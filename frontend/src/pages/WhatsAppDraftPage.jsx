import { useEffect, useState } from 'react'
import {
  ArrowRight,
  Bot,
  CheckCheck,
  Clock,
  ExternalLink,
  ShieldCheck,
  Sparkles,
} from 'lucide-react'
import { useStore } from '../context/StoreContext'
import { SAMPLE_WHATSAPP_DRAFT } from '../data/mockData'
import { formatNaira } from '../services/api'

export default function WhatsAppDraftPage({ onOrderConfirmed }) {
  const { activeBranch, createOrder } = useStore()
  const [customerName, setCustomerName] = useState('Halima Abdullahi')
  const [customerPhone, setCustomerPhone] = useState(SAMPLE_WHATSAPP_DRAFT.customerPhone)
  const [selectedZoneId, setSelectedZoneId] = useState(activeBranch.deliveryZones[0]?.id || '')
  const [deliveryAddress, setDeliveryAddress] = useState(SAMPLE_WHATSAPP_DRAFT.suggestedAddress)

  useEffect(() => {
    setSelectedZoneId(activeBranch.deliveryZones[0]?.id || '')
  }, [activeBranch])

  const selectedZone = activeBranch.deliveryZones.find((z) => z.id === selectedZoneId)
  const subtotal = SAMPLE_WHATSAPP_DRAFT.extractedItems.reduce((sum, i) => sum + i.lineTotal, 0)
  const deliveryFee = Number(selectedZone?.fee || 0)
  const grandTotal = subtotal + deliveryFee

  const handleConfirmDraft = async (e) => {
    e.preventDefault()
    const order = await createOrder({
      orderCode: SAMPLE_WHATSAPP_DRAFT.orderCode,
      customerName: customerName.trim() || 'WhatsApp Customer',
      customerPhone: customerPhone.trim() || SAMPLE_WHATSAPP_DRAFT.customerPhone,
      fulfillmentType: 'delivery',
      deliveryZone: selectedZone,
      deliveryAddress: deliveryAddress.trim(),
      items: SAMPLE_WHATSAPP_DRAFT.extractedItems,
      source: 'whatsapp_ai',
    })
    onOrderConfirmed(order.orderCode)
  }

  return (
    <section className="page-section">
      <div className="container">
        <div className="page-header">
          <div>
            <span className="badge badge-success" style={{ marginBottom: 8 }}>
              <Bot size={13} /> Decoupled AI WhatsApp Bridge
            </span>
            <h1 className="page-title">From WhatsApp DM to Paid Order in 15 Seconds</h1>
            <p className="page-subtitle">
              Our triage filter ignores casual greetings (protecting your 1,000 free monthly Meta replies),
              extracts real orders into structured drafts, and replies with a pre-filled checkout link.
            </p>
          </div>
          <span className="badge badge-gold">
            <Sparkles size={13} /> Confidence Score: {(SAMPLE_WHATSAPP_DRAFT.confidenceScore * 100).toFixed(0)}% (Auto-Draft)
          </span>
        </div>

        <div className="two-col-grid">
          {/* Left: WhatsApp Chat Simulation */}
          <div className="wa-phone">
            <div className="wa-header">
              <div
                style={{
                  width: 38,
                  height: 38,
                  borderRadius: '50%',
                  background: 'var(--accent)',
                  display: 'grid',
                  placeItems: 'center',
                  fontWeight: 800,
                }}
              >
                MS
              </div>
              <div>
                <div style={{ fontWeight: 700, fontSize: '0.96rem' }}>Meenah Shawarma Official</div>
                <div style={{ fontSize: '0.75rem', opacity: 0.85 }}>
                  WhatsApp Business Cloud API · Verified
                </div>
              </div>
            </div>

            <div className="wa-body">
              <div className="wa-bubble incoming">
                <div style={{ fontWeight: 700, fontSize: '0.74rem', color: '#075e54', marginBottom: 4 }}>
                  Customer ({SAMPLE_WHATSAPP_DRAFT.customerPhone})
                </div>
                {SAMPLE_WHATSAPP_DRAFT.rawMessage}
                <div style={{ fontSize: '0.68rem', color: '#777', textAlign: 'right', marginTop: 4 }}>
                  8:14 PM
                </div>
              </div>

              <div
                style={{
                  alignSelf: 'center',
                  background: 'rgba(20, 16, 14, 0.78)',
                  color: '#f8c668',
                  fontSize: '0.74rem',
                  fontWeight: 700,
                  padding: '6px 12px',
                  borderRadius: 99,
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: 6,
                }}
              >
                <Sparkles size={12} /> AI extracted 2 items · DB verified stock &amp; pricing
              </div>

              <div className="wa-bubble outgoing">
                <div style={{ fontWeight: 700, marginBottom: 6 }}>
                  Wa alaikum salam! Your order draft is ready 🔥
                </div>
                <div style={{ fontSize: '0.84rem', marginBottom: 8 }}>
                  • 2× Classic Grilled Beef Shawarma (Extra Cheese, Spicy) — {formatNaira(8400)}
                  <br />• 1× Chilled Pineapple Zobo (500ml) — {formatNaira(1000)}
                  <br />• Zone: {selectedZone?.name} ({formatNaira(deliveryFee)})
                  <br />
                  <strong>Total: {formatNaira(grandTotal)}</strong>
                </div>
                <div
                  style={{
                    background: '#fff',
                    borderRadius: 10,
                    padding: '9px 12px',
                    border: '1px solid #cce3bd',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    gap: 8,
                    fontSize: '0.82rem',
                    fontWeight: 700,
                    color: '#075e54',
                  }}
                >
                  <span>https://meenah.ng/o/{SAMPLE_WHATSAPP_DRAFT.orderCode}</span>
                  <ExternalLink size={14} />
                </div>
                <div
                  style={{
                    fontSize: '0.68rem',
                    color: '#557055',
                    display: 'flex',
                    justifyContent: 'flex-end',
                    alignItems: 'center',
                    gap: 4,
                    marginTop: 5,
                  }}
                >
                  8:14 PM <CheckCheck size={14} color="#34b7f1" />
                </div>
              </div>
            </div>
          </div>

          {/* Right: Pre-filled /o/{code} Draft Checkout */}
          <form className="panel-card" onSubmit={handleConfirmDraft}>
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                gap: 10,
                paddingBottom: 14,
                borderBottom: '1px solid var(--border)',
                marginBottom: 16,
              }}
            >
              <div>
                <div className="menu-card-cat">Pre-filled Checkout Link</div>
                <h3 style={{ margin: 0, fontSize: '1.2rem' }}>
                  /o/{SAMPLE_WHATSAPP_DRAFT.orderCode}
                </h3>
              </div>
              <span className="badge badge-warning">
                <Clock size={12} /> {SAMPLE_WHATSAPP_DRAFT.expiresInText}
              </span>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: 10, marginBottom: 16 }}>
              {SAMPLE_WHATSAPP_DRAFT.extractedItems.map((item) => (
                <div
                  key={item.menuItemId}
                  style={{
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'flex-start',
                    padding: '10px 12px',
                    background: 'var(--bg-cream)',
                    borderRadius: 10,
                  }}
                >
                  <div>
                    <div style={{ fontWeight: 700, fontSize: '0.9rem' }}>
                      {item.quantity}× {item.name}
                    </div>
                    {item.modifiers.length > 0 && (
                      <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                        {item.modifiers.map((m) => m.name).join(' · ')}
                      </div>
                    )}
                  </div>
                  <strong>{formatNaira(item.lineTotal)}</strong>
                </div>
              ))}
            </div>

            <div className="field-group">
              <label className="field-label" htmlFor="wa-name">
                Confirm Your Name
              </label>
              <input
                id="wa-name"
                className="input-control"
                value={customerName}
                onChange={(e) => setCustomerName(e.target.value)}
              />
            </div>

            <div className="field-group">
              <label className="field-label" htmlFor="wa-phone">
                Phone Number
              </label>
              <input
                id="wa-phone"
                className="input-control"
                value={customerPhone}
                onChange={(e) => setCustomerPhone(e.target.value)}
              />
            </div>

            <div className="field-group">
              <label className="field-label" htmlFor="wa-zone">
                Confirm Delivery Zone ({activeBranch.state})
              </label>
              <select
                id="wa-zone"
                className="input-control"
                value={selectedZoneId}
                onChange={(e) => setSelectedZoneId(e.target.value)}
              >
                {activeBranch.deliveryZones.map((zone) => (
                  <option key={zone.id} value={zone.id}>
                    {zone.name} — {formatNaira(zone.fee)}
                  </option>
                ))}
              </select>
            </div>

            <div className="field-group">
              <label className="field-label" htmlFor="wa-address">
                Delivery Landmark / Address
              </label>
              <input
                id="wa-address"
                className="input-control"
                value={deliveryAddress}
                onChange={(e) => setDeliveryAddress(e.target.value)}
              />
            </div>

            <div
              style={{
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                padding: '12px 0',
                borderTop: '1px solid var(--border)',
                marginBottom: 14,
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: '0.82rem', color: 'var(--success)' }}>
                <ShieldCheck size={16} /> Server-verified Naira pricing
              </div>
              <div style={{ fontSize: '1.2rem', fontWeight: 800, color: 'var(--accent)' }}>
                {formatNaira(grandTotal)}
              </div>
            </div>

            <button type="submit" className="btn btn-primary" style={{ width: '100%' }}>
              Confirm Order &amp; Pay via Bank Transfer <ArrowRight size={17} />
            </button>
          </form>
        </div>
      </div>
    </section>
  )
}
