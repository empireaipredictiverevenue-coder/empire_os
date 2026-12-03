-- Disposable test role: wrapper only, no direct native_apply permission.
CREATE ROLE native_wrapper_writer LOGIN;
INSERT INTO public.empire_tenant_role_bindings(role_name,tenant_id,evidence_ref) VALUES ('native_wrapper_writer','00000000-0000-0000-0000-000000000001','proof');
INSERT INTO public.native_actor_bindings(role_name,tenant_id,subject,evidence_ref) VALUES ('native_wrapper_writer','00000000-0000-0000-0000-000000000001','actor-a','proof');
GRANT EXECUTE ON FUNCTION public.native_appointment_resolve_apply(uuid,text,text,text,uuid,uuid,text,text,timestamptz,timestamptz) TO native_wrapper_writer;
