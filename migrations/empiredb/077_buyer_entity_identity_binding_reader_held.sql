-- EmpireDB 077 — canonical tenant-scoped buyer -> legal contracting entity reader.
-- PREPARED ONLY. DO NOT APPLY without explicit founder migration approval.
-- Depends on the trusted tenant resolver and CRM prospect boundary from 040/076.
-- No evidence writer, backfill, login provisioning or customer authority is created.
BEGIN;

SET LOCAL statement_timeout='10s';
SET LOCAL lock_timeout='3s';

DO $guard$
BEGIN
 IF current_database() NOT IN ('empiredb','crm_release_fixture') THEN
   RAISE EXCEPTION 'CRM077_WRONG_DATABASE';
 END IF;
 IF NOT EXISTS (
   SELECT 1 FROM pg_catalog.pg_roles
   WHERE rolname='empiredb_migrator' AND NOT rolcanlogin
     AND NOT rolsuper AND NOT rolbypassrls
     AND NOT rolcreatedb AND NOT rolcreaterole
     AND NOT rolinherit AND NOT rolreplication
 ) THEN RAISE EXCEPTION 'CRM077_UNSAFE_MIGRATOR'; END IF;
 IF EXISTS (
   SELECT 1 FROM pg_catalog.pg_roles privileged
   WHERE (privileged.rolsuper OR privileged.rolbypassrls
          OR privileged.rolcreatedb OR privileged.rolcreaterole
          OR privileged.rolreplication)
     AND pg_catalog.pg_has_role(
       'empiredb_migrator', privileged.oid, 'MEMBER'
     )
 ) THEN RAISE EXCEPTION 'CRM077_MIGRATOR_PRIVILEGED_ROLE_MEMBERSHIP'; END IF;
 IF NOT EXISTS (
   SELECT 1 FROM pg_catalog.pg_roles
   WHERE rolname='empire_revenue_crm_reader'
     AND NOT rolcanlogin AND NOT rolsuper AND NOT rolbypassrls
     AND NOT rolcreatedb AND NOT rolcreaterole AND NOT rolinherit
 ) THEN RAISE EXCEPTION 'CRM077_UNSAFE_READER_ROLE'; END IF;
 IF to_regprocedure('public.empire_current_tenant_id()') IS NULL
    OR to_regprocedure('public.empire_crm_prospect_binding_evidence(uuid)') IS NULL
 THEN RAISE EXCEPTION 'CRM077_TRUSTED_TENANT_AND_CRM076_BOUNDARY_REQUIRED'; END IF;
 IF NOT EXISTS (
   SELECT 1 FROM pg_catalog.pg_proc p
   JOIN pg_catalog.pg_roles owner ON owner.oid=p.proowner
   WHERE p.oid=to_regprocedure('public.empire_crm_prospect_binding_evidence(uuid)')
     AND p.prosecdef IS TRUE AND p.provolatile='s'
     AND owner.rolname='empiredb_migrator'
 ) THEN RAISE EXCEPTION 'CRM077_CRM076_OWNER_CONTRACT_REQUIRED'; END IF;
 IF to_regclass('public.buyers') IS NULL
    OR to_regclass('public.business_entities') IS NULL
    OR to_regclass('public.tenant_business_entity_bindings') IS NULL
 THEN RAISE EXCEPTION 'CRM077_CANONICAL_IDENTITY_SOURCES_REQUIRED'; END IF;
 IF NOT has_table_privilege('empiredb_migrator','public.buyers','SELECT')
    OR NOT has_table_privilege('empiredb_migrator','public.tenant_business_entity_bindings','SELECT')
 THEN RAISE EXCEPTION 'CRM077_MIGRATOR_SOURCE_READ_PRIVILEGES_REQUIRED'; END IF;
 IF has_table_privilege('empire_revenue_crm_reader','public.tenant_business_entity_bindings','SELECT')
 THEN RAISE EXCEPTION 'CRM077_READER_MUST_NOT_ACCESS_RAW_TENANT_BINDINGS'; END IF;
 IF to_regclass('public.buyer_entity_identity_bindings') IS NOT NULL
    OR to_regprocedure('public.empire_crm_buyer_entity_identity_binding(uuid)') IS NOT NULL
 THEN RAISE EXCEPTION 'CRM077_OBJECT_ALREADY_EXISTS_RECONCILE'; END IF;
END;
$guard$;

SET LOCAL ROLE empiredb_migrator;

CREATE TABLE public.buyer_entity_identity_bindings (
 tenant_id uuid NOT NULL,
 buyer_id uuid NOT NULL REFERENCES public.buyers(id) ON DELETE RESTRICT,
 entity_id uuid NOT NULL REFERENCES public.business_entities(id) ON DELETE RESTRICT,
 relationship_kind text NOT NULL CHECK (relationship_kind='contracting_entity'),
 verification_state text NOT NULL DEFAULT 'pending'
   CHECK (verification_state IN ('pending','verified','rejected','revoked')),
 evidence_ref text NOT NULL CHECK (length(btrim(evidence_ref)) > 0),
 verified_at timestamptz,
 verified_by text,
 valid_from timestamptz NOT NULL DEFAULT now(),
 valid_until timestamptz,
 active boolean NOT NULL DEFAULT true,
 created_at timestamptz NOT NULL DEFAULT now(),
 CONSTRAINT buyer_entity_identity_bindings_pk
   PRIMARY KEY (tenant_id,buyer_id,entity_id,relationship_kind),
 CONSTRAINT buyer_entity_identity_bindings_validity_check
   CHECK (valid_until IS NULL OR valid_until > valid_from),
 CONSTRAINT buyer_entity_identity_bindings_verification_check
   CHECK (
     verification_state <> 'verified'
     OR (verified_at IS NOT NULL AND verified_by IS NOT NULL
         AND length(btrim(verified_by)) > 0)
   )
);

-- One current verified legal contracting entity per tenant/buyer.
-- The read function independently rechecks uniqueness and tenant/entity scope.
CREATE UNIQUE INDEX buyer_entity_identity_bindings_one_verified_current
 ON public.buyer_entity_identity_bindings(tenant_id,buyer_id)
 WHERE active IS TRUE
   AND verification_state='verified'
   AND relationship_kind='contracting_entity';

REVOKE ALL ON TABLE public.buyer_entity_identity_bindings
 FROM PUBLIC, empiredb_app, empiredb_readonly, empiredb_tenant_reader,
      empire_revenue_crm_reader;

CREATE FUNCTION public.empire_crm_buyer_entity_identity_binding(p_buyer_id uuid)
RETURNS TABLE (
 tenant_id uuid,
 buyer_id uuid,
 entity_id uuid,
 relationship_kind text,
 evidence_ref text,
 verified_at timestamptz,
 verified_by text
)
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = ''
AS $function$
 SELECT
   public.empire_current_tenant_id(),
   b.id,
   identity_binding.entity_id,
   identity_binding.relationship_kind,
   identity_binding.evidence_ref,
   identity_binding.verified_at,
   identity_binding.verified_by
 FROM public.buyers b
 JOIN public.buyer_entity_identity_bindings identity_binding
   ON identity_binding.buyer_id=b.id
  AND identity_binding.tenant_id=public.empire_current_tenant_id()
 JOIN public.tenant_business_entity_bindings tenant_binding
   ON tenant_binding.tenant_id=public.empire_current_tenant_id()
  AND tenant_binding.entity_id=identity_binding.entity_id
 WHERE p_buyer_id IS NOT NULL
   AND public.empire_current_tenant_id() IS NOT NULL
   AND b.id=p_buyer_id
   AND b.org_id=public.empire_current_tenant_id()
   AND identity_binding.relationship_kind='contracting_entity'
   AND identity_binding.verification_state='verified'
   AND identity_binding.active IS TRUE
   AND identity_binding.evidence_ref IS NOT NULL
   AND length(btrim(identity_binding.evidence_ref)) > 0
   AND identity_binding.verified_at IS NOT NULL
   AND identity_binding.verified_at <= CURRENT_TIMESTAMP
   AND identity_binding.verified_by IS NOT NULL
   AND length(btrim(identity_binding.verified_by)) > 0
   AND identity_binding.valid_from <= CURRENT_TIMESTAMP
   AND (identity_binding.valid_until IS NULL
        OR identity_binding.valid_until > CURRENT_TIMESTAMP)
   AND tenant_binding.active IS TRUE
   AND tenant_binding.evidence_ref IS NOT NULL
   AND length(btrim(tenant_binding.evidence_ref)) > 0
   AND tenant_binding.valid_from <= CURRENT_TIMESTAMP
   AND (tenant_binding.valid_until IS NULL
        OR tenant_binding.valid_until > CURRENT_TIMESTAMP)
   AND (
     SELECT count(*)
     FROM public.buyer_entity_identity_bindings exact_identity
     WHERE exact_identity.tenant_id=public.empire_current_tenant_id()
       AND exact_identity.buyer_id=p_buyer_id
       AND exact_identity.relationship_kind='contracting_entity'
       AND exact_identity.verification_state='verified'
       AND exact_identity.active IS TRUE
       AND exact_identity.valid_from <= CURRENT_TIMESTAMP
       AND (exact_identity.valid_until IS NULL
            OR exact_identity.valid_until > CURRENT_TIMESTAMP)
   ) = 1
   AND (
     SELECT count(*)
     FROM public.tenant_business_entity_bindings exact_tenant_binding
     WHERE exact_tenant_binding.tenant_id=public.empire_current_tenant_id()
       AND exact_tenant_binding.entity_id=identity_binding.entity_id
       AND exact_tenant_binding.active IS TRUE
       AND exact_tenant_binding.evidence_ref IS NOT NULL
       AND length(btrim(exact_tenant_binding.evidence_ref)) > 0
       AND exact_tenant_binding.valid_from <= CURRENT_TIMESTAMP
       AND (exact_tenant_binding.valid_until IS NULL
            OR exact_tenant_binding.valid_until > CURRENT_TIMESTAMP)
   ) = 1
$function$;

REVOKE ALL ON FUNCTION
 public.empire_crm_buyer_entity_identity_binding(uuid)
 FROM PUBLIC, empiredb_app;
GRANT EXECUTE ON FUNCTION
 public.empire_crm_buyer_entity_identity_binding(uuid)
 TO empire_revenue_crm_reader;

COMMENT ON TABLE public.buyer_entity_identity_bindings IS
 'Held canonical buyer-to-legal-contracting-entity relationship. Rows are not evidence-verified by schema presence; only a separately controlled verifier may admit verified records. No customer mandate or diagnostic authority is implied.';
COMMENT ON FUNCTION public.empire_crm_buyer_entity_identity_binding(uuid) IS
 'Read-only authenticated-tenant projection. Requires buyer.org_id, one current verified contracting-entity binding and one current tenant/entity scope binding. Does not expose raw binding tables or grant customer diagnostic authority.';

COMMIT;