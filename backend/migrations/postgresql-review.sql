BEGIN;

CREATE TABLE loreact_alembic_version (
    version_num VARCHAR(32) NOT NULL, 
    CONSTRAINT loreact_alembic_version_pkc PRIMARY KEY (version_num)
);

-- Running upgrade  -> 0001_identity

CREATE SCHEMA IF NOT EXISTS loreact_private;

REVOKE ALL ON SCHEMA loreact_private FROM PUBLIC;

DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
                REVOKE ALL ON SCHEMA loreact_private FROM anon;
            END IF;
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
                REVOKE ALL ON SCHEMA loreact_private FROM authenticated;
            END IF;
        END $$;

CREATE TABLE loreact_private.loreact_profiles (
    id VARCHAR(36) NOT NULL, 
    email VARCHAR(320) NOT NULL, 
    name VARCHAR(80) NOT NULL, 
    job_title VARCHAR(80) NOT NULL, 
    theme VARCHAR(8) NOT NULL, 
    notifications BOOLEAN NOT NULL, 
    created_at BIGINT NOT NULL, 
    policy_version VARCHAR(120) NOT NULL, 
    policy_accepted_at BIGINT, 
    deletion_requested_at BIGINT, 
    deletion_started_at BIGINT, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_profile_theme CHECK (theme IN ('light', 'dark'))
);

CREATE TABLE loreact_private.loreact_sessions (
    digest VARCHAR(64) NOT NULL, 
    user_id VARCHAR(36) NOT NULL, 
    token_ciphertext TEXT NOT NULL, 
    csrf_digest VARCHAR(64) NOT NULL, 
    expires_at BIGINT NOT NULL, 
    PRIMARY KEY (digest), 
    FOREIGN KEY(user_id) REFERENCES loreact_private.loreact_profiles (id) ON DELETE CASCADE
);

CREATE INDEX ix_loreact_private_loreact_sessions_user_id ON loreact_private.loreact_sessions (user_id);

CREATE INDEX ix_loreact_private_loreact_sessions_expires_at ON loreact_private.loreact_sessions (expires_at);

CREATE TABLE loreact_private.loreact_rate_windows (
    key VARCHAR(64) NOT NULL, 
    bucket BIGINT NOT NULL, 
    hits INTEGER NOT NULL, 
    PRIMARY KEY (key, bucket)
);

CREATE INDEX ix_loreact_private_loreact_rate_windows_bucket ON loreact_private.loreact_rate_windows (bucket);

REVOKE ALL ON ALL TABLES IN SCHEMA loreact_private FROM PUBLIC;

DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
                REVOKE ALL ON ALL TABLES IN SCHEMA loreact_private FROM anon;
            END IF;
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
                REVOKE ALL ON ALL TABLES IN SCHEMA loreact_private FROM authenticated;
            END IF;
        END $$;

INSERT INTO loreact_alembic_version (version_num) VALUES ('0001_identity') RETURNING loreact_alembic_version.version_num;

-- Running upgrade 0001_identity -> 0002_workspace

CREATE TABLE loreact_private.organizations (
    id VARCHAR(36) NOT NULL, 
    name VARCHAR(80) NOT NULL, 
    industry VARCHAR(80) NOT NULL, 
    code VARCHAR(6) NOT NULL, 
    owner VARCHAR(36) NOT NULL, 
    version INTEGER NOT NULL, 
    locked BOOLEAN NOT NULL, 
    PRIMARY KEY (id), 
    UNIQUE (code), 
    FOREIGN KEY(owner) REFERENCES loreact_private.loreact_profiles (id)
);

CREATE TABLE loreact_private.memberships (
    org VARCHAR(36) NOT NULL, 
    "user" VARCHAR(36) NOT NULL, 
    role VARCHAR(12) NOT NULL, 
    PRIMARY KEY (org, "user"), 
    CONSTRAINT ck_member_role CHECK (role IN ('Admin','Expert','Employee')), 
    FOREIGN KEY(org) REFERENCES loreact_private.organizations (id) ON DELETE CASCADE, 
    FOREIGN KEY("user") REFERENCES loreact_private.loreact_profiles (id) ON DELETE CASCADE
);

CREATE TABLE loreact_private.invitations (
    org VARCHAR(36) NOT NULL, 
    email VARCHAR(320) NOT NULL, 
    role VARCHAR(12) NOT NULL, 
    expires BIGINT NOT NULL, 
    PRIMARY KEY (org, email), 
    FOREIGN KEY(org) REFERENCES loreact_private.organizations (id) ON DELETE CASCADE
);

CREATE TABLE loreact_private.work_items (
    org VARCHAR(36) NOT NULL, 
    id VARCHAR(36) NOT NULL, 
    kind VARCHAR(20) NOT NULL, 
    author VARCHAR(36) NOT NULL, 
    created BIGINT NOT NULL, 
    data TEXT NOT NULL, 
    PRIMARY KEY (org, id), 
    FOREIGN KEY(org) REFERENCES loreact_private.organizations (id) ON DELETE CASCADE
);

CREATE TABLE loreact_private.org_audit (
    org VARCHAR(36) NOT NULL, 
    version INTEGER NOT NULL, 
    actor VARCHAR(36) NOT NULL, 
    event VARCHAR(80) NOT NULL, 
    target VARCHAR(320) NOT NULL, 
    created BIGINT NOT NULL, 
    PRIMARY KEY (org, version), 
    FOREIGN KEY(org) REFERENCES loreact_private.organizations (id) ON DELETE CASCADE
);

REVOKE ALL ON ALL TABLES IN SCHEMA loreact_private FROM PUBLIC;

DO $$ BEGIN
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
                    REVOKE ALL ON ALL TABLES IN SCHEMA loreact_private FROM anon;
                END IF;
            END $$;

DO $$ BEGIN
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
                    REVOKE ALL ON ALL TABLES IN SCHEMA loreact_private FROM authenticated;
                END IF;
            END $$;

UPDATE loreact_alembic_version SET version_num='0002_workspace' WHERE loreact_alembic_version.version_num = '0001_identity';

-- Running upgrade 0002_workspace -> 0003_operations

ALTER TABLE loreact_private.loreact_sessions ADD COLUMN staff_until BIGINT;

CREATE TABLE loreact_private.support_cases (
    id VARCHAR(36) NOT NULL, 
    org VARCHAR(36) NOT NULL, 
    category VARCHAR(32) NOT NULL, 
    state VARCHAR(16) NOT NULL, 
    handler VARCHAR(36), 
    outcome VARCHAR(50), 
    created BIGINT NOT NULL, 
    updated BIGINT NOT NULL, 
    version INTEGER NOT NULL, 
    open_key VARCHAR(80), 
    PRIMARY KEY (id), 
    CONSTRAINT ck_support_state CHECK (state IN ('Open','In review','Escalated','Resolved')), 
    FOREIGN KEY(org) REFERENCES loreact_private.organizations (id), 
    UNIQUE (open_key)
);

CREATE TABLE loreact_private.support_events (
    id VARCHAR(36) NOT NULL, 
    ticket VARCHAR(36), 
    actor VARCHAR(36) NOT NULL, 
    action VARCHAR(80) NOT NULL, 
    created BIGINT NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(ticket) REFERENCES loreact_private.support_cases (id)
);

CREATE INDEX ix_support_org ON loreact_private.support_cases (org);

CREATE INDEX ix_support_time ON loreact_private.support_events (created);

REVOKE ALL ON loreact_private.support_cases, loreact_private.support_events FROM PUBLIC;

DO $$ BEGIN
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
                    REVOKE ALL ON loreact_private.support_cases, loreact_private.support_events FROM anon;
                END IF;
            END $$;

DO $$ BEGIN
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
                    REVOKE ALL ON loreact_private.support_cases, loreact_private.support_events FROM authenticated;
                END IF;
            END $$;

UPDATE loreact_alembic_version SET version_num='0003_operations' WHERE loreact_alembic_version.version_num = '0002_workspace';

-- Running upgrade 0003_operations -> 0004_workflows

ALTER TABLE loreact_private.loreact_profiles ADD COLUMN factor TEXT;

ALTER TABLE loreact_private.loreact_profiles ADD COLUMN pending_factor TEXT;

ALTER TABLE loreact_private.loreact_profiles ADD COLUMN used_step BIGINT;

ALTER TABLE loreact_private.loreact_profiles ADD COLUMN recovery TEXT;

ALTER TABLE loreact_private.organizations ADD COLUMN preferences TEXT;

ALTER TABLE loreact_private.memberships ADD COLUMN preferences TEXT;

UPDATE loreact_alembic_version SET version_num='0004_workflows' WHERE loreact_alembic_version.version_num = '0003_operations';

COMMIT;

