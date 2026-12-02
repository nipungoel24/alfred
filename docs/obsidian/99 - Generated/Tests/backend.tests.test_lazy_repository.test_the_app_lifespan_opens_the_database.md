---
type: function
generated: true
language: python
layer: test
module: backend.tests.test_lazy_repository
qualified_name: backend.tests.test_lazy_repository.test_the_app_lifespan_opens_the_database
source: backend/tests/test_lazy_repository.py
line: 136
status: active
tags: [test, function, test]
---

# test_the_app_lifespan_opens_the_database

> Auto-generated from source code. Do not manually edit this file; update source code or generator instead.

## Purpose

Deferring the connection must not defer the failure.

## Location

`backend/tests/test_lazy_repository.py:136`

## Signature

```python
(reloaded_main)
```

## Parameters

- `reloaded_main`

## Calls

- `TestClient` (`fastapi.testclient.TestClient`, calls-inferred)

## Side Effects

- network (HTTP)
