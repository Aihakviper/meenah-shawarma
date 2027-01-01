import { useEffect, useState } from 'react'
import {
  ArrowRight,
  Bot,
  CheckCheck,
  Clock,
  ExternalLink,
  Send,
  ShieldCheck,
  Sparkles,
} from 'lucide-react'
import { useStore } from '../context/StoreContext'
import { SAMPLE_WHATSAPP_DRAFT } from '../data/mockData'
import {
  confirmDraftOrder,
  fetchPublicOrder,
  formatNaira,
  simulateWhatsAppIntakeApi,
} from '../services/api'

const PRESET_MESSAGES = [
  {
    label: 'Kano Order',
    text: 'Salam Meenah, pls send 2 classic beef shawarma with extra cheese no cabbage and 1 chilled zobo to Tarauni near NNPC',
  },
  {
    label: 'Zaria (Hausa/Pidgin)',
    text: 'Dan Allah abeg send 2 classic beef shawarma extra cheese zuwa Samaru Zaria near ABU gate',
  },
  {
    label: 'Bulk Catering',
    text: 'We need 150 mini shawarma packs for a wedding catering event in GRA Zaria next month',
  },
  {
    label: 'Complaint (Handoff)',
    text: 'My shawarma delivery arrived cold and late, please call me',
  },
  {
    label: 'Greeting (Quota Saver)',
    text: 'Good evening',
  },
]

export default function WhatsAppDraftPage({ initialOrderCode = null, onOrderConfirmed }) {
  const { apiMode, staffToken, staffUser, activeBranch, createOrder, refreshPublicOrder, showToast } =
    useStore()

  const [simMessage, setSimMessage] = useState(SAMPLE_WHATSAPP_DRAFT.rawMessage)
  const [simPhone, setSimPhone] = useState('2348093217741')
  const [simRunning, setSimRunning] = useState(false)
  const [simResult, setSimResult] = useState(null)

  const [liveDraft, setLiveDraft] = useState(null)
  const [customerName, setCustomerName] = useState('Halima Abdullahi')
  const [customerPhone, setCustomerPhone] = useState(SAMPLE_WHATSAPP_DRAFT.customerPhone)
  const [selectedZoneId, setSelectedZoneId] = useState(activeBranch.deliveryZones[0]?.id || '')
  const [deliveryAddress, setDeliveryAddress] = useState(SAMPLE_WHATSAPP_DRAFT.suggestedAddress)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    setSelectedZoneId(activeBranch.deliveryZones[0]?.id || '')
  }, [activeBranch])

  // Load real /o/{code} draft from FastAPI when navigated via short link
  useEffect(() => {
    if (apiMode !== 'live' || !initialOrderCode) return
    fetchPublicOrder(initialOrderCode)
      .then((ord) => {
        setLiveDraft(ord)
        if (ord.customer_name) setCustomerName(ord.customer_name)
        if (ord.delivery_address) setDeliveryAddress(ord.delivery_address)
        const matchedZone = activeBranch.deliveryZones.find(
          (z) => z.name === ord.delivery_zone_name,
        )
        if (matchedZone) setSelectedZoneId(matchedZone.id)
      })
      .catch(() => {})
  }, [apiMode, initialOrderCode, activeBranch.deliveryZones])

  const canSimulateLive =
    apiMode === 'live' && staffToken && ['super_admin', 'branch_manager'].includes(staffUser?.role)

  const handleSimulateLive = async (e) => {
    e.preventDefault()
    setError('')
    if (!simMessage.trim()) return
    setSimRunning(true)
    try {
      const res = await simulateWhatsAppIntakeApi(staffToken, {
        sender_phone: simPhone.trim(),
        message: simMessage.trim(),
        message_type: 'text',
      })
      setSimResult(res)
      if (res.draft_order_code) {
        const ord = await fetchPublicOrder(res.draft_order_code)
        setLiveDraft(ord)
        setCustomerPhone(simPhone.trim())
        if (ord.delivery_address) setDeliveryAddress(ord.delivery_address)
        const matchedZone = activeBranch.deliveryZones.find(
          (z) => z.name === ord.delivery_zone_name,
        )
        if (matchedZone) setSelectedZoneId(matchedZone.id)
        showToast(`Created live DRAFT order ${res.draft_order_code} in PostgreSQL!`)
      } else {
        setLiveDraft(null)
        showToast(`Triage result: ${res.log.triage_result}`)
      }
    } catch (err) {
      setError(err.message || 'Simulation failed.')
    } finally {
      setSimRunning(false)
    }
  }

  const activeDraftCode = liveDraft?.order_code || SAMPLE_WHATSAPP_DRAFT.orderCode
  const activeItems = liveDraft
    ? liveDraft.items.map((i) => ({
        menuItemId: i.menu_item_id,
        name: i.item_name_snapshot,
        quantity: i.quantity,
        unitPrice: Number(i.unit_price),
        modifiers: (i.modifiers_json || []).map((m) => ({ name: m.name, price: Number(m.price || 0) })),
        lineTotal: Number(i.line_total),
      }))
    : SAMPLE_WHATSAPP_DRAFT.extractedItems

  const selectedZone = activeBranch.deliveryZones.find((z) => z.id === selectedZoneId)
  const subtotal = activeItems.reduce((sum, i) => sum + i.lineTotal, 0)
  const deliveryFee = Number(selectedZone?.fee || 0)
  const grandTotal = subtotal + deliveryFee

  const handleConfirmDraft = async (e) => {
    e.preventDefault()
    setError('')
    setSubmitting(true)
    try {
      if (apiMode === 'live' && liveDraft && liveDraft.status === 'draft') {
        const confirmed = await confirmDraftOrder(liveDraft.order_code, {
          customer_name: customerName.trim(),
          customer_phone: customerPhone.trim(),
          fulfillment_type: 'delivery',
          delivery_zone_id: selectedZone?.id || null,
          delivery_address: deliveryAddress.trim(),
        })
        await refreshPublicOrder(confirmed.order_code)
        showToast(`Draft ${confirmed.order_code} confirmed! Upload transfer receipt to pay.`)
        onOrderConfirmed(confirmed.order_code)
      } else {
        const order = await createOrder({
          orderCode: activeDraftCode,
          customerName: customerName.trim() || 'WhatsApp Customer',
          customerPhone: customerPhone.trim() || SAMPLE_WHATSAPP_DRAFT.customerPhone,
          fulfillmentType: 'delivery',
          deliveryZone: selectedZone,
          deliveryAddress: deliveryAddress.trim(),
          items: activeItems,
          source: 'whatsapp_ai',
        })
        onOrderConfirmed(order.orderCode)
      }
    } catch (err) {
      setError(err.message || 'Could not confirm draft order.')
    } finally {
      setSubmitting(false)
    }
  }

  const displayedConfidence = simResult?.log?.confidence_score ?? SAMPLE_WHATSAPP_DRAFT.confidenceScore
  const displayedTriage = simResult?.log?.triage_result ?? SAMPLE_WHATSAPP_DRAFT.triageResult
  const displayedReply =
    simResult?.reply_text ||
    `Wa alaikum salam! Your order draft (${activeDraftCode}) is ready:\n• 2× Classic Beef Shawarma (Extra Cheese) — ${formatNaira(8400)}\n• 1× Chilled Zobo — ${formatNaira(1000)}\nTotal: ${formatNaira(grandTotal)}\nhttps://meenah.ng/o/${activeDraftCode}`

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
              Rule-based triage blocks greetings &amp; escalates complaints before calling the LLM,
              extracts structured orders into PostgreSQL drafts, and replies with a short checkout link.
            </p>
          </div>
          <span className="badge badge-gold">
            <Sparkles size={13} /> {displayedTriage}
            {displayedConfidence !== null && displayedConfidence !== undefined
              ? ` · ${Math.round(displayedConfidence * 100)}%`
              : ''}
          </span>
        </div>

        {/* Live Backend AI Simulator Bar (when signed in on Live API) */}
        {canSimulateLive && (
          <form className="panel-card" style={{ marginBottom: 22 }} onSubmit={handleSimulateLive}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10, flexWrap: 'wrap', marginBottom: 10 }}>
              <strong>Live Phase 3 Pipeline Tester (Real Triage → Extractor → PostgreSQL Draft)</strong>
              <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                {PRESET_MESSAGES.map((preset) => (
                  <button
                    key={preset.label}
                    type="button"
                    className="btn btn-sm btn-outline"
                    style={{ padding: '5px 10px', fontSize: '0.75rem' }}
                    onClick={() => setSimMessage(preset.text)}
                  >
                    {preset.label}
                  </button>
                ))}
              </div>
            </div>
            <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
              <input
                className="input-control"
                style={{ width: 170 }}
                value={simPhone}
                onChange={(e) => setSimPhone(e.target.value)}
                placeholder="234809..."
              />
              <input
                className="input-control"
                style={{ flex: 1, minWidth: 240 }}
                value={simMessage}
                onChange={(e) => setSimMessage(e.target.value)}
                placeholder="Type any Nigerian customer WhatsApp message..."
              />
              <button type="submit" className="btn btn-primary btn-sm" disabled={simRunning}>
                <Send size={14} /> {simRunning ? 'Processing...' : 'Run Pipeline'}
              </button>
            </div>
          </form>
        )}

        <div className="two-col-grid">
          {/* Left: WhatsApp Chat Preview */}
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
                  Customer ({simResult?.log?.sender_phone || SAMPLE_WHATSAPP_DRAFT.customerPhone})
                </div>
                {simResult?.log?.raw_message || SAMPLE_WHATSAPP_DRAFT.rawMessage}
                <div style={{ fontSize: '0.68rem', color: '#777', textAlign: 'right', marginTop: 4 }}>
                  Just now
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
                <Sparkles size={12} /> {displayedTriage}
              </div>

              {displayedReply && (
                <div className="wa-bubble outgoing" style={{ whiteSpace: 'pre-line' }}>
                  {displayedReply}
                  {liveDraft && (
                    <div
                      style={{
                        marginTop: 8,
                        background: '#fff',
                        borderRadius: 10,
                        padding: '8px 10px',
                        border: '1px solid #cce3bd',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'space-between',
                        fontSize: '0.8rem',
                        fontWeight: 700,
                        color: '#075e54',
                      }}
                    >
                      <span>/o/{liveDraft.order_code}</span>
                      <ExternalLink size={14} />
                    </div>
                  )}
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
                    Just now <CheckCheck size={14} color="#34b7f1" />
                  </div>
                </div>
              )}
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
                <div className="menu-card-cat">
                  {liveDraft ? 'Live PostgreSQL Draft Link' : 'Pre-filled Checkout Link'}
                </div>
                <h3 style={{ margin: 0, fontSize: '1.2rem' }}>/o/{activeDraftCode}</h3>
              </div>
              <span className="badge badge-warning">
                <Clock size={12} /> {SAMPLE_WHATSAPP_DRAFT.expiresInText}
              </span>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: 10, marginBottom: 16 }}>
              {activeItems.map((item, idx) => (
                <div
                  key={`${item.menuItemId}-${idx}`}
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
                    {item.modifiers?.length > 0 && (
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

            {error && (
              <div style={{ color: 'var(--danger)', fontSize: '0.82rem', fontWeight: 600, marginBottom: 12 }}>
                {error}
              </div>
            )}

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

            <button type="submit" className="btn btn-primary" style={{ width: '100%' }} disabled={submitting}>
              {submitting ? 'Confirming...' : 'Confirm Order & Pay via Bank Transfer'}{' '}
              <ArrowRight size={17} />
            </button>
          </form>
        </div>
      </div>
    </section>
  )
}
