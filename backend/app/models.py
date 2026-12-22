from sqlalchemy import BigInteger, Boolean, CheckConstraint, ForeignKey, Integer, MetaData, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


PRIVATE_SCHEMA = "loreact_private"


class Base(DeclarativeBase):
    metadata = MetaData(schema=PRIVATE_SCHEMA)


class Profile(Base):
    __tablename__ = 'loreact_profiles'
    factor: Mapped[str | None] = mapped_column(Text)
    pending_factor: Mapped[str | None] = mapped_column(Text)
    used_step: Mapped[int | None] = mapped_column(BigInteger)
    recovery: Mapped[str | None] = mapped_column(Text)
    __table_args__ = (CheckConstraint("theme IN ('light', 'dark')", name='ck_profile_theme'),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    email: Mapped[str] = mapped_column(String(320))
    name: Mapped[str] = mapped_column(String(80), default='')
    job_title: Mapped[str] = mapped_column(String(80), default='')
    theme: Mapped[str] = mapped_column(String(8), default='light')
    notifications: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[int] = mapped_column(BigInteger)
    policy_version: Mapped[str] = mapped_column(String(120), default='')
    policy_accepted_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    deletion_requested_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    deletion_started_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)


class Session(Base):
    __tablename__ = 'loreact_sessions'
    digest: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey(f'{PRIVATE_SCHEMA}.loreact_profiles.id', ondelete='CASCADE'), index=True)
    token_ciphertext: Mapped[str] = mapped_column(Text)
    csrf_digest: Mapped[str] = mapped_column(String(64))
    staff_until: Mapped[int | None] = mapped_column(BigInteger)
    expires_at: Mapped[int] = mapped_column(BigInteger, index=True)


class RateWindow(Base):
    __tablename__ = 'loreact_rate_windows'
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    bucket: Mapped[int] = mapped_column(BigInteger, primary_key=True, index=True)
    hits: Mapped[int] = mapped_column(Integer, default=1)


class Organization(Base):
    __tablename__ = 'organizations'
    preferences: Mapped[str | None] = mapped_column(Text)
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    industry: Mapped[str] = mapped_column(String(80))
    code: Mapped[str] = mapped_column(String(6), unique=True)
    owner: Mapped[str] = mapped_column(ForeignKey(f'{PRIVATE_SCHEMA}.loreact_profiles.id'))
    version: Mapped[int] = mapped_column(Integer, default=1)
    locked: Mapped[bool] = mapped_column(Boolean, default=False)


class OrgScoped:
    org: Mapped[str] = mapped_column(
        ForeignKey(f'{PRIVATE_SCHEMA}.organizations.id', ondelete='CASCADE'), primary_key=True
    )


class Membership(OrgScoped, Base):
    __tablename__ = 'memberships'
    preferences: Mapped[str | None] = mapped_column(Text)
    __table_args__ = (CheckConstraint("role IN ('Admin','Expert','Employee')", name='ck_member_role'),)
    user: Mapped[str] = mapped_column(
        ForeignKey(f'{PRIVATE_SCHEMA}.loreact_profiles.id', ondelete='CASCADE'), primary_key=True
    )
    role: Mapped[str] = mapped_column(String(12))


class Invitation(OrgScoped, Base):
    __tablename__ = 'invitations'
    email: Mapped[str] = mapped_column(String(320), primary_key=True)
    role: Mapped[str] = mapped_column(String(12))
    expires: Mapped[int] = mapped_column(BigInteger)


class WorkItem(OrgScoped, Base):
    __tablename__ = 'work_items'
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    kind: Mapped[str] = mapped_column(String(20))
    author: Mapped[str] = mapped_column(String(36))
    created: Mapped[int] = mapped_column(BigInteger)
    data: Mapped[str] = mapped_column(Text)


class Audit(OrgScoped, Base):
    __tablename__ = 'org_audit'
    version: Mapped[int] = mapped_column(Integer, primary_key=True)
    actor: Mapped[str] = mapped_column(String(36))
    event: Mapped[str] = mapped_column(String(80))
    target: Mapped[str] = mapped_column(String(320))
    created: Mapped[int] = mapped_column(BigInteger)


class SupportCase(Base):
    __tablename__ = 'support_cases'
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    org: Mapped[str] = mapped_column(ForeignKey(f'{PRIVATE_SCHEMA}.organizations.id'), index=True)
    category: Mapped[str] = mapped_column(String(32))
    state: Mapped[str] = mapped_column(String(16))
    handler: Mapped[str | None] = mapped_column(String(36))
    outcome: Mapped[str | None] = mapped_column(String(50))
    created: Mapped[int] = mapped_column(BigInteger)
    updated: Mapped[int] = mapped_column(BigInteger)
    version: Mapped[int] = mapped_column(Integer)
    open_key: Mapped[str | None] = mapped_column(String(80), unique=True)


class SupportEvent(Base):
    __tablename__ = 'support_events'
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    ticket: Mapped[str | None] = mapped_column(ForeignKey(f'{PRIVATE_SCHEMA}.support_cases.id'))
    actor: Mapped[str] = mapped_column(String(36))
    action: Mapped[str] = mapped_column(String(80))
    created: Mapped[int] = mapped_column(BigInteger, index=True)


class AuthFlow(Base):
    __tablename__ = "auth_flows"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    expires: Mapped[int] = mapped_column(BigInteger)
    payload: Mapped[str] = mapped_column(Text)
