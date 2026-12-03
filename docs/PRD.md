# Alfred — Product Requirements

Status: active
Baseline established: Gate 0, 2026-09-26
Last updated: 2026-12-03 (branch `main`; Gates 0–5 & 7 in-repo controls evidenced)

Every claim in this document is traceable to code, a running command, or an ADR.
Anything not yet true is written in the future tense and marked **NOT YET BUILT**.

---

## 1. Product purpose

Alfred is a local-first Windows desktop application that keeps a private mirror of a
Gmail mailbox on the user's own machine and runs a local language model over it to
answer three questions:

1. What needs my attention?
2. What did I promise to do, and by when?
3. What did somebody actually say?

Alfred is not a mail client. It does not send, modify, delete, or mark mail. It is a
read-only intelligence layer over a mailbox you already own.

## 2. Target users

Stated as roles the product is designed for, not as market segments. Alfred is
Windows-only, Gmail-only, and requires the user to be comfortable running a local
model.

| Role | Why Alfred fits |
| --- | --- |
| Individual knowledge worker on Windows | Wants a daily briefing without opening Gmail. Accepts installing Ollama. |
| Privacy-sensitive professional | Needs mail triaged without handing content to a cloud AI vendor. |
| Technical evaluator | Wants to read the source, run it locally, and verify the privacy claims. |

Explicitly not a target: non-Windows platforms, non-Gmail providers, organisations
requiring Google Workspace admin controls, shared/multi-user machines, and anyone
requiring a compliance certification. See §13 Non-goals.

## 3. User problems

Each problem below is one the current code demonstrably addresses.

| # | Problem | Current implementation |
| --- | --- | --- |
| P1 | Inbox triage is manual and inconsistent | `backend/app/mail/eligibility.py` classification, `backend/app/ai/service.py` analysis, Overview briefing |
| P2 | Commitments buried in mail threads are missed | `backend/app/services/task_derivation.py` derives tasks + deadlines, `frontend/src/features/tasks/TasksPage.tsx` |
| P3 | Search in a large mailbox is slow and imprecise | SQLite FTS5 + BM25, `backend/app/db/repositories.py:369` |
| P4 | AI output cannot be trusted without the source | `frontend/src/mail/SourceEmailPreview.tsx` opens the exact source message |
| P5 | False positives destroy trust in AI output | Durable dismissal, `backend/app/db/repositories.py:861` |
| P6 | Mail content must not leave the machine | Ollama-only, no cloud AI fallback, `backend/app/ai/ollama_client.py` |
| P7 | Mail tokens must be protected at rest | Windows DPAPI, `backend/app/db/secure_store.py` |
| P8 | A large mailbox cannot be synced in one blocking pass | Durable backfill job, `backend/app/mail/backfill.py` |

## 4. Product principles

1. **Local-first, not local-only.** Mail sync talks to Google. AI inference does not
   leave the machine. The product must be honest about which is which.
2. **Show the source.** Every AI-derived claim links to the message it came from.
3. **AI can be wrong, and the UI says so.** Corrections are first-class, not hidden.
4. **Degrade, never block.** Ollama being down must not make the mailbox unusable.
5. **One process, one window, one launch.** The user never runs Alfred twice.
6. **Read-only.** Alfred never writes to Gmail. This is a scope boundary, not a phase.
7. **No invented telemetry.** Alfred has no analytics. Ever.

## 5. Primary workflows

### W1 — First run
Detect Ollama → detect or install the model → connect Gmail via system browser →
initial Inbox sync → background All Mail backfill → background analysis queue →
workspace ready. Current state: steps 3-7 exist; **steps 1-2 are NOT YET BUILT**
(see `docs/Phases.md` Phase 2).

### W2 — Daily briefing
Open Alfred → Overview → read the generated briefing → act on attention items →
open the source email for anything surprising. Exists.

### W3 — Triage the inbox
Mail → Gmail category tabs → read → mark Later → archive. Exists.

### W4 — Search
`Ctrl+K` → typed query with operators (`from:`, `subject:`, `is:`, `in:`, `has:`,
`after:`, `before:`, `category:`) → local FTS5 results. Exists.
Parser: `frontend/src/search/searchParser.ts`.

### W5 — Correct the AI
Tasks → open source preview → mark **Not a task** or override priority → the
correction survives re-derivation. Exists.

### W6 — Recover from a bad state
Failure screen → read diagnostic code → open the log file → Retry. Partially exists;
see F7 in `docs/Memory.md`.

## 6. Desktop features

Verified present in the working tree:

- Mail workspace with resizable Mail / Reader / Intelligence panes, layout persisted
  (`frontend/src/mail/MailWorkspace.tsx`, `frontend/src/mail/layoutStore.ts`)
- Inbox and All Mail scopes; All Mail kind filters for Sent and Archived
- Gmail category tabs (Primary, Social, Promotions, Updates, Forums) with live counts
- Structured local search over the mirrored mailbox
- Tasks and Deadlines pages with source-message preview
- Multi-account support with an account selector
- Background All Mail backfill with progress, pause, retry
- Local AI status surfaced in the rail and header
- Light and dark themes, including system-following
- Configurable pane layout, validated and versioned
- Task priority override and durable task dismissal

## 7. Onboarding

**NOT YET BUILT.** Today a first-run user must independently install Ollama, pull a
model, and create their own Google OAuth Desktop client. This is documented in
`README.md` but is a manual procedure, not product onboarding. Required: a first-run
checklist that detects runtime state and walks the user through what is missing.

## 8. Gmail integration

- Google OAuth 2.0 with PKCE (S256), Desktop-app client type
- System browser for consent — **NOT YET BUILT**; the current implementation opens a
  `window.open` popup (`frontend/src/features/accounts/AccountsPage.tsx:22`)
- Scopes: `userinfo.email`, `gmail.readonly`. No send or modify scope. This is
  deliberate and enforced in `backend/app/mail/providers/gmail.py:20-23`
- Access + refresh tokens encrypted with Windows DPAPI
- Initial sync, incremental history sync, and progressive All Mail backfill
- Token refresh with re-encryption on every refresh
- Disconnect (`DELETE /api/accounts/{id}`) and account deletion

## 9. Local AI

- Ollama at a configurable `OLLAMA_BASE_URL`, default `http://127.0.0.1:11434`
- Default model `qwen3:4b`
- Structured JSON output via Pydantic schemas passed to Ollama's `format` parameter
- Content-fingerprint + model + schema-version cache key
- Prompt-injection defence in the analysis prompt (rule 9, `backend/app/ai/service.py:41`)
- HTML/quote/signature/base64 stripping before inference (`_prepare_body`)
- Runtime supervision with a bounded backoff schedule `(5, 10, 20, 30, 30)`
- One-time Ollama auto-start attempt when the binary is found
- Inference metrics recorded to SQLite (`inference_metrics` table)

## 10. Model management

**NOT YET BUILT.** Today the model name is a build-time constant. Required product
states: `MODEL_RUNTIME_MISSING`, `MODEL_RUNTIME_STARTING`, `MODEL_DOWNLOAD_REQUIRED`,
`MODEL_DOWNLOADING`, `MODEL_READY`, `MODEL_FAILED`, with real progress, size, disk
requirement, cancel, and resume. See `docs/Phases.md` Phase 2.

## 11. Privacy model

Stated precisely, because the product's credibility depends on it being exact.

| Data | Where it goes | Evidence |
| --- | --- | --- |
| Mail content | The local Ollama endpoint only | `backend/app/ai/ollama_client.py`; no cloud fallback exists in the code |
| OAuth tokens | Encrypted with Windows DPAPI, stored in local SQLite | `backend/app/db/secure_store.py` |
| Mail mirror | `%LOCALAPPDATA%\AlfredData\alfred.sqlite3` | `backend/app/config.py:23-34` |
| Analytics | None. Alfred contains no analytics code. | verified by search |
| Error logs | `%LOCALAPPDATA%\AlfredData\logs\`, rotating, 1 MB x 2 | `backend/sidecar.py:31-34` |

Known deviation from the intended model: if DPAPI is unavailable or fails, tokens fall
back to reversible base64 with no log line (`backend/app/db/secure_store.py:41-44`).
This is a defect, tracked in `docs/Memory.md`, not an accepted design.

## 12. Settings

Present: theme preference, account list, build identity. **NOT YET BUILT:** model
selection, sync scope, AI behaviour, data location, log access, backup/restore.

## 13. Public website

**NOT YET BUILT.** No website of any kind exists in the repository — verified by
searching for every common site framework config and site directory name; there are
zero matches. Required surface and content rules are in `docs/Phases.md` Phase 6 and
`docs/Rules.md` §UI.

Two constraints on the website plan, stated now so they are not discovered late:

1. **No page may be created to fill a route list.** The required page list in
   `docs/Phases.md` is a ceiling, not a quota.
2. **`/case-studies` cannot ship.** It requires real customers. Until real evidence
   exists, the honest options are to omit the route or to publish a page that explains
   Alfred is pre-release and has no case studies. A page of invented testimonials is
   forbidden by `docs/Rules.md` and by the product's own integrity.

## 14. Installer and distribution

Present: NSIS per-user installer (`ADR-014`, `allowDowngrades: false` per `ADR-013`),
real teal brand icon asset set (`ADR-005`), publisher/installer metadata, `externalBin`
secret-free sidecar (`ADR-010`), single-source `release-manifest.json` + `SHA256SUMS.txt`,
extended `verify_windows_install.ps1` (orphan-process and `ADR-012` checks), GitHub
Actions CI (`.github/workflows/ci.yml`), and clean-runner release workflow
(`.github/workflows/release.yml`).

**NOT YET BUILT / EXTERNAL:** Authenticode code signing (explicitly deferred for preview
builds per `ADR-014`), MSI (explicitly declined per `ADR-014`), any published GitHub
Release binary, in-app auto-update, live GitHub Actions release-workflow run, and
clean-profile destructive uninstall verification.

## 15. Non-goals

These are rejected deliberately. Adding them requires a new ADR.

1. Sending, replying to, deleting, or modifying mail.
2. Non-Gmail providers.
3. macOS or Linux desktop builds.
4. Cloud AI inference, or any AI fallback that leaves the machine.
5. Team, multi-user, or shared-mailbox support.
6. A mobile application.
7. Telemetry of any kind inside Alfred.
8. Alfred-as-a-service or any hosted component.
9. A calendar, contacts, or task-manager replacement. Alfred derives tasks *from mail*;
   it is not a task manager.

## 16. Acceptance criteria

The product is production-ready only when all of the following are evidenced. Each maps
to a gate in `docs/Phases.md`.

### Startup and process
- [x] AC-1 A single launch produces exactly one visible Alfred window. Verified in Gate 1
      (`16/16` PASS; `StartupGate` reveals the single window once ready and single-instance
      refocuses existing window).
- [x] AC-2 No console window appears in a release build. Verified in Gate 1 (`main.rs`
      `windows_subsystem = "windows"`, `CREATE_NO_WINDOW` on all child commands, and
      `supervisor.py` detached Ollama spawn without `DETACHED_PROCESS` conflict).
- [x] AC-3 Closing Alfred leaves no `alfred-backend.exe` process. Verified in Gate 1
      (ownership-tracked `ProcessRegistry` per `ADR-011`, Rust unit tests, and
      `verify_windows_install.ps1 -ExpectStopped`).
- [x] AC-4 A cold backend start that exceeds the timeout produces a named failure
      state with a diagnostic code, not a raw error string. Verified in `main.rs`
      (`StartupPhase` + `DiagnosticCode`) and `StartupGate.test.tsx`.
- [x] AC-5 Backend stdout/stderr reach the log in a packaged build. Verified in Gate 1
      (redacting file logger writes to `%LOCALAPPDATA%\AlfredData\logs\desktop.log`).

### Gmail
- [ ] AC-6 Consent opens in the system browser. Implemented via `@tauri-apps/plugin-opener`
      and unit-tested (`openExternal.test.ts`, `AccountsPage.states.test.tsx`); live OS
      browser consent with real user Google credentials remains interactive (Gate 2).
- [x] AC-7 A denied or cancelled consent shows a real message and leaves the app usable.
      Verified in Gate 2 (`test_a_denied_callback_releases_its_state_immediately`).
- [x] AC-8 Expired authorization refreshes transparently; unrecoverable expiry prompts
      reconnect. Verified in Gate 2 (`AccountsPage.states.test.tsx`).
- [x] AC-9 The connected account is visibly identified, with disconnect and reconnect.
      Verified in Gate 2 (`AccountsPage.states.test.tsx`).

### Local AI
- [x] AC-10 A machine with no Ollama reaches a usable first-run state with clear
      instructions. Verified in Gate 2 (`FirstRunChecklist`, `SettingsPage.states.test.tsx`).
- [ ] AC-11 Model download shows real progress, real size, and supports cancel/retry.
      Streaming progress, cancellation, and interrupted-download recovery verified live
      with `smollm:135m` (Gate 2); remote unpulled size before download start is not
      exposed by Ollama's local API and is honestly reported as unknown until streaming begins.
- [x] AC-12 Killing Ollama mid-session pauses AI work and the mailbox stays usable.
      Verified in Gate 1/2 (`AISupervisor` degradation state keeps mailbox operational).

### Data and correctness
- [x] AC-13 Schema migration is fail-closed and leaves a restorable backup. Verified in
      `backend/tests/test_database_migrations.py` (`MigrationSafetyError`).
- [x] AC-14 Search never returns a message the user cannot open. Verified across FTS5
      repository queries and frontend search/reader tests.
- [x] AC-15 Every AI-derived task and deadline is traceable to a source message. Verified
      via `source_email_id` and `SourceEmailPreview` (`TasksPage.test.tsx`,
      `DeadlinesPage.test.tsx`, `OverviewPage.test.tsx`).

### Interface
- [x] AC-16 One primary H1 per page. Verified in Gate 3 (`WorkspaceHeader` owns the single
      `<h1>` on all 6 views; tested in `app.test.tsx` and verified live at `1280px` & `900px`).
- [x] AC-17 Skip-to-content exists. Verified in Gate 3 (`focus.test.tsx` and live browser pass).
- [x] AC-18 Full keyboard operation, including the `radiogroup` in `ThemeToggle`, `Ctrl+1..6`,
      `Ctrl+K`, `?` shortcuts dialog, and roving-tabindex Mail `listbox`. Verified in Gate 3
      (`11/11` live keyboard checks).
- [x] AC-19 `prefers-reduced-motion` honoured. Verified in Gate 3 (`motion.css`, `tokens.css`,
      `styles.test.ts`).
- [x] AC-20 No unexpected console errors. Verified in Gate 3 (F20 `MailWorkspace` warning fixed,
      `0` live browser console errors across all 6 pages, and `0` Vitest stderr warnings).

### Build and distribution
- [x] AC-21 No source maps in the production bundle. Verified (`0` `.map` files in
      `frontend/dist`; enforced in `ci.yml`, `release.yml`, and `test_distribution_gate7.py`).
- [x] AC-22 Document title is `Alfred`, never Vite/React/localhost. Verified in Gate 0/3.
- [ ] AC-23 The installer is built from source in CI, not only on one machine.
      `.github/workflows/release.yml` is authored and contract-tested; requires live GitHub
      Actions execution with `GMAIL_CLIENT_ID` configured (Gate 7).
- [ ] AC-24 Install, upgrade, and uninstall are verified on a clean machine. Reinstall and
      upgrade data preservation were verified 2026-11-09 and NSIS uninstall hooks are
      `makensis`-tested; full clean-profile destructive uninstall remains (Gate 7).
- [x] AC-25 Release artifacts carry checksums. `tools/release/make_release_manifest.py` emits
      `release-manifest.json` and `SHA256SUMS.txt` alongside `Alfred_<version>_x64-setup.exe`
      in both `build_release.ps1` and `.github/workflows/release.yml` (Gate 7).

### Public website
- [ ] AC-26 Every page has unique title, description, and canonical URL. *(Separate repo per `ADR-009`.)*
- [ ] AC-27 `/robots.txt`, `/sitemap.xml`, `/llms.txt`, and `favicon.ico` resolve. *(Separate repo per `ADR-009`.)*
- [ ] AC-28 Structured data validates and contains no fabricated ratings, reviews,
      counts, or locations. *(Separate repo per `ADR-009`.)*
- [ ] AC-29 No fake testimonials, metrics, or customer photography anywhere. *(Separate repo per `ADR-009`.)*

### Security
- [x] AC-30 The Google OAuth client secret is not extractable from the shipped binary.
      Verified in Gate 5 (`ADR-010`: `build_sidecar.py` refuses to stage a secret, frozen
      `config.py` rejects it, and `scan_release_secrets.py` passes on all release artifacts).
- [x] AC-31 DPAPI failure is loud, not a silent downgrade to base64. Verified in Gate 5
      (`SecureStoreUnavailable` → `HTTP 503 CREDENTIAL_STORE_UNAVAILABLE`, `test_secure_store.py`).
- [x] AC-32 The runtime session token comes from a CSPRNG. Verified in Gate 5 (256-bit OS
      CSPRNG via `getrandom` in `main.rs`, 5 unit tests).
- [x] AC-33 Token comparison is constant-time. Verified in Gate 5 (`secrets.compare_digest`
      in `backend/app/main.py`).
- [x] AC-34 `postMessage` from the OAuth popup is origin-checked. Verified in Gate 2/5
      (D17 in `AccountsPage.tsx` and `AccountsPage.states.test.tsx`).
- [x] AC-35 No Gmail content, token, or credential appears in any log. Verified in Gate 5
      (redacting Rust logger unit tests + `0` hits across `5,058` lines of live `desktop.log`).
- [x] AC-36 The production CSP does not permit the Vite dev origin. Verified in Gate 5
      (`tauri.conf.json` pinned by `check_windows_deployment.py`).
