-- ATHENA persistent cognitive-run and stage-lease foundation.
--
-- IMPORTANT:
--   PREPARED ONLY. HELD. Do not apply without explicit founder approval.
--
-- Purpose:
--   Canonical EmpireDB persistence contract for tenant-scoped cognitive run
--   checkpoints (immutable, digest-chained), durable stage intents,
--   heartbeats/recovery leases and the single-transaction atomic recovery RPC
--   that reclaims an expired lease and moves its run to RECOVERY_REQUIRED.
--
-- Security:
--   Tables and functions are granted only to the dedicated NOLOGIN runtime
--   role empire_athena_runtime. The generic empiredb_app role receives no
--   access. The database operator must separately grant membership in
--   empire_athena_runtime to the dedicated ATHENA login role before runtime
--   use; this migration does not grant membership to empiredb_app or any
--   commercial/revenue role. No commercial, outbound, payment or revenue
--   authority is added.

BEGIN;
SET LOCAL ROLE empiredb_migrator;

DO $$ BEGIN
  IF current_database() <> 'empiredb' THEN
    RAISE EXCEPTION 'EmpireDB required';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'empire_athena_runtime') THEN
    EXECUTE 'CREATE ROLE empire_athena_runtime NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT';
  END IF;
END $$;

CREATE TABLE public.athena_cognitive_runs (
  tenant_id text NOT NULL CHECK (btrim(tenant_id) <> '' AND length(tenant_id) <= 256),
  cognitive_run_id text NOT NULL
    CHECK (cognitive_run_id ~ '^athena-crun:[0-9a-f]{32}$'),
  task_id text NOT NULL CHECK (btrim(task_id) <> '' AND length(task_id) <= 256),
  latest_checkpoint_version integer NOT NULL
    CHECK (latest_checkpoint_version BETWEEN 1 AND 512),
  lifecycle_state text NOT NULL
    CHECK (lifecycle_state IN ('ACTIVE', 'PENDING_APPROVAL', 'COMPLETED', 'RECOVERY_REQUIRED', 'RETIRED')),
  checkpoint_digest text NOT NULL CHECK (checkpoint_digest ~ '^[0-9a-f]{64}$'),
  created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  PRIMARY KEY (tenant_id, cognitive_run_id)
);

CREATE TABLE public.athena_cognitive_run_checkpoints (
  tenant_id text NOT NULL,
  cognitive_run_id text NOT NULL,
  checkpoint_version integer NOT NULL CHECK (checkpoint_version BETWEEN 1 AND 512),
  checkpoint_digest text NOT NULL CHECK (checkpoint_digest ~ '^[0-9a-f]{64}$'),
  previous_checkpoint_digest text
    CHECK (previous_checkpoint_digest IS NULL OR previous_checkpoint_digest ~ '^[0-9a-f]{64}$'),
  submission_digest text NOT NULL CHECK (submission_digest ~ '^[0-9a-f]{64}$'),
  request_idempotency_key text,
  lifecycle_state text NOT NULL
    CHECK (lifecycle_state IN ('ACTIVE', 'PENDING_APPROVAL', 'COMPLETED', 'RECOVERY_REQUIRED', 'RETIRED')),
  recorded_at timestamptz NOT NULL,
  checkpoint jsonb NOT NULL CHECK (
    jsonb_typeof(checkpoint) = 'object'
    AND checkpoint->>'schema_version' = 'athena.cognitive_checkpoint.v1'
    AND checkpoint->>'tenant_id' = tenant_id
    AND checkpoint->>'cognitive_run_id' = cognitive_run_id
    AND (checkpoint->>'checkpoint_version')::integer = checkpoint_version
    AND checkpoint->>'checkpoint_digest' = checkpoint_digest
    AND checkpoint->>'submission_digest' = submission_digest
    AND checkpoint->>'lifecycle_state' = lifecycle_state
  ),
  PRIMARY KEY (tenant_id, cognitive_run_id, checkpoint_version),
  FOREIGN KEY (tenant_id, cognitive_run_id)
    REFERENCES public.athena_cognitive_runs (tenant_id, cognitive_run_id)
    ON DELETE RESTRICT
);

CREATE TABLE public.athena_cognitive_stage_lease_events (
  tenant_id text NOT NULL,
  cognitive_run_id text NOT NULL,
  lease_id text NOT NULL CHECK (lease_id ~ '^athena-lease:[0-9a-f]{32}$'),
  lease_version integer NOT NULL CHECK (lease_version BETWEEN 1 AND 200),
  event_digest text NOT NULL CHECK (event_digest ~ '^[0-9a-f]{64}$'),
  previous_event_digest text
    CHECK (previous_event_digest IS NULL OR previous_event_digest ~ '^[0-9a-f]{64}$'),
  event jsonb NOT NULL CHECK (
    jsonb_typeof(event) = 'object'
    AND event->>'schema_version' = 'athena.cognitive_stage_lease_event.v1'
    AND event->>'tenant_id' = tenant_id
    AND event->>'cognitive_run_id' = cognitive_run_id
    AND event->>'lease_id' = lease_id
    AND (event->>'lease_version')::integer = lease_version
    AND event->>'event_digest' = event_digest
  ),
  PRIMARY KEY (tenant_id, cognitive_run_id, lease_id, lease_version),
  FOREIGN KEY (tenant_id, cognitive_run_id)
    REFERENCES public.athena_cognitive_runs (tenant_id, cognitive_run_id)
    ON DELETE RESTRICT
);

CREATE OR REPLACE FUNCTION public.guard_athena_cognitive_append_only()
RETURNS trigger LANGUAGE plpgsql SECURITY INVOKER SET search_path = ''
AS $$
BEGIN
  RAISE EXCEPTION 'athena cognitive history is append-only';
END;
$$;

CREATE TRIGGER guard_athena_cognitive_checkpoints_append_only
BEFORE UPDATE OR DELETE ON public.athena_cognitive_run_checkpoints
FOR EACH ROW EXECUTE FUNCTION public.guard_athena_cognitive_append_only();

CREATE TRIGGER guard_athena_cognitive_stage_leases_append_only
BEFORE UPDATE OR DELETE ON public.athena_cognitive_stage_lease_events
FOR EACH ROW EXECUTE FUNCTION public.guard_athena_cognitive_append_only();

ALTER TABLE public.athena_cognitive_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.athena_cognitive_run_checkpoints ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.athena_cognitive_stage_lease_events ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.athena_cognitive_runs,
  public.athena_cognitive_run_checkpoints,
  public.athena_cognitive_stage_lease_events FROM PUBLIC;

GRANT SELECT, INSERT, UPDATE ON public.athena_cognitive_runs TO empire_athena_runtime;
GRANT SELECT, INSERT ON public.athena_cognitive_run_checkpoints TO empire_athena_runtime;
GRANT SELECT, INSERT ON public.athena_cognitive_stage_lease_events TO empire_athena_runtime;

CREATE POLICY athena_cognitive_runs_runtime ON public.athena_cognitive_runs
FOR ALL TO empire_athena_runtime USING (true) WITH CHECK (true);
CREATE POLICY athena_cognitive_checkpoints_runtime ON public.athena_cognitive_run_checkpoints
FOR ALL TO empire_athena_runtime USING (true) WITH CHECK (true);
CREATE POLICY athena_cognitive_stage_leases_runtime ON public.athena_cognitive_stage_lease_events
FOR ALL TO empire_athena_runtime USING (true) WITH CHECK (true);

CREATE OR REPLACE FUNCTION public.athena_append_cognitive_checkpoint(
  p_tenant_id text,
  p_cognitive_run_id text,
  p_expected_version integer,
  p_checkpoint jsonb
) RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY INVOKER SET search_path = '' AS $$
DECLARE
  v_version integer := p_expected_version + 1;
  v_existing public.athena_cognitive_run_checkpoints%ROWTYPE;
  v_run public.athena_cognitive_runs%ROWTYPE;
  v_inserted integer := 0;
  v_digest text := p_checkpoint->>'checkpoint_digest';
  v_prev text := p_checkpoint->>'previous_checkpoint_digest';
  v_sub text := p_checkpoint->>'submission_digest';
  v_life text := p_checkpoint->>'lifecycle_state';
BEGIN
  IF p_expected_version IS NULL OR p_expected_version < 0 OR v_version > 512 THEN
    RAISE EXCEPTION 'checkpoint_version_invalid';
  END IF;
  IF p_checkpoint IS NULL OR jsonb_typeof(p_checkpoint) <> 'object' THEN
    RAISE EXCEPTION 'checkpoint_contract_invalid';
  END IF;
  IF p_checkpoint->>'schema_version' IS DISTINCT FROM 'athena.cognitive_checkpoint.v1'
     OR p_checkpoint->>'tenant_id' IS DISTINCT FROM p_tenant_id
     OR p_checkpoint->>'cognitive_run_id' IS DISTINCT FROM p_cognitive_run_id
     OR (p_checkpoint->>'checkpoint_version') IS DISTINCT FROM v_version::text
     OR v_digest IS NULL OR length(v_digest) <> 64
     OR v_sub IS NULL OR length(v_sub) <> 64
     OR v_life IS NULL
     OR v_life NOT IN ('ACTIVE','PENDING_APPROVAL','COMPLETED','RECOVERY_REQUIRED','RETIRED')
     OR btrim(COALESCE(p_checkpoint->>'task_id','')) = '' THEN
    RAISE EXCEPTION 'checkpoint_contract_invalid';
  END IF;
  IF p_expected_version = 0 THEN
    IF v_prev IS NOT NULL THEN
      RAISE EXCEPTION 'checkpoint_chain_start_invalid';
    END IF;
    INSERT INTO public.athena_cognitive_runs (
      tenant_id, cognitive_run_id, task_id, latest_checkpoint_version,
      lifecycle_state, checkpoint_digest, created_at, updated_at
    ) VALUES (
      p_tenant_id, p_cognitive_run_id, p_checkpoint->>'task_id', 1,
      v_life, v_digest,
      COALESCE((p_checkpoint->>'recorded_at')::timestamptz, clock_timestamp()),
      COALESCE((p_checkpoint->>'recorded_at')::timestamptz, clock_timestamp())
    ) ON CONFLICT (tenant_id, cognitive_run_id) DO NOTHING;
    GET DIAGNOSTICS v_inserted = ROW_COUNT;
    SELECT * INTO v_run FROM public.athena_cognitive_runs
      WHERE tenant_id = p_tenant_id AND cognitive_run_id = p_cognitive_run_id
      FOR UPDATE;
    SELECT * INTO v_existing FROM public.athena_cognitive_run_checkpoints
      WHERE tenant_id = p_tenant_id AND cognitive_run_id = p_cognitive_run_id
        AND checkpoint_version = 1;
    IF FOUND THEN
      RETURN jsonb_build_object('created', false, 'checkpoint', v_existing.checkpoint);
    END IF;
    IF v_inserted = 0 OR v_run.latest_checkpoint_version <> 1 THEN
      RAISE EXCEPTION 'stale_checkpoint_version';
    END IF;
    INSERT INTO public.athena_cognitive_run_checkpoints (
      tenant_id, cognitive_run_id, checkpoint_version, checkpoint_digest,
      previous_checkpoint_digest, submission_digest, request_idempotency_key,
      lifecycle_state, recorded_at, checkpoint
    ) VALUES (
      p_tenant_id, p_cognitive_run_id, 1, v_digest, NULL, v_sub,
      p_checkpoint->>'request_idempotency_key', v_life,
      (p_checkpoint->>'recorded_at')::timestamptz, p_checkpoint
    );
    RETURN jsonb_build_object('created', true, 'checkpoint', p_checkpoint);
  END IF;
  IF v_prev IS NULL OR length(v_prev) <> 64 THEN
    RAISE EXCEPTION 'checkpoint_contract_invalid';
  END IF;
  SELECT * INTO v_run FROM public.athena_cognitive_runs
    WHERE tenant_id = p_tenant_id AND cognitive_run_id = p_cognitive_run_id
    FOR UPDATE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'cognitive_run_not_found';
  END IF;
  SELECT * INTO v_existing FROM public.athena_cognitive_run_checkpoints
    WHERE tenant_id = p_tenant_id AND cognitive_run_id = p_cognitive_run_id
      AND checkpoint_version = v_version;
  IF FOUND THEN
    RETURN jsonb_build_object('created', false, 'checkpoint', v_existing.checkpoint);
  END IF;
  IF v_run.latest_checkpoint_version <> p_expected_version THEN
    RAISE EXCEPTION 'stale_checkpoint_version';
  END IF;
  IF v_prev IS DISTINCT FROM v_run.checkpoint_digest THEN
    RAISE EXCEPTION 'checkpoint_previous_digest_mismatch';
  END IF;
  IF v_run.task_id IS DISTINCT FROM p_checkpoint->>'task_id' THEN
    RAISE EXCEPTION 'checkpoint_task_mismatch';
  END IF;
  INSERT INTO public.athena_cognitive_run_checkpoints (
    tenant_id, cognitive_run_id, checkpoint_version, checkpoint_digest,
    previous_checkpoint_digest, submission_digest, request_idempotency_key,
    lifecycle_state, recorded_at, checkpoint
  ) VALUES (
    p_tenant_id, p_cognitive_run_id, v_version, v_digest, v_prev, v_sub,
    p_checkpoint->>'request_idempotency_key', v_life,
    (p_checkpoint->>'recorded_at')::timestamptz, p_checkpoint
  );
  UPDATE public.athena_cognitive_runs
     SET latest_checkpoint_version = v_version,
         lifecycle_state = v_life,
         checkpoint_digest = v_digest,
         updated_at = (p_checkpoint->>'recorded_at')::timestamptz
   WHERE tenant_id = p_tenant_id AND cognitive_run_id = p_cognitive_run_id;
  RETURN jsonb_build_object('created', true, 'checkpoint', p_checkpoint);
END;
$$;

CREATE OR REPLACE FUNCTION public.athena_read_cognitive_checkpoints(
  p_tenant_id text,
  p_cognitive_run_id text
) RETURNS jsonb
LANGUAGE sql STABLE SECURITY INVOKER SET search_path = '' AS $$
  SELECT COALESCE(jsonb_agg(checkpoint ORDER BY checkpoint_version), '[]'::jsonb)
    FROM public.athena_cognitive_run_checkpoints
   WHERE tenant_id = p_tenant_id AND cognitive_run_id = p_cognitive_run_id;
$$;

CREATE OR REPLACE FUNCTION public.athena_list_cognitive_runs(
  p_tenant_id text,
  p_limit integer DEFAULT 200
) RETURNS jsonb
LANGUAGE sql STABLE SECURITY INVOKER SET search_path = '' AS $$
  SELECT COALESCE(jsonb_agg(jsonb_build_object('cognitive_run_id', cognitive_run_id)), '[]'::jsonb)
    FROM (
      SELECT cognitive_run_id
        FROM public.athena_cognitive_runs
       WHERE tenant_id = p_tenant_id
       ORDER BY cognitive_run_id
       LIMIT LEAST(GREATEST(COALESCE(p_limit, 200), 1), 200)
    ) run_rows;
$$;

CREATE OR REPLACE FUNCTION public.athena_append_cognitive_stage_lease_event(
  p_tenant_id text,
  p_cognitive_run_id text,
  p_lease_id text,
  p_expected_version integer,
  p_event jsonb
) RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY INVOKER SET search_path = '' AS $$
DECLARE
  v_version integer := p_expected_version + 1;
  v_existing public.athena_cognitive_stage_lease_events%ROWTYPE;
  v_latest public.athena_cognitive_stage_lease_events%ROWTYPE;
  v_digest text := p_event->>'event_digest';
  v_prev text := p_event->>'previous_event_digest';
  v_status text := p_event->>'status';
  v_lease_epoch integer := 1;
BEGIN
  IF p_expected_version IS NULL OR p_expected_version < 0 OR v_version > 200 THEN
    RAISE EXCEPTION 'stage_lease_version_invalid';
  END IF;
  IF p_event IS NULL OR jsonb_typeof(p_event) <> 'object'
     OR p_event->>'schema_version' IS DISTINCT FROM 'athena.cognitive_stage_lease_event.v1'
     OR p_event->>'tenant_id' IS DISTINCT FROM p_tenant_id
     OR p_event->>'cognitive_run_id' IS DISTINCT FROM p_cognitive_run_id
     OR p_event->>'lease_id' IS DISTINCT FROM p_lease_id
     OR (p_event->>'lease_version') IS DISTINCT FROM v_version::text
     OR v_digest IS NULL OR length(v_digest) <> 64
     OR v_status IS NULL
     OR v_status NOT IN ('ACTIVE','COMPLETED','ABANDONED','RECOVERY_REQUIRED') THEN
    RAISE EXCEPTION 'stage_lease_event_invalid';
  END IF;
  PERFORM 1 FROM public.athena_cognitive_runs
    WHERE tenant_id = p_tenant_id AND cognitive_run_id = p_cognitive_run_id
    FOR UPDATE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'cognitive_run_not_found';
  END IF;
  SELECT COALESCE(max((h->>'checkpoint_version')::integer), 1)
    INTO v_lease_epoch
    FROM public.athena_cognitive_run_checkpoints c,
         LATERAL jsonb_array_elements(
           COALESCE(c.checkpoint->'lifecycle_history', '[]'::jsonb)
         ) h
   WHERE c.tenant_id = p_tenant_id
     AND c.cognitive_run_id = p_cognitive_run_id
     AND h->>'event' IN ('RUN_INITIALIZED', 'RUN_RESTARTED')
     AND h->>'checkpoint_version' ~ '^[0-9]+$';
  SELECT * INTO v_existing FROM public.athena_cognitive_stage_lease_events
    WHERE tenant_id = p_tenant_id AND cognitive_run_id = p_cognitive_run_id
      AND lease_id = p_lease_id AND lease_version = v_version;
  IF FOUND THEN
    RETURN jsonb_build_object('created', false, 'event', v_existing.event);
  END IF;
  IF p_expected_version = 0 THEN
    IF v_prev IS NOT NULL THEN
      RAISE EXCEPTION 'stage_lease_chain_start_invalid';
    END IF;
    IF v_status = 'ACTIVE' THEN
      IF EXISTS (
        SELECT 1
          FROM public.athena_cognitive_stage_lease_events e
         WHERE e.tenant_id = p_tenant_id
           AND e.cognitive_run_id = p_cognitive_run_id
           AND e.event->>'stage' = p_event->>'stage'
           AND e.event->>'status' = 'ACTIVE'
           AND e.event->>'engine_run_revision' = p_event->>'engine_run_revision'
           AND e.event->>'checkpoint_version' ~ '^[0-9]+$'
           AND (e.event->>'checkpoint_version')::integer >= v_lease_epoch
           AND e.lease_version = (
             SELECT max(e2.lease_version)
               FROM public.athena_cognitive_stage_lease_events e2
              WHERE e2.tenant_id = e.tenant_id
                AND e2.cognitive_run_id = e.cognitive_run_id
                AND e2.lease_id = e.lease_id
           )
      ) THEN
        RAISE EXCEPTION 'stage_lease_conflict';
      END IF;
    END IF;
  ELSE
    -- The run-row lock above serializes lease writes. Lease events are
    -- append-only and the runtime role has no UPDATE privilege, so no
    -- FOR UPDATE lock is taken on this table.
    SELECT * INTO v_latest FROM public.athena_cognitive_stage_lease_events
      WHERE tenant_id = p_tenant_id AND cognitive_run_id = p_cognitive_run_id
        AND lease_id = p_lease_id
      ORDER BY lease_version DESC LIMIT 1;
    IF NOT FOUND THEN
      RAISE EXCEPTION 'stage_lease_not_found';
    END IF;
    IF v_latest.lease_version <> p_expected_version THEN
      RAISE EXCEPTION 'stale_stage_lease_version';
    END IF;
    IF v_prev IS DISTINCT FROM v_latest.event_digest THEN
      RAISE EXCEPTION 'stage_lease_previous_digest_mismatch';
    END IF;
  END IF;
  INSERT INTO public.athena_cognitive_stage_lease_events (
    tenant_id, cognitive_run_id, lease_id, lease_version, event_digest,
    previous_event_digest, event
  ) VALUES (
    p_tenant_id, p_cognitive_run_id, p_lease_id, v_version, v_digest,
    v_prev, p_event
  );
  RETURN jsonb_build_object('created', true, 'event', p_event);
END;
$$;

CREATE OR REPLACE FUNCTION public.athena_read_cognitive_stage_lease_events(
  p_tenant_id text,
  p_cognitive_run_id text DEFAULT NULL
) RETURNS jsonb
LANGUAGE sql STABLE SECURITY INVOKER SET search_path = '' AS $$
  SELECT COALESCE(jsonb_agg(event), '[]'::jsonb)
    FROM (
      SELECT event
        FROM public.athena_cognitive_stage_lease_events
       WHERE tenant_id = p_tenant_id
         AND (p_cognitive_run_id IS NULL OR cognitive_run_id = p_cognitive_run_id)
       ORDER BY lease_id, lease_version
       LIMIT 20000
    ) event_rows;
$$;

CREATE OR REPLACE FUNCTION public.athena_recover_expired_cognitive_stage_lease(
  p_tenant_id text,
  p_cognitive_run_id text,
  p_lease_id text,
  p_recovery_owner text,
  p_expected_lease_version integer,
  p_expected_checkpoint_version integer,
  p_expected_lease_epoch integer,
  p_expected_engine_run_revision integer,
  p_recorded_at timestamptz,
  p_event jsonb,
  p_checkpoint jsonb
) RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY INVOKER SET search_path = '' AS $$
DECLARE
  v_run public.athena_cognitive_runs%ROWTYPE;
  v_latest_checkpoint public.athena_cognitive_run_checkpoints%ROWTYPE;
  v_latest_lease public.athena_cognitive_stage_lease_events%ROWTYPE;
  v_lease_epoch integer := 1;
  v_current_revision integer;
  v_lease_revision integer;
  v_lease_checkpoint_version integer;
  v_lease_version_after integer;
  v_evidence_ref text;
  v_stage text;
  v_lease_created boolean := false;
  v_checkpoint_created boolean := false;
  v_healed boolean := false;
  v_created boolean := false;
  v_result_lease jsonb;
  v_result_checkpoint jsonb;
BEGIN
  IF p_tenant_id IS NULL OR btrim(p_tenant_id) = '' OR length(p_tenant_id) > 256
     OR p_cognitive_run_id IS NULL
     OR p_cognitive_run_id !~ '^athena-crun:[0-9a-f]{32}$'
     OR p_lease_id IS NULL OR p_lease_id !~ '^athena-lease:[0-9a-f]{32}$'
     OR p_recovery_owner IS NULL OR btrim(p_recovery_owner) = ''
     OR length(p_recovery_owner) > 256
     OR p_expected_lease_version IS NULL OR p_expected_lease_version < 1
     OR p_expected_checkpoint_version IS NULL
     OR p_expected_checkpoint_version < 1
     OR p_expected_checkpoint_version > 512
     OR p_expected_lease_epoch IS NULL OR p_expected_lease_epoch < 1
     OR p_expected_lease_epoch > 512
     OR p_expected_engine_run_revision IS NULL
     OR p_expected_engine_run_revision < 1
     OR p_expected_engine_run_revision > 1000
     OR p_recorded_at IS NULL
     OR p_event IS NULL OR jsonb_typeof(p_event) <> 'object' THEN
    RAISE EXCEPTION 'stage_lease_recovery_invalid';
  END IF;
  SELECT * INTO v_run FROM public.athena_cognitive_runs
    WHERE tenant_id = p_tenant_id AND cognitive_run_id = p_cognitive_run_id
    FOR UPDATE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'cognitive_run_not_found';
  END IF;
  IF v_run.lifecycle_state = 'RETIRED' THEN
    RAISE EXCEPTION 'cognitive_run_retired';
  END IF;
  SELECT * INTO v_latest_checkpoint FROM public.athena_cognitive_run_checkpoints
    WHERE tenant_id = p_tenant_id AND cognitive_run_id = p_cognitive_run_id
      AND checkpoint_version = v_run.latest_checkpoint_version;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'checkpoint_contract_invalid';
  END IF;
  v_current_revision := (v_latest_checkpoint.checkpoint->>'engine_run_revision')::integer;
  SELECT COALESCE(max((h->>'checkpoint_version')::integer), 1)
    INTO v_lease_epoch
    FROM jsonb_array_elements(
      COALESCE(v_latest_checkpoint.checkpoint->'lifecycle_history', '[]'::jsonb)
    ) h
   WHERE h->>'event' IN ('RUN_INITIALIZED', 'RUN_RESTARTED')
     AND h->>'checkpoint_version' ~ '^[0-9]+$';
  IF p_expected_lease_epoch IS DISTINCT FROM v_lease_epoch THEN
    RAISE EXCEPTION 'stage_lease_epoch_stale';
  END IF;
  IF p_expected_engine_run_revision IS DISTINCT FROM v_current_revision THEN
    RAISE EXCEPTION 'stage_lease_engine_revision_stale';
  END IF;
  IF p_event->>'schema_version' IS DISTINCT FROM 'athena.cognitive_stage_lease_event.v1'
     OR p_event->>'tenant_id' IS DISTINCT FROM p_tenant_id
     OR p_event->>'cognitive_run_id' IS DISTINCT FROM p_cognitive_run_id
     OR p_event->>'lease_id' IS DISTINCT FROM p_lease_id
     OR p_event->>'status' IS DISTINCT FROM 'RECOVERY_REQUIRED'
     OR p_event->>'execution_authority' IS DISTINCT FROM 'none' THEN
    RAISE EXCEPTION 'stage_lease_event_invalid';
  END IF;
  -- The run-row lock above serializes lease writes. Lease events are
  -- append-only and the runtime role has no UPDATE privilege, so no
  -- FOR UPDATE lock is taken on this table.
  SELECT * INTO v_latest_lease
    FROM public.athena_cognitive_stage_lease_events
   WHERE tenant_id = p_tenant_id
     AND cognitive_run_id = p_cognitive_run_id
     AND lease_id = p_lease_id
   ORDER BY lease_version DESC
   LIMIT 1;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'stage_lease_not_found';
  END IF;
  v_stage := v_latest_lease.event->>'stage';
  v_lease_revision := (v_latest_lease.event->>'engine_run_revision')::integer;
  v_lease_checkpoint_version := (v_latest_lease.event->>'checkpoint_version')::integer;
  IF v_lease_revision IS DISTINCT FROM p_expected_engine_run_revision THEN
    RAISE EXCEPTION 'stage_lease_engine_revision_stale';
  END IF;
  IF v_lease_checkpoint_version < v_lease_epoch THEN
    RAISE EXCEPTION 'stage_lease_epoch_stale';
  END IF;
  IF v_latest_lease.event->>'status' IN ('ACTIVE', 'RECOVERY_REQUIRED') THEN
    IF EXISTS (
      SELECT 1
        FROM (
          SELECT DISTINCT ON (lease_id) lease_id, event
            FROM public.athena_cognitive_stage_lease_events
           WHERE tenant_id = p_tenant_id
             AND cognitive_run_id = p_cognitive_run_id
             AND event->>'stage' = v_stage
           ORDER BY lease_id, lease_version DESC
        ) other
       WHERE other.lease_id <> p_lease_id
         AND (other.event->>'engine_run_revision')::integer = p_expected_engine_run_revision
         AND COALESCE((other.event->>'checkpoint_version')::integer, 0) >= v_lease_epoch
         AND COALESCE((other.event->>'attempt')::integer, 0)
           > COALESCE((v_latest_lease.event->>'attempt')::integer, 0)
    ) THEN
      RAISE EXCEPTION 'stage_lease_superseded';
    END IF;
    IF EXISTS (
      SELECT 1
        FROM jsonb_array_elements(
          COALESCE(v_latest_checkpoint.checkpoint->'lifecycle_history', '[]'::jsonb)
        ) h
       WHERE h->>'event' = 'INTERRUPTION_RECONCILED'
         AND h->>'stage' = v_stage
         AND h->>'recorded_at' IS NOT NULL
         AND (h->>'recorded_at')::timestamptz > (v_latest_lease.event->>'recorded_at')::timestamptz
    ) THEN
      RAISE EXCEPTION 'stage_lease_reconciled';
    END IF;
  END IF;

  IF v_latest_lease.event->>'status' = 'ACTIVE' THEN
    IF v_latest_lease.lease_version IS DISTINCT FROM p_expected_lease_version THEN
      RAISE EXCEPTION 'stale_stage_lease_version';
    END IF;
    IF p_event->>'stage' IS DISTINCT FROM v_stage
       OR p_event->>'worker_id' IS DISTINCT FROM v_latest_lease.event->>'worker_id'
       OR (p_event->>'attempt') IS DISTINCT FROM v_latest_lease.event->>'attempt'
       OR p_event->>'stage_digest' IS DISTINCT FROM v_latest_lease.event->>'stage_digest'
       OR (p_event->>'lease_version') IS DISTINCT FROM (v_latest_lease.lease_version + 1)::text
       OR p_event->>'previous_event_digest' IS DISTINCT FROM v_latest_lease.event_digest
       OR (p_event->>'engine_run_revision') IS DISTINCT FROM v_latest_lease.event->>'engine_run_revision'
       OR (p_event->>'checkpoint_version') IS DISTINCT FROM v_latest_lease.event->>'checkpoint_version'
       OR (p_event->>'expires_at')::timestamptz IS DISTINCT FROM (v_latest_lease.event->>'expires_at')::timestamptz
       OR (p_event->>'acquired_at')::timestamptz IS DISTINCT FROM (v_latest_lease.event->>'acquired_at')::timestamptz
       OR (p_event->>'lease_ttl_seconds') IS DISTINCT FROM v_latest_lease.event->>'lease_ttl_seconds'
       OR p_event->>'recovery_owner' IS DISTINCT FROM btrim(p_recovery_owner)
       OR p_event->>'reason' IS DISTINCT FROM 'stage_lease_expired'
       OR (p_event->>'recorded_at')::timestamptz IS DISTINCT FROM p_recorded_at
       OR p_event->>'event_digest' IS NULL
       OR length(p_event->>'event_digest') <> 64 THEN
      RAISE EXCEPTION 'stage_lease_fencing_mismatch';
    END IF;
    IF (v_latest_lease.event->>'expires_at')::timestamptz > p_recorded_at THEN
      RAISE EXCEPTION 'stage_lease_not_expired';
    END IF;
    v_lease_version_after := v_latest_lease.lease_version + 1;
    IF v_lease_version_after > 200 THEN
      RAISE EXCEPTION 'stage_lease_version_invalid';
    END IF;
    v_evidence_ref := 'stage_lease:' || p_lease_id || ':v' || v_lease_version_after::text;
    v_result_lease := p_event;
    v_lease_created := true;
  ELSIF v_latest_lease.event->>'status' = 'RECOVERY_REQUIRED' THEN
    IF p_expected_lease_version > v_latest_lease.lease_version THEN
      RAISE EXCEPTION 'stale_stage_lease_version';
    END IF;
    v_lease_version_after := v_latest_lease.lease_version;
    v_evidence_ref := 'stage_lease:' || p_lease_id || ':v' || v_lease_version_after::text;
    v_result_lease := v_latest_lease.event;
  ELSE
    RAISE EXCEPTION 'stage_lease_not_active';
  END IF;

  IF v_run.lifecycle_state = 'RECOVERY_REQUIRED' THEN
    v_result_checkpoint := v_latest_checkpoint.checkpoint;
  ELSE
    IF p_expected_checkpoint_version IS DISTINCT FROM v_run.latest_checkpoint_version THEN
      RAISE EXCEPTION 'stale_checkpoint_version';
    END IF;
    IF v_run.latest_checkpoint_version >= 512 THEN
      RAISE EXCEPTION 'checkpoint_version_invalid';
    END IF;
    IF p_checkpoint IS NULL OR jsonb_typeof(p_checkpoint) <> 'object'
       OR jsonb_typeof(p_checkpoint->'recovery_state') IS DISTINCT FROM 'object'
       OR jsonb_typeof(p_checkpoint->'lifecycle_history') IS DISTINCT FROM 'array'
       OR jsonb_typeof(p_checkpoint->'engine_record'->'stages') IS DISTINCT FROM 'array' THEN
      RAISE EXCEPTION 'stage_lease_recovery_invalid';
    END IF;
    IF p_checkpoint->>'schema_version' IS DISTINCT FROM 'athena.cognitive_checkpoint.v1'
       OR p_checkpoint->>'tenant_id' IS DISTINCT FROM p_tenant_id
       OR p_checkpoint->>'cognitive_run_id' IS DISTINCT FROM p_cognitive_run_id
       OR (p_checkpoint->>'checkpoint_version') IS DISTINCT FROM (v_run.latest_checkpoint_version + 1)::text
       OR p_checkpoint->>'previous_checkpoint_digest' IS DISTINCT FROM v_run.checkpoint_digest
       OR p_checkpoint->>'task_id' IS DISTINCT FROM v_run.task_id
       OR p_checkpoint->>'engine_run_id' IS DISTINCT FROM v_latest_checkpoint.checkpoint->>'engine_run_id'
       OR p_checkpoint->>'lifecycle_state' IS DISTINCT FROM 'RECOVERY_REQUIRED'
       OR p_checkpoint->>'checkpoint_digest' IS NULL
       OR length(p_checkpoint->>'checkpoint_digest') <> 64
       OR p_checkpoint->>'submission_digest' IS NULL
       OR length(p_checkpoint->>'submission_digest') <> 64
       OR (p_checkpoint->>'engine_run_revision') IS DISTINCT FROM v_latest_checkpoint.checkpoint->>'engine_run_revision'
       OR (p_checkpoint->'engine_record') IS DISTINCT FROM (v_latest_checkpoint.checkpoint->'engine_record')
       OR p_checkpoint->'recovery_state'->>'state' IS DISTINCT FROM 'RECONCILIATION_REQUIRED'
       OR p_checkpoint->'recovery_state'->>'interrupted_stage' IS DISTINCT FROM v_stage
       OR p_checkpoint->'recovery_state'->>'reason' IS DISTINCT FROM 'stage_lease_expired'
       OR p_checkpoint->'recovery_state'->>'recovery_owner' IS DISTINCT FROM btrim(p_recovery_owner)
       OR p_checkpoint->'recovery_state'->>'recovery_evidence_ref' IS DISTINCT FROM v_evidence_ref
       OR p_checkpoint->'recovery_state'->>'previous_lifecycle_state' IS DISTINCT FROM v_run.lifecycle_state
       OR p_checkpoint->'recovery_state'->>'execution_authority' IS DISTINCT FROM 'none'
       OR (p_checkpoint->'recovery_state'->>'stage_completion_known') IS DISTINCT FROM 'false'
       OR (p_checkpoint->'recovery_state'->>'requires_evidence_for_resolution') IS DISTINCT FROM 'true'
       OR (p_checkpoint->'recovery_state'->>'recorded_at')::timestamptz IS DISTINCT FROM p_recorded_at
       OR (p_checkpoint->>'recorded_at')::timestamptz IS DISTINCT FROM p_recorded_at THEN
      RAISE EXCEPTION 'stage_lease_recovery_invalid';
    END IF;
    IF NOT EXISTS (
      SELECT 1
        FROM jsonb_array_elements(p_checkpoint->'lifecycle_history') WITH ORDINALITY AS lh(row, ord)
       WHERE lh.ord = jsonb_array_length(p_checkpoint->'lifecycle_history')
         AND lh.row->>'event' = 'STAGE_INTERRUPTED'
         AND lh.row->>'stage' = v_stage
         AND lh.row->>'reason' = 'stage_lease_expired'
         AND lh.row->>'evidence_ref' = v_evidence_ref
         AND lh.row->>'lifecycle_state' = 'RECOVERY_REQUIRED'
         AND (lh.row->>'checkpoint_version') = (v_run.latest_checkpoint_version + 1)::text
    ) THEN
      RAISE EXCEPTION 'stage_lease_recovery_invalid';
    END IF;
    IF NOT EXISTS (
      SELECT 1
        FROM jsonb_array_elements(p_checkpoint->'engine_record'->'stages') s
       WHERE s->>'stage' = v_stage
    ) THEN
      RAISE EXCEPTION 'stage_lease_recovery_invalid';
    END IF;
    IF NOT EXISTS (
      SELECT 1
        FROM jsonb_array_elements(p_checkpoint->'engine_record'->'stages') s
       WHERE s->>'stage' = v_stage AND s->>'status' IS DISTINCT FROM 'COMPLETED'
    ) THEN
      RAISE EXCEPTION 'interrupted_stage_already_completed';
    END IF;
    v_result_checkpoint := p_checkpoint;
    v_checkpoint_created := true;
    v_healed := (v_latest_lease.event->>'status' = 'RECOVERY_REQUIRED');
  END IF;

  IF v_lease_created THEN
    INSERT INTO public.athena_cognitive_stage_lease_events (
      tenant_id, cognitive_run_id, lease_id, lease_version, event_digest,
      previous_event_digest, event
    ) VALUES (
      p_tenant_id, p_cognitive_run_id, p_lease_id, v_lease_version_after,
      p_event->>'event_digest', p_event->>'previous_event_digest', p_event
    );
  END IF;
  IF v_checkpoint_created THEN
    INSERT INTO public.athena_cognitive_run_checkpoints (
      tenant_id, cognitive_run_id, checkpoint_version, checkpoint_digest,
      previous_checkpoint_digest, submission_digest, request_idempotency_key,
      lifecycle_state, recorded_at, checkpoint
    ) VALUES (
      p_tenant_id, p_cognitive_run_id, v_run.latest_checkpoint_version + 1,
      p_checkpoint->>'checkpoint_digest',
      p_checkpoint->>'previous_checkpoint_digest',
      p_checkpoint->>'submission_digest',
      p_checkpoint->>'request_idempotency_key',
      'RECOVERY_REQUIRED',
      (p_checkpoint->>'recorded_at')::timestamptz,
      p_checkpoint
    );
    UPDATE public.athena_cognitive_runs
       SET latest_checkpoint_version = v_run.latest_checkpoint_version + 1,
           lifecycle_state = 'RECOVERY_REQUIRED',
           checkpoint_digest = p_checkpoint->>'checkpoint_digest',
           updated_at = (p_checkpoint->>'recorded_at')::timestamptz
     WHERE tenant_id = p_tenant_id AND cognitive_run_id = p_cognitive_run_id;
  END IF;
  v_created := v_lease_created OR v_checkpoint_created;
  RETURN jsonb_build_object(
    'schema_version', 'athena.cognitive_stage_lease_recovery_result.v1',
    'created', v_created,
    'idempotent_replay', NOT v_created,
    'lease_created', v_lease_created,
    'checkpoint_created', v_checkpoint_created,
    'healed_partial_recovery', v_healed,
    'lease', v_result_lease,
    'checkpoint', v_result_checkpoint,
    'run_lifecycle_state', 'RECOVERY_REQUIRED',
    'run_checkpoint_version', (v_result_checkpoint->>'checkpoint_version')::integer,
    'recovery_evidence_ref', v_evidence_ref,
    'recovery_owner', COALESCE(v_result_lease->>'recovery_owner', btrim(p_recovery_owner)),
    'requested_recovery_owner', btrim(p_recovery_owner),
    'expected_lease_version', p_expected_lease_version,
    'expected_lease_epoch', p_expected_lease_epoch,
    'expected_engine_run_revision', p_expected_engine_run_revision,
    'storage_atomicity', 'single_database_transaction',
    'database_transaction', true,
    'single_transaction', true,
    'atomic_transaction', true,
    'reconciliation_performed', false,
    'stage_replay_performed', false,
    'execution_authority', 'none'
  );
END;
$$;

REVOKE ALL ON FUNCTION public.guard_athena_cognitive_append_only() FROM PUBLIC;
REVOKE ALL ON FUNCTION public.athena_append_cognitive_checkpoint(text,text,integer,jsonb) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.athena_read_cognitive_checkpoints(text,text) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.athena_list_cognitive_runs(text,integer) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.athena_append_cognitive_stage_lease_event(text,text,text,integer,jsonb) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.athena_read_cognitive_stage_lease_events(text,text) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.athena_recover_expired_cognitive_stage_lease(text,text,text,text,integer,integer,integer,integer,timestamptz,jsonb,jsonb) FROM PUBLIC;

GRANT EXECUTE ON FUNCTION public.athena_append_cognitive_checkpoint(text,text,integer,jsonb) TO empire_athena_runtime;
GRANT EXECUTE ON FUNCTION public.athena_read_cognitive_checkpoints(text,text) TO empire_athena_runtime;
GRANT EXECUTE ON FUNCTION public.athena_list_cognitive_runs(text,integer) TO empire_athena_runtime;
GRANT EXECUTE ON FUNCTION public.athena_append_cognitive_stage_lease_event(text,text,text,integer,jsonb) TO empire_athena_runtime;
GRANT EXECUTE ON FUNCTION public.athena_read_cognitive_stage_lease_events(text,text) TO empire_athena_runtime;
GRANT EXECUTE ON FUNCTION public.athena_recover_expired_cognitive_stage_lease(text,text,text,text,integer,integer,integer,integer,timestamptz,jsonb,jsonb) TO empire_athena_runtime;

COMMIT;
