---
type: function
generated: true
language: python
layer: backend
module: backend.app.main
qualified_name: backend.app.main._error_response
source: backend/app/main.py
line: 682
status: active
tags: [backend, function]
---

# _error_response

> Auto-generated from source code. Do not manually edit this file; update source code or generator instead.

## Purpose

Purpose inferred from usage: `_error_response` in `backend/app/main.py`.

## Location

`backend/app/main.py:682`

## Signature

```python
(status_code: int, code: str, message: str, details: dict | None = None) -> JSONResponse
```

## Parameters

- `status_code` (`int`)
- `code` (`str`)
- `message` (`str`)
- `details` (`dict | None`)

## Returns

`JSONResponse`

## Calls

- `JSONResponse` (`fastapi.responses.JSONResponse`, calls-inferred)

## Side Effects

- none statically observed
