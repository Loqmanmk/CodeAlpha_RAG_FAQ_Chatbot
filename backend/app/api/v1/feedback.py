"""Answer feedback: public rating, admin-only summary."""

from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.deps import AdminDep, FeedbackServiceDep
from app.api.v1.schemas import ErrorResponse, FeedbackIn, FeedbackSummaryOut

router = APIRouter(prefix="/feedback", tags=["feedback"])

SUMMARY_DEFAULT = 5
SUMMARY_MAX = 20


@router.post(
    "",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Rate a reply (thumbs up / down)",
    responses={
        404: {"model": ErrorResponse, "description": "Unknown or expired reply"},
        422: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
    },
)
async def rate(body: FeedbackIn, service: FeedbackServiceDep) -> None:
    """Store whether a reply helped. Rating again changes the vote."""
    await service.rate(body.message_id, body.helpful)


@router.get(
    "/summary",
    summary="Feedback summary (admin)",
    responses={401: {"model": ErrorResponse}},
)
async def summary(
    service: FeedbackServiceDep,
    _admin: AdminDep,
    limit: Annotated[int, Query(ge=1, le=SUMMARY_MAX)] = SUMMARY_DEFAULT,
) -> FeedbackSummaryOut:
    """Share of helpful answers, and the FAQs whose answers most often didn't help."""
    result, questions = await service.summary(limit)
    return FeedbackSummaryOut.from_domain(result, questions)
