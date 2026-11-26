"""Email delivery for system alerts created with send_email enabled."""
import logging
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from ..database import SessionLocal
from ..models import Investigator, Organizer, Study, SystemAlert
from .audit import audit
from .email import send_email
from .system_alert_types import ALERT_TYPE_LABELS, AlertTarget, AlertType

logger = logging.getLogger(__name__)


def collect_alert_recipients(db: Session, target: AlertTarget) -> list[str]:
    """Return the audience's email addresses, each one once (ignoring case)."""
    addresses: list[str] = []

    if target in (AlertTarget.CTC, AlertTarget.BOTH):
        rows = db.query(Organizer.username).filter(Organizer.is_active.is_(True)).all()
        addresses.extend(email for (email,) in rows)

    if target in (AlertTarget.SI, AlertTarget.BOTH):
        # Don't narrow this to "active": "inactive" also covers new invitees and
        # investigators whose password was reset or whose access was restored.
        rows = (
            db.query(Investigator.email)
            .join(Study, Investigator.study_id == Study.id)
            .join(Organizer, Study.organizer_id == Organizer.id)
            .filter(Investigator.status != "revoked", Organizer.is_active.is_(True))
            .all()
        )
        addresses.extend(email for (email,) in rows)

    unique: dict[str, str] = {}
    for address in addresses:
        cleaned = address.strip()
        if cleaned:
            unique.setdefault(cleaned.lower(), cleaned)
    return list(unique.values())


def send_system_alert_emails(alert_id: int) -> None:
    """Background task: email an alert to its audience, one message per recipient."""
    # Read everything up front so no database connection is held while sending.
    with SessionLocal() as db:
        alert = db.get(SystemAlert, alert_id)
        if alert is None or not alert.send_email or alert.email_sent_at is not None:
            return
        recipients = collect_alert_recipients(db, AlertTarget(alert.target))
        subject = f"SPECTR {ALERT_TYPE_LABELS[AlertType(alert.alert_type)]}: {alert.title}"
        body = f"Hello,\n\n{alert.message}\n\n— SPECTR\n"

    sent = 0
    failed = 0
    for address in recipients:
        try:
            send_email(address, subject, body)
            sent += 1
        except Exception:
            # One bad address must not stop the remaining recipients.
            failed += 1
            logger.warning("System alert %s: could not email %s", alert_id, address)

    audit("system_alert.email_finished", alert_id=alert_id, sent=sent, failed=failed)

    if failed and not sent:
        # Leave email_sent_at empty so the admin screen doesn't report a send.
        return

    with SessionLocal() as db:
        # A bulk update is a no-op if the admin deleted the alert in the meantime.
        db.query(SystemAlert).filter(SystemAlert.id == alert_id).update(
            {SystemAlert.email_sent_at: datetime.now(timezone.utc)}
        )
        db.commit()
