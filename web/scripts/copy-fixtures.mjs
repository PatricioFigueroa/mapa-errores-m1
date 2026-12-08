// Angular serves only workspace assets. Stage the copy before replacing the served directory.
import { copyFileSync, cpSync, mkdirSync, mkdtempSync, readFileSync, renameSync, rmSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { isDeepStrictEqual } from "node:util";

const fixtures = fileURLToPath(new URL("../../contracts/fixtures", import.meta.url));
const source = process.env.ARTIFACTS_DIR
  ? resolve(process.env.ARTIFACTS_DIR)
  : fixtures;
const hub = process.env.MODEL_SOURCE;
const assets = fileURLToPath(new URL("../public/assets", import.meta.url));
const scratch = fileURLToPath(new URL("../tmp", import.meta.url));

JSON.parse(readFileSync(join(source, "manifest.json"), "utf8"));
if (hub) {
  if (!/^[\w.-]+\/[\w.-]+$/.test(hub)) {
    throw new Error("MODEL_SOURCE must be a Hugging Face repository ID (owner/name)");
  }
  const readBank = (directory) => JSON.parse(readFileSync(join(directory, "bank.json"), "utf8"));
  const bank = readBank(source);
  const withoutTags = (value) => ({
    ...value,
    questions: value.questions.map(({ tags, ...question }) => question),
  });
  if (!isDeepStrictEqual(withoutTags(bank), withoutTags(readBank(fixtures))) ||
      bank.questions.some(({ tags }) => Object.values(tags).flat().some(({ source }) => source !== "model"))) {
    throw new Error("A Hub build requires the exported public fixture bank with model tags");
  }
}

mkdirSync(assets, { recursive: true });
mkdirSync(scratch, { recursive: true });
const staging = mkdtempSync(join(scratch, "artifacts-"));
const destination = join(assets, "artifacts");
try {
  if (hub) {
    for (const file of ["manifest.json", "catalog.json", "catalog.f32", "bank.json"]) {
      copyFileSync(join(source, file), join(staging, file));
    }
  } else {
    cpSync(source, staging, { recursive: true });
  }
  writeFileSync(join(staging, "model-source.json"), JSON.stringify(hub ? { hub } : {}));
  rmSync(destination, { recursive: true, force: true });
  renameSync(staging, destination);
} finally {
  rmSync(staging, { recursive: true, force: true });
}
