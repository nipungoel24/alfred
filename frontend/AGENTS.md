# Frontend UI & Stylesheet Rules

Directory-scoped rules for `frontend/`. Automated tests in `src/styles/styles.test.ts` and `src/mail/MessageReader.test.tsx` enforce these invariants.

## Design System & Token Discipline

1. **No raw hex colours in components or component stylesheets**: Define colours strictly in `src/styles/tokens.css` and `src/styles/themes.css` (both `light` and `dark`, >= 4.5:1 WCAG AA contrast). Never pass raw `#hex` outside those two files.
2. **Approved weights & radii only**:
   - Use only `var(--weight-regular)` (400), `var(--weight-medium)` (500), `var(--weight-semibold)` (600), and `var(--weight-bold)` (700).
   - Use only `var(--radius-xs|sm|md|lg|full)` or `50%` (circular indicators/avatars). Avoid literal pixel radii or `border-radius: 0`.
3. **Strict 4 px spacing tokens in owned surfaces**: Inside `.reader-*`, `.status-indicator`, `.page-container`, `.toolbar-action`, `.account-*`, `.settings-*`, and `.shortcuts-*` selectors, express every `padding`, `margin`, and `gap` with `var(--space-*)` or `0` — never literal `px`.
4. **Retired tokens stay deleted**: Never define or reference `--highlight-top`, `--reader-border`, `--radius-xl`, `--shadow-accent`, `--bg-panel-solid`, or `--danger-border`.

## Elevation, Chrome & Accessibility

5. **Restrained shadows & status**: Never attach a blurred `box-shadow` containing `--accent`, `--success`, `--danger`, `--warning`, or `--info`. Keep `box-shadow: 0 0 0 3px var(--accent-soft)` for keyboard focus indicators, and reserve `--shadow-3` exclusively for `.source-preview` and `.analysis-progress-bar`. Status indicators always pair icon + label (and `--text-faint` is decoration-only, never text color).
6. **Zero duplicate selectors or properties**: Never define an identical flat class selector across `shell.css`, `mail.css`, `pages.css`, and `globals.css`, and never repeat a CSS property inside the same declaration block.
7. **Reachable container queries & reading measure**: Keep `.intel-head`, `.intel-scroll`, and `.reader-*` rules inside `@container mail-workspace`, keep `@media (max-width: 1100px)` for rail collapse, and keep `.reader-surface` at `max-width: 68ch` with no `box-shadow`.
8. **Brand & top-right restraint**: Keep the Alfred logo solely at top-left (`.rail-brand`); never place a competing square teal monogram logo on the top-right header.
9. **Test hygiene**: Never include `/` inside a Vitest `it('...')` test description (the knowledge graph generator derives filename segments from slashes).
