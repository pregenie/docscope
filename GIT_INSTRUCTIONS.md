# Preparing the GitHub repository

DocScope is licensed under [Apache License 2.0](LICENSE). The configured upstream is `git@github.com:pregenie/docscope.git`. The maintainer controls when to commit, push, change visibility, and publish releases.

## Review before your first public push

1. Read [CONTRIBUTING.md](CONTRIBUTING.md) and run the contributor checks. Review the [tracker](MILESTONE_STATUS.md) for known release and type-check gaps.
2. Inspect `git status --short` and `git diff`. Stage the intended source, documentation, tests, license notices, lockfiles, and build definitions; then review `git diff --cached --stat` and `git diff --cached`.
3. Keep profiles, private documents, credentials, downloaded runtimes, and generated installers out of Git. Use `.env.production.example` and `kubernetes/secrets.example.yaml` only as legacy deployment templates. Copy to the ignored local filenames before customizing them; the desktop application does not need these templates.
4. Review existing history before making it public. Ignoring a file does not remove earlier versions from history. Do not push old tags as current release claims; the current cross-platform release is still being qualified.
5. Retain `LICENSE`, `NOTICE`, `LICENSES/MIT-legacy.txt`, and `THIRD_PARTY_NOTICES.md`. Rebuild artifacts from the Apache-licensed source before publishing them; earlier local candidates predate this licensing update.

## GitHub settings and automation

Choose a repository description such as “Open, sort, search, and read your development documentation.” Consider enabling private vulnerability reporting and protecting the main branch with contributor checks. No deployment credentials are required by the current contributor workflow.

Pushes and pull requests run tests, distribution checks, and an independent type-check job. Existing type errors remain visible. The manually triggered desktop workflow builds development candidates; it does not publish releases. Legacy deployment and push helper scripts are not part of this workflow.

Use a focused imperative commit, for example `chore: prepare DocScope for Apache 2.0 contributions`. The supplied application icon and platform exports are ready to include; see [icon integration](packaging/icons/README.md).
