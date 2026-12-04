---
type: endpoint
generated: true
layer: backend
qualified_name: backend.app.main.pause_backfill
source: backend/app/main.py
line: 1003
status: active
tags: [backend, function, endpoint, endpoint]
---

# POST /api/accounts/{account_id}/backfill/pause

> Auto-generated from source code. Do not manually edit this file; update source code or generator instead.

## Purpose

Pause the durable backfill. Progress and cursor are preserved.

## Handler

[[backend.app.main.pause_backfill|pause_backfill]]

## Location

`backend/app/main.py:1003`

## Parameters

- `account_id` (`str`)
