-- EmpireDB 076 — minimal CRM prospect-to-tenant binding evidence reader.
-- PREPARED ONLY. DO NOT APPLY without explicit founder migration approval.
-- Returns one canonical relationship only when exactly one active, evidenced
-- prospect/entity/tenant binding exists. It never exposes the raw binding table.
BEGIN;

SET LOCAL statement_timeout='10s';
SET LOCAL lock_timeout='3s';

DO $guard$
BEGIN
 IF current_database() NOT IN ('empiredb','crm_release_fixture') THEN
   RAISE EXCEPTION 'CRM076_WRONG_DATABASE';
 END IF;
 IF NOT EXISTS (
   SELECT 1 FROM pg_catalog.pg_roles
   WHERE rolname='empiredb_migrator' AND NOT rolcanlogin
     AND NOT rolsuper AND NOT rolbypassrls
     AND NOT rolcreatedb AND NOT rolcreaterole
     AND NOT rolinherit AND NOT rolreplication
 ) THEN RAISE EXCEPTION 'CRM076_UNSAFE_MIGRATOR'; END IF;
 IF EXISTS (
   SELECT 1 FROM pg_catalog.pg_roles privileged
   WHERE (privileged.rolsuper OR privileged.rolbypassrls
          OR privileged.rolcreatedb OR privileged.rolcreaterole
          OR privileged.rolreplication)
     AND pg_catalog.pg_has_role(
       'empiredb_migrator', privileged.oid, 'MEMBER'
     )
 ) THEN RAISE EXCEPTION 'CRM076_MIGRATOR_PRIVILEGED_ROLE_MEMBERSHIP'; END IF;
 IF NOT EXISTS (
   SELECT 1 FROM pg_catalog.pg_roles
   WHERE rolname='empire_revenue_crm_reader'
     AND NOT rolcanlogin AND NOT rolsuper AND NOT rolbypassrls
     AND NOT rolcreatedb AND NOT rolcreaterole AND NOT rolinherit
 ) THEN RAISE EXCEPTION 'CRM076_UNSAFE_READER_ROLE'; END IF;
 IF to_regprocedure('public.empire_current_tenant_id()') IS NULL
    OR to_regprocedure('public.empire_crm_prospect_authorized(uuid)') IS NULL
 THEN RAISE EXCEPTION 'CRM076_EXISTING_TENANT_CRM_BOUNDARY_REQUIRED'; END IF;
 IF to_regclass('public.prospect_entity_links') IS NULL
    OR to_regclass('public.tenant_business_entity_bindings') IS NULL
 THEN RAISE EXCEPTION 'CRM076_CANONICAL_BINDING_SOURCES_REQUIRED'; END IF;
 IF NOT EXISTS (
   SELECT 1 FROM pg_catalog.pg_proc p
   JOIN pg_catalog.pg_roles owner ON owner.oid=p.proowner
   WHERE p.oid=to_regprocedure('public.empire_crm_prospect_authorized(uuid)')
     AND p.prosecdef IS TRUE AND p.provolatile='s'
     AND owner.rolname='empiredb_migrator'
 ) THEN RAISE EXCEPTION 'CRM076_TRUSTED_PROSPECT_AUTHORIZER_REQUIRED'; END IF;
 IF NOT has_table_privilege('empiredb_migrator','public.prospect_entity_links','SELECT')
    OR NOT has_table_privilege('empiredb_migrator','public.tenant_business_entity_bindings','SELECT')
 THEN RAISE EXCEPTION 'CRM076_MIGRATOR_SOURCE_READ_PRIVILEGES_REQUIRED'; END IF;
 IF has_table_privilege('empire_revenue_crm_reader','public.prospect_entity_links','SELECT')
    OR has_table_privilege('empire_revenue_crm_reader','public.tenant_business_entity_bindings','SELECT')
 THEN RAISE EXCEPTION 'CRM076_READER_MUST_NOT_ACCESS_RAW_BINDING_TABLES'; END IF;
 IF to_regprocedure('public.empire_crm_prospect_binding_evidence(uuid)') IS NOT NULL
 THEN RAISE EXCEPTION 'CRM076_FUNCTION_ALREADY_EXISTS_RECONCILE'; END IF;
END;
$guard$;

SET LOCAL ROLE empiredb_migrator;

CREATE FUNCTION public.empire_crm_prospect_binding_evidence(p_prospect_id uuid)
RETURNS TABLE (
 tenant_id uuid,
 prospect_id uuid,
 entity_id uuid,
 binding_kind text,
 binding_evidence_ref text
)
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = ''
AS $function$
 SELECT
   public.empire_current_tenant_id(),
   p_prospect_id,
   link.entity_id,
   binding.binding_kind,
   binding.evidence_ref
 FROM public.prospect_entity_links link
 JOIN public.tenant_business_entity_bindings binding
   ON binding.entity_id=link.entity_id
 WHERE p_prospect_id IS NOT NULL
   AND public.empire_current_tenant_id() IS NOT NULL
   AND public.empire_crm_prospect_authorized(p_prospect_id) IS TRUE
   AND link.prospect_id=p_prospect_id
   AND link.active IS TRUE
   AND link.evidence IS NOT NULL
   AND link.evidence <> '{}'::jsonb
   AND binding.tenant_id=public.empire_current_tenant_id()
   AND binding.active IS TRUE
   AND binding.binding_kind IN ('owned','managed','customer','prospect')
   AND binding.evidence_ref IS NOT NULL
   AND length(btrim(binding.evidence_ref)) > 0
   AND binding.valid_from <= CURRENT_TIMESTAMP
   AND (binding.valid_until IS NULL OR binding.valid_until>CURRENT_TIMESTAMP)
   AND (
     SELECT count(*)
     FROM public.prospect_entity_links exact_link
     JOIN public.tenant_business_entity_bindings exact_binding
       ON exact_binding.entity_id=exact_link.entity_id
     WHERE exact_link.prospect_id=p_prospect_id
       AND exact_link.active IS TRUE
       AND exact_link.evidence IS NOT NULL
       AND exact_link.evidence <> '{}'::jsonb
       AND exact_binding.tenant_id=public.empire_current_tenant_id()
       AND exact_binding.active IS TRUE
       AND exact_binding.binding_kind IN ('owned','managed','customer','prospect')
       AND exact_binding.evidence_ref IS NOT NULL
       AND length(btrim(exact_binding.evidence_ref)) > 0
       AND exact_binding.valid_from <= CURRENT_TIMESTAMP
       AND (exact_binding.valid_until IS NULL OR exact_binding.valid_until>CURRENT_TIMESTAMP)
   ) = 1
$function$;

REVOKE ALL ON FUNCTION
 public.empire_crm_prospect_binding_evidence(uuid)
 FROM PUBLIC, empiredb_app;
GRANT EXECUTE ON FUNCTION
 public.empire_crm_prospect_binding_evidence(uuid)
 TO empire_revenue_crm_reader;

COMMENT ON FUNCTION
 public.empire_crm_prospect_binding_evidence(uuid) IS
 'Read-only, authenticated-tenant CRM relationship projection. Returns one exact active prospect/entity binding and provenance reference only when unique. Does not grant raw binding-table access or execution authority.';

COMMIT;
