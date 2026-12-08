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
