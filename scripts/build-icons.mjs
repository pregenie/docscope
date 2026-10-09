// Convert the supplied artwork without changing its design or transparency.
// Regeneration uses macOS sips/iconutil; other platforms use the checked-in exports.
import { execFile } from "node:child_process";
import { cp, mkdir, mkdtemp, readFile, writeFile } from "node:fs/promises";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { promisify } from "node:util";

if (process.platform !== "darwin") {
  throw new Error(
    "Regenerate icons on macOS; committed exports work on every target.",
  );
}
const run = promisify(execFile);
const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const icons = join(root, "packaging/icons");
const source = join(icons, "docscope-source.png");
const web = join(root, "docscope/web/static");
await mkdir(join(root, ".build"), { recursive: true });
const work = await mkdtemp(join(root, ".build/icons-"));
const iconset = join(work, "DocScope.iconset");
await mkdir(iconset);

for (const size of [16, 24, 32, 48, 64, 128, 180, 256, 512, 1024]) {
  await run("sips", [
    "-z",
    String(size),
    String(size),
    source,
    "--out",
    join(work, `${size}.png`),
  ]);
}
for (const size of [16, 32, 128, 256, 512]) {
  await cp(
    join(work, `${size}.png`),
    join(iconset, `icon_${size}x${size}.png`),
  );
  await cp(
    join(work, `${size * 2}.png`),
    join(iconset, `icon_${size}x${size}@2x.png`),
  );
}
await run("iconutil", [
  "-c",
  "icns",
  iconset,
  "-o",
  join(icons, "docscope.icns"),
]);

// ICO supports PNG-compressed entries on every supported Windows version.
async function writeIco(destination, sizes) {
  const images = await Promise.all(
    sizes.map((size) => readFile(join(work, `${size}.png`))),
  );
  const directory = Buffer.alloc(6 + sizes.length * 16);
  directory.writeUInt16LE(1, 2);
  directory.writeUInt16LE(sizes.length, 4);
  let offset = directory.length;
  for (const [i, size] of sizes.entries()) {
    const entry = 6 + i * 16;
    directory[entry] = directory[entry + 1] = size === 256 ? 0 : size;
    directory.writeUInt16LE(1, entry + 4);
    directory.writeUInt16LE(32, entry + 6);
    directory.writeUInt32LE(images[i].length, entry + 8);
    directory.writeUInt32LE(offset, entry + 12);
    offset += images[i].length;
  }
  await writeFile(destination, Buffer.concat([directory, ...images]));
}
await writeIco(join(icons, "docscope.ico"), [16, 24, 32, 48, 64, 128, 256]);
await writeIco(join(web, "favicon.ico"), [16, 32, 48]);
await cp(join(work, "512.png"), join(icons, "docscope.png"));
await cp(join(work, "128.png"), join(web, "docscope-icon.png"));
await cp(join(work, "32.png"), join(web, "favicon-32.png"));
await cp(join(work, "180.png"), join(web, "apple-touch-icon.png"));
console.log(
  "Generated macOS, Windows, Linux, browser, and header icons from the supplied PNG.",
);
