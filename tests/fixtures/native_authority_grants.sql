INSERT INTO public.empire_tenant_role_bindings(role_name,tenant_id,evidence_ref) VALUES
 ('native_writer_a','00000000-0000-0000-0000-000000000001','proof'),('native_writer_other','00000000-0000-0000-0000-000000000001','proof'),('native_writer_b','00000000-0000-0000-0000-000000000002','proof');
INSERT INTO public.empire_crm_tenant_memberships(tenant_id,subject,role,status,evidence_ref,verified_at) VALUES
 ('00000000-0000-0000-0000-000000000001','actor-a','operator','active','proof',now()),
 ('00000000-0000-0000-0000-000000000001','actor-other','operator','active','proof',now()),
 ('00000000-0000-0000-0000-000000000002','actor-b','owner','active','proof',now());
INSERT INTO public.native_actor_bindings(role_name,tenant_id,subject,evidence_ref) VALUES
 ('native_writer_a','00000000-0000-0000-0000-000000000001','actor-a','proof'),
 ('native_writer_other','00000000-0000-0000-0000-000000000001','actor-other','proof'),
 ('native_writer_b','00000000-0000-0000-0000-000000000002','actor-b','proof');
GRANT EXECUTE ON FUNCTION public.native_appointment_apply(uuid,text,text,uuid,uuid,text,text,timestamptz,timestamptz,text) TO native_writer_a,native_writer_other,native_writer_b;
GRANT SELECT, INSERT, UPDATE ON public.native_owner_grants TO native_fixture_issuer;

CREATE POLICY native_fixture_issuer_all ON public.native_owner_grants TO native_fixture_issuer USING (true) WITH CHECK (true);
