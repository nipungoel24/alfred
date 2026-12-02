---
type: component
generated: true
language: typescript
layer: frontend
qualified_name: frontend.src.mail.MailWorkspace.MailWorkspace
source: frontend/src/mail/MailWorkspace.tsx
status: active
tags: [component, frontend]
---

# MailWorkspace

> Auto-generated from source code. Do not manually edit this file; update source code or generator instead.

## Purpose

React component declared in `frontend/src/mail/MailWorkspace.tsx`.

## Location

`frontend/src/mail/MailWorkspace.tsx`

## Signature

```ts
export function MailWorkspace(
```

## React Query usage

- `{
    queryKey: ['emailCounts', selectedAccountId],
    queryFn: () => emailCounts(selectedAccountId || undefined),
    staleTime: 15_000,
  }`
- `{
    queryKey: ['accounts'],
    queryFn: fetchAccounts,
    staleTime: 10_000,
    refetchInterval: ACCOUNTS_REFRESH_MS,
  }`
- `{
    queryKey: ['emails', { view, kind, category, filter, globalSearchActive, searchQuery, viewFilter, selectedAccountId, hasStructuredFilters }],
    queryFn: () => {
      // Global search ALWAYS uses the structured endpoint (FTS5/BM25),
      // even for plain free text: free_text-only filters hit the same
      // production search path as operator queries. The pane-local
      // "Filter inbox" field below stays on the contextual list endpoint.
      if (globalSearchActive && parsedFilters) {
        const searchFilters: SearchFilters = {
          free_text: parsedFilters.freeText,
          sender: parsedFilters.from,
          subject: parsedFilters.subject,
          is_unread: parsedFilters.isUnread,
          is_read: parsedFilters.isRead,
          is_important: parsedFilters.isImportant,
          needs_reply: parsedFilters.isReply,
          after: parsedFilters.after,
          before: parsedFilters.before,
          category: parsedFilters.category,
          mailbox_state: parsedFilters.in,
        };
        return searchEmailsStructured(searchFilters, {
          accountId: selectedAccountId || undefined,
          limit: 500,
        });
      }
      // Standard email list endpoint (pane-local filter only)
      return fetchEmails({
        category: view === 'all' ? null : category,
        scope,
        kind: view === 'all' ? kind : null,
        priority: filter === 'important' ? 'high' : undefined,
        needsReply: filter === 'reply' ? true : undefined,
        query: activeQuery || undefined,
        accountId: selectedAccountId || undefined,
        limit: 500,
      });
    },
    staleTime: 15_000,
  }`
- `mutate: (id: string) => backfillAccount(id)`
- `mutate: (id: string) => pauseBackfill(id)`

## Related

- [[frontend.src.mail.MailWorkspace|MailWorkspace]] (module)
