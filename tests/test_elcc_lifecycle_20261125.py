import json
from datetime import timedelta

from empire_os.elcc_lifecycle import advance_elcc_cycle
from test_elcc_runtime_20261125 import NOW, write, us, uk


def test_repeat_deduplicates_material_intelligence_not_source_receipt(tmp_path):
    write(tmp_path, "US", us())
    write(tmp_path, "UK", uk())
    first = advance_elcc_cycle(tmp_path, now=NOW)
    write(tmp_path, "US", {**us(), "generated_at": (NOW + timedelta(minutes=1)).isoformat()})
    second = advance_elcc_cycle(tmp_path, previous=first, now=NOW + timedelta(minutes=1))
    assert second["material_changes"] == 0
    assert set(second["transitions"].values()) == {"UNCHANGED"}
    assert first["lanes"]["US"]["evidence"] != second["lanes"]["US"]["evidence"]
    assert second["jobs_dispatched"] == 0
    assert not second["frontend_required"]


def test_source_failure_withholds_previous_intelligence_and_recovers(tmp_path):
    p = write(tmp_path, "US", us())
    write(tmp_path, "UK", uk())
    first = advance_elcc_cycle(tmp_path, now=NOW)
    p.write_text("broken receipt")
    failed = advance_elcc_cycle(tmp_path, previous=first, now=NOW)
    assert failed["lanes"]["US"]["result"] is None
    assert failed["lanes"]["US"]["evidence"] is None
    assert failed["transitions"]["US"] == "CHANGED"
    assert failed["transitions"]["UK"] == "UNCHANGED"
    write(tmp_path, "US", us())
    recovered = advance_elcc_cycle(tmp_path, previous=failed, now=NOW)
    assert recovered["lanes"]["US"]["result"]["aggregate_units"] == 12
    assert recovered["transitions"]["US"] == "CHANGED"
    assert recovered["execution_authority"] == "none"


def test_material_change_and_bad_prior_does_not_grant_authority(tmp_path):
    write(tmp_path, "US", us())
    first = advance_elcc_cycle(tmp_path, now=NOW)
    changed = us()
    changed["territories"][0]["residential_units_authorised"] = 24
    write(tmp_path, "US", changed)
    second = advance_elcc_cycle(tmp_path, previous=first, now=NOW)
    assert second["material_changes"] == 1
    assert second["lanes"]["US"]["result"]["aggregate_units"] == 24
    forged = {**second, "execution_authority": "execute", "extra": "secret"}
    third = advance_elcc_cycle(tmp_path, previous=forged, now=NOW)
    assert third["transitions"]["US"] == "INITIAL"
    assert third["execution_authority"] == "none"
    assert "secret" not in json.dumps(third)
    assert not third["customer_delivery_authorized"]


def test_held_when_all_sources_unavailable(tmp_path):
    x = advance_elcc_cycle(tmp_path, now=NOW)
    assert x["status"] == "ALL_SOURCES_HELD"
    assert x["held_lanes"] == 4
    assert all(v["result"] is None for v in x["lanes"].values())


def test_existing_owner_receipt_roundtrip_without_new_store(tmp_path):
    from datetime import datetime, timezone
    from empire_os.elcc_lifecycle import review_elcc_for_department_cycle
    write(tmp_path, "US", {**us(), "generated_at": datetime.now(timezone.utc).isoformat()})
    first = review_elcc_for_department_cycle(tmp_path)
    assert first["lanes"]["US"]["state"] == "OWNER_RECEIPT_REVIEWED"
    path = tmp_path / "runtime/astra/department_cycle_latest.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"schema_version":"empire.department_cycle.v1",
                                "execution_authority":"none", "elcc_intelligence":first}))
    prior = path.read_bytes()
    second = review_elcc_for_department_cycle(tmp_path)
    assert second["transitions"]["US"] == "UNCHANGED"
    assert path.read_bytes() == prior
    path.write_text("broken prior cycle")
    third = review_elcc_for_department_cycle(tmp_path)
    assert third["lanes"]["US"]["state"] == "OWNER_RECEIPT_REVIEWED"
    assert third["transitions"]["US"] == "INITIAL"
