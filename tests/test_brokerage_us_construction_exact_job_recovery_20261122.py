"""Original NYC DOB NOW source-owner exact-job recovery tests (offline, no customer data)."""
from __future__ import annotations
from datetime import datetime,timezone
import json
import pytest

from empire_os.lead_sources import nyc_dobnow as source

DAY="2026-11-19"
STAMP=DAY+"T00:00:00.000"
NOW=datetime(2026,11,22,20,45,tzinfo=timezone.utc)
JOB="B01324244-S2"
WORK=("Earth Work","Foundation","General Construction")

def permit(work, i):
    return {"source_row_id":f"row-abc{i:02d}","job_filing_number":JOB,
            "issued_date":STAMP,"approved_date":STAMP,
            "filing_reason":"Initial Permit","work_type":work,
            "permit_status":"Permit Issued","borough":"Brooklyn",
            "bin":"3002642","bbl":"3002697501"}

def filing():
    return {"job_filing_number":JOB,"filing_date":"2026-05-22T00:00:00.000",
            "first_permit_date":STAMP,"filing_status":"Permit Entire",
            "job_type":"Alteration","borough":"Brooklyn",
            "bin":"3002642","bbl":"3002697501",
            "solar_work_type_":"NO","general_construction_work_type_":"YES"}

class Response:
    def __init__(self, rows): self.content=json.dumps(rows).encode()
    def raise_for_status(self): pass

class Official:
    def __init__(self, *, rows=None, total=3, filing_record=None, malformed_count=False):
        self.rows=list(rows if rows is not None else (permit(work,i) for i,work in enumerate(WORK)))
        self.total=total
        self.filing_record=filing() if filing_record is None else filing_record
        self.malformed_count=malformed_count
        self.calls=[]
    def get(self,url,*,params,timeout,headers):
        self.calls.append((url,params))
        assert timeout==15 and headers=={"Accept":"application/json"}
        assert params["$limit"]<=40
        assert "address" not in params["$select"]
        assert "owner" not in params["$select"]
        if url==source.FILINGS_URL:
            assert f"'{JOB}'" in params["$where"]
            return Response([self.filing_record])
        assert url==source.PERMITS_URL
        if params["$select"]=="count(*) as matching_rows":
            assert f"job_filing_number = '{JOB}'" in params["$where"]
            assert f"issued_date = '{DAY}T00:00:00'" in params["$where"]
            return Response([{"matching_rows":"wrong" if self.malformed_count else str(self.total)}])
        if params.get("$group")=="job_filing_number":
            assert f"job_filing_number in ('{JOB}')" in params["$where"]
            return Response([{"job_filing_number":JOB,"matching_rows":str(self.total)}])
        assert params["$order"]==":id ASC"
        assert f"job_filing_number = '{JOB}'" in params["$where"]
        assert "filing_reason = 'Initial Permit'" in params["$where"]
        return Response(self.rows)

def read(fake):
    return source.current_event_sample(now=NOW,issued_day=DAY,exact_job_ref=JOB,client=fake)

def test_real_research_case_all_three_worktypes_recovered_from_complete_source_scope():
    fake=Official()
    result=read(fake)
    assert len(fake.calls)==4
    assert result["status"]=="OFFICIAL_BOUNDED_EVENT_CROSSCHECK"
    assert result["no_sales_authority"] is True
    assert result["independent_site_or_buyer_verified"] is False
    assert result["query_rows"]==3
    assert result["boundary_jobs_held_for_incomplete_work_types"]==[]
    assert result["source_response_sha256"]["permits"]
    assert result["source_response_sha256"]["filings"]
    assert len(result["events"])==1
    row=result["events"][0]
    assert row["job_filing_number"]==JOB
    assert row["work_types"]==list(WORK)
    assert row["underlying_permit_row_count"]==3
    assert row["official_event_crosscheck"] is True

@pytest.mark.parametrize("bad", [0,2,4,41,100001])
def test_official_job_count_must_match_complete_bounded_rowset(bad):
    with pytest.raises(ValueError,match="DOBNOW_EXACT_JOB_PERMIT_SET_INCOMPLETE"):
        read(Official(total=bad))

def test_garbled_official_count_fails_closed():
    with pytest.raises(ValueError,match="DOBNOW_EXACT_JOB_COUNT_UNTRUSTED"):
        read(Official(malformed_count=True))

def test_corrupt_workpermit_status_must_not_promote_partial_classification():
    rows=[permit(work,i) for i,work in enumerate(WORK)]
    rows[1]["permit_status"]="Not Issued"
    with pytest.raises(ValueError,match="DOBNOW_EXACT_JOB_CROSSCHECK_INCOMPLETE"):
        read(Official(rows=rows))

def test_mismatched_original_filing_bin_fails_closed():
    record=filing()
    record["bin"]="3002643"
    with pytest.raises(ValueError,match="DOBNOW_EXACT_JOB_CROSSCHECK_INCOMPLETE"):
        read(Official(filing_record=record))

@pytest.mark.parametrize("bad", ["B01324244-S2' OR '1'='1","bad-job","",123])
def test_untrusted_job_ref_is_rejected_before_provider_request(bad):
    fake=Official()
    with pytest.raises(ValueError,match="UNSAFE_EXACT_JOB_SOURCE_REVIEW"):
        source.current_event_sample(now=NOW,issued_day=DAY,exact_job_ref=bad,client=fake)
    assert fake.calls==[]

def test_exact_job_cannot_override_keyset_cursor_or_bounded_page_control():
    fake=Official()
    with pytest.raises(ValueError,match="UNSAFE_EXACT_JOB_SOURCE_REVIEW"):
        source.current_event_sample(now=NOW,issued_day=DAY,exact_job_ref=JOB,
                                    after_source_row_id="row-aaaa1",client=fake)
    assert fake.calls==[]

def test_exact_job_cannot_be_used_without_official_date_partition():
    fake=Official()
    with pytest.raises(ValueError,match="UNSAFE_EXACT_JOB_SOURCE_REVIEW"):
        source.current_event_sample(now=NOW,exact_job_ref=JOB,client=fake)
    assert fake.calls==[]
