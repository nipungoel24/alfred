# Changelog

All notable changes to Alfred are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

> **Note:** Alfred is currently pre-release alpha software (`0.1.0-alpha.1`). An unsigned Windows x64 pre-release installer (`Alfred_0.1.0_x64-setup.exe`, `SHA256SUMS.txt`, and `release-manifest.json`) is published on [GitHub Releases](https://github.com/nipungoel24/alfred/releases); you can also build from source using `tools/release/build_release.ps1` as documented in [README.md](README.md).

## [Unreleased]

## [0.1.0-alpha.1] — 2026-12-25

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
  - Architecture Decision Records (`docs/decisions/ADR-001` through `ADR-014`), [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md), `.gitattributes`, and automated Obsidian knowledge-graph generation.
  - Light and Dark Mail workspace screenshots in [README.md](README.md) (`docs/assets/alfred-light.png`, `docs/assets/alfred-dark.png`) and `ADR-010` / `ADR-012` alignment across [README.md](README.md), [docs/GMAIL_SETUP.md](docs/GMAIL_SETUP.md), and [.env.example](.env.example).

### Changed
- **Desktop UI craft redesign & live E2E QA fixes (`cdca5a1`, `8dcd881`):**
  - Redesigned window chrome, sidebar rail, tonal Light/Dark surface ladders (`--bg-rail`, `--bg-rail-active`), unified `Inbox | All Mail` scope switcher, single-row category tabs, borderless reader canvas, and docked Intelligence panel; added workspace UI craft skill (`.agents/skills/alfred-desktop-ui-craft/SKILL.md`) and `frontend/AGENTS.md`.
  - Fixed 8 live E2E defects: JSON `Content-Type` header default, linkifier span offset & modern TLD/`tel:` support, `qwen3:4b` `<think>` reasoning stripping + draft Copy action, balanced Intelligence pane toggle, virtualizer callback-ref remounting, human-readable `formatDueDate` formatting, auto-enqueue of unanalyzed inbox messages + **Analyse now** button, and collapsed-rail accessible names.
- **CI, release automation & Dependabot (`6388d04` and follow-up hardening):**
  - Added `tools/release/verify_clean_vm_lifecycle.ps1` (guarded by `-AllowCleanProfileUninstall`) and `makensis` uninstall-hook verification to `.github/workflows/release.yml`, plus automatic tagged GitHub Release publishing (`publish-github-release` on `refs/tags/v*`).
  - Added least-privilege `permissions: contents: read` and `generate_knowledge_graph.py --check` to `.github/workflows/ci.yml`, and grouped weekly `minor`/`patch` updates in `.github/dependabot.yml`.
- **Dependency hygiene & security fixes:**
  - Removed unused `tauri-cli` from `desktop/src-tauri/Cargo.toml` `[dev-dependencies]` (explicitly declaring `tokio` `macros`/`rt` for unit tests), eliminating transitive `zip`, `rsa`, `rustls`, and `rustls-webpki` alerts on Windows.
  - Declared `@types/node` explicitly in `frontend/package.json` `devDependencies` and updated `minimatch` to `11.0.23` (`GHSA-3924-r96c-gp9w`).

---

## Historical Archive — Pre-Alfred Prototype (2026-01)

Before Alfred became a local-first Windows desktop application, an early Streamlit + CSV prototype existed under `src/`, `config/`, and `Data_clean/`. That prototype was retired and is preserved in-tree strictly for historical context under [ADR-006](docs/decisions/ADR-006-legacy-prototype-stays-in-tree.md). Do not use it.
