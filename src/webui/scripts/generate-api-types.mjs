import { execFileSync } from "node:child_process";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { compile } from "json-schema-to-typescript";

const root = fileURLToPath(new URL("../../../", import.meta.url));
const webui = fileURLToPath(new URL("../", import.meta.url));
const output = fileURLToPath(new URL("../src/api/generated.ts", import.meta.url));
const schemas = JSON.parse(
  execFileSync("uv", ["run", "python", "src/scripts/export_types.py"], {
    cwd: root,
    encoding: "utf8",
  }),
);

const declarations = await Promise.all(
  Object.entries(schemas).map(([name, schema]) =>
    compile(schema, name, { bannerComment: "", additionalProperties: false }),
  ),
);
const source = [
  "// Generated from Pydantic response models. Do not edit.",
  "// Regenerate with: uv run task api-types",
  "",
  ...declarations,
].join("\n");
const formatted = execFileSync("pnpm", ["exec", "biome", "format", "--stdin-file-path", output], {
  cwd: webui,
  input: source,
  encoding: "utf8",
});

if (process.argv.includes("--check")) {
  if (!existsSync(output) || readFileSync(output, "utf8") !== formatted) {
    console.error("API types are out of date. Run: uv run task api-types");
    process.exitCode = 1;
  }
} else {
  writeFileSync(output, formatted);
  console.log(`API types written to ${output}`);
}
