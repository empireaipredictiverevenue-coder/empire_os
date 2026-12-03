import json
from unittest.mock import patch
from empire_os.elcc_lifecycle import review_elcc_for_department_cycle
from empire_os import elcc_fusion

def fixture(digest="a", count=4):
    return {"schema_version":"empire.elcc.evidence_fusion.v1",
        "generated_at":"test", "views":{"fixture":{"verified_view_rows":count,"capsule_sha256":digest}},
        "execution_authority":"none","forecast_verified":False,
        "customer_delivery_authorized":False,"raw_records_exported":False}

def test_fusion_persist_and_dedupe(tmp_path):
    path=tmp_path/"runtime/astra/department_cycle_latest.json"
    path.parent.mkdir(parents=True)
    with patch.object(elcc_fusion,"build_elcc_fusion",return_value=fixture()):
        first=review_elcc_for_department_cycle(tmp_path)
    assert first["fusion_transition"]=="INITIAL"
    path.write_text(json.dumps({"schema_version":"empire.department_cycle.v1","execution_authority":"none","elcc_intelligence":first}))
    with patch.object(elcc_fusion,"build_elcc_fusion",return_value=fixture("b")) as call:
        second=review_elcc_for_department_cycle(tmp_path)
    assert call.call_args.kwargs["dataset_root"]==tmp_path/"runtime/data_brokerage"
    assert second["fusion_transition"]=="UNCHANGED"
    assert second["evidence_fusion"]["views"]["fixture"]["capsule_sha256"]=="b"
    with patch.object(elcc_fusion,"build_elcc_fusion",return_value=fixture("c",5)):
        assert review_elcc_for_department_cycle(tmp_path)["fusion_transition"]=="CHANGED"

def test_fusion_failure_preserves_original_lanes(tmp_path):
    with patch.object(elcc_fusion,"build_elcc_fusion",side_effect=RuntimeError("private detail")):
        x=review_elcc_for_department_cycle(tmp_path)
    assert x["fusion_transition"]=="HELD" and len(x["lanes"])==4
    assert x["execution_authority"]=="none"
    assert "private detail" not in json.dumps(x)

def test_fusion_authority_never_promoted(tmp_path):
    with patch.object(elcc_fusion,"build_elcc_fusion",return_value={**fixture(),"customer_delivery_authorized":True}):
        x=review_elcc_for_department_cycle(tmp_path)
    assert x["fusion_transition"]=="HELD"
    assert not x["evidence_fusion"]["customer_delivery_authorized"]


def test_readback_digest_does_not_change_fingerprint(tmp_path):
    path=tmp_path/"runtime/astra/department_cycle_latest.json"
    path.parent.mkdir(parents=True)
    first_fusion=fixture()
    first_fusion["views"]["fixture"]["fabric_research_readback"]={"status":"verified","receipt_sha256":"a"}
    with patch.object(elcc_fusion,"build_elcc_fusion",return_value=first_fusion):
        first=review_elcc_for_department_cycle(tmp_path)
    path.write_text(json.dumps({"schema_version":"empire.department_cycle.v1","execution_authority":"none","elcc_intelligence":first}))
    first_fusion["views"]["fixture"]["fabric_research_readback"]["receipt_sha256"]="b"
    with patch.object(elcc_fusion,"build_elcc_fusion",return_value=first_fusion):
        assert review_elcc_for_department_cycle(tmp_path)["fusion_transition"]=="UNCHANGED"
