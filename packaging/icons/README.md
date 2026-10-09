# Application icon

The project owner supplied the DocScope icon on 2026-10-09. `docscope-source.png` preserves the original 1254 × 1254 PNG byte for byte, including transparency. Exports resize the supplied artwork without changing its design.

| File | Use |
|---|---|
| `packaging/icons/docscope-source.png` | Original artwork; regenerate exports from this file |
| `packaging/icons/docscope.icns` | macOS application icon, through 1024 px |
| `packaging/icons/docscope.ico` | Windows application/installer icon; 16, 24, 32, 48, 64, 128, 256 px |
| `packaging/icons/docscope.png` | Linux menu icon, 512 px |
| `docscope/web/static/docscope-icon.png` | Application header, 128 px |
| `docscope/web/static/favicon.ico` | Browser icon, 16/32/48 px |
| `docscope/web/static/favicon-32.png` | Browser PNG icon, 32 px |
| `docscope/web/static/apple-touch-icon.png` | Home-screen/bookmark icon, 180 px |

## Regenerate and package

On macOS, run `node scripts/build-icons.mjs`. It uses the system `sips` and `iconutil` tools and writes intermediate images under ignored `.build/`. Commit the exported icons; Windows/Linux builders use them directly without requiring those macOS tools. Run `npm run build` before rebuilding the desktop application.

`build-desktop.py` selects the platform icon automatically. `--icon PATH` overrides the native application icon. Windows installer branding uses the checked-in ICO; Linux menu integration uses the bundled PNG. Rebuild the application to change its native icon; refreshing the browser alone cannot update an already built app bundle.

Keep the original artwork and generated formats together. The icon is included under the project's Apache 2.0 terms. Platform shell/installer checks on Windows and Linux remain part of release qualification.
