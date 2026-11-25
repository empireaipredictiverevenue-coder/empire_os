import json
from datetime import datetime, timezone, timedelta
from pathlib import Path

import pytest

from empire_os.elcc_runtime import SOURCES, build_elcc_runtime

NOW = datetime(2026,11,25,17,0,tzinfo=timezone.utc)


def write(root, name, payload):
    relative, schema, clock, hours = SOURCES[name]
    p = root / "runtime" / relative
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"schema_version":schema,clock:NOW.isoformat(),**payload}))
    return p


def us():
    return dict(mode="FOUNDER_PRIVATE_REVIEW",execution_authority="none",
                **{k:False for k in ("api_entitlements_issued","crm_writes","customer_delivery_enabled","licenced_redistribution_of_source_data","new_scheduler_created","outreach_sent","predictive_forecasts_or_estimated_buying_intent","recognized_revenue","source_rights_review_passed_for_external_distribution")},
                territory_count=1,source_reference_month="202609",
                territories=[dict(state="Example",residential_units_authorised=12,buyer_intent_verified=False,individual_projects_verified=0,private_value="not exported")])


def uk():
    return dict(market="GB",customer_delivery=False,
                **{k:True for k in ("no_crm_writes","no_explicit_customer_buyer_intent","no_outreach","no_payment","no_personal_address_export","no_signed_contract","planning_application_not_a_work_order","status_not_guaranteed_to_remain_current")},
                research_records=[dict(reference="private ref",personal_contact_disclosed=False,proposal_is_job_order=False,official_council_verified=True)])


def test_independent_backend_market_results(tmp_path):
    write(tmp_path,"US",us());write(tmp_path,"UK",uk())
    x=build_elcc_runtime(tmp_path,now=NOW)
    assert x["frontend_required"] is False and x["execution_authority"]=="none"
    assert x["lanes"]["US"]["result"]["aggregate_units"]==12
    assert x["lanes"]["UK"]["result"]["research_records"]==1
    assert x["lanes"]["cloud"]["state"]=="HELD"
    assert "private ref" not in json.dumps(x) and "not exported" not in json.dumps(x)
    assert x["market_comparison"]=="DIFFERENT_METRICS_NOT_COMPARABLE"


@pytest.mark.parametrize("change",[
    {"generated_at":(NOW-timedelta(days=2)).isoformat()},
    {"generated_at":(NOW+timedelta(hours=1)).isoformat()},
    {"customer_delivery_enabled":True},
    {"territory_count":2},
    {"territories":[{"state":"A","residential_units_authorised":True,"buyer_intent_verified":False,"individual_projects_verified":0}]},
    {"territories":[{"state":"A","residential_units_authorised":10,"buyer_intent_verified":False,"individual_projects_verified":1}]},
])
def test_us_invalid_input_held_independently(tmp_path,change):
    write(tmp_path,"US",{**us(),**change});write(tmp_path,"UK",uk())
    x=build_elcc_runtime(tmp_path,now=NOW)
    assert x["lanes"]["US"]["state"]=="HELD" and x["lanes"]["US"]["result"] is None
    assert x["lanes"]["UK"]["state"]=="OWNER_RECEIPT_REVIEWED"


def test_symlink_rejected(tmp_path):
    p=write(tmp_path,"US",us())
    target=p.with_name("other.json");p.rename(target);p.symlink_to(target)
    assert build_elcc_runtime(tmp_path,now=NOW)["lanes"]["US"]["state"]=="HELD"


def test_department_and_cloud_are_not_prediction_or_authority(tmp_path):
    write(tmp_path,"department",dict(mode="OBSERVE",execution_authority="none",
        **{k:False for k in ("raw_customer_records_exported","automatic_outreach_sent","paid_model_invoked","payments_executed","recognized_revenue_proven")},
        routes=[],lane_count=0,current_evidence_lane_count=0))
    write(tmp_path,"cloud",dict(mode="OBSERVE",execution_authority="none",
        **{k:False for k in ("outreach_sent_by_status","payment_action_by_status","revenue_recognized_by_status","customer_forecast_verified","commercial_prediction_authorized")},
        components={"sample":{}},component_count=1,stale_components=[],unknown_freshness_components=[],unavailable_components=[]))
    x=build_elcc_runtime(tmp_path,now=NOW)
    assert x["lanes"]["department"]["result"]["owner_lanes"]==0
    assert x["lanes"]["cloud"]["result"]["forecast_state"]=="HELD_NOT_INDEPENDENTLY_VALIDATED"
    assert x["forecast_verified"] is False and x["customer_delivery_authorized"] is False
