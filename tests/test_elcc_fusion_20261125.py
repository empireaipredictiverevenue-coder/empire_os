import json
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
import empire_os.elcc_fusion as module

NOW=datetime(2026,11,25,20,0,tzinfo=timezone.utc)


def spatial(stamp="2026-09-20T22:50:00Z"):
    return {"schema_version":"empire.spatial-physical-runtime.v1","mode":"OBSERVE",
            "execution_authority":"none","unknown_stays_unknown":True,
            "physical_rows":[{"phenomenon":"storm_exposure","observed_at":stamp,
                              "market":"PRIVATE_FIXTURE_NOT_EXPORTED"}],
            "source_state":{"satellite_real_imagery":False}}


def test_historical_observation_not_current_or_imagery(tmp_path):
    with patch.object(module,"build_spatial_physical_runtime",return_value=spatial()):
        result=module._spatial(tmp_path,NOW)
    assert result["historical_storm_observations"]==1
    assert result["recent_owner_storm_observations"]==0
    assert result["satellite_imagery_state"]=="HELD_NO_REAL_IMAGERY"
    assert result["property_damage_proven"] is False
    assert "PRIVATE_FIXTURE" not in json.dumps(result)


def test_future_and_invalid_authority_held(tmp_path):
    with patch.object(module,"build_spatial_physical_runtime",return_value=spatial("2027-01-01T00:00:00Z")):
        x=module.build_elcc_fusion(tmp_path,now=NOW,dataset_root=tmp_path)
    assert x["spatial"]["status"]=="HELD_SPATIAL_SOURCE"
    assert x["execution_authority"]=="none"


def test_absent_original_compiler_does_not_invent_counts(tmp_path):
    with patch.object(module,"_forge_api",side_effect=ImportError):
        x=module.build_elcc_fusion(tmp_path,now=NOW,dataset_root=tmp_path)
    assert x["original_forge_installed"] is False
    assert all(v["verified_view_rows"] is None for v in x["views"].values())
    assert all(v["forge_state"]=="HELD_ORIGINAL_COMPILER_NOT_INSTALLED" for v in x["views"].values())
    assert not x["forecast_verified"] and not x["customer_delivery_authorized"]


def test_original_view_digest_result_never_promotes_rights(tmp_path):
    name=next(iter(module.VIEWS))
    (tmp_path/(name+".csv")).write_text("fixture")
    integrity={"status":"INTERNAL_DATASET_BYTES_VERIFIED_RESALE_HELD",
               "execution_authority":"none","resale_rights_verified":False,
               "customer_delivery_authorized":False,"source_sha256":"a"*64,"view_sha256":"b"*64}
    with patch.object(module,"_forge_api",side_effect=ImportError), patch.object(module,"inspect_foundry_view_integrity",return_value=integrity):
        x=module.build_elcc_fusion(tmp_path,now=NOW,dataset_root=tmp_path)
    assert x["views"][name]["source_state"]=="ORIGINAL_VIEW_BYTES_VERIFIED_RESEARCH_ONLY"
    assert x["views"][name]["verified_view_rows"] is None
    assert x["raw_records_exported"] is False
    with patch.object(module,"_forge_api",side_effect=ImportError), patch.object(module,"inspect_foundry_view_integrity",return_value={**integrity,"customer_delivery_authorized":True}):
        y=module.build_elcc_fusion(tmp_path,now=NOW,dataset_root=tmp_path)
    assert y["views"][name]["source_state"]=="HELD"


def test_renewable_join_validates_and_holds_independently(tmp_path):
    from empire_os import intelligence_forge_capsule as forge
    name="uk_renewable_projects_active_stage_research"
    integrity={"source_sha256":"a"*64,"view_sha256":"b"*64}
    readback={"status":"VERIFIED_SHARED_SOURCE_RESEARCH_JOIN", "dataset_id":name,
        "source_id":module.ORIGINAL_PRODUCT_VIEWS[name]["source_id"],
        "source_sha256":"a"*64,"view_sha256":"b"*64,
        "fabric_source_version_fingerprint":"c"*64,"verified_view_rows":4,
        "internal_only":True,"execution_authority":"none", "source_rights_verified":False,
        "signed_delivery_receipt":False,"forecast_receipt":False,"customer_delivery_authorized":False}
    with patch.object(forge,"compile_fabric_research_readback",return_value={"fabric_research_readback":readback,"receipt_sha256":"d"*64}), patch.object(forge,"verify_capsule_receipt",return_value=True):
        assert module._renewable_readback({},None,tmp_path,NOW,integrity,4)["status"]==readback["status"]
        for key, value in [("verified_view_rows",True),("source_id","wrong"), ("fabric_source_version_fingerprint","bad"),("customer_delivery_authorized",True)]:
            bad={**readback,key:value}
            with patch.object(forge,"compile_fabric_research_readback",return_value={"fabric_research_readback":bad,"receipt_sha256":"d"*64}):
                assert module._renewable_readback({},None,tmp_path,NOW,integrity,4)["status"].startswith("HELD")
    with patch.object(forge,"compile_fabric_research_readback",side_effect=RuntimeError("private")):
        assert module._renewable_readback({},None,tmp_path,NOW,integrity,4)=={"status":"HELD_FABRIC_RESEARCH_READBACK"}
