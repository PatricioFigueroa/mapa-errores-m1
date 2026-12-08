import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { copyFileSync, existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { test } from "node:test";

test("copies a selected export and replaces it with default fixtures on the next run", () => {
  const scratch = mkdtempSync(resolve("copy-fixtures-test-"));
  try {
    const web = join(scratch, "web");
    const script = join(web, "scripts", "copy-fixtures.mjs");
    const fixtures = join(scratch, "contracts", "fixtures");
    const exported = join(scratch, "manual export");
    const assets = join(web, "public", "assets", "artifacts");
    mkdirSync(join(web, "scripts"), { recursive: true });
    mkdirSync(fixtures, { recursive: true });
    mkdirSync(join(exported, "model", "onnx"), { recursive: true });
    copyFileSync(new URL("./copy-fixtures.mjs", import.meta.url), script);
    writeFileSync(join(fixtures, "manifest.json"), '{"model_id":"fixture-random-vectors"}');
    writeFileSync(join(exported, "manifest.json"), '{"model_id":"trained"}');
    writeFileSync(join(exported, "model", "onnx", "model_quantized.onnx"), "test model");
    const env = { ...process.env };
    delete env.ARTIFACTS_DIR;
    delete env.MODEL_SOURCE;

    execFileSync(process.execPath, [script], { cwd: web, env: { ...env, ARTIFACTS_DIR: "../manual export" } });
    assert.equal(JSON.parse(readFileSync(join(assets, "manifest.json"), "utf8")).model_id, "trained");
    assert.equal(readFileSync(join(assets, "model", "onnx", "model_quantized.onnx"), "utf8"), "test model");

    execFileSync(process.execPath, [script], { cwd: web, env });
    assert.equal(JSON.parse(readFileSync(join(assets, "manifest.json"), "utf8")).model_id, "fixture-random-vectors");
    assert.equal(existsSync(join(assets, "model")), false);
  } finally {
    rmSync(scratch, { recursive: true, force: true });
  }
});

test("a Hub build copies only the public export files and rejects a modified question", () => {
  const scratch = mkdtempSync(resolve("copy-fixtures-test-"));
  try {
    const web = join(scratch, "web");
    const script = join(web, "scripts", "copy-fixtures.mjs");
    const fixtures = join(scratch, "contracts", "fixtures");
    const exported = join(scratch, "demo");
    const assets = join(web, "public", "assets", "artifacts");
    mkdirSync(join(web, "scripts"), { recursive: true });
    mkdirSync(fixtures, { recursive: true });
    mkdirSync(join(exported, "model"), { recursive: true });
    copyFileSync(new URL("./copy-fixtures.mjs", import.meta.url), script);
    copyFileSync(new URL("../../contracts/fixtures/bank.json", import.meta.url), join(fixtures, "bank.json"));
    const bank = JSON.parse(readFileSync(join(fixtures, "bank.json"), "utf8"));
    for (const question of bank.questions) {
      for (const tag of Object.values(question.tags).flat()) tag.source = "model";
    }
    writeFileSync(join(exported, "bank.json"), JSON.stringify(bank));
    for (const file of ["manifest.json", "catalog.json", "catalog.f32"]) {
      writeFileSync(join(exported, file), "{}");
    }
    writeFileSync(join(exported, "model", "weights.onnx"), "test model");
    writeFileSync(join(exported, "extra.txt"), "extra file");
    const env = { ...process.env, ARTIFACTS_DIR: exported, MODEL_SOURCE: "example/demo-libre" };
    const run = () => execFileSync(process.execPath, [script], { cwd: web, env, stdio: 'pipe' });

    run();
    assert.deepEqual(JSON.parse(readFileSync(join(assets, "model-source.json"), "utf8")), { hub: env.MODEL_SOURCE });
    assert.equal(existsSync(join(assets, "catalog.f32")), true);
    assert.equal(existsSync(join(assets, "model")), false);
    assert.equal(existsSync(join(assets, "extra.txt")), false);

    bank.questions[0].stem = "Modified question";
    writeFileSync(join(exported, "bank.json"), JSON.stringify(bank));
    assert.throws(run, /requires the exported public fixture bank/);
    assert.notEqual(JSON.parse(readFileSync(join(assets, "bank.json"), "utf8")).questions[0].stem, bank.questions[0].stem);
  } finally {
    rmSync(scratch, { recursive: true, force: true });
  }
});
