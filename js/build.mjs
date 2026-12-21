import { build } from "esbuild";
import { copyFileSync, readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
process.chdir(fileURLToPath(new URL(".", import.meta.url)));
mkdirSync("lib", { recursive: true });
for (const [format, file] of [
  ["esm", "index.js"],
  ["cjs", "index.cjs"],
]) {
  await build({
    absWorkingDir: process.cwd(),
    entryPoints: ["src/index.js"],
    platform: "browser",
    format,
    bundle: true,
    minify: true,
    target: "es2022",
    outfile: "lib/" + file,
  });
}
for (const file of ["index.d.ts", "index.d.cts"])
  copyFileSync("src/index.d.ts", "lib/" + file);
writeFileSync(
  "lib/NOTICES.txt",
  ["tr46/LICENSE.md", "punycode/LICENSE-MIT.txt"]
    .map((p) => p + "\n" + readFileSync("node_modules/" + p, "utf8"))
    .join("\n\n"),
);
copyFileSync("lib/index.js", "../web/developers/urlens.js");
copyFileSync("lib/NOTICES.txt", "../web/developers/NOTICES.txt");
