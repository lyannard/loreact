"""Phase 1 identity foundation; private schema in PostgreSQL.

Revision ID: 0001_identity
"""
from alembic import op
import sqlalchemy as sa

revision = '0001_identity'
down_revision = None
branch_labels = None
depends_on = None


def schema_name():
    return 'loreact_private' if op.get_context().dialect.name == 'postgresql' else None


def upgrade():
    schema = schema_name()
    if schema:
        op.execute('CREATE SCHEMA IF NOT EXISTS loreact_private')
        op.execute('REVOKE ALL ON SCHEMA loreact_private FROM PUBLIC')
        # Hosted Supabase may have these roles; ordinary PostgreSQL need not.
        op.execute("""DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
                REVOKE ALL ON SCHEMA loreact_private FROM anon;
            END IF;
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
                REVOKE ALL ON SCHEMA loreact_private FROM authenticated;
            END IF;
        END $$""")
    profile_ref = f'{schema}.loreact_profiles.id' if schema else 'loreact_profiles.id'
    op.create_table(
        'loreact_profiles',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('email', sa.String(320), nullable=False),
        sa.Column('name', sa.String(80), nullable=False),
        sa.Column('job_title', sa.String(80), nullable=False),
        sa.Column('theme', sa.String(8), nullable=False),
        sa.Column('notifications', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.BigInteger(), nullable=False),
        sa.Column('policy_version', sa.String(120), nullable=False),
        sa.Column('policy_accepted_at', sa.BigInteger(), nullable=True),
        sa.Column('deletion_requested_at', sa.BigInteger(), nullable=True),
        sa.Column('deletion_started_at', sa.BigInteger(), nullable=True),
        sa.CheckConstraint("theme IN ('light', 'dark')", name='ck_profile_theme'),
        schema=schema,
    )
    op.create_table(
        'loreact_sessions',
        sa.Column('digest', sa.String(64), primary_key=True),
        sa.Column('user_id', sa.String(36), sa.ForeignKey(profile_ref, ondelete='CASCADE'), nullable=False),
        sa.Column('token_ciphertext', sa.Text(), nullable=False),
        sa.Column('csrf_digest', sa.String(64), nullable=False),
        sa.Column('expires_at', sa.BigInteger(), nullable=False),
        schema=schema,
    )
    op.create_index('ix_loreact_private_loreact_sessions_user_id', 'loreact_sessions', ['user_id'], schema=schema)
    op.create_index('ix_loreact_private_loreact_sessions_expires_at', 'loreact_sessions', ['expires_at'], schema=schema)
    op.create_table(
        'loreact_rate_windows',
        sa.Column('key', sa.String(64), primary_key=True),
        sa.Column('bucket', sa.BigInteger(), primary_key=True),
        sa.Column('hits', sa.Integer(), nullable=False),
        schema=schema,
    )
    op.create_index('ix_loreact_private_loreact_rate_windows_bucket', 'loreact_rate_windows', ['bucket'], schema=schema)
    if schema:
        op.execute('REVOKE ALL ON ALL TABLES IN SCHEMA loreact_private FROM PUBLIC')
        op.execute("""DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
                REVOKE ALL ON ALL TABLES IN SCHEMA loreact_private FROM anon;
            END IF;
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
                REVOKE ALL ON ALL TABLES IN SCHEMA loreact_private FROM authenticated;
            END IF;
        END $$""")


def downgrade():
    schema = schema_name()
    op.drop_table('loreact_rate_windows', schema=schema)
    op.drop_table('loreact_sessions', schema=schema)
    op.drop_table('loreact_profiles', schema=schema)
    # Leave the private schema itself in place; it may contain operator-owned objects.
