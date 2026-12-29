import { Flame, Plus, Printer, Send, Trash2 } from 'lucide-react'
import { useStore } from '../context/StoreContext'
import { formatNaira, generateInvoiceNumber } from '../services/api'

export default function CateringInvoicePage() {
  const { activeBranch, invoice, setInvoice, showToast } = useStore()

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

  const handleWhatsAppShare = () => {
    const cleanPhone = (invoice.clientPhone || '').replace(/[^\d]/g, '')
    const msg = encodeURIComponent(
      `Hello ${invoice.clientName},\n\nHere is your Meenah Shawarma Catering Invoice (${invoice.invoiceNumber}) for ${invoice.eventDate}:\n• Total: ${formatNaira(totalAmount)}\n• ${invoice.depositPercent}% Deposit Required: ${formatNaira(depositRequired)}\n• Balance Due: ${formatNaira(balanceDue)}\n\nBank: ${activeBranch.bankName}\nAccount: ${activeBranch.accountNumber}\nName: ${activeBranch.accountName}\n\nThank you for booking Meenah Shawarma!`,
    )
    window.open(`https://wa.me/${cleanPhone}?text=${msg}`, '_blank', 'noopener,noreferrer')
    showToast('Opened pre-filled WhatsApp invoice message')
  }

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
              PDF download, and 1-tap WhatsApp sharing.
            </p>
          </div>
          <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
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
            <button type="button" className="btn btn-dark btn-sm" onClick={() => window.print()}>
              <Printer size={15} /> Print / Save PDF
            </button>
            <button type="button" className="btn btn-success btn-sm" onClick={handleWhatsAppShare}>
              <Send size={15} /> Send via WhatsApp
            </button>
          </div>
        </div>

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
                <label className="field-label">Amount Paid (₦)</label>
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
      </div>
    </section>
  )
}
