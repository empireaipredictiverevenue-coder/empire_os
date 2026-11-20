import json
from types import SimpleNamespace
from scripts import triage_one_first_sale_domain_relationship_readonly_20261120 as audit


def record(label, n=1):
    return json.dumps({'source_row_count':n,'relation_class':label,
                       'identifiers_disclosed':False,'external_actions':False})


def test_exact_and_www_alias_both_stay_unverified_not_rejected():
    for relation in ('EXACT_SUBMITTED_DOMAIN','POTENTIAL_WWW_ALIAS'):
        r=audit.classify(0,record(relation))
        assert r['status']=='DOMAIN_RELATION_CLASSIFIED_RESEARCH_ONLY'
        assert r['relation_class']==relation
        assert r['next_action']=='RECHECK_NORMALIZED_DOMAIN_WITH_ORIGINAL_SOURCE_OWNER'
        assert r['business_identity_verified'] is False
        assert r['outbound_authorized'] is False


def test_distinct_email_provider_and_subdomain_still_require_association_evidence():
    for relation in ('RELATED_SUBDOMAIN_SELF_REPORTED','PUBLIC_EMAIL_PROVIDER',
                     'DISTINCT_DOMAIN_UNVERIFIED','MISSING_DOMAIN_EVIDENCE'):
        r=audit.classify(0,record(relation))
        assert r['next_action']=='VERIFY_BUSINESS_CONTACT_ASSOCIATION_FROM_FIRST_PARTY_EVIDENCE'
        assert r['tenant_links_created'] is False
        assert r['db_writes'] is False


def test_untrusted_or_multiple_rows_fail_closed():
    for raw in ('', '{}','invalid',record('POTENTIAL_WWW_ALIAS',2),
                record('NOT_ALLOWED'),
                json.dumps({**json.loads(record('POTENTIAL_WWW_ALIAS')),'email':'sensitive@example.com'})):
        r=audit.classify(0,raw)
        assert r['status']=='HELD' and r['identifiers_disclosed'] is False


def test_root_required_and_sql_transaction_is_read_only():
    assert audit.run(uid=1000)['reason_code']=='PRIVILEGED_CANONICAL_DB_OWNER_REQUIRED'
    assert 'BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY' in audit.QUERY
    assert audit.QUERY.strip().endswith('ROLLBACK;')
    assert audit.QUERY.count(r'^www\.') == 2  # Postgres regex: literal dot in www.
    assert r'^www\\.' not in audit.QUERY  # No double-escaped SQL pattern.
    assert not any(f'{word} ' in audit.QUERY for word in ('UPDATE','INSERT','DELETE','TRUNCATE'))
    def driver(args,**kw):
        assert args[:3]==['/usr/sbin/runuser','-u','postgres']
        assert args[args.index('-d')+1]=='empiredb'
        return SimpleNamespace(returncode=0,stdout=record('POTENTIAL_WWW_ALIAS'))
    result=audit.run(uid=0,runner=driver)
    assert result['relation_class']=='POTENTIAL_WWW_ALIAS'
    assert 'sensitive@example.com' not in str(result)
