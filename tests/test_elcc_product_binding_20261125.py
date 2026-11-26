import hashlib, json, zipfile
from pathlib import Path
import pytest
from empire_os import elcc_fusion as m

def fixture(tmp_path):
    name=next(iter(m.ORIGINAL_PRODUCT_VIEWS))
    spec=m.ORIGINAL_PRODUCT_VIEWS[name]; sku=spec["sku"]
    raw=b"test-only-fixture\n"
    digest=hashlib.sha256(raw).hexdigest()
    result={"forge_state":"ORIGINAL_CAPSULE_GROUP_COUNTS_VERIFIED","verified_view_rows":1,
            "source_sha256":"a"*64,"view_sha256":digest}
    p=tmp_path/"internal_bundles"/(sku+"_private_research.zip")
    p.parent.mkdir()
    manifest={"schema":"empire.data_brokerage.private_bundle.v1","bundle_format_version":"V2",
              "sku":sku,"view_id":name,"source_id":spec["source_id"],"rows":1,"columns":list(spec["columns"]),
              "source_sha256":result["source_sha256"],"view_sha256":digest,
              "distribution_prohibited_without_contract":True,"raw_resale_approved":False,
              "customer_delivery_authorized":False,"paid_order_verified":False,"founder_release_approved":False}
    def build():
        with zipfile.ZipFile(p,"w") as z:
            for n,b in {"README.md":b"test","data.csv":raw,"field_dictionary.json":b"{}",
                        "manifest.json":json.dumps(manifest).encode(),"quality_report.json":b"{}"}.items():
                z.writestr(n,b)
        return hashlib.sha256(p.read_bytes()).hexdigest()
    row={"status":"PRIVATE_RESEARCH_BUNDLE_VERIFIED","sku":sku,"bundle_format_version":"V2",
         "archive_path":str(p),"row_count":1,"source_sha256":result["source_sha256"],"view_sha256":digest,
         "archive_sha256":build(),"customer_delivery_authorized":False,"resale_licence_cleared":False,
         "revenue_verified":False}
    state={"schema":"empire.data_brokerage.private_research_bundles.v1","owner":"ORIGINAL_DATA_BROKERAGE_SOURCE_MINING",
           "execution_authority":"internal_research_only","customer_delivery_authorized":False,"automated_sales":False,
           "bundles":{name:row}}
    cat={"schema_version":"empire.commercial-product-catalog.v1","execution_authority":"none",
         "actual_revenue":False,"products":[]}
    return name,p,state,cat,result,manifest,build

def test_exact_existing_private_bundle_not_a_sale(tmp_path):
    name,p,state,cat,result,manifest,build=fixture(tmp_path)
    x=m._commercial_binding(name,tmp_path,state,cat,result)
    assert x["status"]=="EXISTING_PRIVATE_PRODUCT_EVIDENCE_VERIFIED"
    assert x["catalogue_identity"]=="HELD_NO_EXACT_CANONICAL_PRODUCT_CODE"
    assert x["verified_view_rows"]==1
    assert not x["sales_authorized"] and not x["customer_delivery_authorized"] and not x["revenue_verified"]
    assert "test-only-fixture" not in json.dumps(x)
    cat["products"]=[{"product_code":x["sku"]}]
    assert m._commercial_binding(name,tmp_path,state,cat,result)["catalogue_identity"]=="EXACT_CODE_FOUND_INTERNAL_REVIEW_ONLY"
    cat["products"]*=2
    assert m._commercial_binding(name,tmp_path,state,cat,result)["catalogue_identity"]=="HELD_AMBIGUOUS_CANONICAL_PRODUCT_CODE"

@pytest.mark.parametrize("change",["bytes","owner","source","rights","archive_manifest","forge","path"])
def test_bundle_fails_closed(tmp_path,change):
    name,p,state,cat,result,manifest,build=fixture(tmp_path)
    row=state["bundles"][name]
    if change=="bytes":p.write_bytes(p.read_bytes()+b"tamper")
    elif change=="owner":state["owner"]="other"
    elif change=="source":row["source_sha256"]="b"*64
    elif change=="rights":row["resale_licence_cleared"]=True
    elif change=="archive_manifest":
        manifest["founder_release_approved"]=True;row["archive_sha256"]=build()
    elif change=="forge":result["forge_state"]="HELD"
    elif change=="path":row["archive_path"]="/tmp/other.zip"
    x=m._commercial_binding(name,tmp_path,state,cat,result)
    assert x["status"]=="HELD_PRIVATE_BUNDLE"
    assert x["customer_delivery_authorized"] is False

def test_proof_contract_no_raw_reasons():
    keys=("SOURCE_VERIFIED","MODEL_RUN_VERIFIED","PREDICTION_PROSPECTIVELY_FROZEN",
          "OUTCOME_INDEPENDENTLY_OBSERVED","CALIBRATION_VERIFIED","CUSTOMER_VALUE_MEASURED")
    p={"schema_version":"empire.intelligence_forge.predictive_evidence.v1","execution_authority":"none",
       "customer_delivery_authorized":False,"model_executed_by_adapter":False,
       "states":dict.fromkeys(keys,"HOLD"),"hold_reasons":["SECRET_FIXTURE","NO_ORIGINAL_FORECAST_ROUTE_FOR_CAPSULE_SOURCE"]}
    x=m._predictive_proof({"predictive_evidence":p})
    assert "SECRET_FIXTURE" not in json.dumps(x)
    assert "OTHER_ORIGINAL_OWNER_HOLD" in x["hold_reasons"]
    assert x["forecast_verified"] is False
    p["execution_authority"]="execute"
    assert m._predictive_proof({"predictive_evidence":p})["status"]=="HELD_PROOF_CONTRACT"


@pytest.mark.parametrize("bad", [[], "invalid", 123, {"states": []},
    {"schema_version": "empire.intelligence_forge.predictive_evidence.v1",
     "states": {}, "hold_reasons": None}])
def test_malformed_proof_keeps_factual_evidence_independent(bad):
    assert m._predictive_proof({"predictive_evidence":bad})["status"]=="HELD_PROOF_CONTRACT"
