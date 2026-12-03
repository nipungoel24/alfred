---
type: class
generated: true
language: python
layer: gmail
module: backend.app.mail.providers.gmail
qualified_name: backend.app.mail.providers.gmail.GmailProvider
source: backend/app/mail/providers/gmail.py
line: 15
status: active
tags: [gmail, class]
---

# GmailProvider

> Auto-generated from source code. Do not manually edit this file; update source code or generator instead.

## Purpose

Purpose inferred from usage: `GmailProvider` in `backend/app/mail/providers/gmail.py`.

## Location

`backend/app/mail/providers/gmail.py:15`

## Bases

- `MailProvider`

## Called By

- [[backend.tests.test_allmail.test_backfill_first_page_and_resume|test_backfill_first_page_and_resume]]
- [[backend.tests.test_allmail.test_backfill_never_requests_spam_trash|test_backfill_never_requests_spam_trash]]
- [[backend.tests.test_allmail.test_backfill_skips_cached_rows_and_updates_labels|test_backfill_skips_cached_rows_and_updates_labels]]
- [[backend.tests.test_gmail_mock.mock_gmail|mock_gmail]]
- [[backend.tests.test_multi_account.test_same_provider_message_id_collision|test_same_provider_message_id_collision]]
- [[backend.tests.test_security_gate5.test_gmail_get_auth_url_percent_encodes_all_parameters|test_gmail_get_auth_url_percent_encodes_all_parameters]]
- [[backend.tests.test_thread_isolation.provider|provider]]

## Side Effects

- none statically observed
