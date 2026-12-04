---
type: module
generated: true
language: typescript
layer: frontend
qualified_name: frontend.src.mail.MailWorkspace
source: frontend/src/mail/MailWorkspace.tsx
status: active
tags: [module, frontend]
---

# frontend.src.mail.MailWorkspace

> Auto-generated from source code. Do not manually edit this file; update source code or generator instead.

## Source

`frontend/src/mail/MailWorkspace.tsx`

## Imports

- `react` â† useCallback, useEffect, useMemo, useRef, useState
- `react` â† ReactNode
- `@tanstack/react-query` â† useQuery, useQueryClient, useMutation
- `react-resizable-panels` â† Group, Panel, Separator
- `react-resizable-panels` â† GroupImperativeHandle
- `lucide-react` â† RefreshCw, Star, MessageSquareReply, Archive, Search, X, Pause, Play
- `../api/emails` â† fetchEmails, emailCounts, fetchAccounts, backfillAccount, pauseBackfill, searchEmailsStructured
- `../api/emails` â† MailCategory, MailKind, MailScope, SearchFilters
- `../api/emails` â† CATEGORY_ORDER
- `../search/searchParser` â† parseSearchQuery, buildSearchQueryString, getSearchFilterChips
- `./layoutStore` â† readSavedLayout, persistLayout, DEFAULT_LAYOUT, PANEL_CONSTRAINTS, toggleIntelLayout
- `./CategoryTabs` â† CategoryTabs
- `./MessageList` â† MessageList
- `./MessageReader` â† MessageReader
- `../intelligence/IntelligencePanel` â† IntelligencePanel
- `../lib/focus` â† useFocusIntent
- `./MessageRow` â† RowFilter
