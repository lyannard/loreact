import hashlib
import hmac
import logging
import secrets
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

from cryptography.fernet import Fernet, InvalidToken
from fastapi import Depends, FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from sqlalchemy import delete, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import SQLAlchemyError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .config import Settings
from .boundaries import bind
from .db import make_database
from .errors import ApiError
from . import workspace, factors
from .models import Organization, Profile, RateWindow, Session
from .provider import SupabaseAuth
from .schemas import (
    Consent, Credentials, DeletionRequest, EmailInput, PasswordUpdate,
    ProfileUpdate, Recovery, Signup, Verification,
)

LOG = logging.getLogger('loreact')
ROOT = Path(__file__).resolve().parents[2]
PREFIX = '/api/v1'
REVISION = '0005_boundaries'


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def now() -> int:
    return int(time.time())


def profile_view(p: Profile, settings: Settings) -> dict:
    return {
        'id': p.id,
        'email': p.email,
        'name': p.name,
        'jobTitle': p.job_title,
        'theme': p.theme,
        'notifications': p.notifications,
        'createdAt': p.created_at, 'factorEnabled':bool(p.factor), 'recoveryAvailable':bool(p.recovery),
        'policyVersion': p.policy_version,
        'policyAcceptedAt': p.policy_accepted_at,
        'policyRequired': bool(settings.policy_version and p.policy_version != settings.policy_version),
        'deletionRequestedAt': p.deletion_requested_at,
    }


def create_app(settings: Settings | None = None, provider_transport=None) -> FastAPI:
    settings = settings or Settings()
    if settings.app_env == "production" and provider_transport is not None:
        raise ValueError("Injected identity transports are restricted to offline environments")
    engine, db_factory = make_database(settings.database_url)
    provider = SupabaseAuth(settings.supabase_url, settings.supabase_public_key, provider_transport)
    cipher = Fernet(settings.session_encryption_key.encode())
    session_cookie = '__Host-loreact_session' if settings.secure else 'loreact_session_dev'
    pre_cookie = '__Host-loreact_pre' if settings.secure else 'loreact_pre_dev'

    def check_database():
        with engine.connect() as conn:
            if settings.app_env == 'production':
                from .provision import check_runtime
                check_runtime(conn)
            revision = conn.execute(text('SELECT version_num FROM loreact_alembic_version')).scalar_one()
            if revision != REVISION:
                raise RuntimeError('Database migration revision does not match this release')

    @asynccontextmanager
    async def lifespan(_app):
        check_database()
        try:
            yield
        finally:
            provider.client.close()
            engine.dispose()

    app = FastAPI(title='Loreact', version="0.11.0", lifespan=lifespan,
                  docs_url=None, redoc_url=None, openapi_url=None)
    hosts = [urlsplit(settings.public_base_url).hostname]
    if settings.api_origin:
        hosts.append(urlsplit(settings.api_origin).hostname)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts)
    app.state.db_factory = db_factory
    app.state.settings = settings

    @app.middleware('http')
    async def headers(request: Request, call_next):
        request.state.request_id = uuid.uuid4().hex
        # Reject oversized and chunked API request bodies before JSON parsing.
        if request.url.path.startswith(PREFIX) and request.method in ('POST', 'PATCH', 'PUT', 'DELETE'):
            length = request.headers.get('content-length')
            if length is None:
                response = JSONResponse({'message': 'Length required.', 'code': 'length_required', 'requestId': request.state.request_id}, 411)
            elif not length.isdigit() or len(length) > 6 or int(length) > (262144 if request.url.path.startswith(PREFIX + '/workspaces/') else 16384):
                response = JSONResponse({'message': 'Request too large.', 'code': 'body_limit', 'requestId': request.state.request_id}, 413)
            elif request.headers.get('content-type', '').split(';', 1)[0].strip().lower() != 'application/json':
                response = JSONResponse({'message': 'JSON required.', 'code': 'content_type', 'requestId': request.state.request_id}, 415)
            elif request.headers.get('origin') != settings.public_base_url:
                response = JSONResponse({'message': 'Origin not allowed.', 'code': 'origin', 'requestId': request.state.request_id}, 403)
            else:
                response = await call_next(request)
        else:
            response = await call_next(request)
        response.headers['X-Request-ID'] = request.state.request_id
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Referrer-Policy'] = 'no-referrer'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Permissions-Policy'] = 'camera=(), microphone=(), geolocation=()'
        response.headers['Content-Security-Policy'] = (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; connect-src 'self'; font-src 'self'; "
            "worker-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
        )
        if settings.secure:
            response.headers['Strict-Transport-Security'] = 'max-age=31536000'
        return response

    @app.exception_handler(ApiError)
    async def api_error(request: Request, exc: ApiError):
        extra = {'Retry-After': '300'} if exc.status == 429 else {}
        return JSONResponse({'message': exc.message, 'code': exc.code, 'requestId': request.state.request_id}, exc.status, headers=extra)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, _exc: RequestValidationError):
        # Never echo Pydantic input; it can contain passwords and OTPs.
        return JSONResponse({'message': 'Check the submitted fields.', 'code': 'validation', 'requestId': request.state.request_id}, 422)

    @app.exception_handler(SQLAlchemyError)
    async def database_error(request: Request, _exc: SQLAlchemyError):
        LOG.error('Database failure request_id=%s', request.state.request_id)
        return JSONResponse({'message': 'Database temporarily unavailable.', 'code': 'database_unavailable', 'requestId': request.state.request_id}, 503)

    def cookie(response: Response, name: str, value: str, seconds: int):
        response.set_cookie(name, value, max_age=seconds, httponly=True,
                            secure=settings.secure, samesite='lax', path='/')

    def clear_cookie(response: Response, name: str):
        response.delete_cookie(name, path='/', secure=settings.secure, httponly=True, samesite='lax')

    def rate_limit(request: Request, route: str, identity: str = '', limit: int = 10):
        # Never trust user-supplied X-Forwarded-For. Configure trusted proxy at Uvicorn.
        ip = request.client.host if request.client else 'unknown'
        subjects = [(f'{route}:ip:{ip}', limit * 3)]
        if identity:
            subjects.append((f'{route}:identity:{identity.casefold()}', limit))
        bucket = now() // 300
        blocked = False
        with db_factory.begin() as db:
            db.execute(delete(RateWindow).where(RateWindow.bucket < bucket - 24))
            db.execute(delete(Session).where(Session.expires_at <= now()))
            insert = pg_insert if engine.dialect.name == 'postgresql' else sqlite_insert
            for subject, max_hits in subjects:
                key = hmac.new(settings.csrf_secret.encode(), subject.encode(), hashlib.sha256).hexdigest()
                statement = insert(RateWindow).values(key=key, bucket=bucket, hits=1)
                statement = statement.on_conflict_do_update(
                    index_elements=['key', 'bucket'], set_={'hits': RateWindow.hits + 1}
                ).returning(RateWindow.hits)
                if db.execute(statement).scalar_one() > max_hits:
                    blocked = True
        if blocked:
            raise ApiError(429, 'rate_limit', 'Too many requests. Try again in five minutes.')

    def csrf_pre(request: Request):
        token = request.cookies.get(pre_cookie, '')
        supplied = request.headers.get('X-CSRF-Token', '')
        if not token or len(token) != 43 or not hmac.compare_digest(token, supplied):
            raise ApiError(403, 'csrf', 'Refresh the page and try again.')

    def verified_identity(token: str):
        user = provider.user(token)
        try:
            uid = str(uuid.UUID(str(user['id'])))
            email = user['email']
            if not isinstance(email, str) or not email or len(email) > 320 or not user.get('email_confirmed_at'):
                raise ValueError
        except (KeyError, TypeError, ValueError) as exc:
            raise ApiError(401, 'unverified_identity', 'A verified email account is required.') from exc
        return uid, email

    def session_from_request(request: Request, mutation: bool = False):
        raw = request.cookies.get(session_cookie, '')
        if len(raw) != 43:
            raise ApiError(401, 'session_required', 'Please sign in.')
        with db_factory() as db:
            session = db.get(Session, digest(raw))
            if not session or session.expires_at <= now():
                raise ApiError(401, 'session_expired', 'Please sign in again.')
            if mutation:
                supplied = request.headers.get('X-CSRF-Token', '')
                if not supplied or not hmac.compare_digest(session.csrf_digest, digest(supplied)):
                    raise ApiError(403, 'csrf', 'Refresh the page and try again.')
            try:
                access = cipher.decrypt(session.token_ciphertext.encode()).decode()
            except InvalidToken as exc:
                raise ApiError(401, 'session_expired', 'Please sign in again.') from exc
            uid, email = verified_identity(access)
            if uid != session.user_id:
                raise ApiError(401, 'session_expired', 'Please sign in again.')
            profile = db.get(Profile, uid)
            if not profile or profile.deletion_started_at is not None:
                raise ApiError(401, 'session_expired', 'Please sign in again.')
            if profile.email != email:
                profile.email = email
                db.commit()
            return session, profile, access

    def current(request: Request):
        return session_from_request(request)

    def current_mutation(request: Request):
        return session_from_request(request, mutation=True)

    def start_session(request: Request, response: Response, data: dict, factor_code=None):
        access = data.get('access_token')
        expiry = data.get('expires_in')
        if not isinstance(access, str) or not access or not isinstance(expiry, int) or expiry <= 0:
            raise ApiError(401, 'session_required', 'Email verification or sign in is required.')
        uid, email = verified_identity(access)
        raw = secrets.token_urlsafe(32)
        csrf = hmac.new(settings.csrf_secret.encode(), digest(raw).encode(), hashlib.sha256).hexdigest()
        lifetime = min(expiry, settings.session_seconds)
        with db_factory.begin() as db:
            insert = pg_insert if engine.dialect.name == 'postgresql' else sqlite_insert
            stmt = insert(Profile).values(id=uid, email=email, name='', job_title='', theme='light', notifications=False,
                                          created_at=now(), policy_version='')
            db.execute(stmt.on_conflict_do_update(index_elements=['id'], set_={'email': email}))
            profile = db.get(Profile, uid)
            replacement = factors.consume(db, profile, cipher, factor_code, rotate=True)
            if profile.deletion_started_at is not None:
                raise ApiError(403, 'account_deleting', 'Account deletion is in progress.')
            old = request.cookies.get(session_cookie, '')
            if len(old) == 43:
                db.execute(delete(Session).where(Session.digest == digest(old)))
            db.add(Session(digest=digest(raw), user_id=uid, token_ciphertext=cipher.encrypt(access.encode()).decode(),
                           csrf_digest=digest(csrf), expires_at=now() + lifetime))
        cookie(response, session_cookie, raw, lifetime)
        clear_cookie(response, pre_cookie)
        result = {'ok': True, 'csrfToken': csrf, 'requiresVerification': False}
        if replacement:
            result['replacementRecovery'] = replacement
        return result

    def reauthenticate(profile: Profile, password: str):
        data = provider.login(profile.email, password)
        token = data.get('access_token')
        if not isinstance(token, str) or verified_identity(token)[0] != profile.id:
            raise ApiError(401, 'reauthentication', 'Could not verify your identity.')
        return token

    def invalidate_all(user_id: str):
        with db_factory.begin() as db:
            db.execute(delete(Session).where(Session.user_id == user_id))

    @app.get('/health/live')
    def liveness():
        return {'status': 'ok'}

    @app.get('/health/ready')
    def readiness():
        try:
            check_database()
        except (SQLAlchemyError, RuntimeError):
            return JSONResponse({'status': 'unavailable'}, 503)
        return {'status': 'ok', 'database': 'ready', 'phase': "B01", "revision": REVISION}

    @app.get(PREFIX + '/auth/csrf')
    def preauth(request: Request, response: Response):
        rate_limit(request, 'csrf', limit=40)
        token = secrets.token_urlsafe(32)
        cookie(response, pre_cookie, token, 900)
        result = {
            'csrfToken': token,
            'registrationEnabled': settings.registration_enabled,
            'policyVersion': settings.policy_version,
        }
        if settings.app_env == 'development' and provider_transport is not None:
            result['localInbox'] = True
        return result

    @app.post(PREFIX + '/auth/signup')
    def signup(body: Signup, request: Request, _=Depends(csrf_pre)):
        rate_limit(request, 'signup', str(body.email), 3)
        if not settings.registration_enabled:
            raise ApiError(403, 'registration_closed', 'Registration is not open yet.')
        if body.policyVersion != settings.policy_version:
            raise ApiError(409, 'policy_changed', 'Review the current policies and try again.')
        try:
            data = provider.signup(str(body.email), body.password.get_secret_value())
        except ApiError as exc:
            if exc.code != 'identity_rejected':
                raise
            # Do not expose whether an address is already registered.
            return {'requiresVerification': True}
        if data.get('access_token'):
            # Email confirmation must be enabled in Supabase; no session issued.
            raise ApiError(503, 'provider_configuration', 'Registration is temporarily unavailable.')
        return {'requiresVerification': True}

    @app.post(PREFIX + '/auth/login')
    def login(body: Credentials, request: Request, response: Response, _=Depends(csrf_pre)):
        rate_limit(request, 'login', str(body.email))
        return start_session(request, response, provider.login(str(body.email), body.password.get_secret_value()), body.factorCode)

    @app.post(PREFIX + '/auth/verify')
    def verify(body: Verification, request: Request, response: Response, _=Depends(csrf_pre)):
        rate_limit(request, 'verify', str(body.email), 5)
        return start_session(request, response, provider.verify(str(body.email), body.code, 'email'), body.factorCode)

    @app.post(PREFIX + '/auth/recover')
    def recover(body: EmailInput, request: Request, _=Depends(csrf_pre)):
        rate_limit(request, 'recover', str(body.email), 3)
        try:
            provider.recover(str(body.email))
        except ApiError as exc:
            if exc.code != 'identity_rejected':
                raise
        return {'ok': True}

    @app.post(PREFIX + '/auth/resend-verification')
    def resend(body: EmailInput, request: Request, _=Depends(csrf_pre)):
        rate_limit(request, 'resend', str(body.email), 3)
        try:
            provider.resend(str(body.email))
        except ApiError as exc:
            if exc.code != 'identity_rejected':
                raise
        return {'ok': True}

    @app.post(PREFIX + '/auth/reset')
    def reset(body: Recovery, request: Request, response: Response, _=Depends(csrf_pre)):
        rate_limit(request, 'reset', str(body.email), 5)
        data = provider.verify(str(body.email), body.code, 'recovery')
        token = data.get('access_token')
        if not isinstance(token, str):
            raise ApiError(401, 'recovery_failed', 'Recovery could not be verified.')
        uid, _email = verified_identity(token)
        provider.change_password(token, body.newPassword.get_secret_value())
        invalidate_all(uid)
        try:
            provider.logout(token)
        except ApiError:
            LOG.warning('Provider logout after recovery failed; app sessions revoked')
        clear_cookie(response, session_cookie)
        return {'ok': True}

    @app.get(PREFIX + '/account')
    def account(response: Response, auth=Depends(current)):
        session, profile, _access = auth
        # Deterministic session-bound CSRF allows multiple tabs; no token stored in browser storage.
        csrf = hmac.new(settings.csrf_secret.encode(), session.digest.encode(), hashlib.sha256).hexdigest()
        return {'profile': profile_view(profile, settings), 'csrfToken': csrf, 'policyVersion': settings.policy_version}

    @app.patch(PREFIX + '/account/profile')
    def update_profile(body: ProfileUpdate, auth=Depends(current_mutation)):
        _, profile, _access = auth
        with db_factory.begin() as db:
            p = db.get(Profile, profile.id)
            p.name, p.job_title, p.theme, p.notifications = body.name, body.jobTitle, body.theme, body.notifications
            db.flush()
            result = profile_view(p, settings)
        return {'profile': result}

    @app.post(PREFIX + '/account/consent')
    def consent(body: Consent, auth=Depends(current_mutation)):
        _, profile, _access = auth
        if not settings.policy_version or not settings.terms_file or not settings.privacy_file or body.policyVersion != settings.policy_version:
            raise ApiError(409, 'policy_changed', 'Review the current policies.')
        with db_factory.begin() as db:
            p = db.get(Profile, profile.id)
            p.policy_version, p.policy_accepted_at = settings.policy_version, now()
        return {'ok': True}

    @app.post(PREFIX + '/account/password')
    def password(body: PasswordUpdate, request: Request, response: Response, auth=Depends(current_mutation)):
        _, profile, _access = auth
        rate_limit(request, 'password', profile.id, 5)
        token = reauthenticate(profile, body.currentPassword.get_secret_value())
        provider.change_password(token, body.newPassword.get_secret_value())
        invalidate_all(profile.id)
        try:
            provider.logout(token)
        except ApiError:
            LOG.warning('Provider logout after password change failed; app sessions revoked')
        clear_cookie(response, session_cookie)
        return {'ok': True, 'requiresLogin': True}

    @app.get(PREFIX + '/account/export')
    def export_profile(auth=Depends(current)):
        _, profile, _access = auth
        return JSONResponse(profile_view(profile, settings), headers={'Content-Disposition': 'attachment; filename="loreact-profile.json"'})

    @app.post(PREFIX + '/account/delete')
    def request_deletion(body: DeletionRequest, request: Request, auth=Depends(current_mutation)):
        _, profile, _access = auth
        rate_limit(request, 'delete', profile.id, 3)
        token = reauthenticate(profile, body.currentPassword.get_secret_value())
        try:
            provider.logout(token)
        except ApiError:
            LOG.warning('Temporary reauthentication session could not be revoked')
        with db_factory.begin() as db:
            p = db.get(Profile, profile.id, with_for_update=True)
            bind(db,p.id)
            if db.scalar(select(Organization.id).where(Organization.owner == p.id)):
                raise ApiError(409, 'ownership', 'Transfer organization ownership before requesting deletion.')
            if p.deletion_requested_at is None:
                p.deletion_requested_at = now()
        # No destructive deletion until ownership, retention and provider deletion are implemented.
        return JSONResponse({'status': 'requested', 'message': 'Deletion request recorded; account is not deleted.'}, 202)

    @app.post(PREFIX + '/auth/logout')
    def logout(response: Response, auth=Depends(current_mutation)):
        session, _, access = auth
        with db_factory.begin() as db:
            db.execute(delete(Session).where(Session.digest == session.digest))
        try:
            provider.logout(access)
        except ApiError:
            LOG.warning('Provider logout failed; app session revoked')
        clear_cookie(response, session_cookie)
        return {'ok': True}

    factors.mount(app,current_mutation,rate_limit,reauthenticate,provider,cipher)
    workspace.mount(app, current, current_mutation, rate_limit, reauthenticate, provider)

    @app.get('/')
    @app.get('/index.html')
    def home():
        return FileResponse(ROOT / 'frontend_phase1/index.html')

    @app.get('/workspace.html')
    @app.get('/dashboard.html')
    def dashboard(request: Request):
        try:
            session_from_request(request)
        except ApiError as exc:
            if exc.status == 401:
                return RedirectResponse('/login.html', 303)
            raise
        if request.url.path == '/workspace.html':
            return FileResponse(ROOT / 'frontend_phase1/workspace.html')
        return FileResponse(ROOT / 'frontend_phase1/dashboard.html')

    @app.get('/terms.html')
    @app.get('/privacy.html')
    def policy(request: Request):
        path = settings.terms_file if request.url.path == '/terms.html' else settings.privacy_file
        if not path or not path.is_file():
            return HTMLResponse('<h1>Policy not published</h1><p>Registration remains closed until approved policies are available.</p>', 503)
        return Response(path.read_text(encoding='utf-8'), media_type='text/plain')

    @app.get('/{filename}')
    def public_file(filename: str):
        if filename in {'login.html', 'signup.html', 'verify.html', 'recover.html', 'phase1.js', 'phase1.css', 'secure.js', 'secure.css', 'flows.js', 'flows.css'}:
            return FileResponse(ROOT / 'frontend_phase1' / filename)
        if filename in {'styles.css', 'app.js', 'liquid.js', 'faq.js', 'auth-mode.js', 'auth.css', 'rays.js', 'dashboard.css', 'icons.js', 'documents.js', 'insights.js', 'operations.js', 'insights.css', 'delivery.js', 'delivery.css', 'chimes.js'}:
            return FileResponse(ROOT / filename)
        raise ApiError(404, 'not_found', 'Not found.')

    @app.get('/assets/{filename}')
    def asset(filename: str):
        if filename not in {'pdf.js', 'pdf.worker.js', 'logo.png', 'logo-light.png', 'logo-dark.png', 'symbol.png', 'symbol-light.png',
                            'footer-ink.webp', 'footer-ink-dark.webp', 'ink-field.webp'}:
            raise ApiError(404, 'not_found', 'Not found.')
        return FileResponse(ROOT / 'assets' / filename)

    return app
