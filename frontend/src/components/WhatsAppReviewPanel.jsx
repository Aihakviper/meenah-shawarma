import { useCallback, useEffect, useState } from 'react'
import { Bot, CheckCircle2, MessageSquareWarning, RefreshCw } from 'lucide-react'
import { useStore } from '../context/StoreContext'
import { fetchWhatsAppReviewLogs, resolveWhatsAppLogApi } from '../services/api'

export default function WhatsAppReviewPanel() {
  const { apiMode, staffToken, staffUser, showToast } = useStore()
  const [logs, setLogs] = useState([])
  const [flaggedOnly, setFlaggedOnly] = useState(true)
  const [loading, setLoading] = useState(false)

  const canReview =
    apiMode === 'live' && ['super_admin', 'branch_manager'].includes(staffUser?.role)

  const loadLogs = useCallback(async () => {
    if (!canReview || !staffToken) return
    setLoading(true)
    try {
      const rows = await fetchWhatsAppReviewLogs(staffToken, flaggedOnly ? true : null)
      setLogs(rows)
    } catch {
      // Quietly ignore transient errors
    } finally {
      setLoading(false)
    }
  }, [canReview, staffToken, flaggedOnly])

  useEffect(() => {
    loadLogs()
  }, [loadLogs])

  const handleResolve = async (logId) => {
    try {
      await resolveWhatsAppLogApi(staffToken, logId)
      showToast('WhatsApp review item marked resolved')
      loadLogs()
    } catch (err) {
      showToast(err.message || 'Could not resolve log')
    }
  }

  if (apiMode !== 'live') {
    return (
      <div className="panel-card" style={{ textAlign: 'center', padding: 36 }}>
        <Bot size={32} color="var(--accent)" style={{ margin: '0 auto 10px' }} />
        <h3 style={{ margin: '0 0 6px' }}>WhatsApp Human-Review Inbox</h3>
        <p style={{ margin: 0, color: 'var(--text-muted)', fontSize: '0.86rem' }}>
          Start the FastAPI backend and sign in as Manager or Super Admin to inspect live WhatsApp AI
          logs, low-confidence escalations, and bulk catering inquiries.
        </p>
      </div>
    )
  }

  if (!canReview) {
    return (
      <div className="panel-card" style={{ textAlign: 'center', padding: 32 }}>
        <p style={{ margin: 0, color: 'var(--text-muted)' }}>
          Only Branch Managers and Super Admins can review flagged WhatsApp AI messages.
        </p>
      </div>
    )
  }

  return (
    <div className="panel-card">
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          gap: 12,
          flexWrap: 'wrap',
          marginBottom: 16,
        }}
      >
        <div>
          <h3 style={{ margin: '0 0 4px', display: 'flex', alignItems: 'center', gap: 8 }}>
            <MessageSquareWarning size={19} color="var(--accent)" />
            WhatsApp AI Review &amp; Audit Logs
          </h3>
          <p style={{ margin: 0, fontSize: '0.83rem', color: 'var(--text-muted)' }}>
            Complaints, voice notes, bulk catering inquiries, and low-confidence (&lt;60%) messages land here.
          </p>
        </div>

        <div style={{ display: 'flex', gap: 8 }}>
          <button
            type="button"
            className={`btn btn-sm ${flaggedOnly ? 'btn-dark' : 'btn-outline'}`}
            onClick={() => setFlaggedOnly((v) => !v)}
          >
            {flaggedOnly ? 'Flagged Only' : 'Showing All Logs'}
          </button>
          <button type="button" className="btn btn-sm btn-outline" onClick={loadLogs} disabled={loading}>
            <RefreshCw size={14} /> Refresh
          </button>
        </div>
      </div>

      {logs.length === 0 ? (
        <div style={{ textAlign: 'center', padding: 32, color: 'var(--text-muted)' }}>
          <CheckCircle2 size={30} color="var(--success)" style={{ margin: '0 auto 8px' }} />
          <div>{flaggedOnly ? 'No flagged WhatsApp messages waiting for human review!' : 'No WhatsApp logs recorded yet.'}</div>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          {logs.map((log) => (
            <div
              key={log.id}
              style={{
                padding: '14px 16px',
                borderRadius: 12,
                border: '1px solid var(--border)',
                background: log.needs_human_review ? 'var(--gold-soft)' : 'var(--bg-cream)',
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                  <strong>{log.sender_phone}</strong>
                  <span className={`badge ${log.needs_human_review ? 'badge-danger' : 'badge-success'}`}>
                    {log.triage_result}
                  </span>
                  {log.confidence_score !== null && log.confidence_score !== undefined && (
                    <span className="badge badge-info">
                      Confidence: {Math.round(log.confidence_score * 100)}%
                    </span>
                  )}
                  {log.linked_order_code && (
                    <span className="badge badge-dark">Draft: {log.linked_order_code}</span>
                  )}
                </div>

                {log.needs_human_review && (
                  <button
                    type="button"
                    className="btn btn-sm btn-success"
                    onClick={() => handleResolve(log.id)}
                  >
                    <CheckCircle2 size={14} /> Mark Resolved
                  </button>
                )}
              </div>

              <div style={{ marginTop: 8, fontSize: '0.9rem', fontWeight: 500 }}>
                “{log.raw_message}”
              </div>
              <div style={{ marginTop: 4, fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                wamid: {log.wamid} · {new Date(log.created_at).toLocaleString()}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
