# ADR-013 — Installer Downgrade Prevention and WebView2 Bootstrapper Policy

Status: Accepted
Date: 2026-12-03
Gate: 5 (Finding D36 — items 5.16 and 5.17)

## Context

`docs/Architecture.md` §16 recorded two unmade Windows installer decisions carried as Gate 5 finding D36:

1. **Downgrades (`ALLOWDOWNGRADES`):** Tauri 2 defaults `bundle.windows.allowDowngrades` to `true`, permitting an older installer to overwrite a newer version in place.
2. **WebView2 runtime delivery (`webviewInstallMode`):** Tauri 2 defaults to `downloadBootstrapper`, which downloads Microsoft Edge WebView2 on demand if absent, rather than embedding the ~130 MB+ offline WebView2 installer.

## Decisions

### 1. Disable silent downgrades (`allowDowngrades: false`)

Alfred evolves its local SQLite mailbox (`%LOCALAPPDATA%\AlfredData\alfred.sqlite3`) and DPAPI credential storage (`ADR-010`, `ADR-012`) through **forward-only migrations**. Overwriting a newer binary with an older release can run outdated SQL/model assumptions against a newer database schema or version-tagged credential format.

Therefore, `desktop/src-tauri/tauri.conf.json` explicitly sets:

```json
"allowDowngrades": false
```

Forward upgrades and same-version reinstalls remain supported; an intentional downgrade requires uninstalling first (with user data preserved unless explicitly deleted per `ADR-012`).

### 2. Keep `downloadBootstrapper` for WebView2

Windows 11 and maintained Windows 10 x64 installations already include Microsoft Edge WebView2, making the runtime check a no-op on the vast majority of machines. Embedding the standalone offline WebView2 installer would increase the Alfred NSIS installer from ~27 MB to ~160 MB+ (~6×) while Alfred already requires internet connectivity to connect Gmail and pull Ollama models.

Therefore, `desktop/src-tauri/tauri.conf.json` explicitly pins:

```json
"webviewInstallMode": { "type": "downloadBootstrapper" }
```

## Consequences

- Prevents accidental silent downgrade over forward-migrated SQLite/credential state.
- Keeps the Windows installer compact (~27 MB) with zero hidden default drift.
- Air-gapped Windows 10 installations lacking preinstalled WebView2 require installing Microsoft Edge WebView2 beforehand; this is documented rather than silently assumed.
