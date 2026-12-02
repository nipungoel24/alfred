# Legacy Streamlit Prototype (Historical Reference Only)

> **LEGACY — DO NOT USE**

This directory (`src/`), along with `config/`, `Data_clean/`, `data/`, `run_app.py`, `tests/test_utils.py`, and the root `requirements.txt`, contains the original pre-Alfred Streamlit + LangGraph prototype.

It was superseded by the modern four-layer Alfred desktop application:

- `backend/` — FastAPI backend, Gmail OAuth + PKCE, SQLite FTS5, local Ollama AI
- `frontend/` — React + TypeScript + Vite desktop workspace
- `desktop/src-tauri/` — Tauri 2 / Rust Windows shell and NSIS installer

Per [ADR-006](../docs/decisions/ADR-006-legacy-prototype-stays-in-tree.md), this legacy prototype is retained in-tree for historical context only. No modern build, runtime, test, or packaging path imports or executes any file here.
