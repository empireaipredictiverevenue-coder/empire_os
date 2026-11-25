from datetime import datetime, timezone, timedelta
import pytest
from empire_os import agent_web_runtime as runtime

@pytest.fixture
def evidence(monkeypatch):
    stamp = datetime.now(timezone.utc).isoformat()
    data = {"schema_version":"empire.agent-web-snapshot.v1","source":"empiredb_current_aggregate_and_public_search_fabric","privacy":"aggregated_public_safe","ok":True,"generated_at":stamp,
        "owned_page_audits":{"source":"four_surface_discovery","observed_at":stamp,"pages":{"/commercial":{"http":200,"available":True,"error":None,"title_present":True,"self_canonical":True,"noindex":False,"link_to_roofing_pillar":False,"h1_count":1,"h2_count":7,"relevant_commercial_links":0,"private":"never expose"}}},
        "search_observations":[{"query":"solar Dallas","engine":"bing_rss","observed_at":stamp,"results":[{"url":"https://example.org/path","title":"not projected"}]}]}
    monkeypatch.setattr(runtime,"load_snapshot",lambda:data)
    return data

@pytest.mark.parametrize("name",["growth.seo.audit","growth.aeo.audit"])
def test_owned_page(name,evidence):
    r=runtime.execute_public_capability(name,{"url":"https://empire-ai.co.uk/commercial"})
    assert r["status"]=="observed_owned_page_structure"
    assert r["checks"]["h2_count"]==7 and r["ai_citations_verified"] is None
    assert "private" not in r["checks"]

@pytest.mark.parametrize("url",["http://127.0.0.1/","https://empire-ai.co.uk@evil.test/commercial","https://empire-ai.co.uk/commercial?secret=1","https://evil.test/",None])
def test_unapproved_url(url,evidence):
    assert runtime.execute_public_capability("growth.seo.audit",{"url":url})["status"]=="unsupported_url"

def test_stale_and_error_page(evidence):
    evidence["owned_page_audits"]["observed_at"]=(datetime.now(timezone.utc)-timedelta(days=3)).isoformat()
    assert runtime.execute_public_capability("growth.seo.audit",{"url":"https://empire-ai.co.uk/commercial"})["status"]=="evidence_unavailable_or_stale"
    evidence["owned_page_audits"]["observed_at"]=evidence["generated_at"]
    evidence["owned_page_audits"]["pages"]["/commercial"]["error"]="response_size_exceeded"
    assert runtime.execute_public_capability("growth.aeo.audit",{"url":"https://empire-ai.co.uk/commercial"})["status"]=="page_observation_unavailable"

@pytest.mark.parametrize("name",["growth.geo.visibility","citation.search"])
def test_search_is_not_ai_citation(name,evidence):
    r=runtime.execute_public_capability(name,{"query":"solar Dallas"})
    assert r["status"]=="public_search_candidates_only"
    assert r["source_candidates"][0]["public_search_source_domains"]==["example.org"]
    assert r["ai_citation_count"] is None and r["brand_cited"] is None
    assert runtime.execute_public_capability(name,{"query":"unrelated"})["status"]=="no_matching_verified_evidence"

def test_untrusted_snapshot(evidence):
    evidence["privacy"]="tenant_private"
    assert runtime.execute_public_capability("citation.search",{"query":"solar Dallas"})["source_candidates"]==[]
