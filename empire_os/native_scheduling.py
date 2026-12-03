"""Native appointment helpers; database authorization remains authoritative."""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo


def local_instant(local, zone, fold=None):
    """Resolve a wall time explicitly; reject gaps and unspecified ambiguous times."""
    if local.tzinfo is not None:
        raise ValueError('naive local wall time required')
    tz = ZoneInfo(zone)
    candidates = {}
    for f in (0, 1):
        aware = local.replace(tzinfo=tz, fold=f)
        utc = aware.astimezone(timezone.utc)
        if utc.astimezone(tz).replace(tzinfo=None) == local:
            candidates[f] = utc
    if not candidates:
        raise ValueError('nonexistent local time')
    if len(set(candidates.values())) > 1 and fold not in (0, 1):
        raise ValueError('ambiguous local time requires fold')
    if fold is not None and fold not in (0, 1):
        raise ValueError('invalid fold')
    return candidates[fold if fold is not None else 0]


def available(start, end, busy):
    """Check half-open aware intervals; DB must recheck during booking."""
    def instant(value):
        if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
            raise ValueError('aware datetime required')
        return value.astimezone(timezone.utc)
    start, end = instant(start), instant(end)
    if end <= start:
        raise ValueError('invalid interval')
    for left, right in busy:
        left, right = instant(left), instant(right)
        if right <= left:
            raise ValueError('invalid busy interval')
        if start < right and left < end:
            return False
    return True


def route_host(hosts, start, end):
    """Choose the lexically first available host from trusted availability."""
    return next((host for host in sorted(hosts) if available(start, end, hosts[host])), None)


def mutate(connection, tenant, action, key, appointment, prospect, host, slug,
           start=None, end=None, evidence=None):
    """Run one operation on an idle connection, committing or rolling back."""
    for value in (start, end):
        if value is not None and (value.tzinfo is None or value.utcoffset() is None):
            raise ValueError('aware datetime required')
    try:
        with connection.cursor() as cur:
            cur.execute('SELECT public.native_appointment_apply(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',
                        (tenant, action, key, appointment, prospect, host, slug, start, end, evidence))
            result = cur.fetchone()[0]
        connection.commit()
        return result
    except BaseException:
        connection.rollback()
        raise
