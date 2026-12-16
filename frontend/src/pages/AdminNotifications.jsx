import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { apiFetch, parseApiError } from '../api'
import Header from '../components/Header'
import {
  ALERT_TARGET,
  ALERT_TARGET_LABELS,
  ALERT_TYPE,
  ALERT_TYPE_META,
} from '../utils/systemAlerts'

const TITLE_MAX_LENGTH = 255
const MESSAGE_MAX_LENGTH = 2000

const EMPTY_FORM = {
  title: '',
  message: '',
  alertType: String(ALERT_TYPE.MAINTENANCE),
  target: String(ALERT_TARGET.BOTH),
  expiresAt: '',
  sendEmail: false,
}

function formatDateTime(value) {
  if (!value) return '—'
  return new Date(value).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
}

/** Format a Date for a datetime-local input, which works in the viewer's local time. */
function toLocalInputValue(date) {
  const offsetMs = date.getTimezoneOffset() * 60 * 1000
  return new Date(date.getTime() - offsetMs).toISOString().slice(0, 16)
}

function validateForm(form) {
  if (!form.title.trim()) return 'Enter a title.'
  if (!form.message.trim()) return 'Enter a message.'
  if (!form.expiresAt) return 'Choose when the notification expires.'
  if (new Date(form.expiresAt) <= new Date()) return 'Expiry must be in the future.'
  return null
}

function EmailStatus({ alert }) {
  if (!alert.send_email) return <span className="table-muted">Not requested</span>
  if (!alert.email_sent_at) return <span className="badge badge--inactive">Not finished</span>
  return (
    <>
      <span className="badge badge--active">Finished</span>
      <div className="table-muted">{formatDateTime(alert.email_sent_at)}</div>
    </>
  )
}

function AdminNotifications() {
  const navigate = useNavigate()
  const [alerts, setAlerts] = useState(null)
  const [listError, setListError] = useState(null)

  const [form, setForm] = useState(EMPTY_FORM)
  const [formError, setFormError] = useState(null)
  const [successMsg, setSuccessMsg] = useState(null)
  const [submitting, setSubmitting] = useState(false)
  const [confirmingEmail, setConfirmingEmail] = useState(false)

  const [pendingDeleteId, setPendingDeleteId] = useState(null)
  const [deletingId, setDeletingId] = useState(null)

  const redirectIfSessionExpired = useCallback(
    (res) => {
      if (res.status !== 401) return false
      navigate('/admin/login', { replace: true })
      return true
    },
    [navigate]
  )

  const loadAlerts = useCallback(() => {
    apiFetch('/admin/system-alerts')
      .then(async (res) => {
        if (redirectIfSessionExpired(res)) return
        if (!res.ok) throw new Error()
        setAlerts(await res.json())
        setListError(null)
      })
      .catch(() => setListError('Could not load notifications.'))
  }, [redirectIfSessionExpired])

  useEffect(() => {
    loadAlerts()
  }, [loadAlerts])

  function updateField(field, value) {
    setForm((current) => ({ ...current, [field]: value }))
    // The email confirmation describes the old values, so ask again.
    setConfirmingEmail(false)
  }

  async function createAlert() {
    setSubmitting(true)
    setFormError(null)
    try {
      const res = await apiFetch('/admin/system-alerts', {
        method: 'POST',
        json: {
          title: form.title,
          message: form.message,
          alert_type: Number(form.alertType),
          target: Number(form.target),
          send_email: form.sendEmail,
          expires_at: new Date(form.expiresAt).toISOString(),
        },
      })
      if (redirectIfSessionExpired(res)) return
      const data = await res.json().catch(() => ({}))
      if (!res.ok) {
        setFormError(parseApiError(data.detail) || 'Could not create the notification.')
        return
      }
      setForm(EMPTY_FORM)
      setSuccessMsg(
        data.send_email
          ? 'Notification created. Emails are sending in the background; use Refresh to check.'
          : 'Notification created.'
      )
      loadAlerts()
    } catch (err) {
      setFormError(err?.name === 'CsrfError' ? err.message : 'Could not connect to backend.')
    } finally {
      setSubmitting(false)
      setConfirmingEmail(false)
    }
  }

  function handleSubmit(e) {
    e.preventDefault()
    setSuccessMsg(null)
    const error = validateForm(form)
    setFormError(error)
    if (error) return
    if (form.sendEmail) {
      setConfirmingEmail(true)
      return
    }
    createAlert()
  }

  async function handleDelete(id) {
    setDeletingId(id)
    setListError(null)
    try {
      const res = await apiFetch(`/admin/system-alerts/${id}`, { method: 'DELETE' })
      if (redirectIfSessionExpired(res)) return
      // 404 means it is already gone, for example deleted from another tab.
      if (!res.ok && res.status !== 404) {
        setListError('Could not delete the notification.')
        return
      }
      setAlerts((current) => current.filter((alert) => alert.id !== id))
      setPendingDeleteId(null)
    } catch (err) {
      setListError(err?.name === 'CsrfError' ? err.message : 'Could not connect to backend.')
    } finally {
      setDeletingId(null)
    }
  }

  const timeZone = Intl.DateTimeFormat().resolvedOptions().timeZone
  const now = new Date()

  return (
    <>
      <Header />

      <main className="app">
        <p style={{ margin: '0 0 8px' }}>
          <Link to="/admin/home" className="nav-link" style={{ display: 'inline' }}>
            ← Back to dashboard
          </Link>
        </p>
        <h1>Notifications</h1>

        <div className="study-form-card" style={{ marginBottom: '32px' }}>
          <div className="setup-card__header">
            <span className="setup-badge">New notification</span>
            <h2>Create notification</h2>
            <p>
              It appears as soon as you create it and stays until it expires or you delete it.
              It cannot be edited. Only signed-in users in the audience you choose can see it.
            </p>
          </div>

          <form className="setup-form" onSubmit={handleSubmit} noValidate>
            <div className="form-grid">
              <div className="field field-full">
                <label htmlFor="alert-title">Title</label>
                <input
                  id="alert-title"
                  type="text"
                  value={form.title}
                  onChange={(e) => updateField('title', e.target.value)}
                  maxLength={TITLE_MAX_LENGTH}
                  placeholder="e.g. Scheduled maintenance on Saturday"
                />
              </div>

              <div className="field field-full">
                <label htmlFor="alert-message">Message</label>
                <textarea
                  id="alert-message"
                  className="textarea-input"
                  rows={5}
                  value={form.message}
                  onChange={(e) => updateField('message', e.target.value)}
                  maxLength={MESSAGE_MAX_LENGTH}
                  placeholder="Plain text. Include the date, time and time zone for maintenance."
                />
                <span className="field-hint">
                  {form.message.length}/{MESSAGE_MAX_LENGTH}
                </span>
              </div>

              <div className="field">
                <label htmlFor="alert-type">Type</label>
                <select
                  id="alert-type"
                  className="select-input"
                  value={form.alertType}
                  onChange={(e) => updateField('alertType', e.target.value)}
                >
                  {Object.entries(ALERT_TYPE_META).map(([value, meta]) => (
                    <option key={value} value={value}>{meta.label}</option>
                  ))}
                </select>
              </div>

              <div className="field">
                <label htmlFor="alert-target">Audience</label>
                <select
                  id="alert-target"
                  className="select-input"
                  value={form.target}
                  onChange={(e) => updateField('target', e.target.value)}
                >
                  {Object.entries(ALERT_TARGET_LABELS).map(([value, label]) => (
                    <option key={value} value={value}>{label}</option>
                  ))}
                </select>
              </div>

              <div className="field field-full">
                <label htmlFor="alert-expires">Expires at</label>
                <input
                  id="alert-expires"
                  type="datetime-local"
                  value={form.expiresAt}
                  min={toLocalInputValue(now)}
                  onChange={(e) => updateField('expiresAt', e.target.value)}
                  required
                />
                <span className="field-hint">Your local time ({timeZone}).</span>
              </div>

              <div className="field-full field-checkbox">
                <label htmlFor="alert-send-email" className="checkbox-label">
                  <input
                    id="alert-send-email"
                    type="checkbox"
                    checked={form.sendEmail}
                    onChange={(e) => updateField('sendEmail', e.target.checked)}
                  />
                  Also send by email
                </label>
                <span className="field-hint">Sent once, when the notification is created.</span>
              </div>
            </div>

            {formError && <p className="error">{formError}</p>}
            {successMsg && <p className="success-msg">{successMsg}</p>}

            <button type="submit" className="btn-primary" disabled={submitting || confirmingEmail}>
              {submitting ? 'Creating…' : 'Create notification'}
            </button>

            {/* Kept below the button so a double-click cannot land on the confirmation. */}
            {confirmingEmail && (
              <div className="info-msg">
                <p style={{ margin: '0 0 10px' }}>
                  This emails all eligible{' '}
                  <strong>{ALERT_TARGET_LABELS[form.target]}</strong>. Sent emails cannot be
                  recalled.
                </p>
                <div className="action-confirm__buttons">
                  <button
                    type="button"
                    className="btn-primary"
                    onClick={createAlert}
                    disabled={submitting}
                  >
                    {submitting ? 'Creating…' : 'Yes, create and send email'}
                  </button>
                  <button
                    type="button"
                    className="btn-secondary"
                    onClick={() => setConfirmingEmail(false)}
                    disabled={submitting}
                  >
                    Cancel
                  </button>
                </div>
              </div>
            )}
          </form>
        </div>

        <div className="section-header">
          <h2 className="section-title">
            All notifications{alerts ? ` (${alerts.length})` : ''}
          </h2>
          <button type="button" className="btn-secondary" onClick={loadAlerts}>
            Refresh
          </button>
        </div>

        {listError && <p className="error">{listError}</p>}

        {alerts === null ? (
          !listError && <p className="loading">Loading notifications…</p>
        ) : alerts.length === 0 ? (
          <p className="empty-state">No notifications yet.</p>
        ) : (
          <div className="table-scroll">
            <table className="data-table system-alert-table">
              <thead>
                <tr>
                  <th>Notification</th>
                  <th>Type / Audience</th>
                  <th>Status</th>
                  <th>Email</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {alerts.map((alert) => {
                  const expired = new Date(alert.expires_at) <= now
                  return (
                    <tr key={alert.id}>
                      <td>
                        <div className="system-alert-cell">
                          <strong>{alert.title}</strong>
                          <div className="system-alert-cell__message">{alert.message}</div>
                          <div className="table-muted">
                            Created {formatDateTime(alert.created_at)}
                          </div>
                        </div>
                      </td>
                      <td>
                        {ALERT_TYPE_META[alert.alert_type]?.label || alert.alert_type}
                        <div className="table-muted">
                          {ALERT_TARGET_LABELS[alert.target] || alert.target}
                        </div>
                      </td>
                      <td>
                        <span className={`badge ${expired ? 'badge--inactive' : 'badge--active'}`}>
                          {expired ? 'Expired' : 'Active'}
                        </span>
                        <div className="table-muted">
                          {expired ? 'Ended' : 'Until'} {formatDateTime(alert.expires_at)}
                        </div>
                      </td>
                      <td>
                        <EmailStatus alert={alert} />
                      </td>
                      <td>
                        {pendingDeleteId === alert.id ? (
                          <div className="action-confirm">
                            <p className="action-confirm__text">
                              Permanently delete this notification?
                              {alert.send_email && ' This does not recall or cancel its emails.'}
                            </p>
                            <div className="action-confirm__buttons">
                              <button
                                type="button"
                                className="btn-danger"
                                onClick={() => handleDelete(alert.id)}
                                disabled={deletingId === alert.id}
                              >
                                {deletingId === alert.id ? 'Deleting…' : 'Yes, delete'}
                              </button>
                              <button
                                type="button"
                                className="btn-secondary"
                                style={{ fontSize: '12px', padding: '4px 10px' }}
                                onClick={() => setPendingDeleteId(null)}
                                disabled={deletingId === alert.id}
                              >
                                Cancel
                              </button>
                            </div>
                          </div>
                        ) : (
                          <button
                            type="button"
                            className="btn-danger"
                            onClick={() => setPendingDeleteId(alert.id)}
                            disabled={deletingId !== null}
                          >
                            Delete
                          </button>
                        )}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </main>
    </>
  )
}

export default AdminNotifications
