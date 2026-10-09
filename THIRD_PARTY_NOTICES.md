# Third-party notices

DocScope's own source and documentation are licensed under [Apache License 2.0](LICENSE). This does not change the licenses of its dependencies or bundled assets. The earlier DocScope MIT copyright/permission notice is retained in [LICENSES/MIT-legacy.txt](LICENSES/MIT-legacy.txt).

## Browser assets

`npm ci` installs the exact dependency graph in `package-lock.json`. `npm run build` bundles the reader locally and writes `docscope/web/static/vendor/THIRD_PARTY_LICENSES.txt` and `dependency-manifest.json` from the packages included in the browser bundle. Preserve these files, esbuild legal comments, and the notices shipped with PDF.js fonts/CMaps/Wasm assets.

These dependencies include Markdown-it and its extensions, DOMPurify, Highlight.js, KaTeX, Mermaid, PDF.js, Inter, JetBrains Mono, and their bundled dependencies. Their own license files remain authoritative; DocScope's Apache license does not replace them.

## Python and desktop runtime

`requirements.lock` pins Python runtime dependencies. The desktop builder copies installed Python distribution notices and records the build environment's package versions in `runtime-manifest.json`. That inventory includes build tools and is not a claim that every listed package is bundled. PyInstaller retains its bootloader notices and exception.

The builder includes DocScope's `LICENSE`, `NOTICE`, this document, and the retained MIT notice. Release maintainers must keep all dependency notices alongside distributed binaries and audit the exact build output before publication.

## LibreOffice

The converter is downloaded from The Document Foundation using the version and checksums in `packaging/office-lock.json`. Its application/runtime tree is copied intact, including its licenses and notices. LibreOffice and its components retain their upstream terms; it is not relicensed as DocScope code.

When publishing a desktop binary, preserve the upstream notices and make the corresponding source available as required by those terms. The pinned source archives are available from the [official LibreOffice source archive](https://download.documentfoundation.org/libreoffice/src/). Record the exact converter version and source location with each release. See [LibreOffice licensing](https://www.libreoffice.org/licenses/) for the upstream terms.
