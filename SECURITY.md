# Security Policy

Alfred is a local-first Windows desktop Gmail client. Because it handles personal email and OAuth tokens, security and privacy are core architectural invariants rather than afterthoughts.

## Security Architecture Summary

| Control | Implementation | Reference |
| --- | --- | --- |
| **Gmail permissions** | Read-only scopes only (`gmail.readonly`, `userinfo.email`). Alfred cannot send, modify, or delete email. | [docs/PRD.md](docs/PRD.md) |
| **OAuth authentication** | Google OAuth 2.0 + PKCE opened in the system browser (`@tauri-apps/plugin-opener`). Zero client secret embedded in packaged builds; build & runtime refuse `GMAIL_CLIENT_SECRET` in frozen mode. | [ADR-010](docs/decisions/ADR-010-google-oauth-no-client-secret.md) |
| **Credential storage** | OAuth tokens are encrypted at rest via Windows DPAPI (`CryptProtectData`, version-tagged). DPAPI failure is fail-closed (`HTTP 503`, never downgraded to plaintext/base64). | [docs/PRD.md](docs/PRD.md) |
| **Local IPC authentication** | Each launch generates a fresh 256-bit OS CSPRNG bearer token (`getrandom`), bound to `127.0.0.1` on an ephemeral port and verified in constant time (`secrets.compare_digest`). | [docs/Phases.md](docs/Phases.md) |
| **Packaged surface hardening** | `/docs`, `/redoc`, and `/openapi.json` are disabled and blocked in packaged/authenticated runs. Production CSP permits no `localhost` or dev origins. | [docs/Phases.md](docs/Phases.md) |
| **Tauri least privilege** | Capabilities grant only `core:default` and `opener:default` (no `shell:` permissions). Downgrades are blocked (`allowDowngrades: false`). | [ADR-013](docs/decisions/ADR-013-installer-downgrade-and-webview2-policy.md) |
| **Log redaction** | Desktop logs (`%LOCALAPPDATA%\AlfredData\logs\desktop.log`) scrub bearer tokens, OAuth codes, refresh/access tokens, and credentials before writing. | [docs/Phases.md](docs/Phases.md) |
| **Local-only AI & zero telemetry** | All AI inference runs locally via Ollama (`127.0.0.1:11434`). Alfred sends zero analytics, crash reports, or telemetry. | [docs/PRD.md](docs/PRD.md) |

### Honest Threat-Model Caveat (Windows DPAPI)

Windows DPAPI protects stored OAuth tokens against offline disk extraction and other Windows user accounts on the same machine. It does **not** protect against malicious software already running under the same Windows user session, because any process running as the same user can invoke `CryptUnprotectData`.

## Supported Versions

Alfred is currently pre-release alpha software (`0.1.x` on `main`). Security fixes are applied directly to `main`.

| Version / Branch | Supported |
| --- | --- |
| `main` (`0.1.x` alpha) | Yes |
| Legacy Streamlit prototype (`src/`, `config/`) | No ([ADR-006](docs/decisions/ADR-006-legacy-prototype-stays-in-tree.md) — archived, do not use) |

## Reporting a Vulnerability

**Please do not report security vulnerabilities through public GitHub issues.**

Instead, report vulnerabilities privately via GitHub's private vulnerability reporting on this repository:

- <https://github.com/nipungoel24/alfred/security/advisories/new>

Please include:
1. A clear description of the vulnerability and its potential impact.
2. Steps to reproduce (or a minimal proof-of-concept).
3. The commit SHA or installer version (`release-manifest.json`) affected.
4. Any suggested remediation or mitigation, if known.

### What to Expect

- We will acknowledge receipt of your report and begin triage as promptly as possible.
- We will coordinate a fix on `main` and credit reporters (unless anonymity is requested) once the fix is published.
- Please never include real OAuth tokens, refresh tokens, or private mailbox contents in a report.
