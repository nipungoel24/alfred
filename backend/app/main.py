"""Alfred local FastAPI application.

Routes are organized here for simplicity. The architecture separates:
- Routes (this file): HTTP request/response handling
- Services: Business logic (AI analysis, task derivation)
- Infrastructure: External system clients (Ollama, Gmail)
- Repository: Data access layer
"""
import csv, io, uuid, secrets, hashlib, base64, json, asyncio, logging, time, sys
from contextlib import asynccontextmanager
from datetime import datetime, timezone, timedelta
import httpx
from fastapi import FastAPI, UploadFile, File, HTTPException, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, HTMLResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException
from .config import get_settings
from .db.repositories import LazyRepository
from .db.secure_store import (
    SecureStoreUnavailable,
    encrypt_token,
    decrypt_token,
    status as secure_store_status,
)
from .mail.normalizer import normalized_email
from .mail.fingerprint import content_fingerprint
from .mail.identity import (
    provider_message_id as provider_id_from_local,
    strip_scope as strip_scope_from_local,
)
from .mail.briefing_fingerprint import briefing_fingerprint, BRIEFING_SCHEMA_VERSION
from .mail.providers.gmail import GmailProvider
from .mail.eligibility import MailEligibilityPolicy, GmailCategory, BackfillState
from .mail.backfill import (
    normalize_cursor, dump_cursor, set_state, record_failure, status_payload,
)
from .ai.ollama_client import OllamaClient, OllamaUnavailable, OllamaTimeout, OllamaInvalidResponse, OllamaModelMissing
from .ai.service import AIService
from .ai.supervisor import AISupervisor
from .ai.resources import check_for_model_download, human_bytes
from .services.task_derivation import derive_tasks, rebuild_tasks_from_analyses, DERIVATION_VERSION
from .schemas import Email, EmailAnalysis, EmailAccount, SearchFilters, TaskPriorityPatch, ModelSelectRequest, ModelPullRequest

settings = get_settings()
logger = logging.getLogger("alfred.oauth")

# ── Shared state ──
# Connects on first use, not at import: see LazyRepository and ADR-012
# finding 7. `lifespan` calls connect_now(), so a database that cannot
# be opened is still a startup failure.
repo = LazyRepository(settings.database_path)
ollama_client = OllamaClient(settings.ollama_base_url)
ai = AIService(ollama_client, settings.ollama_model)
ai_supervisor = AISupervisor(ollama_client, settings.ollama_model)
gmail_provider = GmailProvider(settings.gmail_client_id, settings.gmail_client_secret)

# Pending OAuth handshakes: state -> {verifier, redirect_uri, created_at}.
# Bounded on both axes. Without a TTL and a cap this dict grew by one entry
# for every connect attempt ever made and was never reclaimed, because a
# callback only arrives on success — an abandoned or denied flow leaked
# permanently. The cap bounds a hostile client that spams connect, and the
# TTL bounds ordinary abandonment. 10 minutes tracks Google's own short-lived
# authorisation code; a state older than that could not be redeemed anyway.
OAUTH_STATES = {}
OAUTH_STATE_TTL_SECONDS = 600
OAUTH_STATE_MAX = 32


def _purge_expired_oauth_states(now: float | None = None) -> None:
    """Drop states whose redemption window has closed."""
    now = time.time() if now is None else now
    expired = [
        key for key, value in OAUTH_STATES.items()
        # A missing timestamp is treated as just-registered, not as
        # ancient: defaulting to 0 would discard live handshakes.
        if now - value.get("created_at", now) > OAUTH_STATE_TTL_SECONDS
    ]
    for key in expired:
        OAUTH_STATES.pop(key, None)
    if expired:
        logger.warning("oauth_states_purged_expired count=%d", len(expired))


def _register_oauth_state(state: str, verifier: str, redirect_uri: str) -> None:
    """Record a pending handshake under the size bound."""
    now = time.time()
    _purge_expired_oauth_states(now)
    while len(OAUTH_STATES) >= OAUTH_STATE_MAX:
        # Evict the oldest entry, not an arbitrary one: concurrent flows
        # from one user are all recent, so this drops abandoned ones and
        # never a live handshake.
        oldest = min(OAUTH_STATES, key=lambda k: OAUTH_STATES[k].get("created_at", 0))
        OAUTH_STATES.pop(oldest, None)
        logger.warning("oauth_state_evicted_oldest")
    OAUTH_STATES[state] = {
        "verifier": verifier,
        "redirect_uri": redirect_uri,
        "created_at": now,
    }

# ── Analysis progress events (SSE) ──
progress_subscribers: list[asyncio.Queue] = []

def _broadcast_progress(event: dict):
    """Send a progress event to all SSE subscribers."""
    for q in progress_subscribers:
        try:
            q.put_nowait(event)
        except asyncio.QueueFull:
            pass


# ── Background analysis worker ──
_worker_task: asyncio.Task | None = None
_worker_running = False

# ── Progressive All Mail backfill (backend-owned) ──
BACKFILL_JOB_TYPE = 'backfill_gmail'
BACKFILL_PRIORITY = 5          # always below analysis (100..10)
BACKFILL_PAGE_SIZE = 40        # bounded Gmail page
BACKFILL_PAGE_INTERVAL_S = 2.5 # yield between pages (rate limit)
_backfill_task: asyncio.Task | None = None
_backfill_running = False


def _backfill_job_id(account_id: str) -> str:
    return f"backfill_{account_id}"


async def _backfill_worker():
    """Durable worker for the progressive All Mail backfill.

    Owns the sync loop: one bounded Gmail page per run, persist cursor +
    counters, then re-queue the SAME durable job row with a not_before
    rate-limit. Transient Gmail errors back off exponentially; after the
    attempt budget the backfill state becomes 'failed'. Priority is kept
    below every analysis job so active-inbox intelligence is never starved.
    """
    global _backfill_running
    _backfill_running = True

    while _backfill_running:
        # Promote retryable jobs whose backoff has elapsed
        repo.promote_due_jobs()

        job = repo.next_job(BACKFILL_JOB_TYPE)
        if not job:
            await asyncio.sleep(2.0)
            continue

        job_id = job['id']
        account_id = job['target_id']

        account = repo.account(account_id)
        creds = repo.credentials(account_id) if account else None
        if not account or not creds:
            repo.update_job_status(job_id, 'failed', error_message='Account or credentials missing')
            await asyncio.sleep(5.0)
            continue

        cursor_data = normalize_cursor(account.sync_cursor)
        state = cursor_data.get('backfill_state')
        if state == BackfillState.PAUSED.value:
            repo.update_job_status(job_id, 'paused')
            await asyncio.sleep(5.0)
            continue
        if state == BackfillState.COMPLETE.value:
            repo.update_job_status(job_id, 'succeeded')
            continue

        repo.update_job_status(job_id, 'running')

        cred_payload = {
            "access_token": decrypt_token(creds['encrypted_access_token']),
            "refresh_token": decrypt_token(creds['encrypted_refresh_token']),
            "expires_at": creds['expires_at']
        }

        try:
            res = await gmail_provider.backfill_messages(
                account, cred_payload, repo, page_size=BACKFILL_PAGE_SIZE
            )
            if res.get('has_more'):
                next_run = (datetime.now(timezone.utc)
                            + timedelta(seconds=BACKFILL_PAGE_INTERVAL_S)).isoformat()
                repo.requeue_job(job_id, not_before=next_run)
            else:
                repo.update_job_status(job_id, 'succeeded')
            _broadcast_progress({"type": "backfill_progress",
                                 "account_id": account_id, "status": res})
        except httpx.HTTPStatusError as ex:
            code = ex.response.status_code
            attempts = int(job['attempts'] or 0) + 1
            _mark_backfill_failure(account, code, str(ex)[:200])
            if code in (401, 403) or attempts >= int(job['max_attempts'] or 3):
                _set_backfill_state(account, BackfillState.FAILED)
                repo.update_job_status(job_id, 'failed', error_code=f'HTTP_{code}',
                                       error_message=str(ex)[:200])
            else:
                backoff = min(30 * (2 ** (attempts - 1)), 600)
                next_run = (datetime.now(timezone.utc)
                            + timedelta(seconds=backoff)).isoformat()
                repo.retry_job_with_backoff(job_id, f'HTTP_{code}', str(ex)[:200], next_run)
            _broadcast_progress({"type": "backfill_progress",
                                 "account_id": account_id,
                                 "status": {"state": cursor_data.get('backfill_state')}})
        except Exception as ex:
            attempts = int(job['attempts'] or 0) + 1
            _mark_backfill_failure(account, 'UNKNOWN', str(ex)[:200])
            if attempts >= int(job['max_attempts'] or 3):
                _set_backfill_state(account, BackfillState.FAILED)
                repo.update_job_status(job_id, 'failed', error_code='UNKNOWN',
                                       error_message=str(ex)[:200])
            else:
                backoff = min(30 * (2 ** (attempts - 1)), 600)
                next_run = (datetime.now(timezone.utc)
                            + timedelta(seconds=backoff)).isoformat()
                repo.retry_job_with_backoff(job_id, 'UNKNOWN', str(ex)[:200], next_run)


def _set_backfill_state(account: EmailAccount, state: BackfillState):
    cursor_data = normalize_cursor(account.sync_cursor)
    set_state(cursor_data, state)
    account.sync_cursor = dump_cursor(cursor_data)
    repo.save_account(account)


def _mark_backfill_failure(account: EmailAccount, code: str, message: str):
    cursor_data = normalize_cursor(account.sync_cursor)
    record_failure(cursor_data, code, message)
    account.sync_cursor = dump_cursor(cursor_data)
    repo.save_account(account)


def _ensure_backfill_job(account_id: str):
    """Start/resume the durable backfill job for an account (idempotent).

    Creates the job row if absent AND re-arms it if a previous run left it
    succeeded/cancelled/failed/paused while the account's backfill state
    says work remains. Rows in retry backoff keep their backoff.
    """
    job_id = _backfill_job_id(account_id)
    repo.enqueue_job(job_id, BACKFILL_JOB_TYPE, account_id, priority=BACKFILL_PRIORITY)
    repo.rearm_terminal_job(job_id)


async def _analysis_worker():
    """Background worker that processes analysis jobs from SQLite.

    Pause discipline: when the AI backend is unhealthy the queue does
    NOT churn. Jobs are retained (re-queued with a bounded not_before
    backoff) and consumption resumes automatically once the supervisor
    restores READY via health polling + synthetic smoke test.
    """
    global _worker_running
    _worker_running = True

    while _worker_running:
        # Queue pause: keep queued work, poll health on bounded backoff.
        if ai_supervisor.queue_paused():
            payload = await ai_supervisor.wait_and_recheck()
            _broadcast_progress({
                "type": "ai_state",
                "state": payload["state"],
                "pending": repo.pending_job_count('analyze_email'),
            })
            continue

        job = repo.next_job('analyze_email')
        if not job:
            await asyncio.sleep(1.0)
            continue

        job_id = job['id']
        email_id = job['target_id']

        # Mark as running
        repo.update_job_status(job_id, 'running')

        e = repo.email(email_id)
        if not e:
            repo.update_job_status(job_id, 'failed', error_message='Email not found')
            continue

        # Eligibility guard: a message that became spam/trash/archived after
        # enqueueing must not be analyzed by the background queue. Reads the
        # persisted projection (source of truth at runtime).
        persisted = repo.email_eligibility(email_id)
        if not persisted or persisted['pipeline_eligibility'] == 'excluded':
            repo.update_job_status(job_id, 'cancelled', error_message='Email no longer pipeline-eligible')
            _broadcast_progress({
                "type": "analysis_cancelled", "email_id": e.id,
                "pending": repo.pending_job_count('analyze_email')
            })
            continue

        fp = content_fingerprint(e)
        cached = repo.cached_analysis(e.id, fp, settings.ollama_model)
        if cached:
            # Already analyzed, derive tasks and skip
            _derive_and_save_tasks(e, cached)
            repo.update_job_status(job_id, 'succeeded')
            _broadcast_progress({
                "type": "analysis_complete", "email_id": e.id, "cached": True,
                "pending": repo.pending_job_count('analyze_email')
            })
            continue

        try:
            analysis, metrics = await ai.analyze_email(e)
            repo.save_analysis(e.id, fp, settings.ollama_model, analysis)

            # Record inference metrics
            repo.record_inference_metric(
                job_id=job_id, model=settings.ollama_model,
                total_ms=metrics.total_ms, load_ms=metrics.load_ms,
                prompt_eval_ms=metrics.prompt_eval_ms, eval_ms=metrics.eval_ms,
                prompt_tokens=metrics.prompt_tokens, output_tokens=metrics.output_tokens,
                cache_hit=False, success=True
            )

            # Derive tasks from analysis
            _derive_and_save_tasks(e, analysis)

            repo.update_job_status(job_id, 'succeeded')
            ai_supervisor.reset_backoff()

            _broadcast_progress({
                "type": "analysis_complete", "email_id": e.id, "cached": False,
                "pending": repo.pending_job_count('analyze_email'),
                "total_ms": round(metrics.total_ms, 1),
            })

        except (OllamaUnavailable, OllamaTimeout, OllamaModelMissing) as ex:
            # AI outage: classify, keep the job queued with a bounded
            # backoff, and let the supervisor pause consumption until
            # health is restored. No job is marked failed for this.
            await ai_supervisor.on_analysis_failure(ex)
            delay = ai_supervisor.next_backoff_seconds()
            next_run = (datetime.now(timezone.utc) + timedelta(seconds=delay)).isoformat()
            repo.requeue_job(job_id, not_before=next_run)
            _broadcast_progress({
                "type": "ai_state",
                "state": ai_supervisor.state,
                "email_id": e.id,
                "pending": repo.pending_job_count('analyze_email'),
            })

        except (OllamaInvalidResponse,) as ex:
            repo.update_job_status(job_id, 'failed', error_code=type(ex).__name__, error_message=str(ex))
            _broadcast_progress({
                "type": "analysis_error", "email_id": e.id,
                "error": type(ex).__name__,
                "pending": repo.pending_job_count('analyze_email'),
            })

        except Exception as ex:
            repo.update_job_status(job_id, 'failed', error_code='UNKNOWN', error_message=str(ex))
            _broadcast_progress({
                "type": "analysis_error", "email_id": e.id,
                "error": "UNKNOWN",
                "pending": repo.pending_job_count('analyze_email'),
            })


def _derive_and_save_tasks(email: Email, analysis: EmailAnalysis):
    """Derive tasks from analysis and persist them, deduplicating.

    Excluded source mail (spam/trash/archived) never produces new tasks —
    the guard also covers mid-analysis label transitions.
    Deduplication checks every candidate fingerprint (current scoped-thread
    form plus the legacy raw-thread form) so post-migration re-derivation
    cannot duplicate a pre-migration task.
    """
    from .services.task_derivation import candidate_fingerprints, _normalize_action
    persisted = repo.email_eligibility(email.id)
    if not persisted or persisted['pipeline_eligibility'] == 'excluded':
        return
    tasks = derive_tasks(email, analysis)
    new_tasks = []
    for t in tasks:
        fps = [getattr(t, 'fingerprint', None)]
        try:
            fps.extend(candidate_fingerprints(
                email.thread_id, email.account_id,
                _normalize_action(t.title or '')))
        except Exception as exc:
            logger.warning('task_fingerprint_generation_failed email_id=%s error=%s', email.id, exc)
        if any(fp and repo.task_exists_by_fingerprint(fp) for fp in fps):
            continue
        new_tasks.append(t)
    if new_tasks:
        repo.save_tasks_batch(new_tasks)


def generate_pkce_pair():
    verifier = secrets.token_urlsafe(64)
    sha256_hash = hashlib.sha256(verifier.encode('ascii')).digest()
    challenge = base64.urlsafe_b64encode(sha256_hash).decode('ascii').replace('=', '')
    return verifier, challenge


# ── Lifespan ──
async def _label_backfill():
    """Refresh Gmail labels for cached rows missing mailbox state.

    Uses format=METADATA only — no body transfers. Runs once per startup,
    opportunistically, without blocking the API.

    Groups messages by account_id to use the correct token for each account.
    """
    try:
        gmail_accounts = [a for a in repo.accounts()
                          if a.provider == 'gmail' and a.connection_status == 'connected']
        if not gmail_accounts:
            return

        total_refreshed = 0
        for account in gmail_accounts:
            # Get pending messages for this specific account
            pending = repo.emails_missing_labels(account_id=account.id)
            if not pending:
                continue
            
            creds = repo.credentials(account.id)
            if not creds:
                continue
            
            access_token = decrypt_token(creds['encrypted_access_token'])
            refreshed = 0
            for local_id in pending:
                # Gmail API needs the provider-side message id; the repo
                # works with the account-scoped local id. Never mixed.
                # Resolution order: exact known-account prefix (authoritative,
                # format-independent) -> persisted provider column -> legacy
                # regex parse. Unresolvable ids are skipped, never guessed.
                raw_id = None
                try:
                    raw_id = strip_scope_from_local(local_id, account.id)
                except ValueError:
                    raw_id = repo.provider_message_id_for(local_id) or \
                        provider_id_from_local(local_id)
                if not raw_id:
                    continue
                labels = await gmail_provider.refresh_message_labels(access_token, raw_id)
                if labels is not None and repo.update_email_labels(local_id, labels):
                    refreshed += 1
            total_refreshed += refreshed
        
        if total_refreshed:
            logger.info('gmail_labels_backfilled count=%d', total_refreshed)
    except Exception as exc:
        logger.warning('gmail_label_backfill_failed error=%s', exc)


async def _backfill_estimate_once():
    """One-shot resultSizeEstimate for accounts whose backfill is already
    complete but never recorded an estimate (legacy cursors). Cheap:
    a single maxResults=1 messages.list call per account, once ever."""
    try:
        for account in repo.accounts():
            if account.provider != 'gmail' or account.connection_status != 'connected':
                continue
            cursor_data = normalize_cursor(account.sync_cursor)
            if cursor_data.get('backfill_state') != BackfillState.COMPLETE.value:
                continue
            if cursor_data.get('backfill_estimate') is not None:
                continue
            creds = repo.credentials(account.id)
            if not creds:
                continue
            cred_payload = {
                "access_token": decrypt_token(creds['encrypted_access_token']),
                "refresh_token": decrypt_token(creds['encrypted_refresh_token']),
                "expires_at": creds['expires_at']
            }
            access_token = await gmail_provider._ensure_access_token(
                account, cred_payload, repo
            )
            estimate = await gmail_provider.fetch_backfill_estimate(access_token)
            if estimate is not None:
                cursor_data['backfill_estimate'] = int(estimate)
                account.sync_cursor = dump_cursor(cursor_data)
                repo.save_account(account)
    except Exception as exc:
        logger.warning('backfill_estimate_refresh_failed error=%s', exc)


async def _startup_background():
    """Slow startup work that must NOT block /health readiness.

    Moved out of the lifespan pre-yield path: model preload can take many
    seconds (Ollama loads qwen3:4b into memory) and uvicorn serves no
    requests while the lifespan is pending. The desktop shell polls
    /health with a bounded timeout, so health MUST respond immediately
    after the socket binds.

    AI readiness is owned by the supervisor: health check → (optional
    single-instance auto-start) → model presence → synthetic smoke test
    → READY. The analysis worker pauses until READY and resumes by
    itself when Ollama comes back — no restart required.
    """
    # Warm the model into memory (non-fatal when Ollama is offline —
    # the supervisor's health check below is the source of truth).
    try:
        await ai.preload()
    except Exception as exc:
        logger.debug('ai_preload_skipped error=%s', exc)

    payload = await ai_supervisor.refresh()
    _broadcast_progress({
        "type": "ai_state", "state": payload["state"],
        "pending": repo.pending_job_count('analyze_email'),
    })

    # Rebuild tasks from cached analyses if needed (migration v1→v2)
    try:
        rebuilt = rebuild_tasks_from_analyses(repo, settings.ollama_model)
        if rebuilt > 0:
            logger.info('tasks_rebuilt count=%d version=%s', rebuilt, DERIVATION_VERSION)
        # Reset any stuck 'running' jobs to 'queued' on startup
        repo.requeue_interrupted_jobs()
        # Ensure any unanalyzed active inbox emails (e.g. newly imported or
        # left unqueued after an earlier crash) are scheduled for local AI.
        if payload.get("state") == "ready":
            candidates = repo.eligible_emails_without_analysis(settings.ollama_model)
            enqueued_startup = 0
            for e in candidates:
                if not MailEligibilityPolicy.should_schedule_analysis(e.label_ids):
                    continue
                fp = content_fingerprint(e)
                if repo.cached_analysis(e.id, fp, settings.ollama_model):
                    continue
                prio = MailEligibilityPolicy.analysis_queue_priority(
                    e.label_ids, unread=MailEligibilityPolicy.is_unread(e.label_ids)
                )
                repo.enqueue_job(f"analyze_{e.id}", 'analyze_email', e.id, priority=prio)
                enqueued_startup += 1
            if enqueued_startup > 0:
                logger.info('startup_analysis_enqueued count=%d', enqueued_startup)
    except Exception as exc:
        logger.warning('startup_job_recovery_failed error=%s', exc)

    # Resume durable backfill jobs for accounts left not_started/running.
    try:
        for account in repo.accounts():
            if account.provider != 'gmail' or account.connection_status != 'connected':
                continue
            cursor_data = normalize_cursor(account.sync_cursor)
            state = cursor_data.get('backfill_state')
            if state in (BackfillState.NOT_STARTED.value, BackfillState.RUNNING.value):
                _ensure_backfill_job(account.id)
    except Exception as exc:
        logger.warning('startup_backfill_resume_failed error=%s', exc)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _worker_task, _worker_running, _backfill_task, _backfill_running

    # ── FAST path only: workers + one-shots. ──
    # Slow work (model preload, task rebuild, queue healing, backfill
    # resume) runs in _startup_background AFTER the server starts serving,
    # so the desktop shell's authenticated /health probe answers within
    # seconds of socket bind — never hanging on a cold Ollama load.
    # Open the database here, not at import. An unopenable database must
    # fail at startup, the way it did when the binding was eager — see
    # LazyRepository and ADR-012 finding 7.
    repo.connect_now()

    _worker_task = asyncio.create_task(_analysis_worker())
    _backfill_task = asyncio.create_task(_backfill_worker())
    label_task = asyncio.create_task(_label_backfill())
    estimate_task = asyncio.create_task(_backfill_estimate_once())
    startup_task = asyncio.create_task(_startup_background())

    yield

    # Shutdown
    _worker_running = False
    _backfill_running = False
    for task in (_worker_task, _backfill_task, label_task, estimate_task, startup_task):
        if task:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
    repo.close()


_IS_PACKAGED = bool(getattr(sys, 'frozen', False))
_DOCS_PATHS = {'/docs', '/redoc', '/openapi.json', '/docs/oauth2-redirect'}

app = FastAPI(
    title='Alfred local API',
    lifespan=lifespan,
    docs_url=None if _IS_PACKAGED else '/docs',
    redoc_url=None if _IS_PACKAGED else '/redoc',
    openapi_url=None if _IS_PACKAGED else '/openapi.json',
)
app.add_middleware(
    CORSMiddleware,
    # Dev (vite) origins plus the packaged Tauri origins:
    # - tauri://localhost (Linux/macOS asset protocol)
    # - http(s)://tauri.localhost (Windows WebView2 asset protocol)
    allow_origins=[
        'http://localhost:5173',
        'http://127.0.0.1:5173',
        'tauri://localhost',
        'http://tauri.localhost',
        'https://tauri.localhost',
    ],
    allow_methods=['*'],
    allow_headers=['*']
)


# ── Desktop session authentication ──────────────────────────────────
# When ALFRED_RUNTIME_TOKEN is set (Tauri production mode), every request
# must present it via X-Alfred-Token header or ?token= query (the query
# form exists only because EventSource cannot send custom headers).
# Exemptions:
# - CORS preflights (OPTIONS): browsers never attach the session token to
#   preflight requests; CORSMiddleware answers them instead.
# - /api/accounts/gmail/callback: the system browser's OAuth redirect
#   carries no token BY DESIGN — its security is the one-time PKCE state.
#   (Non-exempted: everything else under /api/*, plus /health.)
UNAUTHENTICATED_PATHS = {"/api/accounts/gmail/callback"}


@app.middleware('http')
async def runtime_token_middleware(request: Request, call_next):
    path = request.url.path
    # OpenAPI / Swagger UI are never exposed in packaged desktop builds
    # (frozen PyInstaller executable or desktop session with runtime token).
    if path in _DOCS_PATHS and (getattr(sys, 'frozen', False) or bool(settings.runtime_token)):
        return JSONResponse(
            status_code=404,
            content={'error': {'code': 'NOT_FOUND', 'message': 'Not found', 'details': {}}},
        )
    token = settings.runtime_token
    if token:
        if request.method == 'OPTIONS':
            return await call_next(request)
        if path in UNAUTHENTICATED_PATHS:
            return await call_next(request)
        if not path.startswith('/api/') and path != '/health':
            return await call_next(request)
        provided = request.headers.get('x-alfred-token') or request.query_params.get('token')
        # Constant-time comparison. A plain `!=` short-circuits on the first
        # differing byte, which leaks the length of the matching prefix to any
        # local process willing to measure.
        if not provided or not secrets.compare_digest(provided, token):
            return JSONResponse(status_code=401, content={
                'error': {'code': 'UNAUTHORIZED', 'message': 'Missing or invalid session token.', 'details': {}}
            })
    return await call_next(request)


@app.post('/api/shutdown')
async def shutdown_backend(request: Request):
    """Graceful in-process shutdown requested by the desktop shell.

    Stops both workers, closes SQLite, then exits the process. Intended
    only for the Tauri-owned sidecar (dev servers can keep Ctrl+C).
    """
    global _worker_running, _backfill_running
    _worker_running = False
    _backfill_running = False
    repo.close()
    import os as _os
    # Give uvicorn a beat to flush the response, then exit cleanly.
    asyncio.get_running_loop().call_later(0.3, lambda: _os._exit(0))
    return {"status": "shutting_down"}


# ── Error handlers (uniform error envelope: F23) ──
_HTTP_ERROR_CODES = {
    400: 'BAD_REQUEST',
    401: 'UNAUTHORIZED',
    403: 'FORBIDDEN',
    404: 'NOT_FOUND',
    405: 'METHOD_NOT_ALLOWED',
    409: 'CONFLICT',
    422: 'VALIDATION_ERROR',
    500: 'INTERNAL_ERROR',
    502: 'BAD_GATEWAY',
    503: 'SERVICE_UNAVAILABLE',
    504: 'GATEWAY_TIMEOUT',
}


def _error_response(status_code: int, code: str, message: str, details: dict | None = None) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={'error': {'code': code, 'message': message, 'details': details or {}}},
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(_, exc: StarletteHTTPException):
    default_code = _HTTP_ERROR_CODES.get(exc.status_code, f'HTTP_{exc.status_code}')
    if isinstance(exc.detail, dict):
        code = str(exc.detail.get('code') or default_code)
        message = str(exc.detail.get('message') or exc.detail.get('detail') or 'Request failed')
        details = exc.detail.get('details') if isinstance(exc.detail.get('details'), dict) else {}
    else:
        code = default_code
        message = str(exc.detail) if exc.detail else 'Request failed'
        details = {}
    return _error_response(exc.status_code, code, message, details)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_, exc: RequestValidationError):
    return _error_response(
        422,
        'VALIDATION_ERROR',
        'Request validation failed',
        {'errors': jsonable_encoder(exc.errors())},
    )


@app.exception_handler(SecureStoreUnavailable)
async def secure_store_unavailable_handler(_, exc: SecureStoreUnavailable):
    logger.error('secure_store_unavailable: %s', exc)
    return _error_response(503, 'CREDENTIAL_STORE_UNAVAILABLE', str(exc))


@app.exception_handler(OllamaUnavailable)
async def ollama_unavailable_handler(_, e):
    return _error_response(503, 'OLLAMA_UNAVAILABLE', str(e), {'model': settings.ollama_model})


@app.exception_handler(OllamaTimeout)
async def ollama_timeout_handler(_, e):
    return _error_response(504, 'OLLAMA_TIMEOUT', str(e), {'model': settings.ollama_model})


@app.exception_handler(OllamaInvalidResponse)
async def ollama_invalid_handler(_, e):
    return _error_response(502, 'OLLAMA_INVALID_RESPONSE', str(e), {'model': settings.ollama_model})


@app.exception_handler(OllamaModelMissing)
async def ollama_model_missing_handler(_, e):
    return _error_response(503, 'OLLAMA_MODEL_MISSING', str(e), {'model': settings.ollama_model})


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception('unhandled_api_error path=%s', request.url.path)
    return _error_response(500, 'INTERNAL_ERROR', 'An internal server error occurred.')


# ── Health & Config ──
@app.get('/health')
async def health():
    # Readiness for the desktop shell means the local API is alive,
    # authenticated, and backed by SQLite. Ollama can be cold or offline
    # without making the installed app unusable.
    db_ok = False
    try:
        db_ok = repo.ping()
    except Exception as exc:
        logger.warning('health_db_ping_failed error=%s', exc)
    return {
        'status': 'ok' if db_ok else 'degraded',
        'database': 'ready' if db_ok else 'unavailable',
        # The shell treats an unavailable credential store as FATAL_ERROR:
        # Alfred will not hold a Google refresh token it cannot protect.
        'credential_store': secure_store_status(),
        'ai': ai_supervisor.state,
        'build': settings.backend_build,
    }

@app.get('/api/config')
def config():
    return {
        'ollama_base_url': settings.ollama_base_url,
        'ollama_model': settings.ollama_model,
        'database_path': str(settings.database_path)
    }


# ── Accounts ──
@app.get('/api/accounts')
def get_accounts():
    accounts = repo.accounts()
    result = []
    for acc in accounts:
        entry = acc.model_dump(mode='json')
        # Typed backfill status for the observer UI (state, counters,
        # estimate — never tokens or secrets).
        cursor_data = normalize_cursor(acc.sync_cursor)
        status = status_payload(cursor_data)
        entry["backfill"] = status
        entry["backfill_complete"] = status["complete"]
        result.append(entry)
    return result

@app.post('/api/accounts/gmail/connect')
async def connect_gmail(redirect_uri: str = Query(...)):
    if settings.gmail_client_id == "PLACEHOLDER_CLIENT_ID" or not settings.gmail_client_id:
        raise HTTPException(
            status_code=400,
            detail="Gmail OAuth credentials are not configured in your .env file."
        )
    state = uuid.uuid4().hex
    verifier, challenge = generate_pkce_pair()
    _register_oauth_state(state, verifier, redirect_uri)
    auth_url = await gmail_provider.get_auth_url(redirect_uri, state, challenge)
    return {"url": auth_url}

def _oauth_callback_page(success: bool) -> HTMLResponse:
    title = "Gmail connected" if success else "Couldn't connect Gmail"
    message = (
        "You can close this window and return to Alfred."
        if success else "Alfred couldn't complete Google authorization. Return to Alfred and try again."
    )
    accent = "#5bd6a0" if success else "#f28b82"
    status = 200 if success else 400
    return HTMLResponse(content=f'''<!doctype html><html><head><meta charset="utf-8"><title>Alfred</title>
    <style>body{{margin:0;min-height:100vh;display:grid;place-items:center;background:#080a12;color:#eaecf5;font:15px "Segoe UI",system-ui,sans-serif}}main{{width:min(440px,calc(100% - 48px));padding:40px;border:1px solid rgba(255,255,255,.1);border-radius:16px;background:rgba(20,24,38,.92);box-shadow:0 18px 48px rgba(0,0,0,.42)}}.brand{{font-weight:800;letter-spacing:.14em;font-size:14px}}.dot{{width:9px;height:9px;border-radius:50%;background:{accent};display:inline-block;margin-right:8px}}h1{{margin:22px 0 10px;font-size:28px}}p{{margin:0;color:#b0b5cc;line-height:1.55}}a{{display:inline-block;margin-top:28px;padding:9px 14px;border-radius:7px;background:#7c6cf2;color:white;text-decoration:none;font-weight:600}}</style></head>
    <body><main><div class="brand">ALFRED</div><h1><span class="dot"></span>{title}</h1><p>{message}</p><a href="http://localhost:5173">Return to Alfred</a></main>
    <script>if ({str(success).lower()} && window.opener) window.opener.postMessage('auth_success', '*');</script></body></html>''', status_code=status)


@app.get('/api/accounts/gmail/callback')
async def gmail_callback(code: str | None = Query(None), state: str | None = Query(None), redirect_uri: str | None = Query(None), error: str | None = Query(None)):
    if error:
        # The user declined, so this handshake is finished. Release the
        # state now instead of letting it sit until the TTL expires.
        if state:
            OAUTH_STATES.pop(state, None)
        logger.warning("oauth_authorization_denied")
        return _oauth_callback_page(False)
    if not code or not state:
        logger.warning("oauth_state_missing")
        return _oauth_callback_page(False)
    state_data = OAUTH_STATES.pop(state, None)
    if not state_data:
        logger.warning("oauth_state_invalid")
        return _oauth_callback_page(False)
    if time.time() - state_data.get("created_at", time.time()) > OAUTH_STATE_TTL_SECONDS:
        # Defence in depth: the purge runs on the next connect, so a state
        # that expired between purges would otherwise still be redeemed.
        logger.warning("oauth_state_expired")
        return _oauth_callback_page(False)
    actual_redirect = redirect_uri or state_data["redirect_uri"]
    verifier = state_data["verifier"]

    stage = "token_exchange_failed"
    try:
        tokens = await gmail_provider.exchange_code(code, actual_redirect, verifier)
        access_token = tokens["access_token"]
        refresh_token = tokens.get("refresh_token", "")
        expires_in = tokens.get("expires_in", 3600)

        stage = "profile_request_failed"
        profile = await gmail_provider.get_user_info(access_token)
        email_address = profile["email"]
        name = profile.get("name", email_address.split("@")[0])

        account_id = f"gmail_{email_address}"

        # Fail closed: if the credential cannot be protected, the connection
        # is refused rather than stored in a reversible encoding. This is a
        # separate stage so the user-facing page can say why.
        stage = "secure_storage_unavailable"
        enc_access = encrypt_token(access_token)
        enc_refresh = encrypt_token(refresh_token)
        expires_at = (datetime.now(timezone.utc) + timedelta(seconds=expires_in)).isoformat()

        account = EmailAccount(
            id=account_id, provider="gmail", email_address=email_address,
            display_name=name, connection_status="connected",
            last_sync_at=None, sync_cursor=None
        )

        repo.save_account(account)
        repo.save_credentials(account_id, enc_refresh, enc_access, expires_at)

        return _oauth_callback_page(True)
    except Exception as exc:
        logger.warning("oauth_%s: %s", stage, type(exc).__name__)
        return _oauth_callback_page(False)

@app.delete('/api/accounts/{account_id}')
def delete_account(account_id: str):
    account = repo.account(account_id)
    if not account:
        raise HTTPException(status_code=404, detail="Email account not found")
    repo.delete_account(account_id)
    return {"status": "deleted"}


# ── Sync ──
@app.post('/api/accounts/{account_id}/sync')
async def sync_account(account_id: str, load_older: bool = Query(False)):
    account = repo.account(account_id)
    if not account:
        raise HTTPException(status_code=404, detail="Email account not found")

    creds = repo.credentials(account_id)
    if not creds:
        raise HTTPException(status_code=400, detail="OAuth credentials missing for this account")

    # A credential that cannot be decrypted is a hard, explainable failure.
    # Returning an empty token here would produce a confusing 401 from Google
    # instead of telling the user their Windows profile changed.
    try:
        access_token = decrypt_token(creds["encrypted_access_token"])
        refresh_token = decrypt_token(creds["encrypted_refresh_token"])
    except SecureStoreUnavailable as exc:
        logger.error("credentials_unreadable account=%s", account_id)
        raise HTTPException(
            status_code=503,
            detail=(
                "This account's saved sign-in could not be decrypted. Alfred "
                "cannot read credentials protected by a different Windows user "
                "profile. Disconnect the account and connect it again."
            ),
        ) from exc

    cred_payload = {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "expires_at": creds["expires_at"]
    }

    try:
        if account.provider == "gmail":
            res = await gmail_provider.sync_messages(account, cred_payload, repo, load_older=load_older)

            # Enqueue analysis jobs for unanalyzed eligible emails (non-blocking)
            enqueued = 0
            candidates = repo.eligible_emails_without_analysis(settings.ollama_model, account_id=account.id)
            for e in candidates:
                # Central policy: scheduling order (not final priority) and
                # lazy low-value categories.
                if not MailEligibilityPolicy.should_schedule_analysis(e.label_ids):
                    continue
                fp = content_fingerprint(e)
                if repo.cached_analysis(e.id, fp, settings.ollama_model):
                    continue
                prio = MailEligibilityPolicy.analysis_queue_priority(
                    e.label_ids, unread=MailEligibilityPolicy.is_unread(e.label_ids)
                )
                repo.enqueue_job(f"analyze_{e.id}", 'analyze_email', e.id, priority=prio)
                enqueued += 1
            res["analysis_enqueued"] = enqueued

            # Backend-owned All Mail backfill: kick off the durable job after
            # the first sync (idempotent; the worker owns the loop).
            cursor_data = normalize_cursor(account.sync_cursor)
            if cursor_data.get('backfill_state') in (
                BackfillState.NOT_STARTED.value, BackfillState.FAILED.value,
            ):
                set_state(cursor_data, BackfillState.RUNNING)
                account.sync_cursor = dump_cursor(cursor_data)
                repo.save_account(account)
                _ensure_backfill_job(account.id)

            # Notify worker to wake up (via progress mechanism or sleep cycle)
            _broadcast_progress({"type": "jobs_enqueued", "count": enqueued, "pending": repo.pending_job_count('analyze_email')})

            return res
        else:
            raise HTTPException(status_code=400, detail="Unsupported account provider")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Sync error: {str(e)}")


@app.post('/api/accounts/{account_id}/backfill')
async def backfill_account(account_id: str):
    """Start/resume the durable All Mail backfill (backend-owned).

    Marks the typed backfill state RUNNING and arms the persistent job;
    the background worker pages through archived/sent Gmail mail (never
    spam/trash/drafts) with bounded pages and rate limiting. The frontend
    observes progress via /api/accounts — it never owns the loop.
    """
    account = repo.account(account_id)
    if not account:
        raise HTTPException(status_code=404, detail="Email account not found")

    cursor_data = normalize_cursor(account.sync_cursor)
    if cursor_data.get('backfill_state') == BackfillState.COMPLETE.value:
        return {"status": status_payload(cursor_data), "action": "already_complete"}

    set_state(cursor_data, BackfillState.RUNNING)
    account.sync_cursor = dump_cursor(cursor_data)
    repo.save_account(account)
    _ensure_backfill_job(account_id)
    return {"status": status_payload(cursor_data), "action": "resumed"}


@app.post('/api/accounts/{account_id}/backfill/pause')
async def pause_backfill(account_id: str):
    """Pause the durable backfill. Progress and cursor are preserved."""
    account = repo.account(account_id)
    if not account:
        raise HTTPException(status_code=404, detail="Email account not found")
    cursor_data = normalize_cursor(account.sync_cursor)
    set_state(cursor_data, BackfillState.PAUSED)
    account.sync_cursor = dump_cursor(cursor_data)
    repo.save_account(account)
    return {"status": status_payload(cursor_data), "action": "paused"}


@app.get('/api/accounts/{account_id}/backfill')
def backfill_status(account_id: str):
    """Observer-facing backfill status (typed state, counters, estimate)."""
    account = repo.account(account_id)
    if not account:
        raise HTTPException(status_code=404, detail="Email account not found")
    return status_payload(normalize_cursor(account.sync_cursor))


# ── Analysis Progress (SSE) ──
@app.get('/api/analysis/progress')
async def analysis_progress():
    """Server-Sent Events endpoint for real-time analysis progress."""
    q: asyncio.Queue = asyncio.Queue(maxsize=100)
    progress_subscribers.append(q)

    async def event_stream():
        try:
            # Send initial status
            yield f"data: {json.dumps({'type': 'status', 'pending': repo.pending_job_count('analyze_email'), 'ai_state': ai_supervisor.state})}\n\n"
            while True:
                try:
                    event = await asyncio.wait_for(q.get(), timeout=15.0)
                    yield f"data: {json.dumps(event)}\n\n"
                except asyncio.TimeoutError:
                    # Send keepalive
                    yield f"data: {json.dumps({'type': 'heartbeat', 'pending': repo.pending_job_count('analyze_email')})}\n\n"
        except asyncio.CancelledError:
            pass
        finally:
            progress_subscribers.remove(q)

    return StreamingResponse(event_stream(), media_type="text/event-stream")

@app.get('/api/analysis/status')
def analysis_status():
    """AI state machine + analysis queue status (observer-facing)."""
    payload = ai_supervisor.payload()
    payload.update({
        "pending": repo.pending_job_count('analyze_email'),
        "worker_running": _worker_running,
        "queue_paused": ai_supervisor.queue_paused(),
    })
    return payload

@app.post('/api/analysis/retry')
async def analysis_retry():
    """Manual recovery trigger: reset backoff and re-check AI health now.

    Idempotent and safe — never touches queued jobs or user data.
    """
    ai_supervisor.reset_backoff()
    payload = await ai_supervisor.refresh()
    _broadcast_progress({
        "type": "ai_state", "state": payload["state"],
        "pending": repo.pending_job_count('analyze_email'),
    })
    payload.update({
        "pending": repo.pending_job_count('analyze_email'),
        "worker_running": _worker_running,
        "queue_paused": ai_supervisor.queue_paused(),
    })
    return payload


# ── Local AI model ──

@app.get('/api/ai/model')
async def ai_model():
    """The configured model, the models really installed, and a preflight.

    Sizes come from Ollama's `/api/tags` and disk usage from the volume
    that holds them. A model that has never been pulled has no knowable
    size here - Ollama does not publish registry sizes through its local
    API - so that is reported as None rather than an estimate. The pull
    itself re-checks space against the first total the registry announces.
    """
    supervisor = ai_supervisor.payload()
    installed: list[dict] = []
    size_bytes: int | None = None
    try:
        installed = await ollama_client.list_models()
        size_bytes = await ollama_client.model_size(ai_supervisor.model)
    except OllamaUnavailable:
        # Offline is a legitimate state; the payload below says so.
        pass

    check = check_for_model_download(size_bytes)
    return {
        "model": ai_supervisor.model,
        "installed": supervisor.get("model_installed"),
        "size_bytes": size_bytes,
        "human_size": human_bytes(size_bytes),
        "local_models": installed,
        "preflight": {
            "disk_free_bytes": check.disk.free_bytes,
            "human_disk_free": human_bytes(check.disk.free_bytes),
            "disk_path": check.disk.path,
            "ram_bytes": check.ram_bytes,
            "human_ram": human_bytes(check.ram_bytes),
            "ram_sufficient": check.ram_sufficient,
            "blocking": check.blocking,
            "code": check.code,
            "guidance": check.guidance,
        },
    }


@app.post('/api/ai/model')
async def ai_model_select(body: ModelSelectRequest):
    """Select the model Alfred analyses with (Settings, criterion 2.7)."""
    try:
        model = ai_supervisor.set_model(body.model)
        settings.ollama_model = model
        ai.model = model
    except RuntimeError as exc:
        # Only reachable while a download is running.
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    # The new target is usually not installed yet; re-run the readiness
    # check so the UI reports model_missing rather than a stale ready.
    payload = await ai_supervisor.refresh()
    _broadcast_progress({
        "type": "ai_state", "state": payload["state"],
        "pending": repo.pending_job_count('analyze_email'),
    })
    return payload


@app.post('/api/ai/model/pull')
async def ai_model_pull(body: ModelPullRequest | None = None):
    """Start downloading a model. Idempotent — returns live progress.

    Progress is observed on /api/analysis/status under "pull". Disk space
    is checked against the first total the registry announces; if it will
    not fit, the request fails with INSUFFICIENT_DISK_SPACE and a real
    shortfall figure before any layer body is transferred.
    """
    model = body.model if body else None
    try:
        payload = await ai_supervisor.start_pull(model)
        if model:
            settings.ollama_model = ai_supervisor.model
            ai.model = ai_supervisor.model
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    _broadcast_progress({
        "type": "ai_state", "state": payload["state"],
        "pending": repo.pending_job_count('analyze_email'),
    })
    return payload


@app.post('/api/ai/model/cancel')
async def ai_model_cancel():
    """Cancel a running download, or report that none is running.

    Idempotent: cancelling when nothing is running is a no-op, so the
    client can call it on unmount without a race.
    """
    payload = await ai_supervisor.cancel_pull()
    _broadcast_progress({
        "type": "ai_state", "state": payload["state"],
        "pending": repo.pending_job_count('analyze_email'),
    })
    return payload


# ── Emails ──
VALID_CATEGORIES = {c.value for c in GmailCategory}

@app.get('/api/emails/counts')
def get_email_counts(account_id: str | None = None):
    """Live category + mailbox-state counts (DB-derived, never hardcoded)."""
    return repo.email_counts(account_id)


@app.get('/api/emails')
def get_emails(q: str | None = None, priority: str | None = None, needs_reply: bool | None = None,
               account_id: str | None = None, category: str | None = None,
               scope: str = 'inbox', kind: str | None = None,
               limit: int = 200, offset: int = 0):
    if category is not None and category not in VALID_CATEGORIES:
        raise HTTPException(status_code=400, detail=f"Unknown category: {category}")
    if scope not in ('inbox', 'all'):
        raise HTTPException(status_code=400, detail=f"Unknown scope: {scope}")
    if kind is not None and kind not in ('received', 'sent', 'archived'):
        raise HTTPException(status_code=400, detail=f"Unknown kind: {kind}")

    # DB-driven filtering: scope + eligibility + search context.
    # scope=all = the real All Mail (inbox + archived + sent); kind refines
    # it. Category tabs apply only to the inbox scope.
    # priority and needs_reply are applied BEFORE LIMIT/OFFSET in SQL.
    result = repo.emails_filtered(
        account_id=account_id, category=category if scope == 'inbox' else None,
        query=q, scope=scope, kind=kind if scope == 'all' else None,
        include_excluded=False, limit=limit, offset=offset,
        priority=priority, needs_reply=needs_reply
    )

    # Attach cached analyses
    for e in result:
        e.analysis = repo.cached_analysis(e.id, content_fingerprint(e), settings.ollama_model)

    return result


@app.post('/api/emails/search')
def search_emails_structured(filters: SearchFilters, account_id: str | None = None,
                             limit: int = 200, offset: int = 0):
    """Structured search with filters applied at the database level.

    Filters are applied BEFORE LIMIT/OFFSET for correct results.
    Uses BM25 ranking when FTS5 is available.
    """
    result = repo.search_emails_structured(
        filters, account_id=account_id, limit=limit, offset=offset
    )
    # Attach cached analyses
    for e in result:
        e.analysis = repo.cached_analysis(e.id, content_fingerprint(e), settings.ollama_model)
    return result

@app.get('/api/emails/{email_id}')
def get_email(email_id: str):
    e = repo.email(email_id)
    if not e:
        return JSONResponse(status_code=404, content={'error': {'code': 'EMAIL_NOT_FOUND', 'message': 'Email was not found.', 'details': {}}})
    e.analysis = repo.cached_analysis(e.id, content_fingerprint(e), settings.ollama_model)
    return e

@app.post('/api/emails/import')
async def import_csv(file: UploadFile = File(...)):
    text = (await file.read()).decode('utf-8-sig', errors='replace')
    rows = list(csv.DictReader(io.StringIO(text)))
    seen = set()
    batch = []
    for i, row in enumerate(rows):
        e = normalized_email(row, i)
        if e.id in seen:
            continue
        seen.add(e.id)
        batch.append((e, content_fingerprint(e)))

    if batch:
        repo.upsert_emails_batch(batch)

    return {'imported': len(batch), 'skipped_duplicates': len(rows) - len(batch)}

@app.post('/api/emails/{email_id}/analyze')
async def analyze(email_id: str):
    e = repo.email(email_id)
    if not e:
        return JSONResponse(status_code=404, content={'error': {'code': 'EMAIL_NOT_FOUND', 'message': 'Email was not found.', 'details': {}}})
    # User-requested analysis: allowed for active + deferred (opened promo/
    # social); refused for excluded (spam/trash/draft/sent/archived).
    persisted = repo.email_eligibility(email_id)
    if not persisted or persisted['pipeline_eligibility'] == 'excluded':
        return JSONResponse(status_code=409, content={
            'error': {'code': 'EMAIL_EXCLUDED', 'message': 'This message is no longer part of the active inbox and is not analyzed.', 'details': {}}
        })
    fp = content_fingerprint(e)
    cached = repo.cached_analysis(e.id, fp, settings.ollama_model)
    if cached:
        return {'analysis': cached, 'cached': True}

    analysis, metrics = await ai.analyze_email(e)
    repo.save_analysis(e.id, fp, settings.ollama_model, analysis)

    # Derive tasks
    _derive_and_save_tasks(e, analysis)

    return {'analysis': analysis, 'cached': False}

@app.post('/api/emails/analyze')
async def analyze_all():
    """Enqueue all eligible unanalyzed emails for background analysis."""
    enqueued = 0
    candidates = repo.eligible_emails_without_analysis(settings.ollama_model)
    for e in candidates:
        if not MailEligibilityPolicy.should_schedule_analysis(e.label_ids):
            continue
        fp = content_fingerprint(e)
        if repo.cached_analysis(e.id, fp, settings.ollama_model):
            continue
        prio = MailEligibilityPolicy.analysis_queue_priority(
            e.label_ids, unread=MailEligibilityPolicy.is_unread(e.label_ids)
        )
        repo.enqueue_job(f"analyze_{e.id}", 'analyze_email', e.id, priority=prio)
        enqueued += 1
    return {'enqueued': enqueued, 'message': 'Analysis jobs queued for background processing.'}

@app.post('/api/emails/{email_id}/draft')
async def draft(email_id: str):
    e = repo.email(email_id)
    if not e:
        return JSONResponse(status_code=404, content={'error': {'code': 'EMAIL_NOT_FOUND', 'message': 'Email was not found.', 'details': {}}})

    # Thread context is account-scoped (privacy boundary): the account
    # filter is REQUIRED so another mailbox's thread with a colliding
    # provider thread id can never enter the AI prompt.
    thread_emails = []
    if e.thread_id:
        thread_emails = repo.emails_by_thread(e.thread_id, account_id=e.account_id)

    draft_reply_text = await ai.draft_reply(e, thread_emails)
    return {'draft': draft_reply_text}


# ── Briefings ──
def _briefing_eligible_emails() -> list[Email]:
    """One authoritative briefing candidate set: active inbox, not spam/
    trash/draft/sent-only, promo/social only with strong attention signals.
    """
    emails = repo.emails_filtered(include_excluded=False, limit=1000)
    for e in emails:
        e.analysis = repo.cached_analysis(e.id, content_fingerprint(e), settings.ollama_model)
    result = []
    for e in emails:
        if MailEligibilityPolicy.should_include_in_briefing(
            e.label_ids,
            analysis_priority=e.analysis.priority.value if e.analysis else None,
            needs_reply=e.analysis.needs_reply if e.analysis else None,
        ):
            result.append(e)
    return result


@app.get('/api/briefing')
async def briefing_get():
    return await generate_briefing(force=False)

@app.post('/api/briefing/generate')
async def generate_briefing(force: bool = True):
    emails = _briefing_eligible_emails()
    fingerprint = briefing_fingerprint(emails, settings.ollama_model)
    cached = repo.cached_briefing(fingerprint, settings.ollama_model, BRIEFING_SCHEMA_VERSION)
    if cached and not force:
        return cached
    generated = await ai.generate_inbox_briefing(emails)
    repo.save_briefing(fingerprint, settings.ollama_model, generated, BRIEFING_SCHEMA_VERSION)
    return generated


# ── Tasks ──
@app.get('/api/tasks')
def get_tasks():
    """Active projection: derived tasks whose source email is excluded are
    hidden here but their rows are preserved."""
    return repo.active_tasks()

@app.post('/api/tasks/{task_id}/toggle')
def toggle_task(task_id: str):
    t = repo.task(task_id)
    if not t:
        raise HTTPException(status_code=404, detail="Task not found")
    t.status = 'completed' if t.status == 'pending' else 'pending'
    repo.save_task(t)
    return t

@app.delete('/api/tasks/{task_id}')
def delete_task(task_id: str):
    task = repo.task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    repo.delete_task(task_id)
    return {"status": "deleted"}

@app.post('/api/tasks/{task_id}/dismiss')
def dismiss_task(task_id: str):
    """Durable "Not a task": hides the task and suppresses re-derivation.

    The row (and its fingerprint) is preserved; the source email and its
    cached analysis are untouched — only the derived task is rejected.
    """
    task = repo.task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    repo.dismiss_task(task_id)
    return {"status": "dismissed"}

@app.patch('/api/tasks/{task_id}')
def patch_task(task_id: str, patch: TaskPriorityPatch):
    """Explicit user priority edit (task only — never rewrites the source
    email's AI analysis). Records an override so derivation/migration keep
    the user's choice across restarts."""
    task = repo.task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    repo.set_task_priority(task_id, patch.priority.value)
    return repo.task(task_id)
