// Angular serves only workspace assets. Stage the copy before replacing the served directory.
import { cpSync, mkdirSync, mkdtempSync, readFileSync, renameSync, rmSync } from "node:fs";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const source = process.env.ARTIFACTS_DIR
  ? resolve(process.env.ARTIFACTS_DIR)
  : fileURLToPath(new URL("../../contracts/fixtures", import.meta.url));
const assets = fileURLToPath(new URL("../public/assets", import.meta.url));
const scratch = fileURLToPath(new URL("../tmp", import.meta.url));

JSON.parse(readFileSync(join(source, "manifest.json"), "utf8"));
mkdirSync(assets, { recursive: true });
mkdirSync(scratch, { recursive: true });
const staging = mkdtempSync(join(scratch, "artifacts-"));
const destination = join(assets, "artifacts");
try {
  cpSync(source, staging, { recursive: true });
  rmSync(destination, { recursive: true, force: true });
  renameSync(staging, destination);
} finally {
  rmSync(staging, { recursive: true, force: true });
}
