from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.jurisdiction.models import JurisdictionLevel
from app.modules.jurisdiction.schemas import (
    AuthorityInfo,
    CategoryInfo,
    JurisdictionTreeItem,
    RoutingRequest,
    RoutingResponse,
)
from app.modules.jurisdiction.service import (
    get_authorities,
    get_jurisdictions,
    get_supported_categories,
    resolve_authority,
)

router = APIRouter(
    prefix="/jurisdiction",
    tags=["Jurisdiction & Authority Registry"],
)


@router.get(
    "/categories",
    response_model=list[CategoryInfo],
)
def list_categories():
    """List all officially verified pilot categories with service commitments."""
    return get_supported_categories()


@router.post(
    "/resolve",
    response_model=RoutingResponse,
    status_code=status.HTTP_200_OK,
)
def resolve_authority_endpoint(
    payload: RoutingRequest,
    db: Session = Depends(get_db),
):
    """Deterministically resolve the responsible authority, department, channel, and required fields."""
    return resolve_authority(db, payload)


@router.get(
    "/authorities",
    response_model=list[AuthorityInfo],
)
def list_authorities(
    db: Session = Depends(get_db),
):
    """List all registered government authorities in the pilot."""
    return get_authorities(db)


@router.get(
    "/tree",
    response_model=list[JurisdictionTreeItem],
)
def list_jurisdiction_hierarchy(
    level: JurisdictionLevel | None = Query(
        default=None, description="Filter by jurisdiction tier"
    ),
    db: Session = Depends(get_db),
):
    """List geographic jurisdictions (state, district, local body, zones, wards)."""
    return get_jurisdictions(db, level=level)
