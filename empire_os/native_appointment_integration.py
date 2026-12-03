"""Owner-injected native appointment authority; no authority is configured here."""
from dataclasses import dataclass
from typing import Callable



@dataclass(frozen=True)
class NativeAppointmentGrant:
    # Issued only by the owner resolver after authenticating the principal and
    # looking up exact prospect, appointment, calendar and scheduling evidence.
    tenant_id: str
    appointment_id: str
    prospect_id: str
    host: str
    event_type: str
    evidence_ref: str | None
    connect: Callable
    verified_subject: str | None = None


def execute_grant(grant, action, key, start, end):
    """Use a fresh dedicated mutation connection, never the CRM reader."""
    connection = grant.connect()
    try:
        if not grant.verified_subject:
            raise ValueError("verified subject required")
        try:
            with connection.cursor() as cur:
                cur.execute(
                    "SELECT public.native_appointment_resolve_apply(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    (grant.tenant_id, grant.verified_subject, action, key,
                     grant.appointment_id, grant.prospect_id, grant.host,
                     grant.event_type, start, end))
                result = cur.fetchone()[0]
            connection.commit()
            return result
        except BaseException:
            connection.rollback()
            raise
    finally:
        connection.close()
