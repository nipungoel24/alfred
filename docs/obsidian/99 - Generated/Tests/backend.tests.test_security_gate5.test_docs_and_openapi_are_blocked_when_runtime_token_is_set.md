---
type: function
generated: true
language: python
layer: test
module: backend.tests.test_security_gate5
qualified_name: backend.tests.test_security_gate5.test_docs_and_openapi_are_blocked_when_runtime_token_is_set
source: backend/tests/test_security_gate5.py
line: 44
status: active
tags: [test, function, test]
---

# test_docs_and_openapi_are_blocked_when_runtime_token_is_set

> Auto-generated from source code. Do not manually edit this file; update source code or generator instead.

## Purpose

Purpose inferred from usage: `test_docs_and_openapi_are_blocked_when_runtime_token_is_set` in `backend/tests/test_security_gate5.py`.

## Location

`backend/tests/test_security_gate5.py:44`

## Signature

```python
(monkeypatch)
```

## Parameters

- `monkeypatch`

## Calls

- `TestClient` (`fastapi.testclient.TestClient`, calls-inferred)

## Side Effects

- network (HTTP); handles credentials/tokens — see [[Token Security]]
