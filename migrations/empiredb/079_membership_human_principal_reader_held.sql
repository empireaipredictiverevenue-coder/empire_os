-- EmpireDB 079 — tenant-scoped, pseudonymous human-principal evidence reader.
-- PREPARED ONLY. DO NOT APPLY without separate founder approval.
-- Depends on 041 canonical membership and 078 legal reviewer role constraint.
-- Adds no LOGIN, user, membership, HMAC key, credential, writer, or grant.
BEGIN;

SET LOCAL statement_timeout='10s';
SET LOCAL lock_timeout='3s';
SET LOCAL ROLE empiredb_migrator;

DO $guard$
DECLARE
  role_constraint text;
  role_definition text;
BEGIN
  IF current_database() NOT IN ('empiredb','crm_membership_fixture') THEN
    RAISE EXCEPTION 'CRM079_WRONG_DATABASE';
  END IF;
  IF NOT EXISTS (
    SELECT 1 FROM pg_catalog.pg_roles
    WHERE rolname='empiredb_migrator'
      AND NOT rolcanlogin AND NOT rolsuper AND NOT rolbypassrls
      AND NOT rolcreatedb AND NOT rolcreaterole
      AND NOT rolinherit AND NOT rolreplication
  ) THEN RAISE EXCEPTION 'CRM079_UNSAFE_MIGRATOR'; END IF;
  IF EXISTS (
    SELECT 1 FROM pg_catalog.pg_roles privileged
    WHERE (privileged.rolsuper OR privileged.rolbypassrls
           OR privileged.rolcreatedb OR privileged.rolcreaterole
           OR privileged.rolreplication)
      AND pg_catalog.pg_has_role(
        'empiredb_migrator', privileged.oid, 'MEMBER'
      )
  ) THEN RAISE EXCEPTION 'CRM079_MIGRATOR_PRIVILEGED_ROLE_MEMBERSHIP'; END IF;
  IF to_regclass('public.empire_crm_tenant_memberships') IS NULL
     OR to_regprocedure('public.empire_crm_read_member(text,uuid)') IS NULL
  THEN RAISE EXCEPTION 'CRM079_MEMBERSHIP_041_REQUIRED'; END IF;
  IF NOT EXISTS (
    SELECT 1 FROM pg_catalog.pg_proc p
    WHERE p.oid=to_regprocedure('public.empire_crm_read_member(text,uuid)')
      AND p.prosecdef AND p.provolatile='s'
      AND pg_catalog.pg_get_userbyid(p.proowner)='empiredb_migrator'
  ) THEN RAISE EXCEPTION 'CRM079_UNEXPECTED_MEMBERSHIP_READER'; END IF;

  SELECT conname, pg_catalog.pg_get_constraintdef(oid)
    INTO role_constraint, role_definition
  FROM pg_catalog.pg_constraint
  WHERE conrelid='public.empire_crm_tenant_memberships'::regclass
    AND contype='c'
    AND pg_catalog.pg_get_constraintdef(oid) ILIKE '%role%'
    AND pg_catalog.pg_get_constraintdef(oid) ILIKE '%legal_identity_reviewer%';
  IF role_constraint IS DISTINCT FROM
     'empire_crm_tenant_memberships_role_check'
     OR role_definition NOT ILIKE '%owner%'
     OR role_definition NOT ILIKE '%viewer%' THEN
    RAISE EXCEPTION 'CRM079_MEMBERSHIP_078_REQUIRED';
  END IF;

  IF EXISTS (
    SELECT 1 FROM pg_catalog.pg_attribute
    WHERE attrelid='public.empire_crm_tenant_memberships'::regclass
      AND attname IN (
        'human_principal_hmac_sha256',
        'human_principal_evidence_ref',
        'human_principal_verified_at',
        'human_principal_verified_by',
        'human_principal_active'
      )
      AND attnum>0 AND NOT attisdropped
  ) OR to_regprocedure('public.empire_crm_read_human_principal(text,uuid)') IS NOT NULL
  THEN RAISE EXCEPTION 'CRM079_EXISTING_HUMAN_PRINCIPAL_REQUIRES_RECONCILIATION'; END IF;
END;
$guard$;

ALTER TABLE public.empire_crm_tenant_memberships
  ADD COLUMN human_principal_hmac_sha256 text,
  ADD COLUMN human_principal_evidence_ref text,
  ADD COLUMN human_principal_verified_at timestamptz,
  ADD COLUMN human_principal_verified_by text,
  ADD COLUMN human_principal_active boolean NOT NULL DEFAULT false;

ALTER TABLE public.empire_crm_tenant_memberships
  ADD CONSTRAINT empire_crm_human_principal_evidence_check
  CHECK (
    (
      human_principal_hmac_sha256 IS NULL
      AND human_principal_evidence_ref IS NULL
      AND human_principal_verified_at IS NULL
      AND human_principal_verified_by IS NULL
      AND human_principal_active IS FALSE
    )
    OR
    (
      human_principal_hmac_sha256 IS NOT NULL
      AND human_principal_hmac_sha256 ~ '^[a-f0-9]{64}
  );

-- A single active human principal cannot be attached to two accounts in one tenant.
-- HMAC keys are held by the trusted identity authority; never stored in this database.
CREATE UNIQUE INDEX empire_crm_active_human_principal_uq
  ON public.empire_crm_tenant_memberships
    (tenant_id, human_principal_hmac_sha256)
  WHERE human_principal_active IS TRUE;

CREATE FUNCTION public.empire_crm_read_human_principal(
  p_subject text, p_tenant uuid
)
RETURNS TABLE (
  subject text,
  tenant_id uuid,
  principal_id_hmac_sha256 text,
  evidence_ref text,
  verified_at timestamptz,
  verified_by text,
  active boolean
)
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = ''
AS $fn$
  SELECT m.subject, m.tenant_id, m.human_principal_hmac_sha256,
         m.human_principal_evidence_ref, m.human_principal_verified_at,
         m.human_principal_verified_by, m.human_principal_active
  FROM public.empire_crm_tenant_memberships m
  WHERE session_user = 'empire_crm_membership_login'
    AND m.subject = p_subject
    AND m.tenant_id = p_tenant
    AND EXISTS (
      SELECT 1
      FROM public.empire_crm_read_member(p_subject, p_tenant)
    )
    AND m.human_principal_active IS TRUE
    AND m.human_principal_hmac_sha256 ~ '^[a-f0-9]{64}$'
    AND m.human_principal_evidence_ref IS NOT NULL
    AND length(btrim(m.human_principal_evidence_ref)) BETWEEN 1 AND 1024
    AND m.human_principal_verified_at <= CURRENT_TIMESTAMP
    AND m.human_principal_verified_by <> m.subject
  LIMIT 1
$fn$;

REVOKE ALL ON FUNCTION public.empire_crm_read_human_principal(text,uuid)
  FROM PUBLIC;
COMMENT ON FUNCTION public.empire_crm_read_human_principal(text,uuid) IS
  'Narrow membership-login-only read of verified tenant human-principal HMAC and evidence provenance. No direct table grants or write authority.';
COMMENT ON COLUMN public.empire_crm_tenant_memberships.human_principal_hmac_sha256 IS
  'Pseudonymous HMAC-SHA256 from a separately protected first-party identity authority; HMAC key is never stored here.';
COMMENT ON COLUMN public.empire_crm_tenant_memberships.human_principal_evidence_ref IS
  'Immutable first-party human identity evidence reference; not client-supplied proof.';
COMMIT;

      AND human_principal_evidence_ref IS NOT NULL
      AND length(btrim(human_principal_evidence_ref)) BETWEEN 1 AND 1024
      AND human_principal_verified_at IS NOT NULL
      AND human_principal_verified_by IS NOT NULL
      AND human_principal_verified_by ~ '^[A-Za-z0-9:@._/-]{1,128}
  );

-- A single active human principal cannot be attached to two accounts in one tenant.
-- HMAC keys are held by the trusted identity authority; never stored in this database.
CREATE UNIQUE INDEX empire_crm_active_human_principal_uq
  ON public.empire_crm_tenant_memberships
    (tenant_id, human_principal_hmac_sha256)
  WHERE human_principal_active IS TRUE;

CREATE FUNCTION public.empire_crm_read_human_principal(
  p_subject text, p_tenant uuid
)
RETURNS TABLE (
  subject text,
  tenant_id uuid,
  principal_id_hmac_sha256 text,
  evidence_ref text,
  verified_at timestamptz,
  verified_by text,
  active boolean
)
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = ''
AS $fn$
  SELECT m.subject, m.tenant_id, m.human_principal_hmac_sha256,
         m.human_principal_evidence_ref, m.human_principal_verified_at,
         m.human_principal_verified_by, m.human_principal_active
  FROM public.empire_crm_tenant_memberships m
  WHERE session_user = 'empire_crm_membership_login'
    AND m.subject = p_subject
    AND m.tenant_id = p_tenant
    AND EXISTS (
      SELECT 1
      FROM public.empire_crm_read_member(p_subject, p_tenant)
    )
    AND m.human_principal_active IS TRUE
    AND m.human_principal_hmac_sha256 ~ '^[a-f0-9]{64}$'
    AND m.human_principal_evidence_ref IS NOT NULL
    AND length(btrim(m.human_principal_evidence_ref)) BETWEEN 1 AND 1024
    AND m.human_principal_verified_at <= CURRENT_TIMESTAMP
    AND m.human_principal_verified_by <> m.subject
  LIMIT 1
$fn$;

REVOKE ALL ON FUNCTION public.empire_crm_read_human_principal(text,uuid)
  FROM PUBLIC;
COMMENT ON FUNCTION public.empire_crm_read_human_principal(text,uuid) IS
  'Narrow membership-login-only read of verified tenant human-principal HMAC and evidence provenance. No direct table grants or write authority.';
COMMENT ON COLUMN public.empire_crm_tenant_memberships.human_principal_hmac_sha256 IS
  'Pseudonymous HMAC-SHA256 from a separately protected first-party identity authority; HMAC key is never stored here.';
COMMENT ON COLUMN public.empire_crm_tenant_memberships.human_principal_evidence_ref IS
  'Immutable first-party human identity evidence reference; not client-supplied proof.';
COMMIT;

      AND human_principal_verified_by <> subject
    )
  );

-- A single active human principal cannot be attached to two accounts in one tenant.
-- HMAC keys are held by the trusted identity authority; never stored in this database.
CREATE UNIQUE INDEX empire_crm_active_human_principal_uq
  ON public.empire_crm_tenant_memberships
    (tenant_id, human_principal_hmac_sha256)
  WHERE human_principal_active IS TRUE;

CREATE FUNCTION public.empire_crm_read_human_principal(
  p_subject text, p_tenant uuid
)
RETURNS TABLE (
  subject text,
  tenant_id uuid,
  principal_id_hmac_sha256 text,
  evidence_ref text,
  verified_at timestamptz,
  verified_by text,
  active boolean
)
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = ''
AS $fn$
  SELECT m.subject, m.tenant_id, m.human_principal_hmac_sha256,
         m.human_principal_evidence_ref, m.human_principal_verified_at,
         m.human_principal_verified_by, m.human_principal_active
  FROM public.empire_crm_tenant_memberships m
  WHERE session_user = 'empire_crm_membership_login'
    AND m.subject = p_subject
    AND m.tenant_id = p_tenant
    AND EXISTS (
      SELECT 1
      FROM public.empire_crm_read_member(p_subject, p_tenant)
    )
    AND m.human_principal_active IS TRUE
    AND m.human_principal_hmac_sha256 ~ '^[a-f0-9]{64}$'
    AND m.human_principal_evidence_ref IS NOT NULL
    AND length(btrim(m.human_principal_evidence_ref)) BETWEEN 1 AND 1024
    AND m.human_principal_verified_at <= CURRENT_TIMESTAMP
    AND m.human_principal_verified_by <> m.subject
  LIMIT 1
$fn$;

REVOKE ALL ON FUNCTION public.empire_crm_read_human_principal(text,uuid)
  FROM PUBLIC;
COMMENT ON FUNCTION public.empire_crm_read_human_principal(text,uuid) IS
  'Narrow membership-login-only read of verified tenant human-principal HMAC and evidence provenance. No direct table grants or write authority.';
COMMENT ON COLUMN public.empire_crm_tenant_memberships.human_principal_hmac_sha256 IS
  'Pseudonymous HMAC-SHA256 from a separately protected first-party identity authority; HMAC key is never stored here.';
COMMENT ON COLUMN public.empire_crm_tenant_memberships.human_principal_evidence_ref IS
  'Immutable first-party human identity evidence reference; not client-supplied proof.';
COMMIT;
