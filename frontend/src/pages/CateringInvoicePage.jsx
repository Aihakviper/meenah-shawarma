import { useCallback, useEffect, useState } from 'react'
import {
  CheckCircle2,
  Download,
  FileCheck2,
  Flame,
  Plus,
  Printer,
  Send,
  Trash2,
  Wallet,
} from 'lucide-react'
import StaffLoginCard from '../components/StaffLoginCard'
import { useStore } from '../context/StoreContext'
import {
  createCateringInvoiceApi,
  fetchCateringInvoices,
  formatNaira,
  generateInvoiceNumber,
  getCateringInvoicePdfUrl,
  recordCateringPaymentApi,
} from '../services/api'

const STATUS_BADGES = {
  draft: { label: 'Draft', cls: 'badge-dark' },
  sent: { label: 'Sent', cls: 'badge-info' },
  deposit_paid: { label: 'Deposit Paid', cls: 'badge-warning' },
  fully_paid: { label: 'Fully Paid', cls: 'badge-success' },
  cancelled: { label: 'Cancelled', cls: 'badge-danger' },
}

export default function CateringInvoicePage() {
  const { apiMode, staffToken, staffUser, activeBranch, invoice, setInvoice, showToast } = useStore()
  const [savedInvoices, setSavedInvoices] = useState([])
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [paymentDraft, setPaymentDraft] = useState({})
  const [activePdfNumber, setActivePdfNumber] = useState(null)

  const loadInvoices = useCallback(async () => {
    if (apiMode !== 'live' || !staffToken || !staffUser) return
    if (!['super_admin', 'branch_manager', 'cashier'].includes(staffUser.role)) return
    try {
      const targetBranchId = staffUser.branch_id || activeBranch.id
      const rows = await fetchCateringInvoices(staffToken, targetBranchId)
      setSavedInvoices(rows)
    } catch {
      // Ignore transient errors
    }
  }, [apiMode, staffToken, staffUser, activeBranch.id])

  useEffect(() => {
    loadInvoices()
  }, [loadInvoices])

  const subtotal = invoice.lineItems.reduce(
    (sum, line) => sum + Number(line.quantity || 0) * Number(line.unitPrice || 0),
    0,
  )
  const discount = Number(invoice.discount || 0)
  const totalAmount = Math.max(0, subtotal - discount)
  const depositRequired = Math.round((totalAmount * Number(invoice.depositPercent || 50)) / 100)
  const balanceDue = Math.max(0, totalAmount - Number(invoice.amountPaid || 0))

  const updateLine = (idx, field, value) => {
    setInvoice((prev) => ({
      ...prev,
      lineItems: prev.lineItems.map((line, i) => (i === idx ? { ...line, [field]: value } : line)),
    }))
  }

  const addLine = () => {
    setInvoice((prev) => ({
      ...prev,
      lineItems: [
        ...prev.lineItems,
        { description: 'Loaded Fries Catering Tray', quantity: 10, unitPrice: 8500 },
      ],
    }))
  }

  const removeLine = (idx) => {
    setInvoice((prev) => ({
      ...prev,
      lineItems: prev.lineItems.filter((_, i) => i !== idx),
    }))
  }

  const handleSaveOfficialInvoice = async () => {
    setError('')
    if (apiMode !== 'live') {
      showToast('Demo Mode: Use Print / Save PDF or start FastAPI to persist invoices in PostgreSQL.')
      return
    }
    if (!staffToken || !staffUser) {
      setError('Sign in as Branch Manager or Super Admin to save official PDF invoices.')
      return
    }
    setSaving(true)
    try {
      const created = await createCateringInvoiceApi(staffToken, {
        branch_id: staffUser.branch_id || activeBranch.id,
        client_name: invoice.clientName,
        client_phone: invoice.clientPhone,
        event_date: invoice.eventDate,
        event_location: invoice.eventLocation,
        discount: Number(invoice.discount || 0),
        deposit_percent: Number(invoice.depositPercent || 50),
        amount_paid: Number(invoice.amountPaid || 0),
        mark_as_sent: true,
        line_items: invoice.lineItems.map((line) => ({
          description: line.description,
          quantity: Number(line.quantity || 1),
          unit_price: Number(line.unitPrice || 0),
        })),
      })
      setInvoice((prev) => ({ ...prev, invoiceNumber: created.invoice_number }))
      setActivePdfNumber(created.invoice_number)
      setSavedInvoices((prev) => [created, ...prev])
      showToast(`Invoice ${created.invoice_number} saved & official PDF generated!`)
    } catch (err) {
      setError(err.message || 'Could not save invoice.')
    } finally {
      setSaving(false)
    }
  }

  const handleRecordPayment = async (inv) => {
    const amount = Number(paymentDraft[inv.id] || 0)
    if (amount <= 0) {
      showToast('Enter a positive payment amount in Naira.')
      return
    }
    try {
      const updated = await recordCateringPaymentApi(staffToken, inv.id, amount)
      setSavedInvoices((prev) => prev.map((row) => (row.id === inv.id ? updated : row)))
      setPaymentDraft((prev) => ({ ...prev, [inv.id]: '' }))
      showToast(`Recorded ${formatNaira(amount)} payment on ${updated.invoice_number} (PDF updated)`)
    } catch (err) {
      showToast(err.message || 'Could not record payment.')
    }
  }

  const handleWhatsAppShare = (target = null) => {
    const invNum = target ? target.invoice_number : invoice.invoiceNumber
    const clientName = target ? target.client_name : invoice.clientName
    const clientPhone = target ? target.client_phone : invoice.clientPhone
    const eventDate = target ? target.event_date : invoice.eventDate
    const tot = target ? Number(target.total_amount) : totalAmount
    const dep = target ? Number(target.deposit_required) : depositRequired
    const bal = target ? Number(target.balance_due) : balanceDue
    const pdfLine =
      apiMode === 'live' && (target || activePdfNumber === invNum)
        ? `\n\nDownload Official PDF Invoice:\n${getCateringInvoicePdfUrl(invNum)}`
        : ''

    const cleanPhone = (clientPhone || '').replace(/[^\d]/g, '')
    const msg = encodeURIComponent(
      `Hello ${clientName},\n\nHere is your Meenah Shawarma Catering Invoice (${invNum}) for ${eventDate}:\n• Total: ${formatNaira(tot)}\n• Deposit Required: ${formatNaira(dep)}\n• Balance Due: ${formatNaira(bal)}\n\nBank: ${activeBranch.bankName}\nAccount: ${activeBranch.accountNumber}\nName: ${activeBranch.accountName}${pdfLine}\n\nThank you for booking Meenah Shawarma!`,
    )
    window.open(`https://wa.me/${cleanPhone}?text=${msg}`, '_blank', 'noopener,noreferrer')
    showToast('Opened pre-filled WhatsApp invoice message')
  }

  const canCreate = apiMode !== 'live' || ['super_admin', 'branch_manager'].includes(staffUser?.role)

  return (
    <section className="page-section">
      <div className="container">
        <div className="page-header no-print">
          <div>
            <span className="badge badge-gold" style={{ marginBottom: 8 }}>
              Bulk Events &amp; Corporate Catering
            </span>
            <h1 className="page-title">Instant Branded Catering Invoice</h1>
            <p className="page-subtitle">
              Generate itemized wedding &amp; event invoices with automatic 50% deposit tracking,
              server-rendered PDF download, and 1-tap WhatsApp sharing.
            </p>
          </div>
          <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
            {apiMode === 'live' && canCreate && (
              <button
                type="button"
                className="btn btn-primary btn-sm"
                onClick={handleSaveOfficialInvoice}
                disabled={saving}
              >
                <FileCheck2 size={15} />
                {saving ? 'Generating PDF...' : 'Save & Generate Official PDF'}
              </button>
            )}
            {apiMode === 'live' && activePdfNumber && (
              <a
                href={getCateringInvoicePdfUrl(activePdfNumber)}
                target="_blank"
                rel="noopener noreferrer"
                className="btn btn-dark btn-sm"
              >
                <Download size={15} /> Download PDF
              </a>
            )}
            {apiMode !== 'live' && (
              <button
                type="button"
                className="btn btn-outline btn-sm"
                onClick={() => {
                  setInvoice((prev) => ({ ...prev, invoiceNumber: generateInvoiceNumber() }))
                  showToast('Generated new invoice reference')
                }}
              >
                New Invoice #
              </button>
            )}
            <button type="button" className="btn btn-outline btn-sm" onClick={() => window.print()}>
              <Printer size={15} /> Print Preview
            </button>
            <button type="button" className="btn btn-success btn-sm" onClick={() => handleWhatsAppShare()}>
              <Send size={15} /> Send via WhatsApp
            </button>
          </div>
        </div>

        {apiMode === 'live' && !staffUser && (
          <div className="no-print" style={{ marginBottom: 24 }}>
            <StaffLoginCard />
          </div>
        )}

        {error && (
          <div
            className="no-print"
            style={{
              background: 'var(--danger-soft)',
              color: 'var(--danger)',
              padding: '12px 14px',
              borderRadius: 12,
              fontSize: '0.86rem',
              fontWeight: 600,
              marginBottom: 18,
            }}
          >
            {error}
          </div>
        )}

        <div className="two-col-grid">
          {/* Left: Builder Form */}
          <div className="panel-card no-print">
            <h3 style={{ marginTop: 0 }}>Event &amp; Line Items</h3>

            <div className="field-group">
              <label className="field-label">Client / Event Name</label>
              <input
                className="input-control"
                value={invoice.clientName}
                onChange={(e) => setInvoice((p) => ({ ...p, clientName: e.target.value }))}
              />
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
              <div className="field-group">
                <label className="field-label">Client WhatsApp Phone</label>
                <input
                  className="input-control"
                  value={invoice.clientPhone}
                  onChange={(e) => setInvoice((p) => ({ ...p, clientPhone: e.target.value }))}
                />
              </div>
              <div className="field-group">
                <label className="field-label">Event Date</label>
                <input
                  type="date"
                  className="input-control"
                  value={invoice.eventDate}
                  onChange={(e) => setInvoice((p) => ({ ...p, eventDate: e.target.value }))}
                />
              </div>
            </div>

            <div className="field-group">
              <label className="field-label">Event Venue</label>
              <input
                className="input-control"
                value={invoice.eventLocation}
                onChange={(e) => setInvoice((p) => ({ ...p, eventLocation: e.target.value }))}
              />
            </div>

            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', margin: '16px 0 8px' }}>
              <span className="field-label" style={{ margin: 0 }}>
                Catering Line Items
              </span>
              <button type="button" className="btn btn-sm btn-outline" onClick={addLine}>
                <Plus size={14} /> Add Line
              </button>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: 8, marginBottom: 16 }}>
              {invoice.lineItems.map((line, idx) => (
                <div
                  key={idx}
                  style={{
                    display: 'grid',
                    gridTemplateColumns: '1fr 72px 96px 34px',
                    gap: 8,
                    alignItems: 'center',
                  }}
                >
                  <input
                    className="input-control"
                    value={line.description}
                    onChange={(e) => updateLine(idx, 'description', e.target.value)}
                  />
                  <input
                    type="number"
                    min="1"
                    className="input-control"
                    value={line.quantity}
                    onChange={(e) => updateLine(idx, 'quantity', Number(e.target.value))}
                  />
                  <input
                    type="number"
                    min="0"
                    className="input-control"
                    value={line.unitPrice}
                    onChange={(e) => updateLine(idx, 'unitPrice', Number(e.target.value))}
                  />
                  <button
                    type="button"
                    className="icon-btn"
                    onClick={() => removeLine(idx)}
                    aria-label="Delete line"
                  >
                    <Trash2 size={14} />
                  </button>
                </div>
              ))}
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 10 }}>
              <div className="field-group">
                <label className="field-label">Discount (₦)</label>
                <input
                  type="number"
                  min="0"
                  className="input-control"
                  value={invoice.discount}
                  onChange={(e) => setInvoice((p) => ({ ...p, discount: Number(e.target.value) }))}
                />
              </div>
              <div className="field-group">
                <label className="field-label">Deposit (%)</label>
                <input
                  type="number"
                  min="10"
                  max="100"
                  className="input-control"
                  value={invoice.depositPercent}
                  onChange={(e) => setInvoice((p) => ({ ...p, depositPercent: Number(e.target.value) }))}
                />
              </div>
              <div className="field-group">
                <label className="field-label">Initial Paid (₦)</label>
                <input
                  type="number"
                  min="0"
                  className="input-control"
                  value={invoice.amountPaid}
                  onChange={(e) => setInvoice((p) => ({ ...p, amountPaid: Number(e.target.value) }))}
                />
              </div>
            </div>
          </div>

          {/* Right: Live Branded PDF-Style Preview */}
          <div className="invoice-paper">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 16 }}>
              <div>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 6 }}>
                  <div className="brand-emblem" style={{ width: 32, height: 32, borderRadius: 9 }}>
                    <Flame size={17} />
                  </div>
                  <strong style={{ fontFamily: 'var(--font-display)', fontSize: '1.2rem' }}>
                    MEENAH SHAWARMA
                  </strong>
                </div>
                <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                  {activeBranch.address}
                  <br />
                  {activeBranch.phone}
                </div>
              </div>

              <div style={{ textAlign: 'right' }}>
                <div style={{ fontSize: '0.72rem', fontWeight: 700, color: 'var(--accent)', textTransform: 'uppercase' }}>
                  Catering Invoice
                </div>
                <div style={{ fontFamily: 'var(--font-display)', fontWeight: 800, fontSize: '1.05rem' }}>
                  {invoice.invoiceNumber}
                </div>
                <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                  Event Date: {invoice.eventDate}
                </div>
              </div>
            </div>

            <div
              style={{
                marginTop: 18,
                padding: '12px 14px',
                background: 'var(--bg-cream)',
                borderRadius: 10,
                fontSize: '0.84rem',
              }}
            >
              <div style={{ fontSize: '0.72rem', textTransform: 'uppercase', color: 'var(--text-muted)', fontWeight: 700 }}>
                Billed To
              </div>
              <strong>{invoice.clientName}</strong> · {invoice.clientPhone}
              <div style={{ color: 'var(--text-muted)', marginTop: 2 }}>Venue: {invoice.eventLocation}</div>
            </div>

            <table className="invoice-table">
              <thead>
                <tr>
                  <th>Item Description</th>
                  <th>Qty</th>
                  <th>Unit</th>
                  <th style={{ textAlign: 'right' }}>Total</th>
                </tr>
              </thead>
              <tbody>
                {invoice.lineItems.map((line, idx) => (
                  <tr key={idx}>
                    <td>{line.description}</td>
                    <td>{line.quantity}</td>
                    <td>{formatNaira(line.unitPrice)}</td>
                    <td style={{ textAlign: 'right', fontWeight: 700 }}>
                      {formatNaira(Number(line.quantity || 0) * Number(line.unitPrice || 0))}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>

            <div style={{ maxWidth: 280, marginLeft: 'auto', fontSize: '0.86rem', display: 'flex', flexDirection: 'column', gap: 6 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--text-muted)' }}>
                <span>Subtotal</span>
                <span>{formatNaira(subtotal)}</span>
              </div>
              {discount > 0 && (
                <div style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--success)' }}>
                  <span>Event Discount</span>
                  <span>-{formatNaira(discount)}</span>
                </div>
              )}
              <div style={{ display: 'flex', justifyContent: 'space-between', fontWeight: 800, fontSize: '1rem', paddingTop: 6, borderTop: '1px solid var(--border)' }}>
                <span>Total Amount</span>
                <span>{formatNaira(totalAmount)}</span>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--text-muted)' }}>
                <span>Deposit Required ({invoice.depositPercent}%)</span>
                <strong>{formatNaira(depositRequired)}</strong>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--success)' }}>
                <span>Amount Paid</span>
                <strong>{formatNaira(invoice.amountPaid)}</strong>
              </div>
              <div
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  fontWeight: 800,
                  fontSize: '1.05rem',
                  color: 'var(--accent)',
                  paddingTop: 6,
                  borderTop: '1px dashed var(--border)',
                }}
              >
                <span>Balance Due</span>
                <span>{formatNaira(balanceDue)}</span>
              </div>
            </div>

            <div
              style={{
                marginTop: 20,
                padding: '12px 14px',
                borderRadius: 10,
                background: '#1a1411',
                color: '#fff',
                fontSize: '0.8rem',
              }}
            >
              <div style={{ color: '#f8c668', fontWeight: 700, marginBottom: 4 }}>
                Official Payment Details ({activeBranch.state} Branch)
              </div>
              {activeBranch.bankName} · <strong>{activeBranch.accountNumber}</strong> ·{' '}
              {activeBranch.accountName}
            </div>
          </div>
        </div>

        {/* Saved Invoices Ledger (Live Mode) */}
        {apiMode === 'live' && staffUser && (
          <div className="panel-card no-print" style={{ marginTop: 24 }}>
            <h3 style={{ marginTop: 0, display: 'flex', alignItems: 'center', gap: 8 }}>
              <Wallet size={18} color="var(--accent)" />
              Saved Catering Invoices ({savedInvoices.length})
            </h3>

            {savedInvoices.length === 0 ? (
              <p style={{ margin: 0, color: 'var(--text-muted)', fontSize: '0.86rem' }}>
                Click <strong>Save &amp; Generate Official PDF</strong> above to store your first
                catering invoice in PostgreSQL.
              </p>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                {savedInvoices.map((inv) => {
                  const st = STATUS_BADGES[inv.status] || STATUS_BADGES.draft
                  const bal = Number(inv.balance_due)
                  return (
                    <div
                      key={inv.id}
                      style={{
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'center',
                        gap: 14,
                        flexWrap: 'wrap',
                        padding: '14px 16px',
                        borderRadius: 12,
                        border: '1px solid var(--border)',
                        background: 'var(--bg-cream)',
                      }}
                    >
                      <div>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                          <strong style={{ fontFamily: 'var(--font-display)' }}>
                            {inv.invoice_number}
                          </strong>
                          <span className={`badge ${st.cls}`}>{st.label}</span>
                        </div>
                        <div style={{ fontSize: '0.86rem', fontWeight: 600, marginTop: 3 }}>
                          {inv.client_name} · Event: {inv.event_date}
                        </div>
                        <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                          Total: <strong>{formatNaira(inv.total_amount)}</strong> · Paid:{' '}
                          <strong style={{ color: 'var(--success)' }}>
                            {formatNaira(inv.amount_paid)}
                          </strong>{' '}
                          · Balance:{' '}
                          <strong style={{ color: bal > 0 ? 'var(--accent)' : 'var(--success)' }}>
                            {formatNaira(bal)}
                          </strong>
                        </div>
                      </div>

                      <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                        {bal > 0 ? (
                          <>
                            <input
                              type="number"
                              min="1"
                              className="input-control"
                              style={{ width: 125, padding: '7px 10px', fontSize: '0.82rem' }}
                              placeholder="Record ₦..."
                              value={paymentDraft[inv.id] || ''}
                              onChange={(e) =>
                                setPaymentDraft((p) => ({ ...p, [inv.id]: e.target.value }))
                              }
                            />
                            <button
                              type="button"
                              className="btn btn-sm btn-primary"
                              onClick={() => handleRecordPayment(inv)}
                            >
                              Log Payment
                            </button>
                          </>
                        ) : (
                          <span className="badge badge-success">
                            <CheckCircle2 size={13} /> Settled
                          </span>
                        )}

                        <a
                          href={getCateringInvoicePdfUrl(inv.invoice_number)}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="btn btn-sm btn-dark"
                        >
                          <Download size={14} /> PDF
                        </a>
                        <button
                          type="button"
                          className="btn btn-sm btn-success"
                          onClick={() => handleWhatsAppShare(inv)}
                        >
                          <Send size={14} /> WhatsApp
                        </button>
                      </div>
                    </div>
                  )
                })}
              </div>
            )}
          </div>
        )}
      </div>
    </section>
  )
}
