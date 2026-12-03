---
type: function
generated: true
language: python
layer: backend
module: backend.app.main
qualified_name: backend.app.main.secure_store_unavailable_handler
source: backend/app/main.py
line: 714
status: active
tags: [backend, function]
---

# secure_store_unavailable_handler

> Auto-generated from source code. Do not manually edit this file; update source code or generator instead.

## Purpose

Purpose inferred from usage: `secure_store_unavailable_handler` in `backend/app/main.py`.

## Location

`backend/app/main.py:714`

## Signature

```python
(_, exc: SecureStoreUnavailable)
```

## Parameters

- `_`
- `exc` (`SecureStoreUnavailable`)

## Side Effects

- async I/O; handles credentials/tokens — see [[Token Security]]
