## Summary

- What does this change do and why?
- Related issue / ADR / phase gate (if applicable):

## Verification

Run the applicable verification suites before requesting review:

- [ ] Backend: `py -3.12 -m pytest backend/app backend/tests -q`
- [ ] Tools: `py -3.12 -m pytest tools -q`
- [ ] Frontend: `npm --prefix frontend run lint && npm --prefix frontend test && npm --prefix frontend run build`
- [ ] Rust/Tauri: `cargo fmt --check && cargo clippy --all-targets -- -D warnings && cargo test` (in `desktop/src-tauri`)

## Checklist

- [ ] No secrets, `.env` files, or real OAuth credentials committed (`ADR-010`)
- [ ] No source maps or dev dependencies introduced into production bundles
- [ ] User data path isolation (`%LOCALAPPDATA%\AlfredData`) preserved (`ADR-012`)
- [ ] Relevant documentation (`docs/Phases.md`, `docs/Memory.md`, ADRs, `README.md`) updated if behavior or contracts changed
