# Changelog

All notable changes to Alfred are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

> **Note:** Alfred is currently pre-release alpha software (`0.1.0` on `main`). No official GitHub Release binary has been published yet; build from source using `tools/release/build_release.ps1` as documented in [README.md](README.md).

## [Unreleased] — 0.1.0 Alpha

### Added
- **Desktop shell & startup reliability (Gate 1):**
  - Tauri 2 desktop shell (`desktop/src-tauri`) with single-instance guard, ownership-tracked FastAPI sidecar lifecycle (`ADR-011`), zero flashing Windows console windows, and structured `StartupGate` diagnostic phases.
  - Per-user data-directory isolation (`%LOCALAPPDATA%\AlfredData`) separated from install binaries (`%LOCALAPPDATA%\Alfred`), with verified NSIS uninstall hooks (`ADR-012`).
- **Local AI & Gmail OAuth onboarding (Gate 2):**
  - Local Ollama supervisor (`backend/app/ai/supervisor.py`) with detached auto-start, model catalog selection, live streaming download progress, clean cancellation, and interrupted-download recovery.
  - Gmail OAuth 2.0 + PKCE via system browser (`@tauri-apps/plugin-opener`), bounded TTL OAuth state registry, strict `postMessage` origin validation, multi-account sync, and read-only scopes (`gmail.readonly`, `userinfo.email`).
  - Local SQLite FTS5/BM25 full-text search with structured filters (`from:`, `subject:`, `is:unread`, `is:important`, `in:inbox`) and traceable AI-derived tasks/deadlines.
- **Design system, UX & accessibility (Gate 3):**
  - Teal brand design system (`ADR-005`) across Dark and Light themes, zero ambient orbs or decorative motion loops, and global `prefers-reduced-motion` support.
  - Single `<h1>` per page, skip-to-content link, WAI-ARIA `listbox`/`option` roving-tabindex message navigation (`ArrowDown`/`ArrowUp`/`Home`/`End`), `Ctrl+1`–`Ctrl+6` page shortcuts, `Ctrl+K` search focus, and discoverable `?` keyboard shortcuts dialog.
  - Verified zero horizontal overflow at `900px` and `1280px` in both themes.
- **Performance & virtualization (Gate 4):**
  - Route-level `React.lazy` code splitting and Vite vendor chunking (entry JS reduced `406.81 kB → 64.51 kB`, largest chunk `178.14 kB`), four-sheet CSS architecture, and `@tanstack/react-virtual` message list virtualization (5,000 messages mount `< 40` DOM rows).
- **Security hardening (Gate 5):**
  - Secret-free packaged sidecar builds (`ADR-010`) with byte-level `scan_release_secrets.py` verification and runtime refusal of `GMAIL_CLIENT_SECRET` in frozen mode.
  - Windows DPAPI credential encryption (fail-closed, version-tagged), 256-bit OS CSPRNG session token with constant-time comparison, disabled `/docs`/`/openapi.json` in packaged runs, uniform JSON error envelope, RFC-3986 OAuth URL encoding, and redacting desktop logs.
  - Pinned `allowDowngrades: false` and `downloadBootstrapper` WebView2 policy (`ADR-013`).
- **Distribution, branding & CI (Gate 7):**
  - Full teal Alfred brand icon asset set (`tools/generate_icons.py`, SVG, 16–512 px PNGs, multi-size `icon.ico`, NSIS `installerIcon`) and complete publisher metadata in `tauri.conf.json`.
  - Documented NSIS-only Windows packaging and unsigned preview checksum policy (`ADR-014`).
  - Canonical build pipeline (`tools/release/build_release.ps1`) emitting single-source `release-manifest.json` and `SHA256SUMS.txt`, extended `tools/release/verify_windows_install.ps1` (orphan process & ADR-012 checks), and GitHub Actions CI (`.github/workflows/ci.yml`) + Windows release workflow (`.github/workflows/release.yml`).
- **Governance & documentation:**
  - Architecture Decision Records (`docs/decisions/ADR-001` through `ADR-014`), [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), and automated Obsidian knowledge-graph generation.

---

## Historical Archive — Pre-Alfred Prototype (2026-01)

Before Alfred became a local-first Windows desktop application, an early Streamlit + CSV prototype existed under `src/`, `config/`, and `Data_clean/`. That prototype was retired and is preserved in-tree strictly for historical context under [ADR-006](docs/decisions/ADR-006-legacy-prototype-stays-in-tree.md). Do not use it.
