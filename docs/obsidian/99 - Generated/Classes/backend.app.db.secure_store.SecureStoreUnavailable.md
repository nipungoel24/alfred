---
type: class
generated: true
language: python
layer: database
module: backend.app.db.secure_store
qualified_name: backend.app.db.secure_store.SecureStoreUnavailable
source: backend/app/db/secure_store.py
line: 51
status: active
tags: [database, class]
---

# SecureStoreUnavailable

> Auto-generated from source code. Do not manually edit this file; update source code or generator instead.

## Purpose

Raised when a credential cannot be protected or unprotected.

## Location

`backend/app/db/secure_store.py:51`

## Bases

- `RuntimeError`

## Called By

- [[backend.tests.test_security_gate5.test_secure_store_unavailable_uses_uniform_error_envelope|test_secure_store_unavailable_uses_uniform_error_envelope]]
- [[backend.tests.test_security_gate5.test_secure_store_unavailable_uses_uniform_error_envelope._boom|_boom]]

## Side Effects

- handles credentials/tokens — see [[Token Security]]
