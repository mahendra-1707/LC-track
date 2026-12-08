from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.crossing import Crossing
from app.models.community_report import CommunityReport
from app.models.gate_status import GateStatus, GateState
from app.schemas.community_report import CommunityReportCreate, CommunityReportResponse

router = APIRouter(prefix="/api/community-reports", tags=["Community Reports"])

# Minimum seconds before allowing identical community report on the same crossing
THROTTLE_SECONDS = 15


def format_report_response(report: CommunityReport) -> CommunityReportResponse:
    return CommunityReportResponse(
        id=report.id,
        crossing_id=report.crossing_id,
        crossing_name=report.crossing.name if report.crossing else None,
        crossing_code=report.crossing.crossing_code if report.crossing else None,
        reported_status=report.reported_status,
        reported_at=report.reported_at,
        description=report.description,
        source=report.source,
        is_verified=False,
        disclaimer="Community-provided report (unverified). Informational only."
    )


@router.post("/", response_model=CommunityReportResponse, status_code=status.HTTP_201_CREATED)
def submit_community_report(
    report_data: CommunityReportCreate,
    db: Session = Depends(get_db)
):
    crossing = db.query(Crossing).filter(Crossing.id == report_data.crossing_id).first()
    if not crossing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Crossing with ID {report_data.crossing_id} not found"
        )

    now = datetime.now(timezone.utc)
    reported_at = report_data.reported_at or now
    if reported_at.tzinfo is None:
        reported_at = reported_at.replace(tzinfo=timezone.utc)

    # Basic spam / duplicate throttle check
    recent_cutoff = now - timedelta(seconds=THROTTLE_SECONDS)
    recent_same_report = db.query(CommunityReport).filter(
        CommunityReport.crossing_id == report_data.crossing_id,
        CommunityReport.reported_status == report_data.reported_status,
        CommunityReport.reported_at >= recent_cutoff
    ).first()

    if recent_same_report:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="A matching community report was recently submitted for this crossing. Please wait before submitting another."
        )

    new_report = CommunityReport(
        crossing_id=report_data.crossing_id,
        reported_status=report_data.reported_status,
        reported_at=reported_at,
        description=report_data.description.strip() if report_data.description else None,
        source="COMMUNITY"
    )
    db.add(new_report)

    # Check whether there is an active verified official status for this crossing
    recent_verified_cutoff = now - timedelta(minutes=20)
    recent_verified = db.query(GateStatus).filter(
        GateStatus.crossing_id == report_data.crossing_id,
        GateStatus.is_verified == True,
        GateStatus.reported_at >= recent_verified_cutoff
    ).order_by(GateStatus.reported_at.desc()).first()

    # Do not allow unverified community reports to overwrite recent official verified status
    if not recent_verified:
        # Create unverified gate status entry reflecting the community report
        gate_state = GateState.OPEN if report_data.reported_status == "OPEN" else GateState.CLOSED
        new_gate_status = GateStatus(
            crossing_id=report_data.crossing_id,
            status=gate_state,
            reported_at=reported_at,
            source="COMMUNITY",
            is_verified=False
        )
        db.add(new_gate_status)

    db.commit()
    db.refresh(new_report)

    return format_report_response(new_report)


@router.get("/{crossing_id}", response_model=list[CommunityReportResponse])
def get_community_reports_for_crossing(
    crossing_id: int,
    limit: int = 50,
    db: Session = Depends(get_db)
):
    crossing = db.query(Crossing).filter(Crossing.id == crossing_id).first()
    if not crossing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Crossing with ID {crossing_id} not found"
        )

    reports = db.query(CommunityReport).filter(
        CommunityReport.crossing_id == crossing_id
    ).order_by(CommunityReport.reported_at.desc()).limit(limit).all()

    return [format_report_response(r) for r in reports]
