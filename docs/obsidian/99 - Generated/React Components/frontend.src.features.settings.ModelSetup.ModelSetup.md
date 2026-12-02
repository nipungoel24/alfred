---
type: component
generated: true
language: typescript
layer: frontend
qualified_name: frontend.src.features.settings.ModelSetup.ModelSetup
source: frontend/src/features/settings/ModelSetup.tsx
status: active
tags: [component, frontend]
---

# ModelSetup

> Auto-generated from source code. Do not manually edit this file; update source code or generator instead.

## Purpose

React component declared in `frontend/src/features/settings/ModelSetup.tsx`.

## Location

`frontend/src/features/settings/ModelSetup.tsx`

## Signature

```ts
export function ModelSetup()
```

## React Query usage

- `{
    queryKey: ['analysisStatus'],
    queryFn: analysisStatus,
    refetchInterval: (query) => {
      const state = query.state.data?.state;
      return state === 'model_downloading' ? 1000 : 10_000;
    },
  }`
- `{ queryKey: ['aiModel'], queryFn: aiModel }`
- `mutate: selectAiModel`
- `mutate: (model?: string) => pullAiModel(model)`
- `mutate: cancelAiModelPull`

## Related

- [[frontend.src.features.settings.ModelSetup|ModelSetup]] (module)
