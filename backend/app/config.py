import base64
import json
from pathlib import Path
from urllib.parse import urlsplit
from uuid import UUID

from cryptography.fernet import Fernet
from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", extra="ignore", hide_input_in_errors=True
    )

    deployment_tier: str = "local"
    api_origin: str | None = None
    app_env: str = "development"
    public_base_url: str = "http://localhost:8000"
    database_url: str = Field(repr=False)
    supabase_url: str
    supabase_public_key: str = Field(repr=False)
    session_encryption_key: str = Field(repr=False)
    csrf_secret: str = Field(repr=False)
    job_rate_idr: int | None = Field(default=None,ge=0,le=1000000000)
    job_terms_version: str = Field(default="",max_length=80)
    job_rate_version: str = Field(default="",max_length=80)
    review_mail_enabled: bool = False
    new_jobs_enabled: bool = False
    payments_enabled: bool = False
    model_calls_enabled: bool = False
    external_writes_enabled: bool = False
    staff_actions_enabled: bool = True
    dialogue_url: str = ""
    dialogue_model: str = ""
    synthesis_url: str = ""
    synthesis_model: str = ""
    synthesis_voice: str = Field(default="",max_length=100)
    speech_url: str = ""
    speech_model: str = ""
    interview_token: str = Field(default="", repr=False)
    documents_enabled: bool = False
    document_key: str = Field(default="", repr=False)
    clamd_host: str = ""
    clamd_port: int = Field(default=3310, ge=1, le=65535)
    registration_enabled: bool = False
    google_enabled: bool = False
    email_change_enabled: bool = False
    invitation_mail_enabled: bool = False
    smtp_host: str = ""
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_sender: str = ""
    smtp_user: str = Field(default="", repr=False)
    smtp_password: str = Field(default="", repr=False)
    policy_version: str = ""
    terms_file: Path | None = None
    privacy_file: Path | None = None
    session_seconds: int = 3600
    staff_user_ids: frozenset[UUID] = Field(default_factory=frozenset, repr=False)

    @property
    def secure(self) -> bool:
        return self.public_base_url.startswith("https://")

    @model_validator(mode="after")
    def validate_config(self):
        origin = urlsplit(self.public_base_url)
        if (
            origin.scheme not in ("http", "https")
            or not origin.hostname
            or origin.path
            or origin.query
            or origin.fragment
            or origin.username
        ):
            raise ValueError(
                "PUBLIC_BASE_URL must be an exact origin, without trailing slash"
            )
        if self.app_env not in ("development", "test", "production"):
            raise ValueError("Invalid APP_ENV")
        if not self.secure and (
            self.app_env == "production"
            or origin.hostname not in ("localhost", "127.0.0.1", "testserver")
        ):
            raise ValueError("HTTPS is required outside loopback development")
        if not self.database_url.startswith(("postgresql+psycopg://", "sqlite:///")):
            raise ValueError(
                "Use PostgreSQL via psycopg, or a local SQLite test database"
            )
        if self.app_env == "production" and not self.database_url.startswith(
            "postgresql+psycopg://"
        ):
            raise ValueError("Production requires PostgreSQL via psycopg")
        if self.deployment_tier not in ("local", "staging", "production"):
            raise ValueError("Unknown deployment tier")
        hosted = self.deployment_tier != "local"
        if hosted != (self.app_env == "production"):
            raise ValueError(
                "Set APP_ENV=production and an explicit hosted deployment tier together"
            )
        if self.api_origin:
            api = urlsplit(self.api_origin)
            if (
                not hosted
                or api.scheme != "https"
                or not api.hostname
                or api.netloc != api.hostname
                or api.path
                or api.query
                or api.fragment
            ):
                raise ValueError("API_ORIGIN requires a hosted HTTPS origin")
        if hosted and (
            origin.hostname in ("localhost", "127.0.0.1", "testserver")
            or "CHANGE_ME"
            in self.database_url + self.csrf_secret + self.supabase_public_key
            or "offline.invalid" in self.supabase_url
            or self.supabase_public_key == "sb_publishable_offline"
        ):
            raise ValueError(
                "Local settings and placeholders are forbidden in hosted environments"
            )
        provider = urlsplit(self.supabase_url)
        if (
            provider.scheme != "https"
            or not provider.hostname
            or provider.path
            or provider.query
            or provider.fragment
            or provider.username
        ):
            raise ValueError("SUPABASE_URL must be an HTTPS project origin")
        if not self.supabase_public_key.strip() or self.supabase_public_key.startswith(
            "sb_secret_"
        ):
            raise ValueError("Use a Supabase publishable or legacy anon key")
        if self.app_env != "test" and not self.supabase_public_key.startswith(
            "sb_publishable_"
        ):
            # The legacy key is a JWT. Decode only to reject privileged key types;
            # identity verification itself always happens at the provider.
            try:
                payload = self.supabase_public_key.split(".")[1]
                claims = json.loads(
                    base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4))
                )
                if claims.get("role") != "anon":
                    raise ValueError("Invalid legacy key role")
            except (IndexError, ValueError, TypeError, AttributeError) as exc:
                raise ValueError("Use a publishable or legacy anon key") from exc
        Fernet(self.session_encryption_key.encode())
        if len(self.csrf_secret) < 32 or not 60 <= self.session_seconds <= 3600:
            raise ValueError("Invalid CSRF secret or session lifetime")
        if self.synthesis_url and not self.synthesis_voice.strip():
            raise ValueError("Choose a voice before enabling speech playback")
        for url, model in ((self.dialogue_url,self.dialogue_model),(self.speech_url,self.speech_model),
                           (self.synthesis_url,self.synthesis_model)):
            if url:
                parsed=urlsplit(url)
                local=not hosted and parsed.hostname in ("localhost","127.0.0.1","::1") and parsed.scheme=="http"
                if (not local and parsed.scheme!="https") or not parsed.hostname or parsed.username or parsed.query or parsed.fragment or not model.strip():
                    raise ValueError("Set a trusted interview endpoint and a pinned model")
        if self.documents_enabled and hosted:
            if not self.clamd_host or self.document_key == self.session_encryption_key:
                raise ValueError("Private uploads require ClamAV and a dedicated encryption key")
            Fernet(self.document_key.encode())
        if (self.invitation_mail_enabled or self.review_mail_enabled) and (
            not all((self.smtp_host, self.smtp_user, self.smtp_password))
            or "@" not in self.smtp_sender
            or any(c.isspace() for c in self.smtp_sender)
        ):
            raise ValueError("Invitation delivery requires a verified sender and SMTP credentials")
        if self.registration_enabled:
            if (
                not self.policy_version.strip()
                or len(self.policy_version) > 120
                or not self.terms_file
                or not self.privacy_file
            ):
                raise ValueError(
                    "Registration requires a policy version and operator-approved policy files"
                )
            for path in (self.terms_file, self.privacy_file):
                if not path.is_file() or not path.read_text(encoding="utf-8").strip():
                    raise ValueError("Policy files must be nonempty UTF-8 text files")
        return self
