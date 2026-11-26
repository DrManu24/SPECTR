from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..config import IS_PRODUCTION, email_is_configured
from ..core.audit import audit
from ..core.rate_limit import limiter
from ..core.security import get_current_admin
from ..core.system_alert_email import send_system_alert_emails
from ..database import get_db
from ..models import Admin, SystemAlert
from ..schemas import (
    ActiveSystemAlertOut,
    MessageResponse,
    SystemAlertCreate,
    SystemAlertOut,
)

# No trailing slashes: in production the SPA catch-all would answer the other form.
public_router = APIRouter(tags=["system alerts"])
admin_router = APIRouter(prefix="/admin/system-alerts", tags=["system alerts"])

NEWEST_FIRST = (SystemAlert.created_at.desc(), SystemAlert.id.desc())


@public_router.get("/system-alerts", response_model=list[ActiveSystemAlertOut])
def list_active_system_alerts(db: Session = Depends(get_db)):
    """Unexpired alerts. Public so that they also show on sign-in screens."""
    return (
        db.query(SystemAlert)
        .filter(SystemAlert.expires_at > func.now())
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
