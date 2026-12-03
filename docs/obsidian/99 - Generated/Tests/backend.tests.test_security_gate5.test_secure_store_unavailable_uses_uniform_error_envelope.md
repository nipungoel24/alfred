---
type: function
generated: true
language: python
layer: test
module: backend.tests.test_security_gate5
qualified_name: backend.tests.test_security_gate5.test_secure_store_unavailable_uses_uniform_error_envelope
source: backend/tests/test_security_gate5.py
line: 97
status: active
tags: [test, function, test]
---

# test_secure_store_unavailable_uses_uniform_error_envelope

> Auto-generated from source code. Do not manually edit this file; update source code or generator instead.

## Purpose

Purpose inferred from usage: `test_secure_store_unavailable_uses_uniform_error_envelope` in `backend/tests/test_security_gate5.py`.

## Location

`backend/tests/test_security_gate5.py:97`

## Signature

```python
(monkeypatch)
```

## Parameters

- `monkeypatch`

## Calls

- [[backend.app.db.secure_store.SecureStoreUnavailable|SecureStoreUnavailable]] (calls)
- `TestClient` (`fastapi.testclient.TestClient`, calls-inferred)

## Side Effects

- network (HTTP); handles credentials/tokens — see [[Token Security]]
