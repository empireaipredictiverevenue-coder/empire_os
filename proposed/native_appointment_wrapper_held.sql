-- HELD: review and provision explicitly; no runtime role or grant issuance here.
-- Installed after native_authority_held.sql. Only the dedicated nonlogin owner
-- can call native_appointment_apply; provision each writer EXECUTE on wrapper only.
CREATE FUNCTION public.native_appointment_resolve_apply(
 p_tenant uuid, p_expected_subject text, p_action text, p_request_key text,
 p_appointment uuid, p_prospect uuid, p_host text, p_slug text,
 p_starts timestamptz, p_ends timestamptz) RETURNS text
 LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,public AS $$
DECLARE v_actor text; v_evidence text; v_start timestamptz; v_end timestamptz;
 v_prior public.native_requests%ROWTYPE;
BEGIN
 IF p_tenant IS NULL OR p_tenant IS DISTINCT FROM public.empire_current_tenant_id() THEN RAISE EXCEPTION 'tenant scope unavailable'; END IF;
 SELECT b.subject INTO STRICT v_actor FROM public.native_actor_bindings b
 JOIN public.empire_tenant_role_bindings t ON t.role_name=b.role_name AND t.tenant_id=b.tenant_id
 JOIN public.empire_crm_tenant_memberships m ON m.tenant_id=b.tenant_id AND m.subject=b.subject
 JOIN pg_catalog.pg_roles r ON r.rolname=b.role_name
 WHERE b.role_name=session_user AND b.tenant_id=p_tenant AND b.active AND t.active
 AND r.rolcanlogin AND NOT r.rolsuper AND NOT r.rolbypassrls
 AND NOT pg_catalog.pg_has_role(session_user,'empiredb_tenant_reader','MEMBER')
 AND m.status='active' AND m.role IN ('owner','admin','operator') AND m.revoked_at IS NULL
 AND m.verified_at<=clock_timestamp() AND btrim(m.evidence_ref)<>''
 AND (m.valid_until IS NULL OR m.valid_until>clock_timestamp()) FOR SHARE OF b,t,m;
 IF p_expected_subject IS NULL OR v_actor IS DISTINCT FROM p_expected_subject THEN RAISE EXCEPTION 'actor mismatch'; END IF;
 PERFORM pg_advisory_xact_lock(hashtextextended(p_tenant::text,841902));
 SELECT * INTO v_prior FROM public.native_requests r WHERE r.tenant_id=p_tenant AND r.request_key=p_request_key;
 IF FOUND THEN
  IF v_prior.request->0 IS DISTINCT FROM to_jsonb(v_actor)
   OR v_prior.request->1 IS DISTINCT FROM to_jsonb(p_action)
   OR v_prior.request->2 IS DISTINCT FROM to_jsonb(p_appointment)
   OR v_prior.request->3 IS DISTINCT FROM to_jsonb(p_prospect)
   OR v_prior.request->4 IS DISTINCT FROM to_jsonb(p_host)
   OR v_prior.request->5 IS DISTINCT FROM to_jsonb(p_slug)
   OR (p_action='cancel' AND (p_starts IS NOT NULL OR p_ends IS NOT NULL))
   OR (p_action IS DISTINCT FROM 'cancel' AND
       (v_prior.request->6 IS DISTINCT FROM to_jsonb(extract(epoch FROM p_starts))
        OR v_prior.request->7 IS DISTINCT FROM to_jsonb(extract(epoch FROM p_ends)))) THEN
   RAISE EXCEPTION 'idempotency conflict';
  END IF;
  v_start:=to_timestamp((v_prior.request->>6)::double precision);
  v_end:=to_timestamp((v_prior.request->>7)::double precision);
  v_evidence:=v_prior.request->>8;
  RETURN public.native_appointment_apply(p_tenant,p_action,p_request_key,p_appointment,p_prospect,p_host,p_slug,v_start,v_end,v_evidence);
 END IF;
 IF p_action='cancel' THEN
  IF p_starts IS NOT NULL OR p_ends IS NOT NULL THEN RAISE EXCEPTION 'invalid cancellation interval'; END IF;
  SELECT a.start_at,a.end_at INTO STRICT v_start,v_end FROM public.crm_appointments a
  WHERE a.tenant_id=p_tenant AND a.appointment_id=p_appointment AND a.prospect_id=p_prospect
   AND a.host_id=p_host AND a.event_type_slug=p_slug AND a.provider='native' AND a.state='confirmed' FOR UPDATE;
 ELSE
  v_start:=p_starts; v_end:=p_ends;
 END IF;
 SELECT g.evidence_ref INTO STRICT v_evidence FROM public.native_owner_grants g
 WHERE g.tenant_id=p_tenant AND g.actor=v_actor AND g.prospect_id=p_prospect
 AND g.appointment_id=p_appointment AND g.host_id=p_host AND g.event_type_slug=p_slug
 AND g.action=p_action AND g.start_at=v_start AND g.end_at=v_end
 AND g.revoked_at IS NULL AND g.expires_at>clock_timestamp() FOR SHARE;
 RETURN public.native_appointment_apply(p_tenant,p_action,p_request_key,p_appointment,p_prospect,p_host,p_slug,v_start,v_end,v_evidence);
END $$;
REVOKE ALL ON FUNCTION public.native_appointment_resolve_apply(uuid,text,text,text,uuid,uuid,text,text,timestamptz,timestamptz) FROM PUBLIC;
GRANT CREATE ON SCHEMA public TO native_appointment_definer;
ALTER FUNCTION public.native_appointment_resolve_apply(uuid,text,text,text,uuid,uuid,text,text,timestamptz,timestamptz) OWNER TO native_appointment_definer;
REVOKE CREATE ON SCHEMA public FROM native_appointment_definer;
-- Ensure provisioned writers cannot bypass principal and exact-grant resolution.
REVOKE ALL ON FUNCTION public.native_appointment_apply(uuid,text,text,uuid,uuid,text,text,timestamptz,timestamptz,text) FROM PUBLIC;
