import { useEffect, useState } from 'react'
import { useLocation } from 'react-router-dom'
import { apiFetch } from '../api'
import {
  ALERT_TYPE,
  ALERT_TYPE_META,
  isAdminPath,
  readSeenAlertIds,
  saveSeenAlertId,
} from '../utils/systemAlerts'

const CHECK_INTERVAL_MS = 5 * 60 * 1000

/**
 * Mounted once, outside <Routes>. Checks for alerts on first load, on every
 * route change (which also covers signing in and out), and periodically for
 * users who stay on one screen. The server answers with an empty list unless a
 * CTC or site investigator is signed in, and then only with their own audience.
 */
function SystemAlerts() {
  const { pathname } = useLocation()
  const onAdminPage = isAdminPath(pathname)
  const [alerts, setAlerts] = useState([])
  const [seenIds, setSeenIds] = useState(readSeenAlertIds)

  useEffect(() => {
    if (onAdminPage) return undefined
    let cancelled = false

    function check() {
      apiFetch('/system-alerts')
        .then((res) => (res.ok ? res.json() : null))
        .then((data) => {
          if (cancelled || !Array.isArray(data)) return
          setAlerts(data)
          // Also pick up alerts dismissed in another tab.
          setSeenIds((current) => [...new Set([...current, ...readSeenAlertIds()])])
        })
        // Keep the last known alerts, e.g. while the server is down for maintenance.
        .catch(() => {})
    }

    check()
    const timer = setInterval(check, CHECK_INTERVAL_MS)
    return () => {
      cancelled = true
      clearInterval(timer)
    }
  }, [pathname, onAdminPage])

  function handleDismiss(id) {
    saveSeenAlertId(id)
    setSeenIds((current) => [...current, id])
  }

  const visibleAlerts = onAdminPage ? [] : alerts.filter((alert) => !seenIds.includes(alert.id))

  if (visibleAlerts.length === 0) return null

  return (
    <div className="system-alerts">
      {visibleAlerts.map((alert) => {
        const type = ALERT_TYPE_META[alert.alert_type] || ALERT_TYPE_META[ALERT_TYPE.INFO]
        return (
          <div
            key={alert.id}
            className={`system-alert ${type.className}`}
            role={alert.alert_type === ALERT_TYPE.MAINTENANCE ? 'alert' : 'status'}
          >
            <div className="system-alert__body">
              <p className="system-alert__title">
                {type.label}: {alert.title}
              </p>
              <p className="system-alert__message">{alert.message}</p>
            </div>
            <button type="button" className="btn-secondary" onClick={() => handleDismiss(alert.id)}>
              OK
            </button>
          </div>
        )
      })}
    </div>
  )
}

export default SystemAlerts
