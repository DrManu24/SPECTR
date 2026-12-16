from fastapi import APIRouter, BackgroundTasks, Cookie, Depends, HTTPException, Request, Response
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..config import IS_PRODUCTION, email_is_configured
from ..core.audit import audit
from ..core.rate_limit import limiter
from ..core.security import get_current_admin, get_current_investigator, get_current_organizer
from ..core.system_alert_email import send_system_alert_emails
from ..core.system_alert_types import AlertTarget
from ..database import get_db
from ..models import Admin, SystemAlert
from ..schemas import (
    ActiveSystemAlertOut,
    MessageResponse,
    SystemAlertCreate,
    SystemAlertOut,
)

# No trailing slashes: in production the SPA catch-all would answer the other form.
user_router = APIRouter(tags=["system alerts"])
admin_router = APIRouter(prefix="/admin/system-alerts", tags=["system alerts"])

NEWEST_FIRST = (SystemAlert.created_at.desc(), SystemAlert.id.desc())


def _signed_in(resolve, token: str | None, db: Session) -> bool:
    """True if the session cookie belongs to a valid, currently allowed user."""
    if not token:
        return False
    try:
        resolve(token, db)
    except HTTPException:
        return False
    return True


@user_router.get("/system-alerts", response_model=list[ActiveSystemAlertOut])
def list_active_system_alerts(
    response: Response,
    organizer_access_token: str | None = Cookie(default=None),
    investigator_access_token: str | None = Cookie(default=None),
    db: Session = Depends(get_db),
):
    """
    Unexpired alerts for the signed-in user's audience only.

    Not public: a CTC alert must not be readable by site investigators, or by
    anyone who has not signed in. Visitors who are not signed in get an empty
    list (not a 401, so the page does not treat it as an expired session).
    """
    # The answer depends on who is asking, so it must never be cached or shared.
    response.headers["Cache-Control"] = "private, no-store"

    targets: set[int] = set()
    if _signed_in(get_current_organizer, organizer_access_token, db):
        targets.update((AlertTarget.CTC, AlertTarget.BOTH))
    if _signed_in(get_current_investigator, investigator_access_token, db):
        targets.update((AlertTarget.SI, AlertTarget.BOTH))
    if not targets:
        return []

    return (
        db.query(SystemAlert)
        .filter(SystemAlert.expires_at > func.now(), SystemAlert.target.in_(targets))
        .order_by(*NEWEST_FIRST)
        .all()
    )


@admin_router.get("", response_model=list[SystemAlertOut])
def list_all_system_alerts(
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    """Every stored alert, including expired ones."""
    return db.query(SystemAlert).order_by(*NEWEST_FIRST).all()


@admin_router.post("", response_model=SystemAlertOut, status_code=201)
@limiter.limit("20/hour")
def create_system_alert(
    request: Request,
    payload: SystemAlertCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    if payload.send_email and IS_PRODUCTION and not email_is_configured():
        raise HTTPException(status_code=503, detail="Email service is not configured.")

    alert = SystemAlert(
        title=payload.title,
        message=payload.message,
        alert_type=int(payload.alert_type),
        target=int(payload.target),
        send_email=payload.send_email,
        expires_at=payload.expires_at,
    )
    db.add(alert)
    db.commit()
    db.refresh(alert)
    audit(
        "system_alert.created",
        alert_id=alert.id,
        alert_type=payload.alert_type.name,
        target=payload.target.name,
        send_email=alert.send_email,
        admin=current_admin.username,
    )

    if alert.send_email:
        background_tasks.add_task(send_system_alert_emails, alert.id)

    return alert


@admin_router.delete("/{alert_id}", response_model=MessageResponse)
@limiter.limit("60/minute")
def delete_system_alert(
    request: Request,
    alert_id: int,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    alert = db.get(SystemAlert, alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="Notification not found.")

    db.delete(alert)
    db.commit()
    audit("system_alert.deleted", alert_id=alert_id, admin=current_admin.username)
    return MessageResponse(message="Notification deleted.")
