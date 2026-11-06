
import pytest
from pydantic import ValidationError

from app.modules.cases.schemas import CaseCreate


def test_valid_case_creation():
    payload = CaseCreate(
        title="Building Permission",
        service_type="building_permission",
        description="Residential construction",
    )

    assert payload.title == "Building Permission"
    assert payload.service_type == "building_permission"


def test_title_cannot_be_empty():
    with pytest.raises(ValidationError):
        CaseCreate(
            title="",
            service_type="building_permission",
        )


def test_extra_fields_are_rejected():
    with pytest.raises(ValidationError):
        CaseCreate(
            title="Building Permission",
            service_type="building_permission",
            status="completed",
        )


def test_whitespace_is_stripped():
    payload = CaseCreate(
        title="  Building Permission  ",
        service_type=" building_permission ",
    )

    assert payload.title == "Building Permission"
    assert payload.service_type == "building_permission"
