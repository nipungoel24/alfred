# Alfred — Engineering Memory

Status: active
Last updated: 2026-12-08, Canonical cdca5a1 release installer rebuilt & verified end-to-end (install -> scratch-DB launch -> WM_CLOSE quit -> uninstall -> reinstall, tools 34/34 0 skipped)

---

## Current state

| Field | Value |
| --- | --- |
| Current phase | **7 — Distribution (8/11 PASS — 3 external clean-runner / clean-VM items remain)** |
| Gate 7 | **8/11 PASS** — teal brand icon set (`ADR-005`), publisher/installer metadata, `ADR-014` (NSIS-only + unsigned preview policy), single-source `release-manifest.json` + `SHA256SUMS.txt`, extended `verify_windows_install.ps1` (`10/10` PASS), `.github/workflows/release.yml`; remaining 3 criteria require a clean GitHub Actions run and clean Windows profile uninstall test |
| Gate 6 | **Deferred to separate repository** (`ADR-009` **Accepted** 2026-12-03) |
| Gate 5 | **12/13 PASS** — `/docs` & `/openapi.json` gated, uniform error envelope (`F23`), `get_auth_url` RFC-3986 encoding (`F22`), 0 bare/broad-pass excepts, 0 `print()`, 0 raw SQL in `main.py`, `allowDowngrades: false` + `ADR-013`, 5,058-line log scan clean; only external Google Cloud Console OAuth secret rotation remains for owner |
| Gate 4 | **7/7 PASS** — entry JS `406.81 kB → 64.51 kB`, max chunk `178.14 kB < 200 kB`, 0 dup deps, 4-sheet CSS split, 5,000-msg virtualization + startup & RSS measured |
| Gate 3 | **15/15 PASS** — live production browser QA verified `0` console errors, `11/11` keyboard-only checks, and `0` horizontal overflow at `900x700` across all 6 pages in both Dark & Light themes |
| Gate 2 | **12/14 PASS** (with 2 documented qualifications / external constraints) — see `docs/Phases.md` §Gate 2 |
| Gate 1 | **16/16 PASS** — criterion 13 closed 2026-11-18 and merged to `main` on 2026-12-02 |
| Branch | `main` (sole long-lived branch; `fix/startup-reliability` merged and removed) |
| CI | `.github/workflows/ci.yml` (4/4 jobs green on GitHub Actions) + `.github/workflows/release.yml` (clean-runner Windows NSIS build + checksums) |
| Next milestone | Owner external actions for **Gate 8**: (1) rotate legacy Google OAuth secret in Cloud Console (Gate 5.12), (2) trigger `.github/workflows/release.yml` on GitHub with `GMAIL_CLIENT_ID` set (Gate 7.1), (3) verify install → launch → quit → uninstall on a clean Windows profile (Gate 7.4/7.11) |

### Branch history note

Before 2026-11-06 the productization work lived only on
`feature/mail-workspace-productization-20260907`; `main` sat 40 commits behind at
`2f609e9` and did not contain `docs/PRD.md`, the ADRs, the AI supervisor, FTS5,
multi-account support or most of the test suite. Anyone reading `main` before that
date was reading a pre-Phase-1 repository. `main` is now the only long-lived branch.

### Defects closed in Phase 2

| ID | Finding | Status |
| --- | --- | --- |
| D15 | `OAUTH_STATES` unbounded and never expired | **Closed** — 10-minute TTL, 32-entry cap, oldest-first eviction, denied flows release immediately |
| D17 | No `event.origin` check on the OAuth message | **Closed** — only the backend's own origin is accepted; foreign origins ignored, with a test |
| D18 | OAuth consent opened as an in-app popup | **Closed** — system browser via `@tauri-apps/plugin-opener`; the account list is watched for completion |

Criterion 13 from Gate 1 (`cargo test` driving `BackendSupervisor`) remains
**unresolved** and was not touched in Phase 2.

Historical, for the record only: this table previously read `HEAD at session start
3cea34f (unchanged — nothing committed)` / `Working tree | Source modified, nothing
committed`. That described the working state during the Gate 0 audit session of
2026-09-26 and has not described the repository since `cbb76e6`.

## STARTUP DEFECTS 2026-11-06 (branch `fix/startup-reliability`)

Two user-visible symptoms were reported: a WebView showing "localhost refused to
connect / ERR_CONNECTION_REFUSED", and CMD windows flashing during startup. Both
are closed. A third defect was found while verifying them.

### S1 — the release build navigated to the dev server

`tauri` derives `cfg(dev)` as `!custom-protocol` (tauri 2.11.5 `build.rs:257`), and
under `cfg(dev)` the webview loads `build.devUrl` instead of the embedded frontend.
The crate declared no `custom-protocol` feature, so a plain `cargo build --release`
produced a release binary pointed at `http://localhost:5173`.

Not inferred — Cargo's own build-script output records it:
`target/release/build/alfred-desktop-aee8728231ba8233/output` contains
`cargo:rustc-cfg=dev`, written 2026-10-11 22:00:05 local. `desktop.log` records a
launch at 2026-10-11T16:31:41Z, which is 22:01 IST — one minute later.

`cargo tauri build` passes `tauri/custom-protocol` itself, so the documented build
path was never broken; only the undocumented one was. `Cargo.toml` now declares
`default = ["custom-protocol"]` to close that path too. This does **not** break
`tauri dev`: the CLI strips any default feature enabling `tauri/custom-protocol`
and adds `--no-default-features` (tauri-cli 2.11.4 `src/interface/rust.rs:434-450`).

### S2 — Alfred's own subprocesses allocated console windows

`kill_orphaned_backends` ran `netstat`, one `tasklist` per loopback socket, and a
`taskkill` per match, all through bare `std::process::Command`. From a
`windows_subsystem = "windows"` process each allocates a console window.

### S3 — the orphan sweep killed other instances' healthy backends

Found while reading the same function. The "skip my own port" guard never fired,
because the sweep runs before the spawn. The effective rule was *kill every
`alfred-backend` on the machine*. `desktop.log` 2026-10-12T10:26:15–22Z shows five
instances doing this to each other in a respawn loop. Rewritten around ownership;
see `ADR-011`. The sweep is now two `tasklist` calls, no `netstat`, and does
nothing at all when another Alfred is alive.

### S4 — Ollama auto-start produced the flashing windows

The source outside the Rust shell, and the one that actually matches "windows that
appear and disappear". `supervisor.py` started `ollama serve` with
`DETACHED_PROCESS | CREATE_NO_WINDOW`. Windows ignores `CREATE_NO_WINDOW` when
`DETACHED_PROCESS` is set, so the server got **no** console — and `ollama serve`
then spawns `llama-server.exe`, a console subsystem program, which therefore
allocates a new **visible** console that vanishes when the model finishes loading.

Proven, not assumed. `ollama.exe` was observed with `ParentPid` equal to the
sidecar's uvicorn process, and Ollama is absent from `HKCU\...\Run`, so nothing
else started it. A standalone experiment with the same parent/console-grandchild
shape measured both flag sets:

| creation flags | new visible console windows |
| --- | --- |
| `DETACHED_PROCESS \| CREATE_NO_WINDOW` | **2** |
| `CREATE_NO_WINDOW` | **0** |

`DETACHED_PROCESS` removed. `CREATE_NEW_PROCESS_GROUP` kept, so a console signal
to Alfred cannot reach the shared Ollama server.

### Packaged verification, 2026-11-06

Built with `tools/release/build_release.ps1` (all four stages green, sidecar
rebuilt after the Python change and proven newer than every backend source,
secret scan clean). `DevCfg` on the shipped shell: **False**.

Measured on real launches of the packaged binary against a scratch database, with
an `EnumWindows` sampler at 100–120 ms:

| Criterion | Result |
| --- | --- |
| Correct frontend assets load | **Pass** — `OPTIONS`/`GET /api/accounts`, `/api/emails`, `/api/emails/counts`, `/api/analysis/status` in `desktop.log`. Only the React app issues these; a `cfg(dev)` build issues none |
| One launch, one window | **Pass** — exactly one visible `Tauri Window` titled `Alfred` |
| Second launch starts no second backend | **Pass** — the second `desktop.start` is followed by `window.revealed`, and no second `backend.spawn_requested` |
| Zero console windows from Alfred | **Pass** — 0 `ConsoleWindowClass`; 0 console-hosting windows owned by any Alfred process across two cycles |
| Orphan sweep clears real orphans | **Pass** — two orphans killed in 1.77 s from a deliberately dirty start, 0 surviving |
| Graceful quit leaves no sidecar | **Pass** — `POST /api/shutdown` 200 → `sidecar.exited exit=Some(0)` → `shutdown.exited_cleanly`, 0 processes after both cycles |
| Relaunch works | **Pass** — cycle 2 identical to cycle 1 |

### S4 verified end to end, 2026-11-09

On 2026-11-06 this was the one open gap: Ollama auto-start only fires when no
server is running, and the server started by that day's first test run — under the
old flags — was still alive, so the packaged path could not be re-observed. By
2026-11-09 nothing was running and `127.0.0.1:11434` was unreachable, so the
auto-start path executed for real.

Same packaged binary (shell 2026-11-06 20:54, sidecar 20:52), scratch database,
`EnumWindows` sampler at 120 ms, 75-second observation window:

| Observation | Result |
| --- | --- |
| Ollama auto-started by Alfred | **Yes** — `ollama.exe` pid 26476, parent `alfred-backend` pid 17860 |
| `llama-server.exe` spawned | **Yes** — pid 33404, parent `ollama` pid 26476 |
| New visible console windows | **0** |
| `backend.log` | `ollama_auto_start_attempt` → `ollama_auto_start_success` |
| Graceful quit | `alfred_desktop=0`, `alfred_backend=0` |

The grandchild that produced the visible Windows Terminal window on 2026-11-06 at
roughly +9 s did start, and produced no window. S4 is closed on a packaged
observation, not only on the flag experiment and the unit test.

Ollama itself is left running after Alfred quits. That is deliberate: Alfred does
not own the shared server exclusively, which is also why
`CREATE_NEW_PROCESS_GROUP` is kept.

One process note for future runs: `<repo>\desktop\src-tauri\target\
release\alfred-desktop.exe` was still the 2026-10-12 build after the merge, because
merging source does not rebuild. A verification run must name the binary it tested
and print its timestamp; the first attempt on 2026-11-09 silently exercised the
stale October build and reported a meaningless pass.

### Installed over the October build, 2026-11-09

`Alfred_0.1.0_x64-setup.exe` run with `/S` at 15:25, exit code 0 in 5 s, replacing
the 2026-10-04 shell and 2026-09-27 sidecar at `%LOCALAPPDATA%\Alfred`.

**The database lives inside the install directory.** This is a legacy install:
`_default_database_path()` returns `%LOCALAPPDATA%\Alfred\alfred.sqlite3` when it
exists, and that directory is also `$INSTDIR`. Read before installing, from the
generated `nsis/x64/installer.nsi`, rather than assumed:

- The uninstall section deletes three *named* files — `alfred-desktop.exe`,
  `alfred-backend.exe`, `uninstall.exe` — then `RMDir "$INSTDIR"` with **no `/r`**,
  which fails harmlessly while the database and its `.bak` files remain.
- `PageReinstall` is a *page* function, so `/S` skips it: the old uninstaller is
  never invoked and the binaries are simply overwritten. Zero deletions.
- The uninstaller's "delete app data" checkbox wipes
  `$LOCALAPPDATA\${BUNDLEID}` = `$LOCALAPPDATA\com.alfred.local`, **a directory
  that does not exist**. It therefore deletes none of the user's data. The
  inverse of the feared risk, but still wrong — see finding 6 below.

The mailbox was hashed, backed up to
`%LOCALAPPDATA%\AlfredData\alfred.sqlite3.20261109-pre-install.bak`
(byte-identical, `dae708cc…`, no WAL — cleanly closed), and re-hashed after the
install: **unchanged**. It changed only once the app opened it, as expected.

#### The installed binary is the verified build, proved not assumed

`desktop.log` reports `build=8755929a5cf4`, which is *older* than both fix commits
(`52b5157` 20:58:06, `6ce56df` 20:58:08) because the binary was compiled at 20:53:46
with the fixes still uncommitted in the working tree — the stamp records HEAD, not
the tree. Three independent checks settle what is actually inside it:

| Check | Result |
| --- | --- |
| Sidecar vs `binaries/alfred-backend-…exe` | **byte-identical**, `792fc61a…` |
| Shell vs `target/release/alfred-desktop.exe` | **3 bytes differ**, at one offset: `__TAURI_BUNDLE_TYPE_VAR_UNK` → `…_NSS`. Tauri compiles in the `UNK` placeholder and its NSIS bundler patches the install type into the packaged copy |
| Corrected sweep compiled in | `backend.orphan_sweep_skipped`, `backend.killing_orphan`, `other_instances=` all **present**; `netstat` and `-ano`, used only by the old destructive sweep, both **absent** |

#### Acceptance on the installed build, real database, Start Menu shortcut

| Criterion | Result |
| --- | --- |
| Frontend loads (S1) | **Pass** — real `/api/*` traffic, no `localhost:5173`, no `ERR_CONNECTION_REFUSED` |
| Real mailbox opened | `db_path=…\Alfred\alfred.sqlite3 frozen=True config_present=True token_set=True` |
| Visible `Tauri Window` | **1**, titled Alfred |
| Second launch | `window.revealed` with **no** second `backend.spawn_requested` |
| Peak processes | `alfred_desktop=1`, `alfred_backend=2` (PyInstaller bootloader + child) — no duplicate backend |
| Console windows owned by Alfred (S2/S4) | **0** across 80 s sampled at 120 ms |
| Graceful quit | `POST /api/shutdown` 200 → `sidecar.exited exit=Some(0)` → `shutdown.exited_cleanly` → `alfred_desktop=0 alfred_backend=0` |

Two honest limits on this run:

1. **Ollama auto-start did not re-fire.** The server Alfred started earlier that day
   (`ollama.exe` pid 26476, parent pid 17860 now exited) was still alive, so the
   precondition was absent. A `llama-server.exe` (pid 34420) *did* spawn beneath it
   during the run and produced **0** visible consoles, so the grandchild case was
   observed again — but the auto-start path itself rests on the 13:59 run above.
   A `tasklist`/`netstat` precondition check run through the Bash tool returned
   empty while `Get-Process` found the process: **use `Get-Process` for these
   preconditions**, not `tasklist` through the sandbox.
2. **`phase=RECOVERY diag=AI_RUNTIME_UNAVAILABLE`** at +2.2 s. The AI runtime probe
   ran before `llama-server` was serving at +4 s. The app stayed usable throughout —
   emails, counts and accounts all returned 200. Not caused by the startup fix, and
   adjacent to finding 1 below.

`phase=FATAL_ERROR diag=SIDECAR_EXITED` on clean quit reproduced here too, as
finding 1 predicts.

### Tests — all run 2026-11-06

| Suite | Command | Result |
| --- | --- | --- |
| Rust | `cargo test` from `desktop/src-tauri` | **53 passed** (was 44) |
| Backend | `py -3.12 -m pytest backend/app backend/tests -q` | **381 passed** (was 380) |
| Tools | `py -3.12 -m pytest tools -q` | **18 passed** |
| Frontend | `npm --prefix frontend test` | **395 passed / 33 files** |
| Lint | `npm --prefix frontend run lint` | exit 0 |
| Build | `npm --prefix frontend run build` | exit 0 — 401.35 kB JS / 121.88 kB gzip, 63.75 kB CSS / 10.98 kB gzip (unchanged from Phase 2) |
| Format / lint | `cargo fmt --check`, `cargo clippy --all-targets` | exit 0, no warnings |

**Total: 847 tests, 0 failures, 0 skipped.**

### Open, found here, not fixed

1. ~~**A clean shutdown logs `phase=FATAL_ERROR diag=SIDECAR_EXITED`.**~~ **FIXED 2026-11-18.** Was: The sidecar
   exiting on purpose during `desktop.exit_requested` still drives the fatal
   transition. Cosmetic today because the window is closing, but it pollutes the
   one log a startup failure is diagnosed from. Pre-existing, visible in the
   October logs too.
2. ~~**`pytest tools` is not hermetic**~~ **FIXED 2026-11-18.** Was: — it regenerates the Obsidian vault into the
   working tree as a side effect.
3. ~~**The TypeScript half of `generate_knowledge_graph.py` fails in a worktree**~~ **FIXED 2026-11-18 - and this diagnosis was wrong.** Was:
   with a Node path-length error. The Python and Rust halves complete.
4. ~~**`npm ci` reports 16 vulnerabilities.**~~ **TRIAGED 2026-11-18**, reduced to 12, none reaching the shipped artifact. Was:
   Gate 5 material.
5. ~~**The single-instance race.**~~ **FIXED 2026-11-18** (the logging half). Was: Five `desktop.start` lines were logged in three
   seconds on 2026-10-12 because the line is written before `Builder::build()`
   arbitrates. S3 removes the damage, not the race.
6. ~~**The uninstaller's "delete app data" checkbox deletes nothing.**~~
   **FIXED 2026-11-09 — see ADR-012 and §USER DATA AND THE INSTALLER below.**
7. ~~**`backend.app.main` binds a module-level `Repository` at import time.**~~ **FIXED 2026-11-18.** Was:
   `repo = Repository(settings.database_path)` runs on import, so any reload with
   the `ALFRED_DATABASE_PATH` guard absent opens the user's live mailbox. This is
   the root cause behind the fixture hole fixed under ADR-012, and it is why
   migration may not live anywhere reachable from `get_settings()`. Contained by
   `conftest.SESSION_DATABASE` plus
   `test_no_fixture_unsets_the_live_mailbox_guard`; removing it means making the
   binding lazy, a refactor across every route module. Not attempted.

## USER DATA AND THE INSTALLER 2026-11-09 (ADR-012)

Finding 6 above, fixed. The mailbox now lives at `%LOCALAPPDATA%\AlfredData`,
the uninstaller's checkbox deletes the real locations, and its label says so.
ADR-012 holds the reasoning; this is what the work turned up.

### The installer was never the only problem

The checkbox aimed at `$LOCALAPPDATA\com.alfred.local`, which has never existed,
so ticking it deleted nothing. Leaving it unticked preserved the mailbox only
because `RMDir "$INSTDIR"` lacks `/r`. Both answers were wrong because the
install directory *was* the data directory on this install.

### A migration in the wrong place moved the real mailbox

The first version called `migrate_legacy_user_data()` from
`resolve_database_path()`. `backend.app.main` binds a Repository to
`settings.database_path` **at import time**, and six test fixtures unset
`ALFRED_DATABASE_PATH` in teardown and then `importlib.reload(main_mod)`. So
running `pytest` moved the live mailbox out of the install directory and bound a
Repository to it.

`backend/tests/conftest.py` existed precisely to stop this — "backend tests must
never touch the user's live database" — and those teardowns were undoing it.
**The suite had therefore been opening and writing to the live mailbox long
before this change**; the migration only made the damage visible by also moving
the file.

What it cost, measured rather than assumed: `PRAGMA integrity_check` ok, and all
15 tables identical in row count to the pre-install backup (1068 emails, 230
tasks, FTS matching). Nothing was lost. The file's hash changed because
`Repository.__init__` writes schema/pragmas.

Three changes, not one:

1. Migration has **one** call site, `backend/sidecar.py`, which only the
   packaged app runs. `resolve_database_path()` reports and never moves.
2. `migrate_legacy_user_data()` returns early when `ALFRED_DATABASE_PATH` is
   set — independent of the call site.
3. All six fixtures restore `conftest.SESSION_DATABASE` instead of unsetting the
   variable, and `test_no_fixture_unsets_the_live_mailbox_guard` forbids the
   pattern returning.

Proof the third one works: the mailbox's SHA-256 was unchanged across three
consecutive full `pytest backend/app backend/tests` runs.

### Two traps worth remembering

**`makensis` reads a BOM as part of the first token.** A vendored language file
opening with a `;` comment became the invalid command `<BOM>;` and failed the
bundle step. Tauri's own generated file carries a BOM but opens with a
`LangString`, which is why nobody noticed. `installer/English.nsh` is now ASCII
with no BOM.

**A hook that is never included fails silently.** `!ifmacrodef
NSIS_HOOK_POSTUNINSTALL` is simply false if `installerHooks` is misspelled, and
the build succeeds with no hook — the same shape of no-op as the original
defect. `test_tauri_wires_the_hook_into_the_script_it_compiles` reads the
generated script and asserts the `!include`.

### Tests

| Suite | Command | Result |
| --- | --- | --- |
| Rust | `cargo test` from `desktop/src-tauri` | **53 passed** |
| Backend | `py -3.12 -m pytest backend/app backend/tests -q` | **402 passed** (was 381) |
| Tools | `py -3.12 -m pytest tools -q` | **24 passed** (was 18) |
| Frontend | `npm --prefix frontend test` | **395 passed / 33 files** |
| Lint | `npm --prefix frontend run lint` | exit 0 |
| Format / lint | `cargo fmt --check`, `cargo clippy --all-targets` | exit 0, no warnings |

**Total: 874 passed, 0 skipped, 0 failures**, measured after the release build.
Before it, `tools` reported 22 passed and 1 skip at `test_release_integrity.py:74`
— the sidecar was older than the Python just changed. Rebuilding regenerates the
sidecar, which both clears that skip and gives
`test_tauri_wires_the_hook_into_the_script_it_compiles` a generated script to
read instead of skipping. Run the suite after a build, not before.

The five NSIS tests compile `hooks.nsh` with real `makensis` and execute it.
Five mutations of that file, the original defect included, were each caught.

### Packaged verification

| Check | Result |
| --- | --- |
| Rebuilt installer | exit 0, secret scan PASS, 27.1 MB |
| Installed over a live install | mailbox hash **byte-identical** afterwards |
| App reads the new location | `sidecar_start … db_path=…\AlfredData\alfred.sqlite3` |
| Install directory | holds three binaries and no user data |
| Launch / quit | one `Tauri Window`, `desktop=0 backend=0` after quit |
| Build identity | `build=5d7159ae4917` — the real HEAD this time |

**Not verified:** a real uninstall with the box ticked. It would delete this
machine's actual mailbox, and NSIS resolves `$LOCALAPPDATA` from the shell
folder, so it cannot be pointed at a scratch directory. That direction rests on
the makensis-executed tests of the same file the build compiles; the safe
direction is covered there and on the real install.

### Still open

`backend.app.main` binding a module-level `Repository` at import time is the
root cause behind both the fixture hole and the migration misplacement. The
guard and the contract test contain it; making the binding lazy would remove it,
and that is a refactor across the whole app — not attempted here.

## GATE 3 ENGINEERING & REPO STANDARDS (2026-12-02)

### Worktree consolidation & repository standards (`286de24`, `ebd059a`)

- Committed and fast-forward merged the staged 2026-11-18 worktree (`fix/startup-reliability`) into `main` and removed the stale worktree and branch.
- Added `.github/workflows/ci.yml` running backend pytest, frontend lint/test/build/zero-sourcemap check, tools pytest, and Rust `cargo fmt --check` / `cargo clippy --all-targets -- -D warnings` / `cargo test` on `windows-latest`.
- Added `.editorconfig` and `CONTRIBUTING.md`; updated `.gitignore` and `README.md`.
- Untracked root `alfred-backend-x86_64-pc-windows-msvc.spec` and updated `backend/build_sidecar.py` to emit `.spec` files into `build/` (`--specpath`).
- Applied ADR-006 Phase 3 items: added `LEGACY — DO NOT USE` headers to all 12 legacy Streamlit prototype files and created `src/README.md`.

### Gate 3 dead code, F20, F21, dependencies (`79deda8`)

- **F20 fixed:** `MailWorkspace.tsx::handleToggleIntel` called `group.setLayout()` inside `setIntelVisible`'s updater callback, triggering React's `Cannot update a component (Separator) while rendering a different component (MailWorkspace)` warning. Moved `group.setLayout()` out of the state updater and added a console-error regression assertion in `MailWorkspace.test.tsx`.
- **F21 fixed:** Replaced/removed all four vacuous frontend tests (`tests/priority.test.ts`, two tests in `MailWorkspace.test.tsx`, and the `expect(true).toBe(true)` stub in `focus.retry.test.tsx`).
- Removed unused `tailwindcss` and `@tailwindcss/vite`, moved `@vitejs/plugin-react`, `typescript`, and `vite` to `devDependencies`, and ran `npm audit fix` — **`npm audit` now reports 0 vulnerabilities** (down from 19).
- Deleted obsolete `frontend/DESIGN.md`, empty `features/email/`, `features/inbox/`, `backend/app/api/`, and 4 unused backend constants (`PROMPT_VERSION`, `BACKFILL_CURSOR_FIELDS`, `SYSTEM_LABELS`, `WORKER_CONCURRENCY`).

### Gate 3 accessibility, keyboard navigation & design tokens (`581b908`, `cfe3d52`)

- **Single `<h1>` per page:** Demoted inner page headings on Overview, Tasks, Deadlines, Accounts, and Settings from `<h1>` to `<h2>` so `WorkspaceHeader` owns the single `<h1>` on every view. *Rule 1.4 test update note:* five standalone page tests (`AccountsPage.states.test.tsx`, `OverviewPage.error.test.tsx`, `SettingsPage.error.test.tsx`, `SettingsPage.states.test.tsx`, `TasksPage.error.test.tsx`) previously asserted `level: 1` in isolation without `WorkspaceHeader`, masking the duplicate `<h1>` bug recorded in UI-10; those assertions now expect `level: 2` / zero `<h1>`, and `tests/app.test.tsx` asserts `getAllByRole('heading', { level: 1 }).toHaveLength(1)` across all 6 views.
- **Keyboard-navigable message list:** Upgraded `MessageList`/`MessageRow` from `role="button"` with per-row `tabIndex={0}` to WAI-ARIA `role="listbox"` / `role="option"` with `aria-selected`, single-tab-stop roving tabindex, and `ArrowDown`/`ArrowUp`/`Home`/`End` navigation (`MailWorkspace.focus.test.tsx` updated from `closest('[role="button"]')` to `closest('[role="option"]')` plus new roving-tabindex arrow tests).
- **Discoverable shortcuts:** Added `Ctrl+1..6` top-level view shortcuts and an accessible, focus-trapped `ShortcutsDialog` triggered by `?` or the header Keyboard Shortcuts button (`tests/app.test.tsx`).
- **Design tokens & motion:** Replaced all 9 `color: var(--text-faint)` text usages with `var(--text-muted)`, removed `.status-dot.online`'s infinite `soft-pulse` animation and dead `drift-a/b/c`/`soft-pulse` keyframes from `motion.css`, removed 4 raw `#f28b82` hex fallbacks, aligned `.section-label` to `--text-2xs` / `0.04em`, and added regression guards in `styles.test.ts` (34/34 passing).

### Verification — 2026-12-02 (after full canonical release build)

| Suite | Command | Result |
| --- | --- | --- |
| Rust | `cargo fmt --check`, `cargo clippy --all-targets -- -D warnings`, `cargo test` | **64 passed**, 0 warnings |
| Backend | `py -3.12 -m pytest backend/app backend/tests -q` | **414 passed** |
| Tools | `py -3.12 -m pytest tools -q` | **24 passed, 0 skipped** |
| Frontend | `npm --prefix frontend run lint`, `test`, `build` | **398 passed / 33 files**, 0 lint warnings, 0 source maps (`406.81 kB` JS / `123.61 kB` gzip, `64.61 kB` CSS / `10.98 kB` gzip) |
| Dependencies | `npm --prefix frontend audit` | **0 vulnerabilities** |
| Release build | `powershell -File tools/release/build_release.ps1` | exit 0, `Alfred_0.1.0_x64-setup.exe` (27.1 MB), freshness OK, secret scan **PASS** |

**Total: 900 passed, 0 failed, 0 skipped.** Three live visual/runtime Gate 3 criteria remain explicitly open (recorded keyboard pass, 900px overflow check in both themes, live production console check).

## GATE 5 SECURITY HARDENING (2026-12-03 — `2df0c30`, 12/13 PASS)

Closed every codebase, runtime, packaging, and verification security item in Gate 5:

- **`/docs`, `/redoc`, `/openapi.json` gated (`5.15`):** Disabled on `FastAPI(...)` when `sys.frozen` is true AND blocked with `404 NOT_FOUND` in `runtime_token_middleware` whenever `sys.frozen` or `settings.runtime_token` is set.
- **Uniform API error envelope (`5.11`, F23):** Registered `StarletteHTTPException`, `RequestValidationError` (using `fastapi.encoders.jsonable_encoder` so Pydantic v2 `ValueError` contexts serialize cleanly), `SecureStoreUnavailable`, and catch-all `Exception` handlers so every API error emits `{"error": {"code", "message", "details"}}`.
- **`GmailProvider.get_auth_url` encoding (`5.10`, F22):** Replaced broken `httpx.URL(v)` string interpolation with `urllib.parse.urlencode(params, quote_via=quote)`. *Rule 1.4 test update note:* `backend/tests/test_gmail_mock.py::test_gmail_oauth_url_generation` previously asserted the unencoded substring `"http://localhost/callback" in url` (matching the pre-fix F22 bug); updated to parse the query string with `parse_qs` and assert proper `%3A%2F%2F` percent-encoding.
- **Code hygiene & repository boundary (`5.12–5.14`):** Eliminated all 16 `except Exception: pass` blocks (`config.py`, `db/database.py`, `db/repositories.py`, `mail/providers/gmail.py`, `main.py`), all 7 `print()` calls in `backend/app/`, and both raw `.con.execute(...)` SQL calls in `main.py` (extracted into `Repository.ping()` and `Repository.requeue_interrupted_jobs()`).
- **Installer policies (`5.16–5.17`, D36):** Set `allowDowngrades: false` and pinned `webviewInstallMode: { type: "downloadBootstrapper" }` in `desktop/src-tauri/tauri.conf.json`, documented in `docs/decisions/ADR-013-installer-downgrade-and-webview2-policy.md`.
- **Log & capability verification (`5.18–5.19`):** Scanned all `5,058` lines of live `%LOCALAPPDATA%\AlfredData\logs\desktop.log` → `0` unredacted tokens/secrets; pinned least-privilege Tauri capabilities (`core:default`, `opener:default`, zero `shell:` grants).
- **Regression suite:** Added 14 tests in `backend/tests/test_security_gate5.py`.
- **Verification (2026-12-03, post full canonical release build):** **428 backend, 64 Rust (`fmt`/`clippy -D warnings`/`test`), 24 tools (0 skipped), 402 frontend / 34 files — 918 passed, 0 failed, 0 skipped**; `tools/release/build_release.ps1` (full PyInstaller sidecar + Tauri NSIS bundle + freshness + `scan_release_secrets.py`) exit 0.
- **Remaining external owner action (Gate 5 criterion 12):** Revoke/rotate the historical OAuth client secret in Google Cloud Console and remove it from any untracked local `.env` (all build outputs and `production.env` files are already secret-free).

## GATE 3 LIVE QA CLOSURE & GATE 4 PERFORMANCE (2026-12-02)

### Gate 3 live production browser QA (`c6f633e` — 15/15 PASS)

Executed against the built production bundle (`frontend/dist` via `vite preview` at `http://127.0.0.1:5173`) backed by an isolated scratch FastAPI backend (`127.0.0.1:8765`, seeded scratch SQLite DB, live user mailbox untouched):

- **Console errors:** `0` across all 18 steps (note: browser HUD tracks console errors; non-error `console.warn` is not enumerated separately by the sandbox harness). One scratch `/api/briefing` request returned `504` when local Ollama `qwen3:4b` timed out after 120s; Alfred handled it cleanly with zero JS console errors.
- **Recorded keyboard-only walkthrough (`1280x850` & `900x700`):** `11/11` PASS — `Tab`→`a.skip-link`→`Enter`→`#main-content`, `Ctrl+K`→`Escape`, `?`→`Escape`, `Ctrl+1..6` with `h1Count=1` on all 6 pages, and Mail `listbox` single `tabIndex=0` + `ArrowDown`/`ArrowUp` + `Enter` → reader `<h2>`.
- **900px width overflow (`900x700`, Dark & Light themes):** `12/12` cells PASS (`900/900`, `0` overflowing elements, `scrolledHorizontally=false`) across `Overview`, `Mail` (message selected), `Tasks`, `Deadlines`, `Accounts`, and `Settings`.
- **Visual micro-polish caught in 900px screenshot:** fixed collapsed `.rail-item` width (`width: 36px`) inside `@media (max-width: 1100px)` so the left active accent bar never crowds the icon.

### Gate 4 performance (`f0a3131`, `5163960` — 7/7 PASS)

| Metric | Before | After | Method |
| --- | --- | --- | --- |
| Entry JS chunk | `406.81 kB` raw / `123.61 kB` gzip | **`64.51 kB`** raw / **`19.26 kB`** gzip (**−84.1%**) | `vite build` |
| Largest JS chunk | `406.81 kB` raw (1 monolith) | **`178.14 kB`** raw (`vendor-react-dom`, **< 200 kB**) | `vite build` + `manualChunks` + `React.lazy` |
| Route / dialog chunks | 0 (eager) | 6 lazy chunks (`2.62–9.09 kB` raw) | `React.lazy` + `<Suspense>` in `App.tsx` |
| Duplicated runtime deps | unchecked | **`0`** (`DUPLICATED_RUNTIME_DEPS=[]`) | `package-lock.json` inspection |
| Component CSS | `globals.css`: `3,434` lines (`87.9 kB`) | 4 contiguous sheets (`shell` `166`, `mail` `1,251`, `pages` `1,290`, `globals` `727` lines); compiled CSS byte-identical (`64.62 kB` / `Ch5warce`) | `vite build` + `styles.test.ts` (37 tests) |
| 5,000-msg list render | unmeasured | **`< 40`** mounted `[role="option"]` DOM rows (`168–212 ms` test time) | `MessageList.perf.test.tsx` (`@tanstack/react-virtual`) |
| Cold backend `/health` | unmeasured | **`1,743.8 ms`** (source uvicorn → HTTP 200); **`648 ms`** window reveal / **`4,126 ms`** packaged cold launch → `/health` 200 | Scratch uvicorn bench + `desktop.log` |
| 5,000-msg ingest & query | unmeasured | Ingest `376.4 ms`, list(100) `61.7 ms`, counts `25.1 ms`, FTS5 search `13.9 ms` | Scratch SQLite + live HTTP endpoints |
| Backend RSS memory | unmeasured | **`55.69 MB`** idle → **`61.49 MB`** post-5,000-msg sync (**`+5.80 MB`**) | PowerShell `Get-Process WorkingSet64` |

### Post-Gate-4 full verification (2026-12-02)

- **Rust:** `cargo fmt --check`, `cargo clippy --all-targets -- -D warnings`, `cargo test` → **64 passed**, 0 warnings
- **Backend:** `py -3.12 -m pytest backend/app backend/tests -q` → **414 passed**
- **Tools:** `py -3.12 -m pytest tools -q` → **24 passed, 0 skipped**
- **Frontend:** `eslint` (0 warnings), `vitest` (**402 passed / 34 files**), `tsc -b && vite build` (0 warnings, 0 source maps)
- **Canonical release build:** `powershell -File tools/release/build_release.ps1 -SkipSidecar` → `Alfred_0.1.0_x64-setup.exe` (27.1 MB), freshness OK, secret scan **PASS**
- **Total: 904 passed, 0 failed, 0 skipped.**

## CLOSING THE BACKLOG 2026-11-18

Gate 1 criterion 13 and findings 1-5 and 7. With finding 6 closed under ADR-012
on 2026-11-09, every recorded finding is now addressed.

### Gate 1 criterion 13 - closed, and the old estimate was wrong

See `docs/Phases.md`. A `[dev-dependencies]` `tauri` with the `test` feature plus
`struct BackendSupervisor<R: Runtime = Wry>` was enough; the default type
parameter meant the eight production sites the earlier note said needed rewriting
compiled **unchanged**. Seven new tests drive the struct. **Gate 1 is 16/16.**

### Finding 1 - a clean quit no longer logs FATAL_ERROR

`ShutdownRegistry` gained `shutting_down: AtomicBool`, set at the top of
`terminate()` before the target is taken, so the exit watcher cannot see the
sidecar die while it still reads false. A requested exit logs
`sidecar.exited ... requested=true` at **info** and publishes no phase; only an
unrequested exit is an ERROR plus a `FATAL_ERROR/SIDECAR_EXITED` transition.
Four new Rust tests.

### Finding 2 - `pytest tools` no longer writes to the working tree

The generator grew `--out DIR`; its test fixture generates into
`tmp_path_factory`. `pytest tools` previously rewrote ~155 tracked vault files
per run, which is why vault churn kept turning up in unrelated commits. Measured
after: `git status docs/obsidian` reports **0** changes before and after a full
`pytest tools`.

Regenerating the committed vault is now explicit -
`py tools/docs/generate_knowledge_graph.py` - and `test_check_mode_current` tells
you it is due. Run the suite **after** a release build: before one,
`test_release_integrity` skips on a sidecar older than the Python just changed.

### Finding 3 - the recorded diagnosis was wrong

It was recorded as "fails in a worktree with a Node path-length error". It is not
a path-length error. The TS analyzer names note files from the `it(...)` string,
and one test name contains double quotes. Windows forbids `"` in a filename, so
`open` returned ENOENT and aborted the whole TypeScript pass. `writeNote` now
sanitises the basename.

**The vault had never contained frontend notes.** It now has **69 TypeScript
modules and 41 components**, 547 new files. Nothing had been lost - a check for
deletions confirmed the committed vault simply never had them.

### Finding 4 - triaged, and the blocker was self-inflicted

`npm audit fix` crashed with an npm internal error (`Cannot read properties of
null (reading 'edgesOut')`) on every invocation, `--dry-run` and
`--package-lock-only` included. Cause, proved in an isolated copy: **nine**
dependencies were specified as `latest`. Pinning them to `^<already-installed>`
- a manifest-only change, every resolved version identical - unblocked the tool.

Advisories went from 9 moderate + 10 high (19) to **12 high**. All nine
moderates cleared.

**Every remaining advisory is build- or test-time tooling and none reaches the
shipped artifact**: `undici` arrives via `jsdom` (a devDependency), `npm ls
sharp` finds no sharp in the tree, and the rest are `vite`, `vitest`, `eslint`,
`typescript-eslint` and their glob matchers. The shipped bundle is app source
plus React, TanStack, lucide and linkify-it.

`--force` was **not** applied: every remaining "fix" is a major *downgrade* -
`vite@6.2.7` against 8.3.8, `vitest@3.1.4` against 4.1.12. Going backwards is
not a fix. Accepted risk, recorded rather than silently carried.

Verified after the bumps (vite 8.2.1 -> 8.3.8, vitest 4.1.10 -> 4.1.12, eslint
10.8.1 -> 10.15.0): lint 0, 395 tests, build 401.58 kB JS / 122.00 kB gzip
against the 401.35 / 121.88 baseline, CSS byte-identical. `dist/index.html`
shrank 3.93 -> 3.01 kB; all 13 `alfred-boot` occurrences are present and the
branded shell markup is intact - an earlier count of 5 was `grep -c` counting
lines in minified output, not occurrences.

**Still open from this:** `vite` sits in `dependencies`, not `devDependencies`.
It does not ship either way, but the placement is wrong.

### Finding 5 - one `desktop.start` per launch

`main()` runs in every launched process and single-instance arbitration happens
during `Builder::build()`, so an info-level start line before that point came
from processes about to exit. The authoritative line moved into `setup()`, which
only the surviving instance reaches; pre-arbitration is now
`desktop.process_launched` at **debug**; and the primary logs
`desktop.second_launch reason=focused_existing_window` when it handles one.
Pinned by `test_the_start_line_is_logged_after_single_instance_arbitration`,
mutation-checked against three regressions.

### Finding 7 - fixed, not merely contained

`backend.app.main` bound a real `Repository` at module scope, so importing it ran
`connect()`: created the file, applied the schema, ran migrations. Now
`LazyRepository` connects on first use, `lifespan` calls `connect_now()` so an
unopenable database is still a startup failure, and `close()` is a no-op while
unresolved. One line of `main.py` changed; the ~120 call sites are untouched.

`Repository` also gained `connect_now()`/`is_connected` so the two are
interchangeable - `test_model_endpoints` substitutes a real Repository for the
module binding, and adding the method only to the proxy raised AttributeError on
startup in 13 tests.

### Tests - all run 2026-11-18, after the release build

| Suite | Result |
| --- | --- |
| Rust `cargo test` | **64 passed** (was 53) |
| Backend | **414 passed** (was 402) |
| Tools | **24 passed, 0 skipped** (was 22 + 1 skip) |
| Frontend | **395 passed / 33 files** |
| Lint / fmt / clippy | exit 0, no warnings |

**Total: 897 passed, 0 skipped, 0 failures.** The live mailbox's SHA-256 was
unchanged across the suite.

**Not verified:** none of this was re-checked on the installed app; the rebuilt
installer was produced but not run.

## Toolchain

| Tool | Version | Note |
| --- | --- | --- |
| Node / npm | 22.20.0 / 10.9.3 | on PATH |
| Python | 3.12 via `py -3.12` | `python` is **not** on PATH |
| Rust / cargo | 1.90.0 | **not** on PATH; at `%USERPROFILE%\.cargo\bin` |

`cargo` must be run as `$env:Path = "$env:USERPROFILE\.cargo\bin;$env:Path"; cargo ...`
from `desktop/src-tauri`.

---

## TESTS — all run 2026-10-11

| Suite | Command | Result |
| --- | --- | --- |
| Backend | `py -3.12 -m pytest backend/app backend/tests -q` | **380 passed** (was 298 at Gate 1, 375 prior) |
| Tools | `py -3.12 -m pytest tools -q` | **17 passed, 1 skipped** |
| Frontend | `npm --prefix frontend test` | **395 passed / 33 files** (0 failures, 0 unhandled errors) |
| Rust | `cargo test` (from `desktop/src-tauri`) | **44 passed, 0 failed** |
| Lint | `npm --prefix frontend run lint` | exit 0 |
| Typecheck | `tsc -b` | exit 0 |
| Build | `npm --prefix frontend run build` | exit 0 |
| Secret scan | `py -3.12 tools\release\scan_release_secrets.py` | **exit 0 (clean)** |

**Total: 836 tests, 0 failures** (1 skipped). Interrupted download recovery,
concurrent cancellation, layer aggregation resumption, and system-browser opener
unit tests added and verified; the full test suite runs cleanly.

### Production bundle

| Asset | Phase 2 | Phase 1 | Delta |
| --- | --- | --- | --- |
| JS | 401.33 kB / **121.87 kB gzip** | 385.82 / 117.03 | +15.51 / **+4.84 kB gzip** |
| CSS | 63.75 kB / **10.98 kB gzip** | 58.86 / 10.40 | +4.89 / **+0.58 kB gzip** |
| Source maps | **0** | 0 | holds |
| Fonts shipped | 0 bytes | 0 | holds |
| `document.title` | `Alfred` | `Alfred` | holds |
| Dev origin in bundle | none | none | holds |
| Analytics in bundle | none | none | holds |

The +4.84 kB gzip buys the model picker, the download progress UI, the first-run
checklist and the shared system-browser opener. CSS grows by the corresponding
component rules; every new token reference was checked against
`styles.test.ts`, which enforces the design-token contract.

---

## STARTUP CHANGES (F1 and process lifecycle)

**Root cause of the reported bug:** `tauri.conf.json:20` set `"visible": false`, and the
only `window.show()` in the codebase was inside the single-instance callback — so a cold
launch produced an invisible application and the window only appeared on a *second*
launch.

Fix:

1. `"visible": true` — the window is created visible, so a splash can paint
2. `index.html` now contains a **static branded boot shell** inside `#root`
   (`alfred-boot`, inline SVG mark, honouring `prefers-reduced-motion`), so the very
   first painted frame is Alfred, never white. React replaces it on mount.
3. `reveal_main_window(app)` is **the single authoritative reveal point**, idempotent,
   called from exactly two legitimate places: `setup` (cold launch) and
   `RunEvent::Ready`. The single-instance callback calls the same function, so the
   second launch can never be the thing that makes the window appear.
4. Removed the broken `apple-touch-icon` → `/icon-192.png` reference (F10): the file does
   not exist and the reference is meaningless in a desktop webview.

**State machine.** Replaced the 3-state enum with 11 explicit phases (`BOOT`,
`INITIALIZING`, `STARTING_BACKEND`, `WAITING_FOR_BACKEND`, `CHECKING_DATABASE`,
`CHECKING_AI_RUNTIME`, `CHECKING_MODEL`, `RESTORING_SESSION`, `READY`, `RECOVERY`,
`FATAL_ERROR`) plus 14 stable `SCREAMING_SNAKE_CASE` diagnostic codes. The UI receives
the real phase via a new `startup_phase` command and live `alfred://startup-phase`
events. Failure reasons are no longer raw prose.

**Readiness is now protocol-based.** `http_request_raw` parses the status line, requires
`content-type: application/json`, and parses the body as `HealthPayload`. A test proves
a `200`-containing HTML page is **rejected** — the exact old defect. Transient 5xx while
the backend warms up is now retryable rather than instantly fatal.

**Supervisor correctness.**
- Generation counter: a stale health poller from a previous spawn can no longer publish
  `Ready` for a dead port. Test: `readiness_after_a_generation_survives_a_restart`.
- `restart_backend` now always performs a real restart. It previously returned `Ok(())`
  without doing anything while `Starting`, so Retry during a slow cold start did nothing.
- `ShutdownRegistry` (owned by Tauri state, independent of the async mutex) makes exit
  termination unconditional: graceful `POST /api/shutdown`, 600 ms, then a hard kill by
  PID. The old `try_lock` silently orphaned the sidecar.

**Logging.** A real `log::Log` implementation now exists. Previously `log::debug!` was
called with **no logger installed**, so all sidecar output was discarded. Now: ISO-8601
millisecond timestamps, level, target, rotation at 2 MB × 3, and **redaction** of
`token=`, `code=`, `access_token`, `refresh_token`, `client_secret`, `code_verifier` in
both URL and JSON form. Redaction matters: uvicorn access logs contain
`?token=...` on the SSE route and `?code=...` on the OAuth callback.

**StartupGate** rewritten: renders the real phase, a named step list, the diagnostic code
and guidance, the real log path, and a bounded single-attempt retry.

---

## SECURITY CHANGES

### Session token (was non-CSPRNG)
256 bits (32 bytes) from the OS CSPRNG via `getrandom` (BCryptGenRandom on Windows),
hex encoded. The old derivation hashed the wall clock, PID and a monotonic reading with
`RandomState` — all observable by any local process. 5 tests: length, lowercase-hex
format, 4096-draw uniqueness, consecutive-draw difference, no low-entropy runs.
Backend now compares with `secrets.compare_digest`.

### OAuth client secret removed (F2)
Google's own documentation lists `client_secret` as **Optional** for Desktop-app clients
and states that for installed apps "the client secret is obviously not treated as a
secret". Verified against
<https://developers.google.com/identity/protocols/oauth2/native-app>.

- `build_sidecar.py` stages only `GMAIL_CLIENT_ID`, `OLLAMA_BASE_URL`, `OLLAMA_MODEL`;
  **exits 2** if a secret is present in the build environment; **exits 3** if the client
  ID is missing or still the placeholder.
- `config.py::_reject_shipped_client_secret` raises at import in a frozen build.
- `tools/release/scan_release_secrets.py` added. It found and I purged the live secret
  from `build/sidecar-config/production.env` and
  `desktop/src-tauri/binaries/production.env`.
- **Honest limitation, documented in the tool output:** the `.exe` files scan *clean*
  because PyInstaller compresses its archive, so a byte-level scan cannot see inside. A
  clean `.exe` means "nothing in the clear", not "nothing inside". The authoritative
  controls are the builder refusing to stage it and the frozen build refusing to run.
- ADR-010 records the architecture, the exposure, and the rotation recommendation.

### DPAPI — fail-closed, and a latent total failure fixed
**Discovery beyond the Gate 0 audit:** `DATA_BLOB` used `ctypes.BYTE`, **removed from
Python 3.12**. Every encrypt/decrypt raised `AttributeError`, and the old
`except Exception: pass` swallowed it and fell through to base64. **Every credential
Alfred had stored on Python 3.12+ was reversible plaintext.** Fail-closed behaviour is
what surfaced this; the silent fallback had hidden it.

- Fixed to `ctypes.c_ubyte`; verified real ciphertext (246 bytes, not base64-decodable,
  does not contain the plaintext, and DPAPI salts so two encryptions differ).
- `SecureStoreUnavailable` raised on any failure. No reversible fallback.
- One-byte format version so DPAPI ciphertext is distinguishable from a legacy value.
- Legacy unversioned rows still readable, but logged as a security event.
- `/health` now reports `credential_store`; the shell treats `unavailable` as
  `FATAL_ERROR` with dedicated guidance.
- 19 new tests including a forced-unavailable path proving no credential is returned.

### CSP
`http://localhost:5173` removed from the production `connect-src`. The dev server is the
document origin, so `default-src 'self'` already covers it — no dev regression.
Verified: no dev origin anywhere in `dist/`.

---

## UI WORK COMPLETED

Documents: `docs/UI-AUDIT.md`, `docs/UI-DESIGN-SPEC.md`, ADR-005 updated to **Accepted**.

| Step | Status | Notes |
| --- | --- | --- |
| UI-1 shell + tokens | done | tokens.css, themes.css, reset.css, surfaces.css, styles.css rewritten; Tailwind preflight removed |
| UI-2 sidebar | done | 56px icon rail → **232px labelled sidebar**; 10 capabilities, 3 groups, real counts, arrow keys, roving tabindex |
| UI-3 header | done | first-class search with clear affordance, sync, AI chip, account |
| UI-4 message list | done | unread bar visible at rest, hover transform removed, badge cap |
| UI-5 reading pane | done | subject → From/To/Date → body → attachments → actions; 68ch measure; responsive rules un-deadened; 43 new tests |
| UI-6 intelligence | done | every section conditional; real empty states; no invented output |
| UI-7 states | done | all 4 pages distinguish loading / empty / success / failure; real `refetch()` retry; 33 new tests |
| UI-8 accounts/settings | done | real account + runtime states; shared primitives; model read from the supervisor, not hardcoded; 39 new tests |
| UI-9 responsive | done | 1100px collapse to icon rail implemented; 900px intelligence collapse remaining |
| UI-10 accessibility | done | roving tabindex in rail and tabs; Ctrl+K/Escape search; skip link; focus follows deliberate navigation, never a background refresh; 37 new focus tests |
| UI-11 motion | done | orb drift animations deleted; reduced motion intact |

### Colour decision (ADR-005, Accepted: teal)
Decided on measurement, not preference:

| | Worst surface | Ratio | Headroom over 4.5 |
| --- | --- | --- | --- |
| violet `#6d5ae0` | `#f2f3f8` | 4.52 | **+0.02** |
| teal `#0b6b6b` | `#f2f3f8` | 5.69 | **+1.19** |

Violet's headroom is effectively zero — any future token nudge fails AA. Accent is the
most-used colour in the interface, so it cannot be the one with no margin.

**The trade-off is recorded honestly:** teal (hue 180°) sits only 20° from success-green
(160°). Handled by a rule, not by pretending otherwise — *accent is never a status
colour; status is always icon + label.* Unread now carries three signals (left bar, font
weight, `.sr-only` text). Six AA failures corrected at the same time; `--text-faint`
redefined as decoration-only because a "faint" text colour cannot pass 4.5:1.

### Removed
Ambient orb layer (4 orbs, 110–140 s drift, `blur(110px)`), six `glass-*`
`backdrop-filter` surfaces, `@import "tailwindcss"`, the broken `@theme inline` mapping,
`components.json`, `src/lib/utils.ts`, and 5 unused dependencies
(`tailwindcss`, `@tailwindcss/vite`, `class-variance-authority`, `clsx`,
`tailwind-merge`, `sharp`, `png-to-ico`).

### Two real bugs found by the new tests
1. **The whole sidebar became keyboard-unreachable** when no nav item was active (a
   search leaves none matching, and every item had `tabIndex={-1}`). Fixed: exactly one
   item is always tabbable, falling back to the first. Test added.
2. `StartupGate` leaked a raw exception string into the user-facing message. Caught by a
   test written for that purpose; fixed with a fixed human sentence and a test that
   guards it.

---

## FILES CHANGED

**New (14):** `docs/UI-AUDIT.md`, `docs/UI-DESIGN-SPEC.md`,
`docs/decisions/ADR-010-google-oauth-no-client-secret.md`,
`backend/tests/test_secure_store.py`, `tools/release/scan_release_secrets.py`,
`frontend/src/components/ui/States.tsx`,
`frontend/src/intelligence/IntelligencePanel.test.tsx`

**Rewritten (10):** `desktop/src-tauri/src/main.rs`, `backend/app/db/secure_store.py`,
`backend/build_sidecar.py`, `tools/release/check_windows_deployment.py`,
`frontend/index.html`, `frontend/src/layout/IconRail.tsx`,
`frontend/src/layout/WorkspaceHeader.tsx`,
`frontend/src/intelligence/IntelligencePanel.tsx`,
`frontend/src/styles/tokens.css`, `frontend/src/styles/themes.css`,
`frontend/src/styles/surfaces.css`, `frontend/src/styles.css`

**Modified:** `tauri.conf.json`, `Cargo.toml`, `backend/app/main.py`,
`backend/app/config.py`, `backend/tests/test_windows_deployment_contract.py`,
`frontend/src/App.tsx`, `frontend/src/api/client.ts`,
`frontend/src/layout/StartupGate.tsx`, `frontend/src/mail/MailWorkspace.tsx`,
`frontend/src/mail/MessageRow.tsx`, `frontend/src/api/emails.ts`,
`frontend/src/styles/globals.css`, `frontend/src/styles/reset.css`,
`frontend/vite.config.ts`, `frontend/package.json`

**Tests updated (4, all intentional API/IA changes):**
`IconRail.test.tsx` (19 tests, rewritten for the labelled sidebar),
`WorkspaceHeader.test.tsx` (4 → 14 tests, `accountInitial` → `accountEmail`),
`tests/app.test.tsx` (3 assertions re-pointed at the new nav),
`MailWorkspace.test.tsx` (2 string changes). **No assertion was weakened or deleted.**

**Deleted:** `frontend/components.json`, `frontend/src/lib/utils.ts`

---

## REGRESSIONS

**None in the security/startup work.** Explicitly re-verified after all UI changes:
F1 reveal · F2 no packaged secret · CSPRNG token · constant-time compare · DPAPI
fail-closed · protocol readiness · supervisor generation guard · shutdown registry ·
redacting logger. The 13 deployment-contract tests assert each of these statically and
all pass.

**One test regression was introduced and fixed during the session:** the
`TasksPage.test.tsx > opens the source email preview` test failed once under 18 parallel
jsdom environments. It passes in isolation (1.7 s) and in the full run. Load-sensitive,
pre-existing, not caused by these changes.

---

## UI-7 ERROR vs EMPTY (DONE — commit `ee05864`)

All four pages previously rendered a failed request as a legitimate empty result: a
`500` from the deadlines endpoint produced "No upcoming deadlines detected", and the
same for tasks and overview. The interface was therefore lying about why it had nothing
to show.

| Page | Before | After |
| --- | --- | --- |
| Overview | no `isLoading` / `isError`; failures became zero counts and empty panels | briefing/email failure renders a real `ErrorState`; retry refetches both **and** the counts |
| Tasks | loading only; failure became "No pending tasks" | error branch ahead of loading/empty; filter bar hidden on failure |
| Deadlines | loading only; failure became "No upcoming deadlines detected" | error branch ahead of loading/empty; filter-specific empty text |
| Settings | runtime failure silently showed placeholder rows | **scoped** runtime error; Theme/Data/Privacy/About stay available |

**`States.tsx` semantics:** errors get `role="alert"` + `aria-live="assertive"`;
non-error states get `role="status"` + polite, so an empty state is announced without
being treated as a failure. Retry exposes a disabled `aria-busy` "Retrying" label.

**Deliberate asymmetry on Overview:** the counts query is *supplementary*. If it fails
alone the page still renders, because blanking a working briefing to satisfy a badge
counter would be worse than showing a slightly stale number.

**Raw error text is never shown.** The `StartupGate` leak was the same class of bug, so
each page's test asserts the transport exception string is absent from the DOM.

**Coverage: 33 new tests** — Deadlines 8, Tasks 9, Overview 9, Settings 7. They assert
loading is not treated as empty, error is not treated as empty, retry re-queries the
real dependency (not a mock toggle), persistent failure stays errored, and the retry
control is keyboard-reachable.

### Three more defects found and fixed here
1. **`.intel-head .intel-title` (specificity 0,2,0) was silently overriding the new
   `.intel-title` (0,1,0)**, so the Alfred panel title still rendered as an 11 px
   uppercase label. The old rule was dead code left by an earlier edit and was removed.
   The existing test passed because it only checked the accessible name, not the styling
   — a reminder that a11y assertions do not catch visual regressions.
2. A duplicated `color` declaration in `.intel-section-label`, left by appending a
   block without removing the old body.
3. `font-weight: 650` in `.startup-title` and `.reader-sender`, which violates
   UI-DESIGN-SPEC §1 ("four weights only"). Both now use `--weight-semibold`.

Three newly added skeleton classes (`skeleton-w-35/30/60`) did not exist in
`globals.css`; remapped to the existing `40/40/55` tokens rather than adding new ones.

**Verification after the change:** Rust 35, backend 239, tools 9, frontend 222 — **505
passed, 0 failed**. `cargo fmt`, `clippy`, `tsc`, ESLint, production build (0 source
maps) and the release secret scan all clean. Knowledge graph `--check` reports current.

---

## UI-5 READING PANE (DONE — commit `69d392b`)

Files: `MessageReader.tsx`, `MessageReader.test.tsx` (new), `globals.css`,
`MailWorkspace.tsx`. +841 / −256.

The order is now the required one, and asserted as a strict DOM-order test:
**subject → From → To → Date → body → attachments → actions.** Actions moved out of
the sticky toolbar that sat *above* the subject into a right-aligned row at the foot
of the document. Sender address and recipients were one concatenated string
(`a@b.com · to x, y`); they are now separate labelled fields in a
`max-content minmax(0,1fr)` grid, so a long name or a long recipient list wraps
inside its own cell instead of pushing the timestamp off the pane.

Also corrected: measure `800px` → `68ch` (800px was ~110 characters per line against
a spec ceiling of ~80); body `--text-md` → `--text-base`; subject `700` → semibold;
sender/address sizes per §9.6; `MailWorkspace`'s `sr-only` `<h2>Mail</h2>` removed
because `WorkspaceHeader` already renders that view's `<h1>Mail</h1>` — a screen
reader was hearing "Mail" twice. The sender avatar was removed: §0 rejects fake
avatars, §8 allows an icon only where it carries meaning, and the name is already on
screen. It was also the only source of a raw `#ffffff` and two raw `rgba()` values.

### The finding that mattered most
**Every responsive rule for the reading pane had never once applied.**
`.mail-pane` (the list pane) is `container-name: mail-pane`, and four
`@container mail-pane` queries style `.reader-scroll`, `.reader-document`,
`.reader-subject` and `.toolbar-title`. But the reader is a **sibling** of the list
pane, not a descendant, so none of those rules ever matched. The reader had no
responsive behaviour at any width. They now sit in `@container mail-workspace`, whose
container element (`.mail-workspace`) does contain the reader. This is the same class
of defect as the UI-7 specificity bug: code that looks correct and does nothing.

### Undefined tokens
`--reader-border`, `--radius-xl` and `--highlight-top` are referenced 26 times across
the app and **defined in no stylesheet**, so every one of those declarations is
invalid at computed-value time. Six were in the reader: the surface had no border, no
radius and no shadow, there was no divider under the metadata, and the attachment tile
had no border — all quietly absent, not merely wrong. The reader's six are fixed.
**The other 20 sites are not** and are listed under remaining work.

### Honesty fix
`hasAttachments()` inferred attachments from `sizeEstimate > 250_000` and checked that
guess *before* the provider's `has_attachment` flag — but `sizeEstimate` is Gmail's
size for the **whole RFC822 message**, not its attachments. A large plain email was
therefore reported as "Attachment · 900 KB". The authoritative flag is now checked
first and the heuristic is only a fallback. The backend persists no per-file metadata,
so the pane shows a count only when one is actually supplied and never invents a
filename; it says "Attachments" rather than guessing. A per-file list needs a backend
data change, not a UI change.

### Also fixed
`.skeleton` was defined twice with different gradients and durations (the later block
won); a duplicate `.reader-body` rule; `.reader-scroll` padding of `28px 32px 44px`
(§2 names 28 and 44 as non-existent); `160px` and `380px` magic numbers; `9px`/`5px`
gaps and a literal `font-weight: 600` on `.toolbar-action`; `0.06em` tracking on a
caps label (§1 says `0.04em`); six inline `style` blocks in the loading skeleton.
A copy-acknowledgement timer is now cleared on message change, so selecting another
message could not leave "Copied" showing against the wrong email.

**43 new tests** cover short and very long subjects, long sender names, empty/single/
twelve recipients, long and short bodies, absent and unparseable timestamps, missing
display names, attachments with and without a flag or count, the narrow-width CSS
rules, and heading order. Nine of them assert against the **real stylesheets on disk**,
because a declaration naming an undefined token or a rule stranded in a dead
container query passes every DOM test and does nothing on screen. They would have
caught both defects above.

**Verification:** Rust 35, backend 239, tools 9, frontend 265 — **548 passed, 0
failed** (up from 505). `cargo fmt`, `clippy`, `tsc`, ESLint, production build (0
source maps) and the secret scan clean. Knowledge graph current.

---

## DEAD CSS GATE (DONE — commit `fix(alfred): resolve dead responsive and token CSS`)

Files: `styles/globals.css`, `styles/surfaces.css`, `styles/styles.test.ts` (new),
`docs/UI-DESIGN-SPEC.md`. CSS shrank 57.93 kB → 56.57 kB.

### The intelligence pane had exactly the reader's bug
`.intel-head` and `.intel-scroll` padding rules sat in `@container mail-pane
(max-width: 900px)`. The intelligence pane is a **sibling** of the list pane, so
that query could never match them — the rules had never applied. They now sit in
`@container mail-workspace`, whose container element contains them. The
`@container mail-pane` blocks now hold only list-pane selectors, and
`@container mail-workspace` holds only reader and intelligence selectors. The
1100px rail collapse is a window `@media` block and touches only shell/rail/header
selectors, so it cannot collide.

Design intent was preserved verbatim — the 900px intelligence rule is padding
compression, *not* the collapse-to-toggle of spec §13. That collapse was never
written; the old comment claiming otherwise was corrected.

### Four tokens, none of them defined — and none of them worth defining
| Token | Sites | Resolution |
| --- | --- | --- |
| `--highlight-top` | 18 | **Deleted.** A fake inset gloss. Spec §6 allows shadow for elevation only, never decoration. Every one of those declarations was invalid, so 18 elements were rendering with *no shadow at all*. Where the same declaration also held a valid token it was kept. |
| `--shadow-accent` | 3 | **Deleted.** Spec §6 and §15 removed it by name. |
| `--reader-border` | 2 | **Replaced with `--border-subtle`.** A separate "reader border" would duplicate it. |
| `--radius-xl` | 2 | **Replaced** with `--radius-lg` on the modal `.source-preview` and `--radius-md` on the `.intelligence-pane` panel. §4's scale is xs/sm/md/lg/full; §4 also says a panel is not a card. |

The sweep then found two more: `--bg-panel-solid` on `.startup-mark` (→ `--bg-panel`)
and `--danger-border` on `.analysis-progress-bar.tone-error` (→ `--danger`, dropping a
raw `rgba()` fallback). `--stagger` is **not** a defect: it is set inline by Overview
and Settings and carries a `0` fallback, which is the one legitimate use of an
undefined property.

### Six selectors were fighting themselves
Two generations of button and badge styling, with the older block's values silently
dead in every case: `.badge` (4), `.btn` (5), `.btn-danger`, `.btn-primary` (its
whole gradient background), `.btn-sm`, `.draft-panel`. Merged, with the later
value winning per property — provably render-neutral, and verified as such by
diffing effective computed declarations against HEAD. Also removed: an exact
duplicate `.reader-pane` block **introduced during UI-5**, and a cross-sheet
`.pane-separator:focus-visible` defined in both `surfaces.css` and `globals.css`
with conflicting values.

### Spec violations fixed along the way
`font-weight: 800` at 4 sites (spec §1 allows four steps) and 43 more weights
written as literals rather than tokens. Three coloured glows removed — the
`.status-dot` trio and `.deadline-dot` — because §6 says shadow is elevation,
never glow, and no coloured shadow. The 7 zero-blur `0 0 0 3px var(--accent-soft)`
rings were **kept**: those are focus indicators, which §5 and §11 require.

### The gate is a test, not a promise
`src/styles/styles.test.ts` (27 tests) reads the six real stylesheets from disk and
asserts: no property is referenced without a definition or a fallback; the retired
tokens stay retired; no raw hex outside the token layer; weights are tokens and
only the four steps exist; no tinted glow while focus rings survive; every
container name a query names is actually declared; no reader or intelligence rule
sits in a container that cannot reach it; no property is declared twice in one
rule; no identical selector is defined twice in flat scope; the reading measure
stays 68ch; the reader and intelligence text containers can wrap.

**It was mutation-tested.** Reintroducing each defect one at a time — the undefined
tokens, the intel rule moved back into `mail-pane`, a coloured glow, `font-weight:
800`, the duplicate `.reader-pane`, a deleted wrap guard, and a query naming a
container that does not exist — fails the suite in all seven cases. It is not a
string search.

### What this gate changed on screen
Fixing an invalid declaration restores the style that was always meant to be there,
so these are real visual changes: the intelligence pane, the draft panel and the
startup mark **gain** a border or background that was never rendering; the source
preview gains an 8px radius and the intelligence pane a 6px one; four small-caps
labels drop from 800 to 600; the status dots lose their coloured halo. None of it
can be confirmed without rendering the app.

**Verification:** Rust 35, backend 239, tools 9, frontend 292 — **575 passed, 0
failed** (up from 548). `cargo fmt`, `clippy`, `tsc`, ESLint, production build (0
source maps), secret scan and knowledge graph all clean.

---

## UI-8 ACCOUNTS + SETTINGS (DONE — commit `feat(alfred): productize accounts and settings UI`)

Files: `AccountsPage.tsx`, `SettingsPage.tsx`, `WorkspaceHeader.tsx`, `States.tsx`,
`styles/globals.css`, plus new `components/ui/Settings.tsx`, `lib/aiState.ts`,
`AccountsPage.states.test.tsx`, `SettingsPage.states.test.tsx`.

### Two real defects, not restyling
**Accounts had no error state at all.** A failed `/api/accounts` rendered
"No accounts connected" — the exact conflation UI-7 removed from four other pages,
still live in the fifth. It now has a distinct error branch with a real `refetch`
retry, and a test asserts the empty state never appears on failure.

**Settings fabricated the model.** The page hardcoded `qwen3:4b` while
`AnalysisStatus.model` reports what the supervisor is actually running. It now reads
the real field, shows `Unknown` before the first response, and a test fails if the
hardcoded string reappears. The status row also used the loose `health.ai` string
where the typed `AIState` machine exists; it now uses the real state.

### States are the backend's, not invented
The backend only ever writes `connection_status` of `connected` or `error`
(`gmail.py` sets `error` when the token refresh fails). There is no `disconnected`,
no `connecting`, no `auth_required` value — so none is shown. `error` is presented
as **Authentication required** with a **Reconnect** action, because that is what it
actually means and reconnect is an action the app really supports. An unrecognised
status is reported as reported rather than coerced into a healthy-looking row.

Backfill is surfaced read-only (`Complete` / `Importing · about N left` / `Paused` /
`Failed`), because the resume and pause controls already live in the mail pane and
duplicating them would be two places to keep in sync.

### One component layer, not a bespoke one per page
`SettingsSection`, `SettingsRow`, `SettingsValue` and `StatusIndicator` in
`components/ui/Settings.tsx`. `StatusIndicator` is the spec §3.5 requirement made
real: icon *and* label, so status survives greyscale and a screen reader. The old
`.status-dot`-plus-adjacent-text pattern is gone from both pages.

`lib/aiState.ts` is now the single description of the AI state machine, carrying a
chip label, a settings word, a hint, a sentence and a tone. It was previously
restated with **five** vocabularies; the header and Settings now share it and the
strings their tests pin are unchanged.

### Preserved deliberately
The OAuth flow is untouched: same `connectGmail(apiBase() + callback)` call, same
`window.open`, same `auth_success` message listener, same dynamic-port handling for
packaged Tauri. Both existing tests for that still pass. No token handling, no
origin validation and no credential storage was touched — UI-8 styles the current
OAuth state and nothing more. `analysisRetry` stays in `AnalysisProgress` alone
rather than gaining a second restart button in Settings.

### What was removed, and why
The account card's 38px accent-soft tile with a Mail glyph: spec §0 rejects fake
avatars and §8 allows an icon only where it carries meaning. The real identity is
the address, which is shown as text. A test asserts no avatar element and no
"score"/"health" copy exists.

~25 inline `style` objects across the two pages became classes. One real UI bug
surfaced while testing them: with no `display_name`, the address rendered **twice**
(name and detail). The detail line is now shown only when it adds something.

### CSS
New rules are intrinsically responsive — `flex-wrap` and `repeat(auto-fit, minmax())`
— deliberately **not** container queries, because these pages sit outside the mail
workspace and a pane-keyed query could never reach them. The style gate now asserts
that no `@container` block mentions settings or accounts, so that mistake cannot be
reintroduced silently. The account card dropped `--radius-lg` to `--radius-md` and
its `--shadow-1`: §4 says a panel is not a card, and §6 gives panels no shadow.

**39 new tests** (22 Accounts, 17 Settings) plus 5 new stylesheet guards. The style
guards were **mutation-tested**: dropping `min-width: 0`, un-wrapping a row, turning
`auto-fit` into a fixed count, deleting a tone, and substituting a literal for a
spacing token are each caught.

One gap the mutation pass exposed and I closed: the off-scale check had been lost
when the stylesheet suite was rewritten in the dead-CSS gate, so a `2px` gap slipped
in. It now also rejects *on-scale literals*, because `padding: 20px` is as much a
one-off as `padding: 22px`.

**Verification:** Rust 35, backend 239, tools 9, frontend 337 — **620 passed, 0
failed** (up from 575). `cargo fmt`, `clippy`, `tsc`, ESLint, production build (0
source maps), secret scan and knowledge graph all clean.

---

## UI-10 FOCUS MOVEMENT (DONE — commit `feat(alfred): complete keyboard focus management`)

Files: new `lib/focus.ts`, `App.tsx`, `WorkspaceHeader.tsx`, `MessageReader.tsx`,
`MessageList.tsx`, `MessageRow.tsx`, `MailWorkspace.tsx`, and the four pages that
own a retry. New tests: `layout/focus.test.tsx`, `mail/MailWorkspace.focus.test.tsx`,
`features/focus.retention.test.tsx`, `features/focus.retry.test.tsx`.

### The rule, made structural rather than remembered
Focus intent is **recorded by whatever replaces the user's context and consumed
once**. Nothing infers it from a state change, which is what makes "a background
refetch never moves focus" true by construction instead of by discipline. Two bugs
found during the audit came from the obvious alternative — an effect keyed on
`page` — and both were fixed by recording intent instead.

### Defects found and fixed
**Message activation never moved focus at all.** Selecting a message updated the
reader silently; the user's focus stayed wherever it was. The reader subject is now
focusable (`tabIndex={-1}`, so no new tab stop) and keyboard activation of a row —
Enter or Space, not a click — moves focus to it, so the message is announced.
Pointer activation deliberately does not: the cursor is already where the user is
looking.

**A successful retry stranded focus on `<body>`.** The "Try again" button lives
*inside* the error block, so a successful retry unmounts the element that had
focus. `useRetryPreservingFocus` awaits the refetch and re-homes focus to the view
heading **only when the retry actually worked** — on a persistent failure the
error and its button are still the right place to be, and a test pins that.

**Escape in the search field dropped focus on the floor.** It called `blur()` and
stopped, leaving the user on `<body>`. It now records where focus came from before
`Ctrl+K` and hands it back, guarded on the element still being connected.

**Cross-page "Open in Mail" lost focus entirely.** The Tasks or Deadlines button
the user pressed unmounts on navigation, so focus fell to `<body>`. It now records
reader intent.

### Two judgement calls, both deliberate and tested
**The sidebar does not get focus moved on navigation.** Arrowing the rail both
moves focus *and* changes the page, so honouring intent there would pull the user
out of the rail on the first arrow press and break arrow navigation outright. Rail
activation keeps focus on the item; a test asserts it. **Typing a global search
does not move focus either**, even though it changes page — the user's focus is in
the search field and taking it away mid-keystroke would be hostile. That case is
the reason intent is explicit rather than derived from `page`.

**The skip link now moves focus explicitly.** The `href` is kept so it works with
scripting off; the explicit focus makes the behaviour deterministic instead of
depending on fragment navigation, which jsdom does not perform. The target was
already `tabIndex={-1}`.

### Found, reported, not fixed
`MessageList` is `role="listbox"` whose rows are `role="button"`: no arrow-key
handling, no `aria-activedescendant`, and every row is a tab stop, so tabbing
through a large mailbox is unusable. Spec §11.5 wants options in a single tab
stop. That is an interaction-model change rather than focus movement, so it is
recorded as the top remaining item. It is also the honest limitation of the reader
focus: because the list has no arrow keys, focusing the reader on Enter leaves
Shift+Tab as the route back, and proper listbox semantics would make that moot.

Five views render **two `h1`s** (their own plus the header's). Focus targets the
header heading because it is the unambiguous one; the duplication is recorded.

A static guard asserting every `.focus()` sits in an effect or a handler was
written and **deliberately not shipped** — it flagged the dialog focus trap, which
is correct code inside a long keydown listener. A guard with false positives
trains people to ignore it. The `autoFocus` check shipped; the behavioural tests
are the real evidence.

**37 new focus tests**, all asserting `document.activeElement` rather than
presence: sidebar single-tab-stop and arrow/Home/End, activation keeping focus,
keyboard vs pointer activation, second-message activation, intent consumed exactly
once, a re-render that must not steal focus, re-activating the same message,
`Ctrl+K`, typing, Escape returning focus, theme control, retry recovery, retry
failure leaving focus put, and a failing refetch arriving under the user.

**Verification:** Rust 35, backend 239, tools 9, frontend 374 — **657 passed, 0
failed** (up from 620). `cargo fmt`, `clippy`, `tsc`, ESLint, production build (0
source maps), secret scan and knowledge graph all clean. Static review confirmed
no `autoFocus` anywhere, and every `useEffect` has a dependency array.

---

## PHASE 2 — FIRST RUN AND LOCAL AI SETUP (commits `1a13298`, `2e53cea`, `bb70971`, + frontend)

### Model download is real, not simulated

Ollama's `/api/pull` streams newline-delimited JSON with per-layer
`completed`/`total` byte counts. Every progress figure in the product is computed
from those counts; there is no timer, no fake bar, and no estimated model size.

- `NdjsonStreamDecoder` reassembles records split across HTTP chunks, holds an
  unterminated tail, and drops malformed lines without stalling the stream.
- `LayerProgressAggregator` keeps the latest value per digest so a layer that
  reports twice is not double-counted — the common cause of a bar that races
  past 100%.
- The stream runs with an **infinite total timeout and a 300 s read timeout**:
  an idle registry is tolerated, a dead connection is not.
- Cancellation closes the HTTP stream, which is how Ollama is told to abandon a
  pull. There is no byte-level HTTP range resume; resumability is Ollama's
  layer granularity, and the docs say so rather than claiming more.

### Disk and RAM preflight

`check_for_model_download` runs on the **first announced total**, inside the
stream, so an undersized disk aborts before layer bodies move rather than after
the drive is full. It reports a real shortfall in bytes.

- Free space is read from the volume that holds `~/.ollama`, walking up to the
  nearest existing ancestor.
- Installed RAM is read from the Windows API where available. An unreadable
  measurement is reported as **uncertain**, never as a failure.
- An unknown size (a model never pulled) is **not** judged insufficient — Ollama
  does not publish registry sizes through its local API, and inventing one would
  be a lie the user might act on.

### Supervisor state machine

`model_downloading` and `model_failed` were added; the other four required model
states already existed under the shipped vocabulary and were left alone. Renaming
`ollama_not_running` → `MODEL_RUNTIME_MISSING` and friends would have broken the
frontend contract and its tests for no behavioural gain. The mapping is recorded
in the `AISupervisor` docstring.

Two invariants worth restating, because both are easy to get wrong:

- **A finished download is not readiness.** On success the pull re-runs the real
  health check and smoke test before the state can become `ready`.
- **A download owns the state machine.** `refresh()` and `on_analysis_failure()`
  defer to a live pull rather than reclassifying it, but the pull's own re-entry
  into `refresh()` is allowed — distinguished by comparing against
  `asyncio.current_task()`.

`_pull_task` is deliberately **not** cleared on completion. Clearing it made the
handle unobtainable for callers and turned the guard into a race; the guard now
checks `task.done()` and identity instead.

### HTTP surface

`GET /api/ai/model` (status, real sizes, preflight), `POST /api/ai/model`
(selection, 409 while pulling), `POST /api/ai/model/pull` (idempotent),
`POST /api/ai/model/cancel` (idempotent). Pull progress rides on the existing
`/api/analysis/status` under `"pull"`.

### Frontend

- Settings gains a model picker driven by the installed list, an arbitrary-tag
  input, the real installed size, free disk, and RAM. The download bar is
  **indeterminate until a total is announced**, then driven by byte counts.
- A first-run checklist on Overview reports only live state and is dismissible.
- `lib/openExternal.ts` is now the single path for opening a URL outside the app;
  `LinkifiedBody` and OAuth share it instead of carrying two copies.

### Test-infrastructure findings

Three things that will otherwise be re-discovered:

1. **`TestClient` without `with` gets a fresh event loop per request.** A task
   created by one request is finished by the time the next arrives. Pull
   tests need the context-manager form, with the lifespan's workers stubbed and
   the repository swapped for a throwaway one so the session connection is not
   closed.
2. **`asyncio.Event` binds to the loop that first waits on it.** A fake built on
   the test thread and awaited on the portal loop must use a plain flag, not an
   `Event`.
3. **Comparing two live free-space readings is a race.** Two resource tests did
   exactly that and failed whenever anything else wrote to disk between the
   reads. Both are pinned now, with the real-machine path covered separately by
   a test that only asserts well-formed output.

---

## REMAINING WORK

**UI (this phase):**
1. **The message list is not keyboard navigable.** `MessageList` is
   `role="listbox"` but its rows are `role="button"`, there is no arrow-key
   handling, and every row is its own tab stop. Spec §11.5 wants a listbox of
   options with a single tab stop. This is an interaction-model change, not focus
   movement, so it was left alone — but it is why focusing the reader on Enter
   leaves no arrow-key route to the next message.
2. Four AI-state vocabularies (rail, intelligence panel, progress bar, and the
   header's own consumers) still restate the state machine. `src/lib/aiState.ts`
   is the single source; fold them in.
3. Three pre-existing off-scale values survive in the intelligence panel
   (`.intel-kv` and `.intel-item` at `6px 0`, and a `3px` optical nudge on
   `.intel-item svg`). Deliberately left: correcting them moves pixels in a pane
   that has never been rendered, so it belongs with the visual pass.
4. `.section-label` uses `font-size: 10px` and `letter-spacing: 0.09em`; the spec
   scale is `--text-2xs` (10.5px) and `0.04em` for caps. It is shared with pages
   outside this phase, so it was not changed here.
5. `.status-dot.online` pulses on a 3.2 s infinite loop. Spec §7 does not list a
   looping status pulse as animatable, and it never stops. UI-11 decision.
6. `.badge-reply` is coloured with `--accent-soft` / `--accent-text`. Spec §3.3
   reserves accent for selected, focused, unread and primary action — "nothing
   else". A reply-needed badge is arguably none of those. Needs a call.
7. Four `#f28b82` values survive as `var(--danger, #f28b82)` fallbacks. They never
   paint, so they are harmless, but spec §3 says components never name a raw hex.
8. Every non-rail view renders its own `<h1>` while `WorkspaceHeader` also renders
   one, so those five views have two `h1`s. Focus targets the header heading
   precisely because it is unambiguous; the duplicate is recorded, not fixed.
9. Remaining inline `style` objects on pages other than Accounts and Settings.
10. `Ctrl+1..6` navigation shortcuts and a `?` shortcut overlay (spec §12).
11. Real brand asset set — still placeholders (F8).
12. Accounts: OAuth popup → system browser, `event.origin` check (F13, F14) — Phase 2.

**Not started (later phases):** first-run model setup (Phase 2), website (Phase 6),
installer signing and CI (Phases 5, 7).

**Verification owed — corrected 2026-09-28.** This paragraph previously treated the
visual pass as Gate 1 work. It is not. `docs/Phases.md` defines Gate 1 as "Startup and
process lifecycle"; visual/UX verification is Phase 3 (Gate 3). The visual pass is now
recorded as a Gate 3 backlog in `docs/VISUAL-QA-PHASE1.md`, which preserves it in full.

Two of the items listed here as outstanding are in fact done: the reader with a real
message open was verified, and the Tasks page was verified. The genuine Gate 1
verification was performed separately — see §Gate status and
`docs/VISUAL-QA-PHASE1.md` §Authoritative Gate 1 verification.

---

## SECOND VISUAL PASS - INSTALLED APP (commit `fix(alfred): correct rail active state, snippet entities and startup flash`)

The first pass stopped at "the installer exists". This pass installed and ran it.

### The installed build was stale

`%LOCALAPPDATA%\Alfred` held a **10 Sep** shell *and* sidecar while four backend sources
were newer, including `secure_store.py`. Shipping it would have omitted the current DPAPI
credential handling. Rebuilt before drawing any conclusion.

Two build steps, both required:

1. `py -3.12 backend/build_sidecar.py` — the sidecar is PyInstaller, not Rust, so
   editing backend Python does nothing until this runs. PyInstaller was **not installed**
   in this interpreter.
2. `cargo tauri build` from `desktop/`.

`build_sidecar.py` **refuses** when `GMAIL_CLIENT_SECRET` is set (ADR-010). It reads
`backend/.env` via `load_dotenv`, so unsetting it in the shell is useless — it is
reloaded. Building without touching `backend/.env` needs the key set to a *present but
empty* value: `load_dotenv(override=False)` then skips it and the guard's truthiness
check passes. PowerShell 5.1 makes this awkward — `$env:X=$null` and `$env:X=''` both
**remove** the key, so the variable has to be set from Python.

The install itself preserved the 14.6 MB mailbox database untouched.

### Four confirmed defects, all fixed

- **B1 - the sidebar lit two items at once** (high). Reproduced on Overview, Deadlines,
  Settings and Accounts: the current page *and* a mail row both carried the active
  treatment. `App.tsx:184` builds `activeMailView` as a template string, so it is
  **always truthy**, and `handleNavigate` never resets it; `IconRail.tsx:110` then made
  the Overview row permanently unactivatable. A mail item is now active only when
  `page === 'mail'`. Two regression tests added, one iterating all five non-mail pages.
- **B2 - ~1.2 s blank white frame** (medium). Window at +1.22 s showed pure white; boot
  shell at +2.89 s. `tauri.conf.json` had `visible: true` and no background. Added
  `"backgroundColor": "#0b0d13"`. Re-verified: first frame is now the dark boot shell.
- **B3 - raw HTML entities in snippets** (medium). `gmail.py` took `snippet` and
  `subject` raw. `normalize_text()` already unescapes but **only on the import path** —
  the Gmail sync path builds `Email` directly and bypassed it. Fixed at ingestion.
  *Residual:* already-stored messages keep their snippet, so the backlog still shows
  `&#39;` until re-fetched. Confirmed still visible, as expected.
- **B4 - the sidecar exit code was redacted out of the log** (low). Every line passes
  through a global filter that treats bare `code=` as the OAuth code, so
  `sidecar.exited … code=Some(0)` logged as `code=[redacted]` — destroying the one value
  that explains a sidecar exit. Renamed the field to `exit=`. Redaction logic untouched.

### A retracted false finding

"Reader shows a full-bleed unconstrained image covering the whole window, making the app
unusable." **Not a defect.** A topmost Chrome window was painting over Alfred, and
`CopyFromScreen` captured Chrome. The "image" was a product page in the operator's
browser; the "dead navigation" was my clicks landing on Chrome. The reader renders plain
text via `LinkifiedBody` and has no HTML image path. Caught only by checking
`WindowFromPoint` before trusting a frame.

### The app did not quit by itself

It exited cleanly twice, both times at my own tool-call boundaries, with
`desktop.exit_requested` and no error. There is no idle timer or watchdog in `main.rs`,
and `/health` was still 200 immediately before each exit. Running launch + tour inside a
single invocation kept it alive throughout. Do not read this as an app fault.

---

## GATE STATUS

**Gate 2: 12/14 PASS (with 2 documented qualifications / external constraints)** (verified 2026-10-11).
Twelve of fourteen criteria are met with automated and live runtime evidence (Ollama auto-start,
real byte streaming progress against `ollama list`, cancellation integrity, and interrupted/resumed
layer blob recovery all verified live on Windows with authorized model `smollm:135m`). Two criteria
remain: unpulled model size (honest local API conflict documented) and system-browser OAuth
(fully unit tested; live consent requires interactive user credentials). D15, D17 and D18 are closed.
Gate 1's criterion 13 remains unresolved and was not touched.

**Gate 1: PASS** (2026-10-04). Verified against the packaged artifact built from the
defect-closure work, with faults injected using OS primitives only.

Satisfied: one launch produces one window; the branded shell is revealed before the
backend exists; the backend reaches a workspace-showing phase; a second launch focuses
the existing window and starts no second backend; zero console windows; retry is
bounded and cancellable and its round trip is proven at runtime (`restart.requested` →
`backend.spawned` → ready, new generation); a forced health timeout surfaces
`BACKEND_HEALTH_TIMEOUT` with its own guidance, the log path and a working Retry; a
killed backend is detected *and* surfaced as `SIDECAR_EXITED` instead of leaving a
stale healthy workspace; the runtime token is 32 bytes from `getrandom`; the production
CSP carries no dev origin; `cargo fmt --check`, `cargo clippy --all-targets` and
`cargo test` (44 passed) are green. The lifecycle tests drive `ShutdownRegistry`
ownership (real child process, real `terminate()`) and the generation-guarded state
channel directly; **no test constructs a `BackendSupervisor` itself**, which is the one
Gate 1 criterion left unresolved — see the note under Gate 1 in `docs/Phases.md`. No
Rust test references `SIDECAR_EXITED`, and a clean shutdown ends with sidecar exit code
0 and no orphans.

Six real defects were found by this verification and fixed, each with a regression test.
Full record, including the "before" evidence for each: `docs/VISUAL-QA-PHASE1.md`
§Gate 1 defect closure and re-verification.

- **D1** the poller cleared the shutdown registry on terminal failure, so a hung
  backend was orphaned at exit (`tasklist` showed 2). Ownership is now released only by
  `stop_child()` and `terminate()`.
- **D2** a hung backend was reported as `STARTUP_TIMEOUT`. The outer watchdog now
  exceeds `HEALTH_TIMEOUT`, and the gate renders the shell's authoritative code.
- **D3** the embedded build stamp went stale because `build.rs` declared no
  `cargo:rerun-if-changed`; it now tracks `.git/HEAD` and its ref.
- **D4** `startup.phase ... code=` was being redacted as an OAuth code; the field is
  now `diag=`. OAuth and token redaction are unchanged.
- **D5** log records interleaved mid-line because `writeln!` wrote unbuffered, one
  syscall per argument; records are now rendered then written once under a lock.
- **D6** a backend crash was logged but never shown; the gate now reuses its existing
  failure surface for a post-ready fatal phase.

Also reconciled: `docs/Phases.md` said "12 named states" while the implementation has
**11** (`docs/Memory.md` recorded 11 all along). The gate criterion is now
self-contained and `startup_phases_serialise_as_documented` pins all 11. No twelfth
state was invented.

**Gate 0: PASS** (unchanged).

The visual items that earlier notes listed as Gate 1 blockers — the intelligence panel,
1100px, 1000px, the 900px re-check, and light theme on Tasks / Overview / Deadlines /
Accounts — are **not Gate 1 items**. They are open Phase 3 / Gate 3 QA, preserved in
`docs/VISUAL-QA-PHASE1.md`.

---

## NEXT TASK

**Two things, in this order.**

1. **Gate 2 Live Closure & Remaining Architectural / Interactive Criteria.**
   Twelve of fourteen criteria are closed with full automated and OS runtime evidence:
   - *Ollama auto-start:* Verified live (`_try_auto_start` starts detached `ollama.exe serve`, polls to healthy).
   - *Download progress against `ollama list`:* Verified live with authorized model `smollm:135m` (streaming progress across 23 records matches 91,739,413 bytes on disk and passes smoke test).
   - *Cancellation integrity:* Verified live (closing stream cleanly restores `model_missing`, clears progress, leaves no corrupt model in `ollama list`).
   - *Interrupted download recovery:* Verified live (re-pull cleanly reuses cached layer blobs and reaches `ready` in 12s; disconnect failure recovery verified in unit tests).
   Two qualifications remain honestly documented:
   - *Required size of unpulled model:* Ollama local API (`127.0.0.1:11434`) does not expose remote registry manifests; sizes are honestly reported as unknown prior to download initiation, and preflight dynamically evaluates the first announced total.
   - *System browser OAuth consent:* Automated opener and callback validation verified; full end-to-end OS browser launch and consent requires real user Google credentials.
2. **The visual pass.** See `docs/VISUAL-QA-PHASE1.md` for the full record, the
   capture hazards, and the exact outstanding list. Phase 2 added three new
   surfaces that visual QA has never seen: the first-run checklist, the Settings
   model section, and the download progress bar.

Three environment lessons from the last visual pass, each of which cost real time:

1. **A DPI-unaware capture produces convincing false defects.** `GetWindowRect` returns
   logical pixels while `CopyFromScreen` reads physical ones. Call
   `SetProcessDpiAwarenessContext(PER_MONITOR_AWARE_V2)` first. This display is
   3840x2160 physical / 2560x1440 logical at 150%.
2. **Verify occlusion before trusting a frame.** A covering window silently turns a
   capture into fiction. `WindowFromPoint` before capture, and prefer
   `PrintWindow(PW_RENDERFULLCONTENT)` which renders the target's own surface. Note
   `PrintWindow` intermittently returns an all-black frame here, so reject uniformly
   black frames and retry. UI Automation finds 0 buttons in this WebView2, and
   `MoveWindow` repeatedly collapsed the window to 199x34 - navigation has to be driven
   by mouse input at verified coordinates.
3. **`cargo build --release` does not embed the frontend.** Build with
   `cargo tauri build` **from `desktop/`** - `tauri-cli` is a Rust dev-dependency, so
   `npx tauri build` does not work. And any backend Python change needs
   `build_sidecar.py` re-run before it reaches the app at all.

Still unverified, in priority order: the reading pane with a message open, the
intelligence panel with real content, the Tasks page, error and empty states, and
1100/1000/900/800px. Also unresolved: Deadlines reported `0 upcoming` while skeleton rows
were still on screen - whether the empty state replaces the skeleton promptly was never
rechecked.

**Automated verification status: PASS** (836 tests across Rust, backend, tools,
and frontend; 0 failures, 1 skipped). Interrupted download recovery, cancellation
races, layer resumption, and system-browser opener unit tests verified; model
selection synchronization verified; full test suite runs cleanly.

---

## GATE 7 DISTRIBUTION HARDENING — 2026-12-03

Closed all in-repo Gate 7 distribution criteria (8/11 PASS; 3 external clean-runner / clean-VM checks honestly left open per `docs/Rules.md` §1.17):

- **Real brand icon asset set (`ADR-005`):** Replaced the placeholder violet icon SVG/PNG/ICO files with a 4x-supersampled teal Alfred brand mark (`#0f8484 → #074a4e`) generated by `tools/generate_icons.py` across `desktop/src-tauri/icons/*` (SVG, 16–512 px PNGs, multi-size `icon.ico`) and `frontend/public/alfred-icon.png`.
- **Publisher & installer metadata:** Added `bundle.publisher` (`"Alfred"`), `homepage`, `shortDescription`, `longDescription`, `copyright`, and `bundle.windows.nsis.installerIcon` (`"icons/icon.ico"`) in `desktop/src-tauri/tauri.conf.json`.
- **Packaging & signing decision:** Recorded `docs/decisions/ADR-014-windows-distribution-nsis-and-signing.md` (NSIS-only per-user Windows installer; unsigned preview builds with mandatory SHA-256 checksums until a code-signing certificate is acquired).
- **Single-source manifest & checksums:** Updated `tools/release/make_release_manifest.py` and `tools/release/build_release.ps1` to read `productName` and `version` dynamically from `tauri.conf.json`, emitting `release-manifest.json` and `SHA256SUMS.txt` alongside `Alfred_0.1.0_x64-setup.exe` (27.1 MB; SHA-256 `42E1C443CCDA930EBD549DBA9353E0F1E270FBFFC53604A987478C69788D825D`).
- **Install verifier extended:** Extended `tools/release/verify_windows_install.ps1` with `-ExpectStopped` / `-ExpectRunning`, always-on orphan `alfred-backend` detection, and ADR-012 check (no `alfred.sqlite3` inside `%LOCALAPPDATA%\Alfred`); verified `10/10` PASS with `-ExpectStopped`.
- **Clean-runner release workflow & tests:** Added `.github/workflows/release.yml` (`windows-latest`, secret-free sidecar, zero source maps check, `cargo tauri build`, `scan_release_secrets.py`, `make_release_manifest.py`, artifact upload) and 7 contract tests in `tools/release/tests/test_distribution_gate7.py`.
- **Full verified suite on `main`:** **925 passed, 0 failed, 0 skipped** (428 backend, 31 tools, 402 frontend across 34 files, 64 Rust; ESLint 0 warnings, `cargo fmt --check`, `cargo clippy --all-targets -- -D warnings`, canonical `build_release.ps1` PASS).

---

## LIVE END-TO-END QA SWEEP & FIXES — 2026-12-04

Verified both the packaged native shell and the live web workspace against local Ollama (`qwen3:4b`) using an isolated scratch SQLite DB (`ALFRED_DATABASE_PATH`, never touching user mailbox data):

- **Native desktop shell (`alfred-desktop.exe`) verification:** Window revealed immediately (`0 ms`), cold PyInstaller sidecar reached `GET /health` `200 OK` in `1.68s`, session token redacted in `desktop.log`, Ollama auto-started detached with zero flashing console windows, and window close terminated cleanly (`0` desktop/backend processes).
- **Live browser QA sweep (`2195dd6d-fb0e-4435-9f63-76357bd2202a` at `http://127.0.0.1:5173` + live `127.0.0.1:8765` + `qwen3:4b`):** Uncovered 8 real defects missed by unit mocks, all fixed and covered by regression tests:
  1. **Search & task-priority HTTP 422 + double `×`:** `frontend/src/api/client.ts` now defaults `Content-Type: application/json` whenever `init.body` is a string; hidden native `::-webkit-search-cancel-button` in `globals.css` / `mail.css`.
  2. **Body linkifier offset corruption & missing `.dev`/phone links:** Fixed `m.lastIndex` span end offset in `frontend/src/mail/LinkifiedBody.tsx` and added modern-TLD `mailto:` and E.164 `tel:` linkification.
  3. **`qwen3:4b` `<think>` reasoning leak & missing draft copy:** Added `strip_reasoning()` in `backend/app/ai/ollama_client.py` (handles complete `<think>...</think>`, opening-tag-free `...</think>`, and dangling `<think>...`) and added a **Copy** button in `IntelligencePanel.tsx`.
  4. **Intelligence pane toggle & `.toolbar-action` CSS:** Added balanced 100%-sum `toggleIntelLayout()` in `layoutStore.ts`, explicit `%` `defaultSize` props in `MailWorkspace.tsx`, and `.toolbar-action` styling in `mail.css`.
  5. **All Mail account filter virtualizer bug:** Switched `MessageList.tsx` and `TasksPage.tsx` to callback-ref `scrollEl` + `.measure()` so unmounting during `isLoading` never strands `@tanstack/react-virtual`.
  6. **Raw ISO timestamps, Deadlines clipping & Tasks double chevron:** Added `frontend/src/lib/dates.ts` (`formatDueDate`) across Overview, Intelligence, Deadlines, and Tasks (`<time className="task-due" dateTime={...}>`), changed Deadlines `View email` to `.btn.btn-surface.btn-sm`, and removed redundant `<ChevronDown>` next to native `<select>` in `TasksPage.tsx`.
  7. **Pending message stuck in queue / no manual trigger:** Enqueued unanalyzed active inbox messages in `_startup_background()` (`backend/app/main.py`) and wired an **Analyse now** action in `IntelligencePanel.tsx` / `States.tsx`.
  8. **Collapsed 900px icon rail accessible names:** Added `aria-label` + `title` to every nav button in `IconRail.tsx`.
- **Full automated suite after fixes:** **941 passed, 0 failed, 1 skipped** (`434` backend, `410` frontend across 35 files with 0 Vitest stderr warnings & clean `vite build` / `0` source maps, `33` tools with 1 local sidecar-freshness skip due to owner's untracked local `.env` `GMAIL_CLIENT_SECRET`, `64` Rust; `ruff` / `eslint` / `cargo fmt` / `cargo clippy -D warnings` all 0 errors).
- **Honest status note:** Post-fix live browser re-verification paused with `NO_ACTIVE_WEBVIEW_BROWSER` after an IDE Language Server restart disconnected the built-in webview pane; isolated live QA servers (`127.0.0.1:8765` + `127.0.0.1:5173`) were kept running for immediate browser reconnect.

---

## DESKTOP UI CRAFT REDESIGN, SKILL & RULES — 2026-12-04

Redesigned Alfred's chrome, sidebar, and mail workspace layout to achieve calm native desktop craft (inspired by Meetily Pro, Linear, Mimestream, and Things 3) and persisted project design rules and skills in-repo:

- **Persisted UI craft skill & rules:** Created [.agents/skills/alfred-desktop-ui-craft/SKILL.md](../.agents/skills/alfred-desktop-ui-craft/SKILL.md) and [frontend/AGENTS.md](../frontend/AGENTS.md) encoding tonal surface separation, single top-left branding, compact list headers, single-row tabs, 4 px spacing tokens, and Alfred's CSS correctness gates.
- **Refined tokens & Light/Dark themes (`tokens.css`, `themes.css`):** Added dedicated `--bg-rail` and `--bg-rail-active` surface tokens (`#f6f7f9` / `#ffffff` in light mode; obsidian `#101216` / translucent active pill in dark mode), neutral paper/slate panel ladders maintaining >= 4.5:1 WCAG AA contrast and `ADR-005` teal accents, and tightened chrome dimensions (`--rail-width: 224px`, `--header-height: 48px`).
- **Fixed top-right logo clutter & sidebar (`WorkspaceHeader.tsx`, `shell.css`, `globals.css`):** Removed header drop-shadow, replaced the square teal monogram `.avatar-chip` with a calm circular Lucide `User` icon (preserving screen-reader account announcement), replaced the full-bleed sidebar active block and left accent bar with an elevated `--bg-rail-active` pill, increased rail section breathing room, centered `#global-search`, and removed hover icon bounce.
- **De-cluttered MailWorkspace (`MailWorkspace.tsx`, `MessageList.tsx`, `MessageRow.tsx`, `mail.css`, `pages.css`, `globals.css`):** Combined list title/count and `Inbox | All Mail` segmented pill switcher into `.mail-pane-top`, tightened `@container mail-pane` breakpoints (`320px` / `250px`) and `.category-tab` spacing so all 5 category tabs fit unclipped on one horizontal strip at desktop width, fixed the stale-closure `setView` / `setFilter` overlap on the `Mailbox scope` segmented pill (adding a regression test in `frontend/tests/app.test.tsx`), moved to inset `.message-row` containers with a `7 px` unread dot (replacing the full-height edge stripe), converted `.reader-pane` / `.reader-surface` to a seamless borderless document canvas, docked `.intelligence-pane` cleanly, toned badges to sentence case, and removed static shadows from metric tiles and structured lists.
- **Full automated & live verification:** **942 passed, 0 failed, 1 skipped** (`411` frontend / 35 files with `eslint --max-warnings=0`, clean `vite build`, 0 source maps; `467` backend + tools via `pytest` with `ruff` 0 errors; `64` Rust tests with `cargo fmt` & `clippy -D warnings`; `generate_knowledge_graph.py --check` OK). Live browser QA across Light Mode, Dark Mode, and `900x700` confirmed 0 console errors, 0 failed network requests, and clean visual parity.

---

## CANONICAL `cdca5a1` INSTALLER BUILD & E2E INSTALL/UNINSTALL LOOP — 2026-12-08

Rebuilt the canonical Windows NSIS installer from `HEAD` (`cdca5a1`) and ran the full local install → launch → quit → uninstall → reinstall verification loop without touching user mailbox `%LOCALAPPDATA%\AlfredData\alfred.sqlite3` (SHA-256 `7DF4E8FBFD133606B8FB2A212056A7809ED362C2C332DED2F9AEEDD5B498FB95`, unchanged end-to-end):

- **Canonical release build (`tools/release/build_release.ps1`):** Rebuilt secret-free PyInstaller sidecar (`alfred-backend-x86_64-pc-windows-msvc.exe`, SHA-256 `F3645D8E47D6481834E5EE20B7602F66FD1878E524EA7306E28B062A8013120A`), release Tauri bundle, `scan_release_secrets.py` PASS, `make_release_manifest.py` (`Alfred_0.1.0_x64-setup.exe`, 28,436,411 bytes, SHA-256 `EA905E2F26CF51B9538BD0CAF0C8E20DEF923A174A9068BBC4ED511A7DFF74BE`), and `SHA256SUMS.txt`.
- **Tools contract suite (`py -3.12 -m pytest tools -q`):** **34 passed, 0 failed, 0 skipped** (sidecar freshness, secret scan, distribution contracts, and `makensis` uninstall hook execution all active and green).
- **Real install → launch (scratch DB) → quit → uninstall → reinstall loop:**
  1. Silent `/S` install succeeded (exit `0`), `verify_windows_install.ps1 -ExpectStopped` passed `10/10` (installed backend hash matches rebuilt sidecar byte-for-byte; installed NSIS-patched `alfred-desktop.exe` `522860D516A7F7F900E23EDF218F416F1473942CCA99AA77338D6B5C4DB45B31`).
  2. Launched installed `%LOCALAPPDATA%\Alfred\alfred-desktop.exe` against isolated scratch DB (`ALFRED_DATABASE_PATH`): `desktop.log` recorded `desktop.start version=0.1.0 build=cdca5a15fdfe`, visible `'Tauri Window'` titled `'Alfred'` (`hwnd=0x2E02DC`), all initial frontend API calls (`/health`, `/api/analysis/progress?token=[redacted]`, `/api/emails`, `/api/emails/counts`, `/api/analysis/status`, `/api/accounts`) returned HTTP `200`, `0` unredacted secret hits, and `verify_windows_install.ps1 -ExpectRunning` passed `10/10`.
  3. Graceful quit via `PostMessage(WM_CLOSE)` drove `POST /api/shutdown 200` -> `sidecar.exited exit=Some(0) requested=true` -> `shutdown.exited_cleanly`, passing `verify_windows_install.ps1 -ExpectStopped` (`10/10`).
  4. Real `/S` uninstall completely removed `%LOCALAPPDATA%\Alfred`, Start Menu shortcut, `HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Alfred`, and all Alfred processes (`desktop=0`, `backend=0`) while leaving `%LOCALAPPDATA%\AlfredData\alfred.sqlite3` SHA-256 unchanged.
  5. Reinstalled fresh `cdca5a1` build (`/S`) and confirmed `verify_windows_install.ps1 -ExpectStopped` `10/10` PASS and mailbox SHA-256 still identical (`7DF4E8FB...`).
- **Remaining manual/external items:** Interactive Google OAuth sign-in in the user's browser and interactive GUI uninstall ("delete my data" checkbox) / clean GitHub Actions `release.yml` run on a fresh Windows VM or profile without existing host state.
- **Automated clean-VM gating added in `.github/workflows/release.yml`:** Added `tools/release/verify_clean_vm_lifecycle.ps1` (guarded by `-AllowCleanProfileUninstall` and absence of pre-existing `%LOCALAPPDATA%\Alfred` / `alfred.sqlite3`) and wired both `verify_clean_vm_lifecycle.ps1 -AllowCleanProfileUninstall` and `pytest tools/release/test_installer_hooks.py -q` into the `windows-latest` release workflow (pinned by `test_distribution_gate7.py`, `35` passed / `0` skipped).

---

## GITHUB REPOSITORY POLISH & WORKFLOW HARDENING — 2026-12-25

Completed all in-repo GitHub polish, documentation alignment, screenshot additions, and CI/release workflow hardening items on `main`:

- **Screenshots & governance:** Added verified synthetic-data `1280x850` Light and Dark Mail workspace screenshots (`docs/assets/alfred-light.png`, `docs/assets/alfred-dark.png`) embedded in `README.md` (adaptive `<picture>` hero + Screenshots section), added Contributor Covenant v2.1 `CODE_OF_CONDUCT.md`, and added `.gitattributes` (LF default; CRLF for `.ps1`/`.bat`/`.cmd`/`.nsh`; binary rules).
- **`ADR-010` & `ADR-012` doc alignment + path hygiene:** Updated `.env.example`, `docs/GMAIL_SETUP.md`, and `README.md` to use `backend/.env`, `GMAIL_CLIENT_ID` only (no client secret for PKCE/packaged builds), and `%LOCALAPPDATA%\AlfredData\alfred.sqlite3`. Updated `CHANGELOG.md` (recording `cdca5a1`, `8dcd881`, `6388d04`, and this pass) and `docs/Phases.md` (Gate 6 `ADR-009` accepted `2026-12-03`). Removed hardcoded personal paths from `docs/Phases.md`, `docs/Memory.md`, `docs/VISUAL-QA-PHASE1.md`, and legacy `Data_clean/test_parser.py` (leaving only `FORBIDDEN_RUNTIME_PATHS` in `tools/release/check_windows_deployment.py`).
- **CI, release & Dependabot hardening:** Grouped weekly updates per ecosystem in `.github/dependabot.yml`; added top-level `permissions: contents: read` and `generate_knowledge_graph.py --check` to `.github/workflows/ci.yml`; added `publish-github-release` job (`refs/tags/v*`, `contents: write`, `gh release create`/`upload`) to `.github/workflows/release.yml`. Extended `tools/release/tests/test_distribution_gate7.py` to pin all new governance files, screenshots, links, and workflow contracts.
- **Verification:** `py -3.12 -m ruff check backend tools` clean; `py -3.12 -m pytest tools -q` **35 passed, 0 failed, 0 skipped**; YAML validation passed for `ci.yml`, `release.yml`, and `dependabot.yml`; `py -3.12 tools/docs/generate_knowledge_graph.py --check` OK; personal-path grep matched only `tools/release/check_windows_deployment.py:17`.
- **Remaining owner actions on GitHub web UI:** Add repo About description/topics, enable branch protection on `main`, triage the 19 pre-existing Dependabot PRs, and trigger the first `release.yml` clean-runner workflow run (external desktop Chrome cannot be automated here without `chrome-devtools-mcp --autoConnect`).

---

## GITHUB SETTINGS, DEPENDABOT TRIAGE & CLEAN-RUNNER `release.yml` PASS — 2026-12-25

Completed GitHub repository configuration via the connected `github` plugin CLI (`nipungoel24`) and verified the first passing clean-runner Windows release build on `windows-latest`:

- **Repository metadata & governance (`health_percentage: 100`):** Set About description and 10 topics (`desktop-app`, `fastapi`, `gmail`, `local-first`, `ollama`, `privacy`, `react`, `sqlite`, `tauri`, `windows`), disabled unused Wiki/Projects tabs, enabled `delete_branch_on_merge`, enabled Private Vulnerability Reporting, enabled Dependabot vulnerability alerts + automated security updates, added Actions variable `GMAIL_CLIENT_ID` (public Desktop OAuth Client ID per `ADR-010`), and enabled `main` branch protection (`strict: true`, 4 required CI checks, `enforce_admins: false`, `allow_force_pushes: false`, `allow_deletions: false`).
- **Dependabot PR triage & scoping:** Merged green PRs `#21` (`github-actions` group), `#22` (`backend-dependencies` group), and `#26` (`cookie` `0.18.2 → 0.18.4` security bump); closed failing major-bump PRs `#23` and `#24`. Updated `.github/dependabot.yml` groups with `update-types: ["minor", "patch"]` so breaking major bumps stay isolated.
- **Clean-runner `release.yml` bug caught & fixed (`9196e33`):** First clean-runner run `51749264184` built the sidecar and NSIS installer cleanly and passed `scan_release_secrets.py`, then failed in `make_release_manifest.py` looking only for `target/release/alfred-backend.exe`. Added `sidecar_path()` fallback to `desktop/src-tauri/binaries/alfred-backend-x86_64-pc-windows-msvc.exe` (with regression test in `test_distribution_gate7.py`), added `actions/cache@v4` for `~/.cargo/bin/cargo-tauri.exe`, and added failure diagnostics to `verify_clean_vm_lifecycle.ps1`.
- **Verified clean-runner release pass:** `release.yml` run `51752266269` on `9196e33` passed every step on `windows-latest` (sidecar build, freshness, `cargo tauri build`, zero source maps, `scan_release_secrets.py`, `make_release_manifest.py`, `verify_clean_vm_lifecycle.ps1 -AllowCleanProfileUninstall`, `test_installer_hooks.py` via `makensis`, and artifact upload `alfred-windows-x64-nsis` = `22,723,249` bytes). Updated `docs/Phases.md` (Gate 7 now **9/11 PASS**) and `README.md`.
- **Honest remaining items:** Interactive GUI *"delete my data"* checkbox and live browser Google OAuth consent, Gate 5.12 legacy OAuth secret rotation, optional Social Preview image upload in GitHub **Settings → General**, triaging newly opened Dependabot PRs (`#25`, `#27`–`#32`, including `#25` failing `tsc -b` on undeclared `@types/node`), and deciding when to push the first pre-release tag (e.g., `v0.1.0-alpha.1`).

---

## DEPENDABOT SECURITY REMEDIATION & `v0.1.0-alpha.1` RELEASE PREP — 2026-12-25

Resolved all open Dependabot security alerts and prepared the first unsigned Windows x64 alpha pre-release (`v0.1.0-alpha.1`):

- **Merged PR `#27`** (`actions/cache 4 → 6`, `f969200`).
- **Rust security cleanup (`desktop/src-tauri/Cargo.toml`, `Cargo.lock`):** Removed unused `tauri-cli` from `[dev-dependencies]` (explicitly declaring `tokio = { version = "1", features = ["macros", "rt"] }` for the 3 `#[tokio::test]` functions) without upgrading Tauri/MSRV (`rustc 1.90.0` compatible). Completely eliminated `zip`, `rsa`, `rustls`, `rustls-webpki`, and `tauri-cli` from `Cargo.lock` (clearing alerts `#2`–`#14`). Linux-only `glib 0.18.5` (GTK3 transitive dep, unused on Windows x64) dismissed as `not_used`. Verified `cargo fmt --check`, `cargo clippy --all-targets -- -D warnings`, and `cargo test` (**64 passed, 0 failed**).
- **Frontend security & `@types/node` fix (`frontend/package.json`, `package-lock.json`):** Explicitly declared `@types/node: ^25.9.5` (resolved `25.9.13`) in `devDependencies` and updated `minimatch` to `11.0.23` (clearing alert `#15` and preventing Dependabot lockfile refreshes from breaking `tsc -b`). Verified `eslint --max-warnings=0`, `vitest run` (**35 files, 411 passed**), `vite build`, and zero `.map` files.
- **Release docs:** Cut `## [0.1.0-alpha.1] — 2026-12-25` in `CHANGELOG.md` and updated `README.md` to reference the unsigned alpha pre-release on GitHub Releases (`ADR-014`).
