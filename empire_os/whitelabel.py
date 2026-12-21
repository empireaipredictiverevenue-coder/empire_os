#!/usr/bin/env python3
"""White-label config stored in the same database as EmpireOS tenant records.

Per-tenant branding is read by tenant-aware portal and email renderers.
The caller must enforce tenant authorization before reading or changing a brand.
"""
import json
import os
import sqlite3


SCHEMA = """
CREATE TABLE IF NOT EXISTS si_whitelabel (
    tenant_id   TEXT PRIMARY KEY,
    brand_name  TEXT,
    logo_url    TEXT,
    primary_color TEXT DEFAULT '#39ff88',
    domain      TEXT,
    config_json TEXT DEFAULT '{}',
    created_at  TEXT DEFAULT (strftime('%Y-%m-%dT%H:%M:%f','now'))
);
"""


def _db_path(db_path=None):
    return db_path or os.environ.get("EMPIRE_DB_PATH", "empire_os.db")


def init(db_path=None):
    with sqlite3.connect(_db_path(db_path), timeout=15) as conn:
        conn.executescript(SCHEMA)


def set_brand(
    tenant_id, brand_name, logo_url="", primary_color="#39ff88",
    domain="", config=None, db_path=None,
):
    init(db_path)
    with sqlite3.connect(_db_path(db_path), timeout=15) as conn:
        conn.execute(
            "INSERT OR REPLACE INTO si_whitelabel "
            "(tenant_id, brand_name, logo_url, primary_color, domain, config_json) "
            "VALUES (?,?,?,?,?,?)",
            (tenant_id, brand_name, logo_url, primary_color, domain,
             json.dumps(config or {})),
        )


def get_brand(tenant_id, db_path=None):
    init(db_path)
    with sqlite3.connect(_db_path(db_path), timeout=15) as conn:
        row = conn.execute(
            "SELECT brand_name, logo_url, primary_color, domain, config_json "
            "FROM si_whitelabel WHERE tenant_id=?",
            (tenant_id,),
        ).fetchone()
    if not row:
        return None
    return {
        "brand_name": row[0],
        "logo_url": row[1],
        "primary_color": row[2],
        "domain": row[3],
        "config": json.loads(row[4] or "{}"),
    }


if __name__ == "__main__":
    init()
    print("whitelabel schema ready")
