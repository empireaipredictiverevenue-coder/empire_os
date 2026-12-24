from empire_os.departments import (
    default_departments,
    department_role_component_contracts,
    departments_for_component,
    validate_departments,
)


def test_canonical_departments_include_marketing_and_rd():
    by_key = {row.key: row for row in default_departments()}
    assert "marketing_growth" in by_key
    assert "rd_innovation" in by_key
    assert by_key["marketing_growth"].blueprint_refs == (
        "docs/MARKETING_DEPARTMENT_BLUEPRINT.md",
    )
    assert by_key["rd_innovation"].blueprint_refs == (
        "docs/RD_DEPARTMENT_BLUEPRINT.md",
    )


def test_agents_are_roles_inside_departments_not_departments_themselves():
    by_key = {row.key: row for row in default_departments()}
    assert "marketing" in by_key["marketing_growth"].agent_roles
    assert "growth" in by_key["marketing_growth"].agent_roles
    assert "research" in by_key["rd_innovation"].agent_roles
    assert "engineering" in by_key["rd_innovation"].agent_roles


def test_component_can_serve_multiple_departments():
    departments = departments_for_component("quant_brain")
    assert "data_quant" in departments
    assert "finance_capital" in departments


def test_validation_reports_unregistered_department_components():
    result = validate_departments(
        registered_components={"astra_executive", "astra", "control_fabric"}
    )
    assert result["all_components_registered"] is False
    assert "marketing_growth" in result[
        "departments_with_missing_components"
    ]


def test_default_control_fabric_covers_all_department_components():
    from empire_os.control_fabric import default_registry

    result = validate_departments(
        registered_components={
            row.name for row in default_registry()
        }
    )
    assert result["all_components_registered"] is True
    assert result["fully_wired_department_count"] == result[
        "department_count"
    ]
    assert result["departments_with_missing_components"] == {}



def test_business_transformation_managed_intelligence_is_canonical_department_15():
    departments = default_departments()
    by_key = {row.key: row for row in departments}
    department = by_key["business_transformation_managed_intelligence"]

    assert len(departments) == 15
    assert department.name == "Business Transformation & Managed Intelligence"
    assert department.authority == "internal_write"
    assert department.blueprint_refs == (
        "docs/architecture/BUSINESS_TRANSFORMATION_MANAGED_INTELLIGENCE_DEPARTMENT_V1.md",
    )
    assert "managed_services" in department.agent_roles
    assert "customer_accepted_deliverables" in department.kpis


def test_business_transformation_reuses_registered_shared_components():
    from empire_os.control_fabric import default_registry

    registered = {row.name for row in default_registry()}
    result = validate_departments(registered_components=registered)
    department = next(
        row for row in default_departments()
        if row.key == "business_transformation_managed_intelligence"
    )

    assert set(department.components) <= registered
    assert result["all_components_registered"] is True
    assert result["department_count"] == 15
    assert "business_transformation_managed_intelligence" in departments_for_component(
        "commercial_product_catalog"
    )



def test_btmi_roles_have_explicit_observe_only_component_contracts():
    result = department_role_component_contracts()
    assert result["status"] == "DECLARED_NOT_ACTIVATED"
    assert len(result["contracts"]) == 7
    department = next(
        row for row in default_departments()
        if row.key == "business_transformation_managed_intelligence"
    )
    for role, contract in result["contracts"].items():
        assert role in department.agent_roles
        assert set(contract["allowed_components"]) <= set(department.components)
        assert contract["initial_operating_mode"] == "OBSERVE"
        assert contract["execution_authority"] == "none"
        assert contract["worker_instance_provisioned"] is False
        assert contract["credentials_provisioned"] is False
        assert contract["component_ownership_transferred"] is False


def test_btmi_role_component_contract_fails_closed_for_unknown_scope():
    import pytest

    with pytest.raises(ValueError, match="unknown_department"):
        department_role_component_contracts("unknown_department")
    with pytest.raises(ValueError, match="role_component_contract_not_defined"):
        department_role_component_contracts("sales_revenue")
