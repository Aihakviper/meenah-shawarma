import { useEffect, useState } from 'react'
import {
  AlertTriangle,
  Check,
  CheckCircle2,
  Clock,
  Copy,
  FileCheck,
  RefreshCw,
  Sparkles,
  Upload,
  X,
} from 'lucide-react'
import { useStore } from '../context/StoreContext'
import { formatNaira } from '../services/api'

const STATUS_STEPS = [
  { key: 'awaiting_transfer', label: 'Transfer' },
  { key: 'awaiting_verification', label: 'Cashier Verify' },
  { key: 'preparing', label: 'Grilling' },
  { key: 'ready', label: 'Ready' },
  { key: 'delivered', label: 'Delivered' },
]

export default function OrderTransferModal({ orderCode, onClose, onJumpToStaff }) {
  const { apiMode, orders, branches, uploadOrderReceipt, refreshPublicOrder, showToast } = useStore()
  const [copied, setCopied] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [uploadError, setUploadError] = useState('')

  useEffect(() => {
    if (apiMode !== 'live' || !orderCode) return undefined
    refreshPublicOrder(orderCode)
    const timer = window.setInterval(() => refreshPublicOrder(orderCode), 10000)
    return () => window.clearInterval(timer)
  }, [apiMode, orderCode, refreshPublicOrder])

  const order = orders.find((o) => o.orderCode === orderCode)
  if (!order) return null

  const branch = branches.find((b) => b.id === order.branchId) || branches[0]
  const currentStepIdx = Math.max(
    0,
    STATUS_STEPS.findIndex((s) => s.key === order.status || (order.status === 'out_for_delivery' && s.key === 'ready')),
  )

  const handleCopyAccount = async () => {
    try {
      await navigator.clipboard.writeText(branch.accountNumber)
    } catch {
      // Clipboard API fallback on insecure contexts
    }
    setCopied(true)
    showToast(`Copied ${branch.bankName} account: ${branch.accountNumber}`)
    setTimeout(() => setCopied(false), 2400)
  }

  const handleFileChange = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    setUploadError('')
    setUploading(true)
    try {
      const previewUrl = file.type.startsWith('image/') ? URL.createObjectURL(file) : null
      await uploadOrderReceipt(order.orderCode, { file, fileName: file.name, previewUrl })
    } catch (err) {
      setUploadError(err.message || 'Receipt upload failed.')
    } finally {
      setUploading(false)
    }
  }

  const handleSampleReceipt = async () => {
    setUploadError('')
    await uploadOrderReceipt(order.orderCode, {
      file: null,
      fileName: 'OPay_Transfer_Receipt.jpg',
      previewUrl: null,
    })
  }

  return (
    <div className="overlay" onClick={onClose}>
      <div className="modal-card" style={{ maxWidth: 560 }} onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <div>
            <div className="menu-card-cat">Order Reference</div>
            <h3 style={{ margin: 0, display: 'flex', alignItems: 'center', gap: 10 }}>
              <span>{order.orderCode}</span>
              <span className="badge badge-info" style={{ textTransform: 'capitalize' }}>
                {order.status.replaceAll('_', ' ')}
              </span>
            </h3>
          </div>
          <button type="button" className="icon-btn" onClick={onClose} aria-label="Close">
            <X size={18} />
          </button>
        </div>

        <div className="modal-body">
          {/* Progress Stepper */}
          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(5, 1fr)',
              gap: 6,
              marginBottom: 18,
            }}
          >
            {STATUS_STEPS.map((step, idx) => {
              const active = idx <= currentStepIdx
              return (
                <div key={step.key} style={{ textAlign: 'center' }}>
                  <div
                    style={{
                      height: 5,
                      borderRadius: 99,
                      background: active ? 'var(--accent)' : 'var(--border)',
                      marginBottom: 6,
                    }}
                  />
                  <div
                    style={{
                      fontSize: '0.68rem',
                      fontWeight: active ? 700 : 500,
                      color: active ? 'var(--text-dark)' : 'var(--text-muted)',
                    }}
                  >
                    {step.label}
                  </div>
                </div>
              )
            })}
          </div>

          {order.rejectionReason && (
            <div
              style={{
                background: 'var(--danger-soft)',
                color: 'var(--danger)',
                padding: '12px 14px',
                borderRadius: 12,
                fontSize: '0.84rem',
                display: 'flex',
                gap: 10,
                alignItems: 'flex-start',
                marginBottom: 16,
              }}
            >
              <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: 2 }} />
              <div>
                <strong>Receipt Rejected by Cashier:</strong> {order.rejectionReason}
              </div>
            </div>
          )}

          {/* Branch Bank Card */}
          <div className="bank-box">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontSize: '0.76rem', color: '#bfb2a8', textTransform: 'uppercase', fontWeight: 700 }}>
                Transfer Exact Total · {branch.state} Branch
              </span>
              <span className="badge badge-gold">{branch.bankName}</span>
            </div>

            <div style={{ fontSize: '1.7rem', fontWeight: 800, fontFamily: 'var(--font-display)', marginTop: 6 }}>
              {formatNaira(order.totalAmount)}
            </div>

            <div className="bank-account-row">
              <div>
                <div style={{ fontSize: '0.7rem', color: '#bfb2a8' }}>Account Number</div>
                <div className="account-num">{branch.accountNumber}</div>
              </div>
              <button type="button" className="btn btn-sm btn-primary" onClick={handleCopyAccount}>
                {copied ? <Check size={14} /> : <Copy size={14} />}
                {copied ? 'Copied' : 'Copy'}
              </button>
            </div>

            <div style={{ fontSize: '0.8rem', color: '#dfd5cc' }}>
              Account Name: <strong>{branch.accountName}</strong>
            </div>
          </div>

          {/* Receipt Upload / Status View */}
          {order.status === 'awaiting_transfer' ? (
            <div>
              <label className="upload-zone" style={{ display: 'block', opacity: uploading ? 0.65 : 1 }}>
                <input
                  type="file"
                  accept="image/*,.pdf"
                  style={{ display: 'none' }}
                  disabled={uploading}
                  onChange={handleFileChange}
                />
                <Upload size={26} color="var(--accent)" style={{ margin: '0 auto 8px' }} />
                <div style={{ fontWeight: 700, fontSize: '0.94rem', marginBottom: 4 }}>
                  {uploading ? 'Uploading Receipt...' : 'Upload Bank Transfer Receipt'}
                </div>
                <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                  Tap to pick screenshot or PDF (OPay, PalmPay, GTBank, Kuda · Max 5MB)
                </div>
              </label>

              {uploadError && (
                <div style={{ color: 'var(--danger)', fontSize: '0.82rem', fontWeight: 600, marginTop: 10 }}>
                  {uploadError}
                </div>
              )}

              {apiMode !== 'live' && (
                <div style={{ textAlign: 'center', marginTop: 12 }}>
                  <button
                    type="button"
                    className="btn btn-sm btn-outline"
                    onClick={handleSampleReceipt}
                  >
                    <Sparkles size={14} color="var(--accent)" />
                    Demo Shortcut: Simulate Receipt Upload
                  </button>
                </div>
              )}
            </div>
          ) : order.status === 'awaiting_verification' ? (
            <div
              className="panel-card"
              style={{ background: 'var(--gold-soft)', borderColor: '#efd08a', textAlign: 'center' }}
            >
              <Clock size={28} color="#9e6508" style={{ margin: '0 auto 8px' }} />
              <div style={{ fontWeight: 800, fontSize: '1rem', marginBottom: 4 }}>
                Receipt Received — Cashier Verifying
              </div>
              <p style={{ margin: '0 0 14px', fontSize: '0.84rem', color: '#6b4d12' }}>
                As soon as our cashier approves your transfer ({formatNaira(order.totalAmount)}), your
                order hits the grill immediately.
              </p>
              <div style={{ display: 'flex', justifyContent: 'center', gap: 8, flexWrap: 'wrap' }}>
                {apiMode === 'live' && (
                  <button
                    type="button"
                    className="btn btn-sm btn-outline"
                    onClick={() => refreshPublicOrder(order.orderCode)}
                  >
                    <RefreshCw size={14} /> Check Status
                  </button>
                )}
                <button
                  type="button"
                  className="btn btn-sm btn-dark"
                  onClick={() => {
                    onClose()
                    onJumpToStaff()
                  }}
                >
                  <FileCheck size={15} /> Open Cashier Queue
                </button>
              </div>
            </div>
          ) : (
            <div
              className="panel-card"
              style={{ background: 'var(--success-soft)', borderColor: '#9dd8b7', textAlign: 'center' }}
            >
              <CheckCircle2 size={30} color="var(--success)" style={{ margin: '0 auto 8px' }} />
              <div style={{ fontWeight: 800, fontSize: '1rem', color: 'var(--success)', marginBottom: 4 }}>
                Payment Verified! Kitchen Status: {order.status.replaceAll('_', ' ').toUpperCase()}
              </div>
              <p style={{ margin: 0, fontSize: '0.84rem', color: '#1b5e38' }}>
                Your flame-grilled order is actively moving through our {branch.state} kitchen.
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
