import { INVESTIGATOR_LABEL_PLURAL, ORGANIZER_LABEL_PLURAL } from '../labels'

// Numeric values mirror backend/app/core/system_alert_types.py.
export const ALERT_TYPE = { MAINTENANCE: 1, UPDATE: 2, INFO: 3 }
export const ALERT_TARGET = { CTC: 1, SI: 2, BOTH: 3 }

export const ALERT_TYPE_META = {
  [ALERT_TYPE.MAINTENANCE]: { label: 'Maintenance', className: 'system-alert--maintenance' },
  [ALERT_TYPE.UPDATE]: { label: 'Update', className: 'system-alert--update' },
  [ALERT_TYPE.INFO]: { label: 'Information', className: 'system-alert--info' },
}

export const ALERT_TARGET_LABELS = {
  [ALERT_TARGET.CTC]: ORGANIZER_LABEL_PLURAL,
  [ALERT_TARGET.SI]: INVESTIGATOR_LABEL_PLURAL,
  [ALERT_TARGET.BOTH]: `${ORGANIZER_LABEL_PLURAL} and ${INVESTIGATOR_LABEL_PLURAL}`,
}

/**
 * The server only returns alerts for the signed-in CTC or site investigator, so
 * nothing is shown (or fetched) before sign-in. Admin screens are not an
 * audience; showing alerts there would also let the admin dismiss them for this
 * browser by accident.
 */
export function isAdminPath(pathname) {
  return pathname.split('/')[1] === 'admin'
}

const SEEN_STORAGE_KEY = 'seen_system_alert_ids'

export function readSeenAlertIds() {
  try {
    const ids = JSON.parse(localStorage.getItem(SEEN_STORAGE_KEY) || '[]')
    return Array.isArray(ids) ? ids : []
  } catch {
    return []
  }
}

export function saveSeenAlertId(id) {
  const ids = [...new Set([...readSeenAlertIds(), id])]
  try {
    localStorage.setItem(SEEN_STORAGE_KEY, JSON.stringify(ids))
  } catch {
    // Storage is blocked or full: the alert will come back after a reload.
  }
}
