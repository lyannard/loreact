import httpx

from .errors import ApiError


class SupabaseAuth:
    """Server-only adapter. Never returns raw provider errors to clients."""

    def __init__(self, url: str, key: str, transport=None):
        self.client = httpx.Client(
            base_url=url + '/auth/v1/',
            headers={'apikey': key, 'Accept': 'application/json'},
            timeout=10.0,
            follow_redirects=False,
            transport=transport,
        )

    def call(self, method, path, body=None, token=None, params=None):
        headers = {'Authorization': f'Bearer {token}'} if token else {}
        try:
            response = self.client.request(method, path, json=body, headers=headers, params=params)
        except httpx.RequestError as exc:
            raise ApiError(503, 'identity_unavailable', 'Identity service is temporarily unavailable.') from exc
        if response.status_code == 429:
            raise ApiError(429, 'identity_rate_limit', 'Too many requests. Try again later.')
        if response.status_code >= 500:
            raise ApiError(503, 'identity_unavailable', 'Identity service is temporarily unavailable.')
        if not response.is_success:
            raise ApiError(400, 'identity_rejected', 'Identity request was rejected. Check the information or try again.')
        if not response.content:
            return {}
        try:
            data = response.json()
        except ValueError as exc:
            raise ApiError(502, 'identity_response', 'Invalid identity service response.') from exc
        if not isinstance(data, dict):
            raise ApiError(502, 'identity_response', 'Invalid identity service response.')
        return data

    def signup(self, email, password):
        return self.call('POST', 'signup', {'email': email, 'password': password})

    def login(self, email, password):
        try:
            return self.call('POST', 'token', {'email': email, 'password': password}, params={'grant_type': 'password'})
        except ApiError as exc:
            if exc.code == 'identity_rejected':
                raise ApiError(401, 'invalid_credentials', 'Invalid credentials or email not verified.') from exc
            raise

    def verify(self, email, code, kind):
        return self.call('POST', 'verify', {'email': email, 'token': code, 'type': kind})

    def user(self, token):
        try:
            return self.call('GET', 'user', token=token)
        except ApiError as exc:
            if exc.code == 'identity_rejected':
                raise ApiError(401, 'session_expired', 'Please sign in again.') from exc
            raise

    def recover(self, email):
        return self.call('POST', 'recover', {'email': email})

    def resend(self, email):
        return self.call('POST', 'resend', {'email': email, 'type': 'signup'})

    def change_password(self, token, password):
        return self.call('PUT', 'user', {'password': password}, token=token)

    def logout(self, token):
        return self.call('POST', 'logout', token=token, params={'scope': 'local'})

    def exchange(self, code, verifier):
        return self.call(
            "POST", "token", {"auth_code": code, "code_verifier": verifier},
            params={"grant_type": "pkce"},
        )

    def change_email(self, token, email):
        return self.call("PUT", "user", {"email": email}, token=token)
