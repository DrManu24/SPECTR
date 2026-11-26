from enum import IntEnum


class AlertType(IntEnum):
    MAINTENANCE = 1
    UPDATE = 2
    INFO = 3


class AlertTarget(IntEnum):
    CTC = 1
    SI = 2
    BOTH = 3


ALERT_TYPE_LABELS: dict[AlertType, str] = {
    AlertType.MAINTENANCE: "Maintenance",
    AlertType.UPDATE: "Update",
    AlertType.INFO: "Information",
}

ALERT_TITLE_MAX_LENGTH = 255
ALERT_MESSAGE_MAX_LENGTH = 2000
