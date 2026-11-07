import uuid
from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from app.modules.complaints.models import ComplaintStatus
from app.modules.complaints.schemas import (
    ComplaintApprove,
    ComplaintCreate,
    ComplaintResponse,
    ComplaintUpdate,
)


def test_valid_complaint_create():
    case_id = uuid.uuid4()
    payload = ComplaintCreate(
        case_id=case_id,
        category="street_lighting",
        description_original="Streetlight pole 42 is broken.",
        location_address="Tonk Road, Jaipur",
        location_ward="Ward 24",
    )

    assert payload.case_id == case_id
    assert payload.category == "street_lighting"
    assert payload.description_original == "Streetlight pole 42 is broken."
    assert payload.language_code == "hi"
    assert payload.location_address == "Tonk Road, Jaipur"
    assert payload.location_ward == "Ward 24"


def test_complaint_create_missing_description():
    with pytest.raises(ValidationError):
        ComplaintCreate(
            case_id=uuid.uuid4(),
            description_original="",
        )


def test_complaint_create_forbids_extra_fields():
    with pytest.raises(ValidationError):
        ComplaintCreate(
            case_id=uuid.uuid4(),
            description_original="Broken road",
            user_id=uuid.uuid4(),
        )


def test_complaint_update_forbids_user_id_and_id():
    with pytest.raises(ValidationError):
        ComplaintUpdate(
            user_id=uuid.uuid4(),
        )

    with pytest.raises(ValidationError):
        ComplaintUpdate(
            id=uuid.uuid4(),
        )


def test_complaint_approve_schema():
    payload = ComplaintApprove(notes="Approved by citizen after review.")
    assert payload.notes == "Approved by citizen after review."

    with pytest.raises(ValidationError):
        ComplaintApprove(extra_field="invalid")


def test_complaint_response_mapping():
    comp_id = uuid.uuid4()
    case_id = uuid.uuid4()
    user_id = uuid.uuid4()
    now = datetime.now(UTC)

    response = ComplaintResponse(
        id=comp_id,
        case_id=case_id,
        user_id=user_id,
        category="sanitation",
        description_original="Garbage near house",
        description_draft="Garbage accumulation near premises",
        language_code="hi",
        location_address="Civil Lines",
        location_ward="Ward 10",
        status=ComplaintStatus.DRAFT,
        approved_at=None,
        created_at=now,
        updated_at=now,
    )

    assert response.id == comp_id
    assert response.case_id == case_id
    assert response.user_id == user_id
    assert response.status == ComplaintStatus.DRAFT
    assert response.approved_at is None
