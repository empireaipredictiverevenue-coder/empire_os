#!/usr/bin/env python3
"""One-time, minimal-domain-relation triage for original first-party enquiry.

NEVER prints source company, email, contact, domains or record IDs. No writes,
no corporate identity verification, no marketing permission. Use existing EmpireDB.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
from typing import Callable

SCHEMA = 'empire.first_sale.domain_relation_class.v1'
CLASSES = {
    'EXACT_SUBMITTED_DOMAIN', 'POTENTIAL_WWW_ALIAS',
    'RELATED_SUBDOMAIN_SELF_REPORTED', 'PUBLIC_EMAIL_PROVIDER',
    'DISTINCT_DOMAIN_UNVERIFIED', 'MISSING_DOMAIN_EVIDENCE',
}
# Exact first-party intake source; no raw identifiers leave the privileged SQL.
QUERY = r"""
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;
SET LOCAL statement_timeout='10000ms';
SET LOCAL lock_timeout='2000ms';
WITH one AS MATERIALIZED (
 SELECT lower(btrim(coalesce(evidence->>'company_domain',''))) AS company,
        split_part(lower(btrim(coalesce(evidence->>'contact_email',''))),'@',2) AS sender
 FROM public.prospect_acquisitions
 WHERE source='first_party_commercial_sales_enquiry'
), relationship AS (
 SELECT CASE
   WHEN company='' OR sender='' THEN 'MISSING_DOMAIN_EVIDENCE'
   WHEN company=sender THEN 'EXACT_SUBMITTED_DOMAIN'
   WHEN regexp_replace(company, '^www\.', '')=regexp_replace(sender, '^www\.', '')
     THEN 'POTENTIAL_WWW_ALIAS'
   WHEN company LIKE '%.'||sender OR sender LIKE '%.'||company
     THEN 'RELATED_SUBDOMAIN_SELF_REPORTED'
   WHEN sender IN ('gmail.com','googlemail.com','hotmail.com','outlook.com',
                  'yahoo.com','yahoo.co.uk','icloud.com','aol.com','proton.me',
                  'protonmail.com','live.com') THEN 'PUBLIC_EMAIL_PROVIDER'
   ELSE 'DISTINCT_DOMAIN_UNVERIFIED'
 END AS relationship_class FROM one
)
SELECT jsonb_build_object(
 'source_row_count', (SELECT count(*)::integer FROM one),
 'relation_class', CASE WHEN (SELECT count(*) FROM one)=1
   THEN (SELECT relationship_class FROM relationship) ELSE 'NOT_EXACTLY_ONE' END,
 'identifiers_disclosed', false,
 'external_actions', false
)::text;
ROLLBACK;
"""


def held(reason: str) -> dict:
    return {'schema_version': SCHEMA, 'status': 'HELD', 'reason_code': reason,
            'read_only': True, 'identifiers_disclosed': False,
            'business_identity_verified': False, 'outbound_authorized': False,
            'db_writes': False, 'tenant_links_created': False}


def classify(returncode: int, stdout: str) -> dict:
    if returncode != 0 or not isinstance(stdout, str) or len(stdout)>4096:
        return held('SOURCE_QUERY_UNVERIFIED')
    try:
        lines=[x.strip() for x in stdout.splitlines() if x.strip().startswith('{')]
        if len(lines) != 1: raise ValueError('invalid result count')
        payload=json.loads(lines[0])
        if (not isinstance(payload, dict)
            or set(payload) != {'source_row_count','relation_class','identifiers_disclosed','external_actions'}
            or type(payload['source_row_count']) is not int
            or payload['source_row_count'] != 1
            or payload['relation_class'] not in CLASSES
            or payload['identifiers_disclosed'] is not False
            or payload['external_actions'] is not False):
            raise ValueError('unexpected shape')
    except (KeyError, ValueError, TypeError):
        return held('SOURCE_NOT_EXACTLY_ONE_OR_UNVERIFIED')
    label=payload['relation_class']
    next_step = (
        'RECHECK_NORMALIZED_DOMAIN_WITH_ORIGINAL_SOURCE_OWNER'
        if label in {'POTENTIAL_WWW_ALIAS','EXACT_SUBMITTED_DOMAIN'}
        else 'VERIFY_BUSINESS_CONTACT_ASSOCIATION_FROM_FIRST_PARTY_EVIDENCE'
    )
    return {**held('INDEPENDENT_BUSINESS_IDENTITY_NOT_YET_VERIFIED'),
            'status':'DOMAIN_RELATION_CLASSIFIED_RESEARCH_ONLY',
            'relation_class':label, 'next_action':next_step,
            'first_party_source_rows':1}


def run(*, uid: int|None=None, runner: Callable|None=None) -> dict:
    if (os.geteuid() if uid is None else uid) != 0:
        return held('PRIVILEGED_CANONICAL_DB_OWNER_REQUIRED')
    argv=['/usr/sbin/runuser','-u','postgres','--','/usr/bin/psql',
          '-X','-q','-w','-A','-t','-v','ON_ERROR_STOP=1',
          '-h','/var/run/postgresql','-d','empiredb','-f','-']
    try:
        execute=runner or subprocess.run
        proc=execute(argv,input=QUERY,text=True,capture_output=True,timeout=16,
                     check=False,env={'PATH':'/usr/bin:/bin','LC_ALL':'C',
                                      'PGCONNECT_TIMEOUT':'4'})
        return classify(proc.returncode,proc.stdout)
    except (OSError,ValueError,TypeError,subprocess.TimeoutExpired):
        return held('PRIVILEGED_READ_ONLY_QUERY_FAILED')


def main() -> int:
    p=argparse.ArgumentParser()
    p.add_argument('--read-only',action='store_true')
    args=p.parse_args()
    result=run() if args.read_only else held('EXPLICIT_READ_ONLY_FLAG_REQUIRED')
    print(json.dumps(result,sort_keys=True))
    return 0 if result['status'] != 'HELD' else 2

if __name__=='__main__':
    raise SystemExit(main())
