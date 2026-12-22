"""Real FastAPI routes and migrations; the external Auth service is simulated."""
import uuid

import httpx
import pytest
from alembic import command
from alembic.config import Config
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.config import Settings
from app.main import create_app
from app.models import Profile, Session

TEST_DATABASE = None
ORIGIN = 'http://testserver'
PREFIX = '/api/v1'
PASSWORD = 'long-test-password-123'
NEW_PASSWORD = 'new-long-password-456'


class IdentityBoundary:
    def __init__(self):
        self.users = {}
        self.tokens = {}

    def issue(self, email):
        token = uuid.uuid4().hex
        self.tokens[token] = email
        return {'access_token': token, 'expires_in': 3600}

    def __call__(self, request):
        import json
        body = json.loads(request.content) if request.content else {}
        path = request.url.path.removeprefix('/auth/v1/')
        email = body.get('email')
        token = request.headers.get('Authorization', '').removeprefix('Bearer ')
        if path == 'signup':
            self.users.setdefault(email, {'id': str(uuid.uuid4()), 'email': email,
                                          'password': body['password'], 'email_confirmed_at': None})
            return httpx.Response(200, json={})
        if path == 'verify':
            if email not in self.users or body.get('token') != '123456':
                return httpx.Response(400, json={'error': 'bad code'})
            self.users[email]['email_confirmed_at'] = '2026-12-17T00:00:00Z'
            return httpx.Response(200, json=self.issue(email))
        if path == 'token':
            user = self.users.get(email)
            if not user or user['password'] != body.get('password') or not user['email_confirmed_at']:
                return httpx.Response(400, json={'error': 'bad password'})
            return httpx.Response(200, json=self.issue(email))
        if path in ('recover', 'resend'):
            return httpx.Response(200, json={})
        if path == 'user' and token in self.tokens:
            user = self.users[self.tokens[token]]
            if request.method == 'PUT':
                user['password'] = body['password']
            return httpx.Response(200, json={k: v for k, v in user.items() if k != 'password'})
        if path == 'logout':
            self.tokens.pop(token, None)
            return httpx.Response(204)
        return httpx.Response(401, json={'error': 'invalid token'})


@pytest.fixture
def system(tmp_path, monkeypatch):
    terms = tmp_path / 'terms.txt'
    terms.write_text('Test-only terms')
    privacy = tmp_path / 'privacy.txt'
    privacy.write_text('Test-only privacy')
    env = {
        'APP_ENV': 'test', 'DOCUMENTS_ENABLED': 'true', 'CLAMD_HOST': '',
        'DOCUMENT_KEY': Fernet.generate_key().decode(), 'PUBLIC_BASE_URL': ORIGIN,
        'DATABASE_URL': TEST_DATABASE or f'sqlite:///{tmp_path / "identity.db"}',
        'DEPLOYMENT_TIER': 'local', 'API_ORIGIN': None,
        'SUPABASE_URL': 'https://auth.example.com', 'SUPABASE_PUBLIC_KEY': 'test-publishable-key',
        'SESSION_ENCRYPTION_KEY': Fernet.generate_key().decode(), 'CSRF_SECRET': 'x' * 40,
        'REGISTRATION_ENABLED': 'true', 'POLICY_VERSION': 'test-v1',
        'TERMS_FILE': str(terms), 'PRIVACY_FILE': str(privacy),
    }
    for key, value in env.items():
        if value is None:
            monkeypatch.delenv(key, raising=False)
        else:
            monkeypatch.setenv(key, value)
    command.upgrade(Config('alembic.ini'), 'head')
    if TEST_DATABASE:
        from app.provision import provision
        from sqlalchemy import create_engine
        from sqlalchemy.engine import make_url
        owner = create_engine(TEST_DATABASE)
        test_url = make_url(TEST_DATABASE)
        with owner.begin() as conn:
            provision(conn, test_url.database)
        owner.dispose()
        runtime = test_url.update_query_dict({"options":"-crole="+test_url.database+"_api"})
        monkeypatch.setenv("DATABASE_URL",runtime.render_as_string(hide_password=False))
    boundary = IdentityBoundary()
    app = create_app(Settings(_env_file=None), httpx.MockTransport(boundary))
    with TestClient(app) as client:
        yield client, app, boundary


def mutate(client, route, body, csrf, method='POST'):
    return client.request(method, PREFIX + route, json=body,
                          headers={'Origin': ORIGIN, 'X-CSRF-Token': csrf})


def pre(client):
    return client.get(PREFIX + '/auth/csrf').json()['csrfToken']


def create_identity(client, email='alice@example.com'):
    result = mutate(client, '/auth/signup', {'email': email, 'password': PASSWORD,
                    'policyVersion': 'test-v1', 'consent': True}, pre(client))
    assert result.status_code == 200, result.text
    assert result.json()['requiresVerification']
    assert mutate(client, '/auth/login', {'email': email, 'password': PASSWORD}, pre(client)).status_code == 401
    result = mutate(client, '/auth/verify', {'email': email, 'code': '123456'}, pre(client))
    assert result.status_code == 200, result.text
    return client.get(PREFIX + '/account').json()


def test_lifecycle(system):
    client, app, boundary = system
    assert client.get('/health/ready').status_code == 200
    assert client.get('/dashboard.html', follow_redirects=False).status_code == 303
    account = create_identity(client)
    csrf = account['csrfToken']
    assert account['profile']['email'] == 'alice@example.com'
    assert account['profile']['policyRequired']
    assert mutate(client, '/account/consent', {'policyVersion': 'test-v1', 'consent': True}, csrf).status_code == 200
    body = {'name': 'Alice', 'jobTitle': 'Engineer', 'theme': 'dark', 'notifications': False}
    assert mutate(client, '/account/profile', body, csrf, 'PATCH').status_code == 200
    assert client.get(PREFIX + '/account').json()['profile']['name'] == 'Alice'
    assert client.get(PREFIX + '/account/export').json()['name'] == 'Alice'
    assert client.get('/dashboard.html').status_code == 200
    with app.state.db_factory() as db:
        stored = db.scalars(select(Session)).one()
        assert stored.token_ciphertext not in boundary.tokens
        assert stored.digest != client.cookies.get('loreact_session_dev')
        assert db.scalars(select(Profile)).one().name == 'Alice'
    assert mutate(client, '/account/password', {'currentPassword': PASSWORD, 'newPassword': NEW_PASSWORD}, csrf).status_code == 200
    assert client.get(PREFIX + '/account').status_code == 401
    assert mutate(client, '/auth/login', {'email': 'alice@example.com', 'password': PASSWORD}, pre(client)).status_code == 401
    assert mutate(client, '/auth/login', {'email': 'alice@example.com', 'password': NEW_PASSWORD}, pre(client)).status_code == 200
    csrf = client.get(PREFIX + '/account').json()['csrfToken']
    assert mutate(client, '/account/delete', {'currentPassword': NEW_PASSWORD, 'confirmation': 'DELETE'}, csrf).status_code == 202
    assert client.get(PREFIX + '/account').json()['profile']['deletionRequestedAt']
    assert mutate(client, '/auth/logout', {}, csrf).status_code == 200
    assert client.get(PREFIX + '/account').status_code == 401


def test_recovery_and_invalid_code(system):
    client, _, _ = system
    create_identity(client)
    assert mutate(client, '/auth/recover', {'email': 'alice@example.com'}, pre(client)).status_code == 200
    payload = {'email': 'alice@example.com', 'code': '999999', 'newPassword': NEW_PASSWORD}
    assert mutate(client, '/auth/reset', payload, pre(client)).status_code == 400
    payload['code'] = '123456'
    assert mutate(client, '/auth/reset', payload, pre(client)).status_code == 200
    assert client.get(PREFIX + '/account').status_code == 401
    assert mutate(client, '/auth/login', {'email': 'alice@example.com', 'password': NEW_PASSWORD}, pre(client)).status_code == 200


def test_security(system):
    client, _, _ = system
    assert client.get(PREFIX + '/account').status_code == 401
    assert client.post(PREFIX + '/auth/login', json={}).status_code == 403
    assert mutate(client, '/auth/login', {'email': 'alice@example.com', 'password': PASSWORD}, 'wrong').status_code == 403
    account = create_identity(client)
    csrf = account['csrfToken']
    body = {'name': 'Alice', 'jobTitle': '', 'theme': 'light', 'notifications': False}
    assert mutate(client, '/account/profile', body, 'wrong', 'PATCH').status_code == 403
    assert mutate(client, '/account/profile', {**body, 'role': 'admin'}, csrf, 'PATCH').status_code == 422
    assert mutate(client, '/account/profile', {**body, 'name': '   '}, csrf, 'PATCH').status_code == 422
    assert client.get('/demo-service.js').status_code == 404
    assert client.get('/backend/.env').status_code == 404
    assert client.get('/account.js').status_code == 404
    assert client.get('/login.html').headers['Cache-Control'] == 'no-store'
    assert client.get('/login.html').headers['X-Frame-Options'] == 'DENY'
    assert client.get('/login.html', headers={'Host': 'attacker.example'}).status_code == 400
    assert client.post(PREFIX + '/auth/login', content='x' * 17000, headers={'Origin': ORIGIN}).status_code == 413


def test_separate_identities(system):
    client, _, _ = system
    alice = create_identity(client)
    csrf = alice['csrfToken']
    assert mutate(client, '/account/profile', {'name': 'Alice', 'jobTitle': '', 'theme': 'light', 'notifications': False}, csrf, 'PATCH').status_code == 200
    assert mutate(client, '/auth/logout', {}, csrf).status_code == 200
    bob = create_identity(client, 'bob@example.com')
    assert bob['profile']['id'] != alice['profile']['id']
    assert bob['profile']['name'] == ''
    assert mutate(client, '/account/profile', {'name': 'Bob', 'jobTitle': '', 'theme': 'light', 'notifications': False}, csrf, 'PATCH').status_code == 403


def test_rate_limit(system):
    client, _, _ = system
    for _ in range(3):
        assert mutate(client, '/auth/recover', {'email': 'unknown@example.com'}, pre(client)).status_code == 200
    assert mutate(client, '/auth/recover', {'email': 'unknown@example.com'}, pre(client)).status_code == 429


def test_invalid_config_and_provider_failure(system):
    client, app, boundary = system
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        Settings(app_env='production')
    assert client.get('/').status_code == 200
    assert client.get('/phase1.js').status_code == 200
    assert client.get('/signup.html').status_code == 200
    assert client.get('/terms.html').text == 'Test-only terms'
    assert mutate(client, '/auth/signup', {'email': 'bad@example.com', 'password': 'short',
        'policyVersion': 'test-v1', 'consent': True}, pre(client)).status_code == 422
    assert mutate(client, '/auth/signup', {'email': 'bad@example.com', 'password': PASSWORD,
        'policyVersion': 'obsolete', 'consent': True}, pre(client)).status_code == 409
