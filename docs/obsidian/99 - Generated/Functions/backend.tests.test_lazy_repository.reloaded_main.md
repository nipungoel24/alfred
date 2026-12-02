---
type: function
generated: true
language: python
layer: test
module: backend.tests.test_lazy_repository
qualified_name: backend.tests.test_lazy_repository.reloaded_main
source: backend/tests/test_lazy_repository.py
line: 105
status: active
tags: [test, function]
---

# reloaded_main

> Auto-generated from source code. Do not manually edit this file; update source code or generator instead.

## Purpose

Reload backend.app.main against a database that does not exist.

## Location

`backend/tests/test_lazy_repository.py:105`

## Signature

```python
(tmp_path, monkeypatch)
```

## Parameters

- `tmp_path`
- `monkeypatch`

## Calls

- `reload` (`importlib.reload`, calls-inferred)

## Side Effects

- none statically observed
