# Contributing to Alfred

Thank you for your interest in Alfred. Before making changes, read the project's governing engineering documents:

- [docs/Rules.md](docs/Rules.md) — mandatory engineering, UI, security, and testing rules
- [docs/Architecture.md](docs/Architecture.md) — four-layer architecture and trust boundaries
- [docs/Phases.md](docs/Phases.md) — phase gates and acceptance criteria
- [docs/Memory.md](docs/Memory.md) — current state, findings, and lessons learned

## Repository Layout

```text
backend/             FastAPI backend, Gmail OAuth + PKCE, SQLite FTS5, Ollama AI supervisor
frontend/            React + TypeScript + Vite desktop UI
desktop/src-tauri/   Tauri 2 / Rust Windows shell, sidecar supervisor, NSIS installer hooks
tools/               Release build/verification scripts and documentation generators
docs/                PRD, architecture, design spec, ADRs, phase gates, and Obsidian vault
```

Legacy Streamlit prototype files (`src/`, `config/`, `Data_clean/`, `run_app.py`, root `requirements.txt`) are kept for historical reference only per [ADR-006](docs/decisions/ADR-006-legacy-prototype-stays-in-tree.md). Do not import from or add dependencies to them.

## Local Setup

1. **Python 3.12+**
   ```powershell
   py -3.12 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r backend\requirements.txt python-dotenv
   ```
2. **Node.js 22+ / npm**
   ```powershell
   npm --prefix frontend ci
   ```
3. **Rust stable + Tauri CLI 2**
   ```powershell
   cargo install tauri-cli --version "^2.0.0" --locked
   ```

## Required Verification Checks

Run all applicable suites before opening a pull request:

```powershell
# Backend & Python lint
py -3.12 -m ruff check backend tools
py -3.12 -m pytest backend/app backend/tests -q

# Frontend
npm --prefix frontend run lint
npm --prefix frontend test
npm --prefix frontend run build

# Tools & release contracts
py -3.12 -m pytest tools -q

# Rust / Tauri desktop shell
cd desktop/src-tauri
cargo fmt --check
cargo clippy --all-targets -- -D warnings
cargo test
```

## Packaging & Release Builds

Always use the canonical release script rather than ad-hoc `cargo` commands so the PyInstaller sidecar, freshness check, Tauri bundle, and secret scan execute in order:

```powershell
powershell -File tools/release/build_release.ps1
```

## Security & Privacy Rules

- Never commit `.env`, `backend/.env`, OAuth secrets, tokens, or SQLite mailbox files.
- Never embed `GMAIL_CLIENT_SECRET` in packaged builds (see [ADR-010](docs/decisions/ADR-010-google-oauth-no-client-secret.md)).
- Keep `docs/Memory.md` updated at the end of substantive work sessions.
