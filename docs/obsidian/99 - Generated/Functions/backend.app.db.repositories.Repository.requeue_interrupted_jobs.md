---
type: function
generated: true
language: python
layer: database
module: backend.app.db.repositories.Repository
qualified_name: backend.app.db.repositories.Repository.requeue_interrupted_jobs
source: backend/app/db/repositories.py
line: 121
status: active
tags: [database, function]
---

# requeue_interrupted_jobs

> Auto-generated from source code. Do not manually edit this file; update source code or generator instead.

## Purpose

Reset jobs left in running state from a prior process exit.

## Location

`backend/app/db/repositories.py:121`

## Signature

```python
(self) -> None
```

## Parameters

- `self`

## Returns

`None`

## Writes

- [[table_jobs]]

## Side Effects

- SQLite
