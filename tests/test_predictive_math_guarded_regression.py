import pytest
from empire_os.predictive_cloud_formula import CLOUD_FACTORS, predictive_cloud_formula
from empire_os.predictive_revenue_formula import CORE_FACTORS, ERV_REQUIRED, predictive_revenue_formula, expected_revenue_value, next_best_action_value

def cloud(rows, u=0.5):
    return predictive_cloud_formula(factors=dict.fromkeys(CLOUD_FACTORS,1), residual_uncertainty=u, opportunities=rows)

def row(k,v):
    return {"opportunity_key":k,"expected_revenue_value_cents":v}
@pytest.mark.parametrize("rows", [[],[row("a",None)]])
def test_unknown_portfolio(rows):
    result=cloud(rows)
    assert result["portfolio"]["value_status"]=="UNAVAILABLE"
    assert result["portfolio"]["portfolio_expected_revenue_value_cents"] is None
    assert result["cloud_adjusted_portfolio_value_cents"] is None
    assert result["cloud_operating_score"]==50
def test_partial_portfolio():
    result=cloud([row("a",100),row("b",None)])
    assert result["portfolio"]["value_status"]=="PARTIAL"
    assert result["portfolio"]["portfolio_expected_revenue_value_cents"]==100
    assert result["cloud_adjusted_portfolio_value_cents"] is None
def test_zero_is_known():
    assert cloud([row("a",0)])["cloud_adjusted_portfolio_value_cents"]==0
@pytest.mark.parametrize("rows", [[row("a",100),row("a",100)],[row("a",None),row("a",100)],[row("",100)]])
def test_portfolio_identity(rows):
    with pytest.raises(ValueError): cloud(rows)
def test_losses_not_discounted():
    assert cloud([row("a",-100)])["cloud_adjusted_portfolio_value_cents"]==-100
    assert cloud([row("a",100),row("b",-100)])["cloud_adjusted_portfolio_value_cents"]==-50
    assert cloud([row("a",100),row("b",-100)],1)["cloud_adjusted_portfolio_value_cents"]==-100
@pytest.mark.parametrize("v",[float("nan"),float("inf"),-float("inf")])
def test_nonfinite(v):
    with pytest.raises(ValueError): cloud([row("a",v)])
    with pytest.raises(ValueError): predictive_revenue_formula(dict(dict.fromkeys(CORE_FACTORS,1),ltv_cents=v))
    with pytest.raises(ValueError): expected_revenue_value(dict(dict.fromkeys(ERV_REQUIRED,1),ltv_cents=v))
def test_overflow():
    with pytest.raises(ValueError): cloud([row("a",1e308),row("b",1e308)])
    with pytest.raises(ValueError): expected_revenue_value(dict(dict.fromkeys(ERV_REQUIRED,1), acquisition_cost_cents=1e308, fulfilment_cost_cents=1e308))
def action(k,cost):
    return dict(action_key=k, probability_action_changes_outcome=1, incremental_revenue_if_changed_cents=100, action_cost_cents=cost,confidence=1)
@pytest.mark.parametrize("cost",[100,200])
def test_abstain(cost):
    result=next_best_action_value([action("a",cost)])
    assert result["decision"]=="ABSTAIN" and result["recommended_action"] is None
    assert len(result["actions"])==1
def test_positive_recommendation():
    assert next_best_action_value([action("a",200),action("b",10)])["recommended_action"]["action_key"]=="b"

def test_jev_does_not_route_negative_action():
    from datetime import datetime, timezone
    import importlib.util
    from pathlib import Path
    p=Path(__file__).with_name('test_predictive_revenue_jev.py')
    spec=importlib.util.spec_from_file_location('original_jev_test_fixtures',p)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    from empire_os.predictive_revenue_jev import compile_predictive_revenue_jev
    packet=compile_predictive_revenue_jev(signal=mod.signal(),normalized_opportunity=mod.normalized(),as_of=mod.NOW,actions=[action("loss",200)])
    assert packet.output_type=="HOLD"
    assert packet.recommended_action is None
    assert packet.execution_authority=="none"
