-- EmpireDB 078 — dedicated tenant-scoped legal identity reviewer permission.
-- PREPARED ONLY. DO NOT APPLY without separate founder approval.
-- Requires CRM membership authority 041; no users, memberships, credentials,
-- LOGIN roles, key material or grants are created or changed.
BEGIN;

SET LOCAL statement_timeout='10s';
SET LOCAL lock_timeout='3s';

DO $guard$
DECLARE
  role_constraint text;
  role_definition text;
BEGIN
  IF current_database() NOT IN ('empiredb','crm_membership_fixture') THEN
    RAISE EXCEPTION 'CRM078_WRONG_DATABASE';
  END IF;
  IF NOT EXISTS (
    SELECT 1 FROM pg_catalog.pg_roles
    WHERE rolname='empiredb_migrator'
      AND NOT rolcanlogin AND NOT rolsuper AND NOT rolbypassrls
      AND NOT rolcreatedb AND NOT rolcreaterole
      AND NOT rolinherit AND NOT rolreplication
  ) THEN RAISE EXCEPTION 'CRM078_UNSAFE_MIGRATOR'; END IF;
  IF EXISTS (
    SELECT 1 FROM pg_catalog.pg_roles privileged
    WHERE (privileged.rolsuper OR privileged.rolbypassrls
           OR privileged.rolcreatedb OR privileged.rolcreaterole
           OR privileged.rolreplication)
      AND pg_catalog.pg_has_role(
        'empiredb_migrator', privileged.oid, 'MEMBER'
      )
  ) THEN RAISE EXCEPTION 'CRM078_MIGRATOR_PRIVILEGED_ROLE_MEMBERSHIP'; END IF;
  IF to_regclass('public.empire_crm_tenant_memberships') IS NULL THEN
    RAISE EXCEPTION 'CRM078_MEMBERSHIP_041_REQUIRED';
  END IF;
  SELECT conname, pg_catalog.pg_get_constraintdef(oid)
    INTO role_constraint, role_definition
  FROM pg_catalog.pg_constraint
  WHERE conrelid='public.empire_crm_tenant_memberships'::regclass
    AND contype='c'
    AND pg_catalog.pg_get_constraintdef(oid) ILIKE '%role%'
    AND pg_catalog.pg_get_constraintdef(oid) ILIKE '%owner%'
    AND pg_catalog.pg_get_constraintdef(oid) ILIKE '%viewer%';
  IF role_constraint IS DISTINCT FROM
     'empire_crm_tenant_memberships_role_check'
     OR role_definition NOT ILIKE '%owner%'
     OR role_definition NOT ILIKE '%admin%'
     OR role_definition NOT ILIKE '%operator%'
     OR role_definition NOT ILIKE '%analyst%'
     OR role_definition NOT ILIKE '%viewer%'
     OR role_definition ILIKE '%legal_identity_reviewer%' THEN
    RAISE EXCEPTION 'CRM078_UNEXPECTED_MEMBERSHIP_ROLE_CONSTRAINT';
  END IF;
END;
$guard$;

SET LOCAL ROLE empiredb_migrator;
DO $rows$
BEGIN
  IF EXISTS (
    SELECT 1 FROM public.empire_crm_tenant_memberships
    WHERE role='legal_identity_reviewer'
  ) THEN
    RAISE EXCEPTION 'CRM078_EXISTING_LEGAL_REVIEWER_ROWS_REQUIRE_RECONCILIATION';
  END IF;
END;
$rows$;

ALTER TABLE public.empire_crm_tenant_memberships
  DROP CONSTRAINT empire_crm_tenant_memberships_role_check;
ALTER TABLE public.empire_crm_tenant_memberships
  ADD CONSTRAINT empire_crm_tenant_memberships_role_check
  CHECK (role IN (
    'owner','admin','operator','analyst','viewer',
    'legal_identity_reviewer'
  ));

COMMENT ON CONSTRAINT empire_crm_tenant_memberships_role_check
ON public.empire_crm_tenant_memberships IS
  'Legal identity reviewers have only buyer_entity_contracting_binding; this role grants no CRM read, admin, membership-management or operational permission.';

RESET ROLE;
COMMIT;
