---
name: alfred-desktop-ui-craft
description: >-
  Guides desktop UI design, refinement, and stylesheet reviews for Alfred. Use
  this skill whenever designing, auditing, or refactoring Alfred components,
  layout chrome, theme tokens, or CSS so the interface stays calm, cohesive,
  and compliant with Alfred's stylesheet correctness gates.
---

# Alfred Desktop UI Craft

Alfred is a focused desktop workspace for reading mail and acting on local AI
intelligence. Every visual decision borrows discipline from native desktop mail
and productivity tools (Linear, Mimestream, Things 3, Meetily Pro): structure
comes from tonal surface separation and 1 px hairlines rather than heavy cards,
drop shadows, or glowing borders.

## Core Design Principles

1. **Tonal Surface Ladder**
   - Separate chrome from content with subtle luminance steps: `--bg-rail` ->
     `--bg-panel` -> `--bg-reader` / `--bg-panel-subtle`, divided by 1 px
     `--border-subtle` hairlines.
   - Reserve `box-shadow` elevation for floating popovers, dialogs
     (`.source-preview`, `.analysis-progress-bar`), and the active pill inside a
     segmented switcher. Never apply drop shadows to `.workspace-header`,
     message rows, metrics tiles, or the reading canvas.

2. **Brand Singularity & Quiet Top Chrome**
   - The Alfred brand mark appears once at the top-left of the sidebar
     (`.rail-brand`).
   - Top-right header controls stay neutral and balanced: search capsule
     centered cleanly (`max-width: 460px`), subtle flat status pill (`.status-chip`),
     and a monochrome circular user icon (`.avatar-chip` using Lucide `User`,
     never a duplicate square monogram logo box).

3. **Calm Sidebar & List Chrome**
   - Sidebar sections carry quiet uppercase labels with clean breathing room
     above each group and tabular right-aligned counts (`font-variant-numeric:
     tabular-nums`).
   - Active navigation items use a soft elevated pill (`--bg-rail-active` +
     `--border-subtle`) with the single accent on the icon — never a full-bleed
     accent wall or thick neon side stripe.
   - Mail list headers stay compact: combine view title and segmented switcher
     (`Inbox | All Mail`) onto a single top band, keep category tabs on one
     horizontal strip (`flex-wrap: nowrap; overflow-x: auto;`) so no orphan tab
     wraps onto a second line, and keep sync/backfill lines understated.

4. **Inset Selection & Document-First Reading**
   - Message rows use inset rounded containers (`border-radius: var(--radius-md)`
     inside `.message-row-slot`) with calm borders and whitespace.
   - Unread state uses both semibold sender weight and a crisp 7 px `--accent`
     dot (`UI-DESIGN-SPEC §11`) — never a full-height vertical bar on the row
     edge, and never weight alone.
   - The reader canvas (`.reader-pane` / `.reader-surface`) is a serene,
     borderless paper column capped at `68ch` (`--measure-reading`).
   - Badges remain restrained micro-pills (`text-transform: none`, sentence
     case) capped at two per row.

5. **4 px Grid, Typography & Sub-300 ms Motion**
   - Spacing uses `--space-*` (4 px increments); typography uses the four
     approved weights (`400`, `500`, `600`, `700`) and `--text-*` scale.
   - State transitions stay crisp (`--motion-micro` 110 ms, `--motion-hover`
     150 ms, `--motion-pane` 220 ms) with zero hover bounce or ambient loops,
     honouring `prefers-reduced-motion`.

## Verification Checklist

After any UI or stylesheet change in `frontend/`, run:

1. `npm --prefix frontend run lint` (`--max-warnings=0`)
2. `npm --prefix frontend test` (all suites including `styles.test.ts` and `MessageReader.test.tsx`)
3. `npm --prefix frontend run build` (must emit zero source maps)
4. Inspect both Dark and Light themes plus `900x700` collapsed-rail layout with zero horizontal overflow.
