---
type: function
generated: true
language: python
layer: backend
module: backend.app.main
qualified_name: backend.app.main._startup_background
source: backend/app/main.py
line: 491
status: active
tags: [backend, function]
---

# _startup_background

> Auto-generated from source code. Do not manually edit this file; update source code or generator instead.

## Purpose

Slow startup work that must NOT block /health readiness.

## Location

`backend/app/main.py:491`

## Signature

```python
()
```

## Calls

- [[backend.app.mail.backfill.normalize_cursor|normalize_cursor]] (calls)
- [[backend.app.mail.eligibility.MailEligibilityPolicy.analysis_queue_priority|analysis_queue_priority]] (calls)
- [[backend.app.mail.eligibility.MailEligibilityPolicy.is_unread|is_unread]] (calls)
- [[backend.app.mail.eligibility.MailEligibilityPolicy.should_schedule_analysis|should_schedule_analysis]] (calls)
- [[backend.app.mail.fingerprint.content_fingerprint|content_fingerprint]] (calls)
- [[backend.app.services.task_derivation.rebuild_tasks_from_analyses|rebuild_tasks_from_analyses]] (calls)

## Side Effects

- async I/O
