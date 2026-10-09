# Apache 2.0 preparation evidence

Date: 2026-10-09. Scope: public source preparation in the uncommitted working tree based on `f305429`. No commit, push, release publication, or replacement of the running desktop app was performed.

## Changes and validation

- Official Apache 2.0 text, `NOTICE`, SPDX package metadata, and contributor/security guidance added. The earlier MIT notice matches `git show HEAD:LICENSE` byte for byte.
- `npm run build` passed and collected notices for 83 bundled browser packages, including transitive dependencies. Dependency licenses remain distinct from DocScope's license.
- `python -m build --outdir .build/apache-dist` and `python scripts/verify-distribution.py .build/apache-dist` passed. Source/wheel metadata, license texts, and offline reader assets were inspected.
- `python -m pytest`: **276 passed**, 13 warnings. Critical Ruff syntax/undefined-name check passed. Desktop/distribution build scripts passed focused Ruff/Black; Linux installer shell syntax passed.
- Repository-wide mypy remains failing: **402 errors in 57 files**. Contributor CI exposes this independently from tests.
- Production environment/Kubernetes templates use `.example` names; customized local paths are ignored. A limited credential-pattern scan found no private-key, AWS-key, GitHub-token, or Slack-webhook matches in available source/history. This is not a comprehensive secrets audit.
- `AGENTS.md` is unchanged. Public historical text/JSON evidence has machine-specific paths normalized; originals remain in ignored local build storage.

## Checked package artifacts

These artifacts are local and ignored by Git. Hashes identify the checked build, not future builds or public desktop installers.

| File | SHA-256 |
|---|---|
| `docscope-1.0.0-py3-none-any.whl` | `186db7f0b78d9c381dbafced10f2b2080001404f3dc35e68cbbdc238ed7e50c1` |
| `docscope-1.0.0.tar.gz` | `45cdea90773cfb0bc9ac45adb592ec41cdec48096dd59fa917c1fc927b18ed9e` |

## Remaining release work

The owner is preparing the final icon. Integration hooks exist, but final artwork has not been supplied or tested. Native installers have not been rebuilt for this licensing change. Signing, all-platform qualification, existing quality gates, and owner acceptance remain in the [tracker](../../MILESTONE_STATUS.md). Earlier DMG evidence is retained as historical implementation proof only.
