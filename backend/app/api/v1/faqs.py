"""FAQ endpoints: public reads, admin-only writes (each write re-indexes)."""

from typing import Annotated

from fastapi import APIRouter, Path, Query, status

from app.api.deps import AdminDep, FaqAdminServiceDep
from app.api.v1.schemas import ErrorResponse, FaqIn, FaqOut
from app.domain.models import FaqCategory

router = APIRouter(prefix="/faqs", tags=["faqs"])

SEARCH_MAX_CHARS = 100
FaqId = Annotated[int, Path(gt=0, le=2**31 - 1)]

ADMIN_ERRORS: dict[int | str, dict[str, object]] = {
    401: {"model": ErrorResponse, "description": "Not signed in"},
    422: {"model": ErrorResponse, "description": "Invalid FAQ"},
}


@router.get("", summary="List FAQs")
async def list_faqs(
    service: FaqAdminServiceDep,
    q: Annotated[str | None, Query(max_length=SEARCH_MAX_CHARS)] = None,
    category: FaqCategory | None = None,
) -> list[FaqOut]:
    """All FAQs, optionally filtered by text (question, answer, tags) and category."""
    return [FaqOut.from_domain(faq) for faq in await service.search(q, category)]


@router.get("/{faq_id}", summary="Get one FAQ", responses={404: {"model": ErrorResponse}})
async def get_faq(faq_id: FaqId, service: FaqAdminServiceDep) -> FaqOut:
    """One FAQ by id."""
    return FaqOut.from_domain(await service.get(faq_id))


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    summary="Create a FAQ (admin)",
    responses={**ADMIN_ERRORS, 409: {"model": ErrorResponse}},
)
async def create_faq(body: FaqIn, service: FaqAdminServiceDep, _admin: AdminDep) -> FaqOut:
    """Add a FAQ; the assistant can answer with it as soon as this returns."""
    return FaqOut.from_domain(await service.create(body.to_draft()))


@router.put(
    "/{faq_id}",
    summary="Update a FAQ (admin)",
    responses={**ADMIN_ERRORS, 404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
)
async def update_faq(
    faq_id: FaqId, body: FaqIn, service: FaqAdminServiceDep, _admin: AdminDep
) -> FaqOut:
    """Replace a FAQ's content; answers use the new version immediately."""
    return FaqOut.from_domain(await service.update(faq_id, body.to_draft()))


@router.delete(
    "/{faq_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a FAQ (admin)",
    responses={401: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
)
async def delete_faq(faq_id: FaqId, service: FaqAdminServiceDep, _admin: AdminDep) -> None:
    """Remove a FAQ; it stops appearing in answers immediately."""
    await service.delete(faq_id)
