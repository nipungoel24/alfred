---
type: function
generated: true
language: python
layer: ai
module: backend.app.ai.ollama_client
qualified_name: backend.app.ai.ollama_client.strip_reasoning
source: backend/app/ai/ollama_client.py
line: 18
status: active
tags: [ai, function]
---

# strip_reasoning

> Auto-generated from source code. Do not manually edit this file; update source code or generator instead.

## Purpose

Remove model reasoning so only the answer reaches the user.

## Location

`backend/app/ai/ollama_client.py:18`

## Signature

```python
(text: str) -> str
```

## Parameters

- `text` (`str`)

## Returns

`str`

## Called By

- [[backend.tests.test_ollama_mock.test_strip_reasoning_handles_all_think_tag_shapes|test_strip_reasoning_handles_all_think_tag_shapes]]

## Side Effects

- none statically observed
