"""Held native redirect decision and signed, privacy-minimal receipt admission.

Resolvers and signing keys are independently provisioned owner authorities. This
module issues no cookie, owns no HTTP endpoint, and accepts no raw request headers.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

FIELDS = frozenset({'tenant_id', 'property_key', 'host', 'slug', 'campaign_id',
                    'session_digest', 'event_nonce', 'occurred_at', 'signature'})

@dataclass(frozen=True)
class RedirectDecision:
    destination: str
    outcome: str
    set_cookie: bool = False


def decide_redirect(*, registry, host_authority, session_authority, consent_authority,
                    slug, signed_event, event_public_key, admission, accept, now):
    """Resolve using trusted authorities; unknown consent always redirects only.

    Host resolver returns (tenant, property, host); session resolver returns an
    independently authenticated session digest or None. Neither consumes headers
    or a browser consent flag here. Exceptions in consent resolution fail closed.
    """
    scope = host_authority()
    if not isinstance(scope, tuple) or len(scope) != 3:
        raise ValueError('verified host authority required')
    link = registry.resolve(verified_tenant_id=scope[0], verified_property_key=scope[1],
                            verified_host=scope[2], slug=slug)
    if link is None:
        raise ValueError('unregistered link')
    try:
        session = session_authority()
        consent = consent_authority(scope[0], scope[1], session) if session else None
    except Exception:
        consent = None
        session = None
    if consent is not True or not session:
        return RedirectDecision(link.destination, 'redirect_only')
    if not isinstance(signed_event, dict) or set(signed_event) != FIELDS:
        raise ValueError('exact signed event required')
    payload = {k: signed_event[k] for k in FIELDS if k != 'signature'}
    if any(payload[k] != v for k, v in (('tenant_id', link.tenant_id),
        ('property_key', link.property_key), ('host', link.host), ('slug', link.slug),
        ('campaign_id', link.campaign_id), ('session_digest', session))):
        raise ValueError('event authority mismatch')
    try:
        encoded = json.dumps(payload, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False).encode('ascii')
        sig = bytes.fromhex(signed_event['signature'])
        if len(sig) != 64 or signed_event['signature'] != sig.hex():
            raise ValueError('invalid signature')
        Ed25519PublicKey.from_public_bytes(event_public_key).verify(sig, b'empire-native-redirect-054:' + encoded)
        stamp = payload['occurred_at']
        if not isinstance(stamp, str) or not stamp.endswith('Z'):
            raise ValueError('invalid occurrence')
        occurrence = datetime.fromisoformat(stamp[:-1] + '+00:00')
        if occurrence.tzinfo is None or occurrence.astimezone(timezone.utc).isoformat().replace('+00:00', 'Z') != stamp:
            raise ValueError('noncanonical occurrence')
    except (InvalidSignature, TypeError, ValueError, UnicodeError, KeyError) as exc:
        raise ValueError('invalid signed event') from exc
    row = admission.prepare_event(session_digest=session, event_nonce=payload['event_nonce'],
        event_kind='branded_link_redirect', page_key='branded_link_redirect', occurred_at=occurrence, now=now)
    if row[0] != link.tenant_id or row[1] != link.property_key:
        raise ValueError('admission scope mismatch')
    outcome = accept(row, hashlib.sha256(encoded).hexdigest(), link.campaign_id, link.slug, payload['host'])
    if outcome not in ('accepted', 'duplicate', 'conflict'):
        raise ValueError('invalid acceptance result')
    return RedirectDecision(link.destination, outcome)


def atomic_acceptor(connect):
    """Call the held scalar writer in one READ COMMITTED transaction."""
    def accept(row, digest, campaign, slug, host):
        conn = connect()
        try:
            if conn.autocommit:
                raise ValueError('transaction required')
            with conn.cursor() as cur:
                cur.execute('SET TRANSACTION ISOLATION LEVEL READ COMMITTED')
                cur.execute('SELECT public.empire_analytics_native_accept(%s,%s,%s,%s,%s,%s,%s,%s,%s)',
                            (row[0], row[2], row[3], row[6], digest, campaign, slug, host, row[5]))
                result = cur.fetchone()[0]
            if result == 'conflict': conn.rollback()
            else: conn.commit()
            return result
        except BaseException:
            conn.rollback()
            raise
        finally:
            conn.close()
    return accept
