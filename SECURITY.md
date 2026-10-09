# Security policy

DocScope is a local application that reads user-selected folders and can save Markdown files. Source permissions, original-byte preservation, untrusted rendering, and draft/conflict recovery are security-sensitive areas.

## Reporting a vulnerability

If private vulnerability reporting is enabled, use this repository's **Security → Report a vulnerability** action. If that action is unavailable, open an issue titled “Request a private security contact” without vulnerability details so the maintainer can arrange a private channel. Do not open a public issue containing an exploit against private files, credentials, session tokens, or personal documents.

Include the affected revision/version, operating system, file format, minimal synthetic reproduction, and expected versus observed behavior. Share a small crafted fixture when possible instead of a real documentation folder. Redact paths and secrets from logs and screenshots.

## Support status

Development currently targets the latest source revision. There is no promised security maintenance window or fully qualified signed desktop release yet. See [MILESTONE_STATUS.md](MILESTONE_STATUS.md) for platform, isolation, and release qualification gaps.

The desktop service is intended for the local machine and loopback interface. The historical Docker/Kubernetes examples are separate, unqualified deployment work; they are not instructions to expose the local reader to the Internet.
