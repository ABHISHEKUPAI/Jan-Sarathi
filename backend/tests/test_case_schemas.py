import uuid
from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from app.modules.cases.models import CaseStatus
from app.modules.cases.schemas import CaseCreate, CaseResponse, CaseUpdate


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


def test_case_update_forbids_user_id():
    with pytest.raises(ValidationError):
        CaseUpdate(
            title="Updated Title",
            user_id="123e4567-e89b-12d3-a456-426614174000",
        )


def test_case_response_includes_user_id():
    case_id = uuid.uuid4()
    user_id = uuid.uuid4()
    now = datetime.now(UTC)

    response = CaseResponse(
        id=case_id,
        user_id=user_id,
        title="Title",
        service_type="service",
        description="desc",
        status=CaseStatus.DRAFT,
        created_at=now,
        updated_at=now,
    )

    assert response.user_id == user_id
    assert response.id == case_id
