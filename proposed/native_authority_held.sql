-- HELD candidate only: integrate with the existing appointment contract; no runtime provisioning.
-- The owner issues dedicated LOGIN-to-subject bindings and controls all authority rows.
CREATE ROLE native_appointment_definer NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
CREATE TABLE public.native_actor_bindings (
 role_name name PRIMARY KEY, tenant_id uuid NOT NULL, subject text NOT NULL,
 active boolean NOT NULL DEFAULT true, evidence_ref text NOT NULL CHECK (length(btrim(evidence_ref)) BETWEEN 1 AND 512),
 FOREIGN KEY (tenant_id,subject) REFERENCES public.empire_crm_tenant_memberships(tenant_id,subject)
);
REVOKE ALL ON public.native_actor_bindings FROM PUBLIC;
-- Row locks require UPDATE privilege. Restrict its RLS policies to lock-only;
-- never grant membership in this dedicated function-owner role to a runtime.
ALTER TABLE public.native_actor_bindings ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.native_actor_bindings FORCE ROW LEVEL SECURITY;
CREATE POLICY native_actor_read ON public.native_actor_bindings FOR SELECT TO native_appointment_definer USING (true);
CREATE POLICY native_actor_lock ON public.native_actor_bindings FOR UPDATE TO native_appointment_definer USING (true) WITH CHECK (false);
-- 018's resolver is owned by the table owner and continues to bypass non-forced RLS.
ALTER TABLE public.empire_tenant_role_bindings ENABLE ROW LEVEL SECURITY;
CREATE POLICY native_binding_read ON public.empire_tenant_role_bindings FOR SELECT TO native_appointment_definer USING (true);
CREATE POLICY native_binding_lock ON public.empire_tenant_role_bindings FOR UPDATE TO native_appointment_definer USING (true) WITH CHECK (false);
GRANT SELECT, UPDATE ON public.native_actor_bindings, public.empire_tenant_role_bindings, public.empire_crm_tenant_memberships TO native_appointment_definer;
CREATE POLICY native_membership_lock ON public.empire_crm_tenant_memberships FOR UPDATE TO native_appointment_definer USING (true) WITH CHECK (false);
CREATE POLICY native_membership_read ON public.empire_crm_tenant_memberships FOR SELECT TO native_appointment_definer USING (true);
GRANT EXECUTE ON FUNCTION public.empire_current_tenant_id() TO native_appointment_definer;
GRANT SELECT, UPDATE ON public.prospect_entity_links, public.tenant_business_entity_bindings TO native_appointment_definer;
GRANT SELECT, INSERT, UPDATE ON public.crm_appointments TO native_appointment_definer;
-- Existing permissive appointment policy uses the 018 resolver. Explicit role policy
-- also limits this restricted definer to the session's canonical tenant.
CREATE POLICY native_appointment_definer_scope ON public.crm_appointments TO native_appointment_definer USING (tenant_id=public.empire_current_tenant_id()) WITH CHECK (tenant_id=public.empire_current_tenant_id());
-- Retire the earlier draft entry point, which does not recheck current membership.
DROP FUNCTION public.native_appointment(uuid,text,text,uuid,uuid,text,text,timestamptz,timestamptz,text);
CREATE TABLE public.native_owner_grants (
 tenant_id uuid NOT NULL, evidence_ref text NOT NULL CHECK (length(btrim(evidence_ref)) BETWEEN 1 AND 255),
 actor text NOT NULL CHECK (length(btrim(actor)) BETWEEN 1 AND 255),
 prospect_id uuid NOT NULL REFERENCES public.prospects(id) ON DELETE RESTRICT,
 appointment_id uuid NOT NULL, host_id text NOT NULL, event_type_slug text NOT NULL,
 action text NOT NULL CHECK (action IN ('book','reschedule','cancel')),
 start_at timestamptz NOT NULL, end_at timestamptz NOT NULL CHECK(end_at>start_at),
 expires_at timestamptz NOT NULL, revoked_at timestamptz,
 PRIMARY KEY (tenant_id,evidence_ref)
);
-- For cancellation the interval identifies the exact current appointment target.
CREATE TABLE public.native_requests (
 tenant_id uuid NOT NULL, request_key text NOT NULL, request jsonb NOT NULL,
 result text NOT NULL, PRIMARY KEY (tenant_id,request_key)
);
REVOKE ALL ON public.native_owner_grants, public.native_requests FROM PUBLIC;
ALTER TABLE public.native_owner_grants ENABLE ROW LEVEL SECURITY;
CREATE POLICY native_grant_read ON public.native_owner_grants FOR SELECT TO native_appointment_definer USING (true);
CREATE POLICY native_grant_lock ON public.native_owner_grants FOR UPDATE TO native_appointment_definer USING (true) WITH CHECK (false);
GRANT SELECT, UPDATE ON public.native_owner_grants TO native_appointment_definer;
GRANT SELECT, INSERT ON public.native_requests TO native_appointment_definer;

CREATE FUNCTION public.native_appointment_apply(p_tenant uuid, p_action text, p_request_key text,
 p_appointment uuid, p_prospect uuid, p_host text, p_slug text, p_starts timestamptz,
 p_ends timestamptz, p_evidence text) RETURNS text
 LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,public AS $$
<<native_apply>>
DECLARE v_actor text; v_appointment public.crm_appointments%ROWTYPE; v_old public.native_requests%ROWTYPE;
 v_req jsonb; v_outcome text; v_scope_entity uuid;
BEGIN
 IF native_appointment_apply.p_tenant IS NULL OR native_appointment_apply.p_tenant IS DISTINCT FROM public.empire_current_tenant_id() THEN RAISE EXCEPTION 'tenant scope unavailable'; END IF;
 SELECT b.subject INTO native_apply.v_actor FROM public.native_actor_bindings b
 JOIN public.empire_tenant_role_bindings t ON t.role_name=b.role_name AND t.tenant_id=b.tenant_id
 JOIN public.empire_crm_tenant_memberships m ON m.tenant_id=b.tenant_id AND m.subject=b.subject
 WHERE b.role_name=session_user AND b.tenant_id=native_appointment_apply.p_tenant AND b.active AND t.active
 AND EXISTS (SELECT 1 FROM pg_catalog.pg_roles r WHERE r.rolname=session_user AND r.rolcanlogin AND NOT r.rolsuper AND NOT r.rolbypassrls)
 AND NOT pg_catalog.pg_has_role(session_user, 'empiredb_tenant_reader', 'MEMBER')
 AND m.role IN ('owner','admin','operator') AND m.status='active' AND m.revoked_at IS NULL
 AND m.verified_at<=clock_timestamp() AND btrim(m.evidence_ref)<>''
 AND (m.valid_until IS NULL OR m.valid_until>clock_timestamp()) FOR SHARE OF b,t,m;
 IF NOT FOUND THEN RAISE EXCEPTION 'verified actor unavailable'; END IF;
 IF native_appointment_apply.p_action IS NULL OR native_appointment_apply.p_action NOT IN ('book','reschedule','cancel') OR native_appointment_apply.p_request_key IS NULL OR length(btrim(native_appointment_apply.p_request_key)) NOT BETWEEN 1 AND 255
 OR native_appointment_apply.p_appointment IS NULL OR native_appointment_apply.p_prospect IS NULL OR native_appointment_apply.p_host IS NULL OR length(btrim(native_appointment_apply.p_host)) NOT BETWEEN 1 AND 255
 OR native_appointment_apply.p_slug IS NULL OR length(btrim(native_appointment_apply.p_slug)) NOT BETWEEN 1 AND 255 OR native_appointment_apply.p_starts IS NULL OR native_appointment_apply.p_ends IS NULL OR native_appointment_apply.p_ends<=native_appointment_apply.p_starts
 OR native_appointment_apply.p_evidence IS NULL OR length(btrim(native_appointment_apply.p_evidence)) NOT BETWEEN 1 AND 255 THEN RAISE EXCEPTION 'invalid request'; END IF;
 native_apply.v_req := jsonb_build_array(native_apply.v_actor,native_appointment_apply.p_action,native_appointment_apply.p_appointment,native_appointment_apply.p_prospect,native_appointment_apply.p_host,native_appointment_apply.p_slug,extract(epoch FROM native_appointment_apply.p_starts),extract(epoch FROM native_appointment_apply.p_ends),native_appointment_apply.p_evidence);
 PERFORM pg_advisory_xact_lock(hashtextextended(native_appointment_apply.p_tenant::text,841902));
 -- Lock both scope rows: concurrent deactivation or expiry changes serialize
 -- with this transaction. Clock time is checked after locks are acquired.
 SELECT l.entity_id INTO native_apply.v_scope_entity FROM public.prospect_entity_links l
 JOIN public.tenant_business_entity_bindings b ON b.entity_id=l.entity_id
 WHERE l.prospect_id=native_appointment_apply.p_prospect AND l.active AND b.tenant_id=native_appointment_apply.p_tenant AND b.active
 AND b.valid_from<=clock_timestamp() AND (b.valid_until IS NULL OR b.valid_until>clock_timestamp())
 FOR SHARE OF l,b;
 IF NOT FOUND THEN RAISE EXCEPTION 'prospect outside tenant scope'; END IF;
 PERFORM 1 FROM public.native_owner_grants g WHERE g.tenant_id=native_appointment_apply.p_tenant AND g.evidence_ref=native_appointment_apply.p_evidence
 AND g.actor=native_apply.v_actor AND g.prospect_id=native_appointment_apply.p_prospect AND g.appointment_id=native_appointment_apply.p_appointment
 AND g.host_id=native_appointment_apply.p_host AND g.event_type_slug=native_appointment_apply.p_slug AND g.action=native_appointment_apply.p_action
 AND g.start_at=native_appointment_apply.p_starts AND g.end_at=native_appointment_apply.p_ends AND g.revoked_at IS NULL
 AND g.expires_at>clock_timestamp() FOR SHARE;
 IF NOT FOUND THEN RAISE EXCEPTION 'appointment authority unavailable'; END IF;
 -- Recheck time after waiting on row locks; revocation updates wait until commit.
 IF NOT EXISTS (SELECT 1 FROM public.empire_crm_tenant_memberships m WHERE m.tenant_id=native_appointment_apply.p_tenant AND m.subject=native_apply.v_actor AND m.status='active' AND m.role IN ('owner','admin','operator') AND m.revoked_at IS NULL AND m.verified_at<=clock_timestamp() AND btrim(m.evidence_ref)<>'' AND (m.valid_until IS NULL OR m.valid_until>clock_timestamp())) OR NOT EXISTS (SELECT 1 FROM public.native_owner_grants g WHERE g.tenant_id=native_appointment_apply.p_tenant AND g.evidence_ref=native_appointment_apply.p_evidence AND g.revoked_at IS NULL AND g.expires_at>clock_timestamp())
 OR NOT EXISTS (SELECT 1 FROM public.prospect_entity_links l JOIN public.tenant_business_entity_bindings b ON b.entity_id=l.entity_id WHERE l.prospect_id=native_appointment_apply.p_prospect AND l.entity_id=native_apply.v_scope_entity AND l.active AND b.tenant_id=native_appointment_apply.p_tenant AND b.active AND b.valid_from<=clock_timestamp() AND (b.valid_until IS NULL OR b.valid_until>clock_timestamp())) THEN RAISE EXCEPTION 'authority expired'; END IF;
 SELECT * INTO native_apply.v_old FROM public.native_requests r WHERE r.tenant_id=native_appointment_apply.p_tenant AND r.request_key=native_appointment_apply.p_request_key;
 IF FOUND THEN
  IF native_apply.v_old.request IS DISTINCT FROM native_apply.v_req THEN RAISE EXCEPTION 'idempotency conflict'; END IF;
  RETURN native_apply.v_old.result;
 END IF;
 SELECT * INTO native_apply.v_appointment FROM public.crm_appointments x WHERE x.tenant_id=native_appointment_apply.p_tenant AND x.appointment_id=native_appointment_apply.p_appointment FOR UPDATE;
 IF native_appointment_apply.p_action='book' THEN
  IF FOUND THEN RAISE EXCEPTION 'appointment exists'; END IF;
  INSERT INTO public.crm_appointments(tenant_id,appointment_id,prospect_id,provider,host_id,event_type_slug,state,start_at,end_at,scheduling_evidence_ref) VALUES(native_appointment_apply.p_tenant,native_appointment_apply.p_appointment,native_appointment_apply.p_prospect,'native',native_appointment_apply.p_host,native_appointment_apply.p_slug,'confirmed',native_appointment_apply.p_starts,native_appointment_apply.p_ends,native_appointment_apply.p_evidence);
  native_apply.v_outcome := 'confirmed';
 ELSE
  IF NOT FOUND OR native_apply.v_appointment.provider<>'native' OR native_apply.v_appointment.state<>'confirmed' OR native_apply.v_appointment.prospect_id<>native_appointment_apply.p_prospect OR native_apply.v_appointment.host_id<>native_appointment_apply.p_host OR native_apply.v_appointment.event_type_slug<>native_appointment_apply.p_slug THEN RAISE EXCEPTION 'appointment unavailable'; END IF;
  IF native_appointment_apply.p_action='cancel' AND (native_apply.v_appointment.start_at<>native_appointment_apply.p_starts OR native_apply.v_appointment.end_at<>native_appointment_apply.p_ends) THEN RAISE EXCEPTION 'cancellation target changed'; END IF;
  native_apply.v_outcome := CASE WHEN native_appointment_apply.p_action='cancel' THEN 'cancelled' ELSE 'confirmed' END;
  UPDATE public.crm_appointments AS ca SET state=native_apply.v_outcome,
   start_at=CASE WHEN native_appointment_apply.p_action='reschedule' THEN native_appointment_apply.p_starts ELSE ca.start_at END,
   end_at=CASE WHEN native_appointment_apply.p_action='reschedule' THEN native_appointment_apply.p_ends ELSE ca.end_at END
   WHERE ca.tenant_id=native_appointment_apply.p_tenant AND ca.appointment_id=native_appointment_apply.p_appointment;
 END IF;
 INSERT INTO public.native_requests VALUES(native_appointment_apply.p_tenant,native_appointment_apply.p_request_key,native_apply.v_req,native_apply.v_outcome);
 RETURN native_apply.v_outcome;
END $$;
REVOKE ALL ON FUNCTION public.native_appointment_apply(uuid,text,text,uuid,uuid,text,text,timestamptz,timestamptz,text) FROM PUBLIC;
-- Owner explicitly provisions separate issuer and executor privileges after
-- review; runtime must have no direct DML or grant issuance privileges.

GRANT CREATE ON SCHEMA public TO native_appointment_definer;
ALTER FUNCTION public.native_appointment_apply(uuid,text,text,uuid,uuid,text,text,timestamptz,timestamptz,text) OWNER TO native_appointment_definer;
REVOKE CREATE ON SCHEMA public FROM native_appointment_definer;
