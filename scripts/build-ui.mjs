import { build } from "esbuild";
import { cp, mkdir, readFile, readdir, writeFile } from "node:fs/promises";
import { dirname, resolve } from "node:path";
const out = "docscope/web/static/vendor";
await mkdir(out, { recursive: true });
const result = await build({
  entryPoints: ["docscope/web/static/js/app.js"],
  bundle: true,
  format: "esm",
  splitting: true,
  outdir: out,
  minify: true,
  sourcemap: false,
  target: ["chrome110", "firefox115", "safari17"],
  assetNames: "assets/[name]-[hash]",
  loader: {
    ".woff2": "file",
    ".woff": "file",
    ".ttf": "file",
    ".svg": "file",
    ".png": "file",
    ".gif": "file",
  },
  legalComments: "linked",
  metafile: true,
});
await cp(
  "node_modules/pdfjs-dist/build/pdf.worker.min.mjs",
  `${out}/pdf.worker.min.mjs`,
);
for (const dir of ["cmaps", "standard_fonts", "wasm"])
  await cp(`node_modules/pdfjs-dist/${dir}`, `${out}/${dir}`, {
    recursive: true,
  });
// Collect actual bundled packages, including transitive dependencies. PDF.js also
// supplies the worker and font assets copied above.
const packages = new Map();
const inputs = [
  ...Object.keys(result.metafile.inputs),
  "node_modules/pdfjs-dist/build/pdf.worker.min.mjs",
];
for (const input of inputs) {
  if (!input.includes("node_modules/")) continue;
  let dir = dirname(resolve(input));
  while (dir.includes("node_modules")) {
    try {
      const pkg = JSON.parse(await readFile(`${dir}/package.json`, "utf8"));
      if (pkg.name && pkg.version) {
        packages.set(dir, pkg);
        break;
      }
    } catch (error) {
      if (error.code !== "ENOENT") throw error;
    }
    dir = dirname(dir);
  }
}
let licenses = "DocScope offline UI dependencies\n\n";
const manifest = [];
for (const [dir, pkg] of [...packages].sort((a, b) =>
  a[1].name.localeCompare(b[1].name),
)) {
  const files = (await readdir(dir))
    .filter((name) =>
      /^(unlicen[sc]e|licen[sc]e|copying|notice|ofl)([._-]|$)/i.test(name),
    )
    .sort();
  if (!files.length) throw new Error(`Missing license notice for ${pkg.name}`);
  manifest.push({
    name: pkg.name,
    version: pkg.version,
    license: pkg.license || "See included notice",
    notices: files,
  });
  for (const name of files) {
    licenses +=
      `\n===== ${pkg.name} ${pkg.version}: ${name} =====\n` +
      (await readFile(`${dir}/${name}`, "utf8")) +
      "\n";
  }
}
await writeFile(`${out}/THIRD_PARTY_LICENSES.txt`, licenses);
await writeFile(
  `${out}/dependency-manifest.json`,
  JSON.stringify(manifest, null, 2) + "\n",
);
const projectNotices = "docscope/web/static/licenses";
await mkdir(projectNotices, { recursive: true });
for (const name of ["LICENSE", "NOTICE", "THIRD_PARTY_NOTICES.md"])
  await cp(name, `${projectNotices}/${name}`);
await cp("LICENSES", `${projectNotices}/LICENSES`, { recursive: true });
