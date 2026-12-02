---
type: function
generated: true
language: python
layer: test
module: backend.tests.test_lazy_repository
qualified_name: backend.tests.test_lazy_repository.test_close_on_an_unused_repository_does_not_connect
source: backend/tests/test_lazy_repository.py
line: 55
status: active
tags: [test, function, test]
---

# test_close_on_an_unused_repository_does_not_connect

> Auto-generated from source code. Do not manually edit this file; update source code or generator instead.

## Purpose

Shutting down without ever touching the database must not open it.

## Location

`backend/tests/test_lazy_repository.py:55`

## Signature

```python
(tmp_path)
```

## Parameters

- `tmp_path`

## Calls

- [[backend.app.db.repositories.LazyRepository|LazyRepository]] (calls)

## Side Effects

- none statically observed
