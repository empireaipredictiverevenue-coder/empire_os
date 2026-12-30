-- EmpireDB 081 — tenant-bound universal workflow run persistence.
-- PREPARED ONLY. HELD. DO NOT APPLY without separate founder approval.
-- The runtime login must be a tenant-bound session_user mapped in
-- empire_tenant_role_bindings (migration 018). The database compares every
-- supplied tenant UUID with empire_current_tenant_id(). Caller GUCs and SET
-- ROLE cannot change session_user. DBA role membership is provisioned
-- separately; this migration grants no LOGIN, no tenant-login membership in the runtime role, and no credentials. It grants only the owner role to the migration role so the migration can create isolated SECURITY DEFINER RPCs.
-- No outbound, payment, commercial approval or revenue-recognition authority.
BEGIN;
SET LOCAL ROLE empiredb_migrator;
SET LOCAL statement_timeout='10s';
SET LOCAL lock_timeout='3s';

DO $guard$
DECLARE
  v_role pg_catalog.pg_roles%ROWTYPE;
  v_function pg_catalog.pg_proc%ROWTYPE;
BEGIN
  IF current_database() <> 'empiredb' THEN
    RAISE EXCEPTION 'EMPIREDB_081_WRONG_DATABASE';
  END IF;
  IF to_regclass('public.empire_tenant_role_bindings') IS NULL
     OR to_regprocedure('public.empire_current_tenant_id()') IS NULL THEN
    RAISE EXCEPTION 'EMPIREDB_081_TENANT_CONTEXT_018_REQUIRED';
  END IF;
  SELECT * INTO v_function FROM pg_catalog.pg_proc
   WHERE oid=to_regprocedure('public.empire_current_tenant_id()');
  IF NOT FOUND OR NOT v_function.prosecdef OR v_function.provolatile <> 's'
     OR pg_catalog.pg_get_userbyid(v_function.proowner) <> 'empiredb_migrator'
     OR pg_catalog.pg_get_functiondef(v_function.oid) NOT LIKE '%session_user%' THEN
    RAISE EXCEPTION 'EMPIREDB_081_UNTRUSTED_TENANT_RESOLVER';
  END IF;
  IF NOT EXISTS (
    SELECT 1 FROM pg_catalog.pg_roles
     WHERE rolname='empiredb_migrator' AND NOT rolsuper
       AND NOT rolbypassrls AND NOT rolcreatedb AND rolcreaterole
       AND NOT rolinherit AND NOT rolreplication
  ) THEN
    RAISE EXCEPTION 'EMPIREDB_081_UNSAFE_MIGRATOR';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_catalog.pg_roles WHERE rolname='empire_harness_runtime') THEN
    EXECUTE 'CREATE ROLE empire_harness_runtime NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_catalog.pg_roles WHERE rolname='empire_harness_owner') THEN
    EXECUTE 'CREATE ROLE empire_harness_owner NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS';
  END IF;
  SELECT * INTO v_role FROM pg_catalog.pg_roles WHERE rolname='empire_harness_runtime';
  IF NOT FOUND OR v_role.rolcanlogin OR v_role.rolsuper OR v_role.rolcreatedb
     OR v_role.rolcreaterole OR v_role.rolreplication OR v_role.rolbypassrls
     OR v_role.rolinherit OR pg_catalog.pg_has_role('empire_harness_runtime','empire_harness_owner','MEMBER')
     OR EXISTS (
       SELECT 1 FROM pg_catalog.pg_roles privileged
        WHERE (privileged.rolsuper OR privileged.rolbypassrls OR privileged.rolcreatedb
               OR privileged.rolcreaterole OR privileged.rolreplication)
          AND pg_catalog.pg_has_role('empire_harness_runtime',privileged.oid,'MEMBER')
     ) THEN
    RAISE EXCEPTION 'EMPIREDB_081_UNSAFE_RUNTIME_ROLE';
  END IF;
  SELECT * INTO v_role FROM pg_catalog.pg_roles WHERE rolname='empire_harness_owner';
  IF NOT FOUND OR v_role.rolcanlogin OR v_role.rolsuper OR v_role.rolcreatedb
     OR v_role.rolcreaterole OR v_role.rolreplication OR v_role.rolbypassrls
     OR v_role.rolinherit OR EXISTS (
       SELECT 1 FROM pg_catalog.pg_roles privileged
        WHERE (privileged.rolsuper OR privileged.rolbypassrls OR privileged.rolcreatedb
               OR privileged.rolcreaterole OR privileged.rolreplication)
          AND pg_catalog.pg_has_role('empire_harness_owner',privileged.oid,'MEMBER')
     ) THEN
    RAISE EXCEPTION 'EMPIREDB_081_UNSAFE_OWNER_ROLE';
  END IF;
END;
$guard$;

GRANT empire_harness_owner TO empiredb_migrator;
GRANT USAGE ON SCHEMA public TO empire_harness_owner,empire_harness_runtime;
GRANT CREATE ON SCHEMA public TO empire_harness_owner;
GRANT EXECUTE ON FUNCTION public.empire_current_tenant_id() TO empire_harness_owner;
SET LOCAL ROLE empire_harness_owner;

CREATE TABLE public.empire_workflow_runs (
  tenant_id uuid NOT NULL,
  run_id text NOT NULL CHECK (length(btrim(run_id)) BETWEEN 1 AND 256),
  workflow_id text NOT NULL CHECK (length(btrim(workflow_id)) BETWEEN 1 AND 256),
  workflow_version text NOT NULL CHECK (length(btrim(workflow_version)) BETWEEN 1 AND 64),
  state text NOT NULL CHECK (state IN ('pending','running','waiting_approval','failed','completed')),
  revision integer NOT NULL CHECK (revision BETWEEN 1 AND 10000),
  snapshot jsonb NOT NULL CHECK (
    jsonb_typeof(snapshot)='object'
    AND snapshot->>'run_id'=run_id
    AND snapshot->>'workflow_id'=workflow_id
    AND snapshot->>'workflow_version'=workflow_version
    AND snapshot->>'state'=state
  ),
  created_at timestamptz NOT NULL,
  updated_at timestamptz NOT NULL,
  PRIMARY KEY (tenant_id,run_id),
  CHECK (created_at<=updated_at)
);

CREATE TABLE public.empire_workflow_run_events (
  tenant_id uuid NOT NULL,
  run_id text NOT NULL,
  revision integer NOT NULL CHECK (revision BETWEEN 1 AND 10000),
  state text NOT NULL CHECK (state IN ('pending','running','waiting_approval','failed','completed')),
  snapshot jsonb NOT NULL CHECK (
    jsonb_typeof(snapshot)='object'
    AND snapshot->>'run_id'=run_id
    AND snapshot->>'state'=state
  ),
  recorded_at timestamptz NOT NULL,
  PRIMARY KEY (tenant_id,run_id,revision),
  FOREIGN KEY (tenant_id,run_id)
    REFERENCES public.empire_workflow_runs(tenant_id,run_id) ON DELETE RESTRICT
);

CREATE OR REPLACE FUNCTION public.guard_empire_workflow_run_events_append_only()
RETURNS trigger LANGUAGE plpgsql SECURITY INVOKER SET search_path=''
AS $fn$
BEGIN
  RAISE EXCEPTION 'empire_workflow_run_events_append_only';
END;
$fn$;

CREATE TRIGGER empire_workflow_run_events_append_only
BEFORE UPDATE OR DELETE ON public.empire_workflow_run_events
FOR EACH ROW EXECUTE FUNCTION public.guard_empire_workflow_run_events_append_only();

ALTER TABLE public.empire_workflow_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.empire_workflow_runs FORCE ROW LEVEL SECURITY;
ALTER TABLE public.empire_workflow_run_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.empire_workflow_run_events FORCE ROW LEVEL SECURITY;

CREATE POLICY empire_workflow_runs_tenant_scope ON public.empire_workflow_runs
FOR ALL TO empire_harness_owner
USING (tenant_id=public.empire_current_tenant_id())
WITH CHECK (tenant_id=public.empire_current_tenant_id());
CREATE POLICY empire_workflow_run_events_tenant_scope ON public.empire_workflow_run_events
FOR ALL TO empire_harness_owner
USING (tenant_id=public.empire_current_tenant_id())
WITH CHECK (tenant_id=public.empire_current_tenant_id());

REVOKE ALL ON public.empire_workflow_runs,public.empire_workflow_run_events
  FROM PUBLIC,empiredb_app,empiredb_readonly,empire_harness_runtime;

CREATE OR REPLACE FUNCTION public.empire_harness_current_tenant_id()
RETURNS uuid
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path=''
AS $fn$
DECLARE
  v_tenant_id uuid;
BEGIN
  v_tenant_id:=public.empire_current_tenant_id();
  IF v_tenant_id IS NULL THEN
    RAISE EXCEPTION 'workflow_tenant_context_mismatch';
  END IF;
  RETURN v_tenant_id;
END;
$fn$;

REVOKE ALL ON FUNCTION public.empire_harness_current_tenant_id() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.empire_harness_current_tenant_id() TO empire_harness_runtime;

CREATE OR REPLACE FUNCTION public.empire_harness_save_workflow_run(
  p_tenant_id uuid,p_run_id text,p_workflow_id text,p_workflow_version text,
  p_state text,p_snapshot jsonb,p_expected_updated_at timestamptz
) RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=''
AS $fn$
DECLARE
  v_revision integer;
  v_created boolean:=false;
  v_created_at timestamptz;
  v_updated_at timestamptz;
BEGIN
  IF p_tenant_id IS NULL OR p_tenant_id IS DISTINCT FROM public.empire_current_tenant_id() THEN
    RAISE EXCEPTION 'workflow_tenant_context_mismatch';
  END IF;
  IF p_run_id IS NULL OR length(btrim(p_run_id)) NOT BETWEEN 1 AND 256
     OR p_workflow_id IS NULL OR length(btrim(p_workflow_id)) NOT BETWEEN 1 AND 256
     OR p_workflow_version IS NULL OR length(btrim(p_workflow_version)) NOT BETWEEN 1 AND 64
     OR p_state IS NULL OR p_state NOT IN ('pending','running','waiting_approval','failed','completed')
     OR p_snapshot IS NULL OR jsonb_typeof(p_snapshot)<>'object'
     OR p_snapshot->>'run_id' IS DISTINCT FROM p_run_id
     OR p_snapshot->>'workflow_id' IS DISTINCT FROM p_workflow_id
     OR p_snapshot->>'workflow_version' IS DISTINCT FROM p_workflow_version
     OR p_snapshot->>'state' IS DISTINCT FROM p_state
     OR jsonb_typeof(p_snapshot->'inputs') IS DISTINCT FROM 'object'
     OR p_snapshot->>'created_at' IS NULL OR p_snapshot->>'updated_at' IS NULL THEN
    RAISE EXCEPTION 'workflow_snapshot_contract_invalid';
  END IF;
  v_created_at:=(p_snapshot->>'created_at')::timestamptz;
  v_updated_at:=(p_snapshot->>'updated_at')::timestamptz;
  IF v_created_at>v_updated_at
     OR (p_expected_updated_at IS NOT NULL AND v_updated_at<=p_expected_updated_at) THEN
    RAISE EXCEPTION 'workflow_timestamp_order_invalid';
  END IF;

  IF p_expected_updated_at IS NULL THEN
    INSERT INTO public.empire_workflow_runs(
      tenant_id,run_id,workflow_id,workflow_version,state,revision,snapshot,created_at,updated_at
    ) VALUES (
      p_tenant_id,p_run_id,p_workflow_id,p_workflow_version,p_state,1,p_snapshot,v_created_at,v_updated_at
    ) ON CONFLICT(tenant_id,run_id) DO NOTHING RETURNING revision INTO v_revision;
    IF NOT FOUND THEN RAISE EXCEPTION 'workflow_run_already_exists'; END IF;
    v_created:=true;
  ELSE
    UPDATE public.empire_workflow_runs
       SET state=p_state,revision=revision+1,snapshot=p_snapshot,updated_at=v_updated_at
     WHERE tenant_id=p_tenant_id AND run_id=p_run_id
       AND workflow_id=p_workflow_id AND workflow_version=p_workflow_version
       AND created_at=v_created_at AND updated_at=p_expected_updated_at
       AND revision<10000
     RETURNING revision INTO v_revision;
    IF NOT FOUND THEN RAISE EXCEPTION 'workflow_run_stale_or_contract_conflict'; END IF;
  END IF;

  INSERT INTO public.empire_workflow_run_events(
    tenant_id,run_id,revision,state,snapshot,recorded_at
  ) VALUES(p_tenant_id,p_run_id,v_revision,p_state,p_snapshot,v_updated_at);

  RETURN jsonb_build_object('created',v_created,'revision',v_revision,'updated_at',v_updated_at);
END;
$fn$;

CREATE OR REPLACE FUNCTION public.empire_harness_load_workflow_run(
  p_tenant_id uuid,p_run_id text
) RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=''
AS $fn$
DECLARE v_row public.empire_workflow_runs%ROWTYPE;
BEGIN
  IF p_tenant_id IS NULL OR p_tenant_id IS DISTINCT FROM public.empire_current_tenant_id() THEN
    RAISE EXCEPTION 'workflow_tenant_context_mismatch';
  END IF;
  IF p_run_id IS NULL OR length(btrim(p_run_id)) NOT BETWEEN 1 AND 256 THEN
    RAISE EXCEPTION 'workflow_run_id_invalid';
  END IF;
  SELECT * INTO v_row FROM public.empire_workflow_runs
   WHERE tenant_id=p_tenant_id AND run_id=p_run_id;
  IF NOT FOUND THEN RETURN NULL; END IF;
  RETURN jsonb_build_object('snapshot',v_row.snapshot,'revision',v_row.revision,'updated_at',v_row.updated_at);
END;
$fn$;

CREATE OR REPLACE FUNCTION public.empire_harness_read_workflow_run_history(
  p_tenant_id uuid,p_run_id text
) RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=''
AS $fn$
BEGIN
  IF p_tenant_id IS NULL OR p_tenant_id IS DISTINCT FROM public.empire_current_tenant_id() THEN
    RAISE EXCEPTION 'workflow_tenant_context_mismatch';
  END IF;
  IF p_run_id IS NULL OR length(btrim(p_run_id)) NOT BETWEEN 1 AND 256 THEN
    RAISE EXCEPTION 'workflow_run_id_invalid';
  END IF;
  RETURN COALESCE((
    SELECT jsonb_agg(jsonb_build_object(
      'revision',revision,'state',state,'snapshot',snapshot,'recorded_at',recorded_at
    ) ORDER BY revision)
    FROM public.empire_workflow_run_events
    WHERE tenant_id=p_tenant_id AND run_id=p_run_id
  ),'[]'::jsonb);
END;
$fn$;

REVOKE ALL ON FUNCTION public.empire_harness_save_workflow_run(uuid,text,text,text,text,jsonb,timestamptz) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.empire_harness_load_workflow_run(uuid,text) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.empire_harness_read_workflow_run_history(uuid,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.empire_harness_save_workflow_run(uuid,text,text,text,text,jsonb,timestamptz) TO empire_harness_runtime;
GRANT EXECUTE ON FUNCTION public.empire_harness_load_workflow_run(uuid,text) TO empire_harness_runtime;
GRANT EXECUTE ON FUNCTION public.empire_harness_read_workflow_run_history(uuid,text) TO empire_harness_runtime;

COMMENT ON TABLE public.empire_workflow_runs IS
  'Tenant-bound current state for governed workflow runs; session_user tenant binding is enforced by EmpireDB.';
COMMENT ON TABLE public.empire_workflow_run_events IS
  'Append-only tenant-bound workflow snapshot history for audit and recovery.';
SET LOCAL ROLE empiredb_migrator;
REVOKE CREATE ON SCHEMA public FROM empire_harness_owner;
COMMIT;
