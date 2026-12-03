"""Held native branded-link registry and redirect resolution.

Construct the registry only from owner-approved configuration. The request host
must come from the deployment's verified host/property resolver, not a forwarded
header. This module does not collect events, set cookies, or open a database.
"""
from dataclasses import dataclass
import re
from urllib.parse import urlsplit
from uuid import UUID

_KEY = re.compile(r"[A-Za-z0-9_-]{1,128}\Z")
_HOST = re.compile(r"(?=.{1,253}\Z)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}\Z")


def _https_url(value):
    if not isinstance(value, str) or not value.isascii() or len(value) > 2048:
        raise ValueError('invalid approved destination')
    if any(ord(c) <= 32 or ord(c) == 127 for c in value) or '\\' in value:
        raise ValueError('invalid approved destination')
    try:
        parts = urlsplit(value)
        port = parts.port
    except ValueError:
        raise ValueError('invalid approved destination') from None
    if (parts.scheme != 'https' or not parts.netloc or parts.username is not None
            or parts.password is not None or not parts.hostname
            or not _HOST.fullmatch(parts.hostname) or parts.hostname != parts.hostname.lower()
            or parts.netloc != parts.hostname + (':' + str(port) if port is not None else '')
            or (port is not None and not 1 <= port <= 65535)):
        raise ValueError('invalid approved destination')
    return value


@dataclass(frozen=True)
class ApprovedLink:
    tenant_id: str
    property_key: str
    host: str
    slug: str
    destination: str
    campaign_id: str
    evidence_ref: str


class BrandedLinkRegistry:
    """Immutable snapshot of exact owner-approved links; no request URL input."""
    def __init__(self, links):
        rows = {}
        for link in links:
            if not isinstance(link, ApprovedLink):
                raise ValueError('approved link required')
            try:
                tenant = UUID(link.tenant_id)
            except (ValueError, TypeError, AttributeError):
                raise ValueError('invalid tenant') from None
            if str(tenant) != link.tenant_id or tenant.version not in (4, 7):
                raise ValueError('invalid tenant')
            if (link.property_key != 'empire-ai.co.uk' or not isinstance(link.host, str)
                    or not _HOST.fullmatch(link.host)
                    or any(not isinstance(x, str) or not _KEY.fullmatch(x)
                           for x in (link.slug, link.campaign_id, link.evidence_ref))):
                raise ValueError('invalid approved link')
            _https_url(link.destination)
            key = (link.tenant_id, link.property_key, link.host, link.slug)
            if key in rows:
                raise ValueError('duplicate approved link')
            rows[key] = link
        self._rows = rows

    def resolve(self, *, verified_tenant_id, verified_property_key, verified_host, slug):
        """Return the exact registered link or None; authority comes from caller.

        The caller must independently verify tenant and host/property ownership.
        No consent assertion is accepted and resolution itself records nothing.
        """
        if not all(isinstance(v, str) for v in
                   (verified_tenant_id, verified_property_key, verified_host, slug)):
            return None
        return self._rows.get((verified_tenant_id, verified_property_key, verified_host, slug))
