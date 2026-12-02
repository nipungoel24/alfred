---
type: component
generated: true
language: typescript
layer: frontend
qualified_name: frontend.src.features.onboarding.FirstRunChecklist.FirstRunChecklist
source: frontend/src/features/onboarding/FirstRunChecklist.tsx
status: active
tags: [component, frontend]
---

# FirstRunChecklist

> Auto-generated from source code. Do not manually edit this file; update source code or generator instead.

## Purpose

React component declared in `frontend/src/features/onboarding/FirstRunChecklist.tsx`.

## Location

`frontend/src/features/onboarding/FirstRunChecklist.tsx`

## Signature

```ts
export function FirstRunChecklist(
```

## React Query usage

- `{ queryKey: ['accounts'], queryFn: fetchAccounts }`
- `{
    queryKey: ['analysisStatus'],
    queryFn: analysisStatus,
    refetchInterval: (query) => {
      const state = query.state.data?.state;
      return state === 'ready' ? false : 10_000;
    },
  }`

## Related

- [[frontend.src.features.onboarding.FirstRunChecklist|FirstRunChecklist]] (module)
