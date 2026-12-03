# Architecture Decision Records (ADRs)

This directory records the architectural, security, UX, and distribution decisions governing Alfred. Decisions are append-only; reversing an accepted decision requires a new superseding ADR.

| ADR | Title | Status | Date |
| --- | --- | --- | --- |
| [ADR-001](ADR-001-preserve-four-layer-architecture.md) | Preserve the four-layer architecture (Tauri, React, FastAPI, SQLite/Ollama) | Accepted | 2026-09-26 |
| [ADR-002](ADR-002-shell-owns-process-lifecycle.md) | The native shell owns process lifecycle | Accepted | 2026-09-26 |
| [ADR-003](ADR-003-csprng-session-token.md) | CSPRNG session token, constant-time comparison | Accepted | 2026-09-26 |
| [ADR-004](ADR-004-hand-written-css-design-system.md) | Hand-written CSS is the design system; remove the Tailwind/shadcn preflight | Accepted | 2026-09-26 |
| [ADR-005](ADR-005-accent-colour-and-ambient-layer.md) | Accent colour: teal, and removal of the ambient orb layer | Accepted | 2026-09-26 |
| [ADR-006](ADR-006-legacy-prototype-stays-in-tree.md) | Legacy Streamlit prototype stays in-tree, marked as legacy | Accepted | 2026-09-26 |
| [ADR-007](ADR-007-model-management-via-ollama-api.md) | Model management is built on Ollama's own API | Accepted | 2026-09-26 |
| [ADR-008](ADR-008-no-analytics-in-alfred.md) | No analytics in Alfred, under any circumstances | Accepted | 2026-09-26 |
| [ADR-009](ADR-009-website-in-separate-repository.md) | The public website lives in a separate repository | Accepted | 2026-12-03 |
| [ADR-010](ADR-010-google-oauth-no-client-secret.md) | Google Desktop-app OAuth with PKCE and no client secret | Accepted | 2026-09-26 |
| [ADR-011](ADR-011-sidecar-ownership-and-orphan-sweeping.md) | A sidecar belongs to one instance, and a sweep never crosses instances | Accepted | 2026-11-06 |
| [ADR-012](ADR-012-user-data-lives-outside-the-install-directory.md) | User data lives outside the install directory, and "delete my data" means it | Accepted | 2026-11-09 |
| [ADR-013](ADR-013-installer-downgrade-and-webview2-policy.md) | Installer downgrade prevention and WebView2 bootstrapper policy | Accepted | 2026-12-03 |
| [ADR-014](ADR-014-windows-distribution-nsis-and-signing.md) | Windows distribution format (NSIS-only) and Authenticode signing policy | Accepted | 2026-12-03 |
