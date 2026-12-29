import { useEffect, useState } from 'react'
import { Bike, Minus, Plus, ShoppingBag, Store, Trash2, X } from 'lucide-react'
import { useStore } from '../context/StoreContext'
import { formatNaira } from '../services/api'

export default function CartDrawer({ onClose, onOrderCreated }) {
  const { activeBranch, cart, updateCartQuantity, removeFromCart, createOrder } = useStore()
  const [fulfillmentType, setFulfillmentType] = useState('delivery')
  const [selectedZoneId, setSelectedZoneId] = useState(activeBranch.deliveryZones[0]?.id || '')
  const [customerName, setCustomerName] = useState('')
  const [customerPhone, setCustomerPhone] = useState('')
  const [deliveryAddress, setDeliveryAddress] = useState('')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    setSelectedZoneId(activeBranch.deliveryZones[0]?.id || '')
  }, [activeBranch])

  const selectedZone = activeBranch.deliveryZones.find((z) => z.id === selectedZoneId)
  const subtotal = cart.reduce((sum, item) => sum + item.lineTotal, 0)
  const deliveryFee = fulfillmentType === 'delivery' ? Number(selectedZone?.fee || 0) : 0
  const grandTotal = subtotal + deliveryFee

  const handleCheckout = async (e) => {
    e.preventDefault()
    setError('')
    if (cart.length === 0) return
    if (!customerName.trim() || !customerPhone.trim()) {
      setError('Please enter your name and phone number.')
      return
    }
    if (fulfillmentType === 'delivery' && (!selectedZone || !deliveryAddress.trim())) {
      setError('Please pick your delivery zone and enter a street address / landmark.')
      return
    }

    setSubmitting(true)
    try {
      const order = await createOrder({
        customerName: customerName.trim(),
        customerPhone: customerPhone.trim(),
        fulfillmentType,
        deliveryZone: selectedZone,
        deliveryAddress: deliveryAddress.trim(),
        items: cart,
        source: 'web',
      })
      onOrderCreated(order.orderCode)
      onClose()
    } catch (err) {
      setError(err.message || 'Failed to place order. Please check your details.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="overlay drawer-align" onClick={onClose}>
      <div className="drawer-panel" onClick={(e) => e.stopPropagation()}>
        <div className="drawer-header">
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <ShoppingBag size={20} color="var(--accent)" />
            <div>
              <h3 style={{ margin: 0, fontSize: '1.08rem' }}>Your Order Bag</h3>
              <div style={{ fontSize: '0.76rem', color: 'var(--text-muted)' }}>
                {activeBranch.name}
              </div>
            </div>
          </div>
          <button type="button" className="icon-btn" onClick={onClose} aria-label="Close bag">
            <X size={18} />
          </button>
        </div>

        <form className="drawer-body" onSubmit={handleCheckout} id="checkout-form">
          {cart.length === 0 ? (
            <div style={{ textAlign: 'center', padding: '48px 16px', color: 'var(--text-muted)' }}>
              <ShoppingBag size={40} style={{ opacity: 0.35, margin: '0 auto 12px' }} />
              <div style={{ fontWeight: 700, color: 'var(--text-dark)', marginBottom: 6 }}>
                Your bag is empty
              </div>
              <p style={{ margin: 0, fontSize: '0.86rem' }}>
                Add a flame-grilled shawarma or platter from the menu to start your order.
              </p>
            </div>
          ) : (
            <>
              {/* Items */}
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10, marginBottom: 20 }}>
                {cart.map((item) => (
                  <div
                    key={item.cartItemId}
                    className="panel-card"
                    style={{ padding: 14, display: 'flex', flexDirection: 'column', gap: 8 }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', gap: 10 }}>
                      <div>
                        <div style={{ fontWeight: 700, fontSize: '0.92rem' }}>{item.name}</div>
                        {item.modifiers.length > 0 && (
                          <div style={{ fontSize: '0.77rem', color: 'var(--text-muted)', marginTop: 2 }}>
                            {item.modifiers.map((m) => m.name).join(' · ')}
                          </div>
                        )}
                        {item.specialInstructions && (
                          <div style={{ fontSize: '0.75rem', color: 'var(--accent)', marginTop: 2 }}>
                            Note: {item.specialInstructions}
                          </div>
                        )}
                      </div>
                      <strong style={{ fontSize: '0.92rem', whiteSpace: 'nowrap' }}>
                        {formatNaira(item.lineTotal)}
                      </strong>
                    </div>

                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                        <button
                          type="button"
                          className="icon-btn"
                          style={{ width: 28, height: 28 }}
                          onClick={() => updateCartQuantity(item.cartItemId, -1)}
                        >
                          <Minus size={13} />
                        </button>
                        <strong style={{ fontSize: '0.88rem' }}>{item.quantity}</strong>
                        <button
                          type="button"
                          className="icon-btn"
                          style={{ width: 28, height: 28 }}
                          onClick={() => updateCartQuantity(item.cartItemId, 1)}
                        >
                          <Plus size={13} />
                        </button>
                      </div>
                      <button
                        type="button"
                        onClick={() => removeFromCart(item.cartItemId)}
                        style={{
                          border: 'none',
                          background: 'transparent',
                          color: 'var(--text-muted)',
                          cursor: 'pointer',
                          display: 'inline-flex',
                          alignItems: 'center',
                          gap: 4,
                          fontSize: '0.76rem',
                        }}
                      >
                        <Trash2 size={14} /> Remove
                      </button>
                    </div>
                  </div>
                ))}
              </div>

              {/* Delivery / Pickup Toggle */}
              <div
                style={{
                  display: 'grid',
                  gridTemplateColumns: '1fr 1fr',
                  gap: 8,
                  marginBottom: 16,
                }}
              >
                <button
                  type="button"
                  className={`btn btn-sm ${fulfillmentType === 'delivery' ? 'btn-dark' : 'btn-outline'}`}
                  onClick={() => setFulfillmentType('delivery')}
                >
                  <Bike size={15} /> Delivery
                </button>
                <button
                  type="button"
                  className={`btn btn-sm ${fulfillmentType === 'pickup' ? 'btn-dark' : 'btn-outline'}`}
                  onClick={() => setFulfillmentType('pickup')}
                >
                  <Store size={15} /> Kitchen Pickup
                </button>
              </div>

              {/* Location Zone Picker */}
              {fulfillmentType === 'delivery' && (
                <div className="field-group">
                  <label className="field-label" htmlFor="zone-select">
                    Delivery Location Zone ({activeBranch.state})
                  </label>
                  <select
                    id="zone-select"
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
              )}

              <div className="field-group">
                <label className="field-label" htmlFor="cust-name">
                  Full Name
                </label>
                <input
                  id="cust-name"
                  className="input-control"
                  placeholder="e.g. Sadiq Abdullahi"
                  value={customerName}
                  onChange={(e) => setCustomerName(e.target.value)}
                />
              </div>

              <div className="field-group">
                <label className="field-label" htmlFor="cust-phone">
                  Phone / WhatsApp Number
                </label>
                <input
                  id="cust-phone"
                  className="input-control"
                  placeholder="e.g. 0803 123 4567"
                  value={customerPhone}
                  onChange={(e) => setCustomerPhone(e.target.value)}
                />
              </div>

              {fulfillmentType === 'delivery' && (
                <div className="field-group">
                  <label className="field-label" htmlFor="cust-address">
                    Delivery Address &amp; Nearest Landmark
                  </label>
                  <textarea
                    id="cust-address"
                    rows={2}
                    className="input-control"
                    placeholder="House number, street, and landmark for rider..."
                    value={deliveryAddress}
                    onChange={(e) => setDeliveryAddress(e.target.value)}
                  />
                </div>
              )}

              {error && (
                <div
                  style={{
                    background: 'var(--danger-soft)',
                    color: 'var(--danger)',
                    padding: '10px 12px',
                    borderRadius: 10,
                    fontSize: '0.82rem',
                    fontWeight: 600,
                    marginBottom: 12,
                  }}
                >
                  {error}
                </div>
              )}
            </>
          )}
        </form>

        {cart.length > 0 && (
          <div className="drawer-footer">
            <div style={{ display: 'flex', flexDirection: 'column', gap: 6, marginBottom: 14, fontSize: '0.88rem' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--text-muted)' }}>
                <span>Subtotal</span>
                <span>{formatNaira(subtotal)}</span>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--text-muted)' }}>
                <span>
                  Delivery {fulfillmentType === 'delivery' && selectedZone ? `(${selectedZone.name})` : '(Pickup)'}
                </span>
                <span>{deliveryFee > 0 ? formatNaira(deliveryFee) : 'Free'}</span>
              </div>
              <div
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  fontWeight: 800,
                  fontSize: '1.08rem',
                  paddingTop: 8,
                  borderTop: '1px solid var(--border)',
                }}
              >
                <span>Total to Transfer</span>
                <span style={{ color: 'var(--accent)' }}>{formatNaira(grandTotal)}</span>
              </div>
            </div>

            <button
              type="submit"
              form="checkout-form"
              className="btn btn-primary"
              style={{ width: '100%' }}
              disabled={submitting}
            >
              {submitting ? 'Creating Order...' : `Proceed to Bank Transfer · ${formatNaira(grandTotal)}`}
            </button>
          </div>
        )}
      </div>
    </div>
  )
}
