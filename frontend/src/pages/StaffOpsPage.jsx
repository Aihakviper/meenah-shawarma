import { useState } from 'react'
import {
  ArrowRight,
  Boxes,
  CheckCircle2,
  ChefHat,
  Clock,
  CreditCard,
  LogOut,
  MessageSquareWarning,
  PackageCheck,
  Receipt,
  RefreshCw,
  Settings,
  ToggleLeft,
  ToggleRight,
  Wifi,
  WifiOff,
  XCircle,
} from 'lucide-react'
import AdminManagementPanel from '../components/AdminManagementPanel'
import RawMaterialInventoryPanel from '../components/RawMaterialInventoryPanel'
import StaffLoginCard from '../components/StaffLoginCard'
import WhatsAppReviewPanel from '../components/WhatsAppReviewPanel'
import { useStore } from '../context/StoreContext'
import { formatNaira } from '../services/api'

const KITCHEN_STATUS_META = {
  preparing: { label: 'Grilling / Preparing', nextLabel: 'Mark Ready for Rider', badge: 'badge-warning' },
  ready: { label: 'Ready for Pickup/Dispatch', nextLabel: 'Send Out for Delivery', badge: 'badge-info' },
  out_for_delivery: { label: 'Out for Delivery', nextLabel: 'Mark Delivered', badge: 'badge-gold' },
  delivered: { label: 'Delivered', nextLabel: null, badge: 'badge-success' },
}

export default function StaffOpsPage() {
  const {
    apiMode,
    loadLiveBranches,
    staffUser,
    logoutStaff,
    refreshStaffData,
    activeBranch,
    orders,
    menu,
    rawMaterials,
    isItemAvailable,
    toggleItemStock,
    verifyOrderTransfer,
    advanceKitchenStatus,
  } = useStore()
  const [subTab, setSubTab] = useState('cashier')

  // Require real JWT sign-in when connected to live FastAPI backend
  if (apiMode === 'live' && !staffUser) {
    return (
      <section className="page-section">
        <div className="container">
          <StaffLoginCard />
        </div>
      </section>
    )
  }

  const branchOrders = orders.filter((o) => o.branchId === activeBranch.id)
  const cashierQueue = branchOrders.filter((o) => o.status === 'awaiting_verification')
  const kitchenQueue = branchOrders.filter((o) =>
    ['preparing', 'ready', 'out_for_delivery', 'delivered'].includes(o.status),
  )
  const verifiedRevenue = branchOrders
    .filter((o) => o.paymentStatus === 'paid')
    .reduce((sum, o) => sum + o.totalAmount, 0)
  const lowStockCount = rawMaterials.filter(
    (r) => (r.branchId === activeBranch.id || apiMode === 'live') && r.isLowStock,
  ).length

  return (
    <section className="page-section">
      <div className="container">
        <div className="page-header">
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap', marginBottom: 8 }}>
              <span className="badge badge-dark">
                Branch-Isolated Operations · {activeBranch.name}
              </span>
              {apiMode === 'live' ? (
                <span className="badge badge-success">
                  <Wifi size={12} /> Live FastAPI Connected
                </span>
              ) : (
                <span className="badge badge-warning">
                  <WifiOff size={12} /> Offline Demo Mode
                </span>
              )}
              {staffUser && (
                <span className="badge badge-info" style={{ textTransform: 'capitalize' }}>
                  {staffUser.name} ({staffUser.role.replaceAll('_', ' ')})
                </span>
              )}
            </div>
            <h1 className="page-title">Cashier, Kitchen, Stock &amp; Raw Materials</h1>
            <p className="page-subtitle">
              Kitchen sees verified paid orders only. Approving transfers auto-deducts recipe raw materials.
            </p>
          </div>

          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            {apiMode === 'live' ? (
              <>
                <button type="button" className="btn btn-sm btn-outline" onClick={refreshStaffData}>
                  <RefreshCw size={14} /> Refresh
                </button>
                <button type="button" className="btn btn-sm btn-danger-soft" onClick={logoutStaff}>
                  <LogOut size={14} /> Sign Out
                </button>
              </>
            ) : (
              <button type="button" className="btn btn-sm btn-outline" onClick={loadLiveBranches}>
                <RefreshCw size={14} /> Connect Live API
              </button>
            )}
          </div>
        </div>

        {/* KPI Cards */}
        <div className="kpi-grid">
          <div className="kpi-card">
            <div className="kpi-label">Pending Receipts</div>
            <div
              className="kpi-value"
              style={{ color: cashierQueue.length > 0 ? 'var(--accent)' : 'var(--success)' }}
            >
              {cashierQueue.length}
            </div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">Active Kitchen Orders</div>
            <div className="kpi-value">
              {kitchenQueue.filter((o) => o.status !== 'delivered').length}
            </div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">Verified Revenue</div>
            <div className="kpi-value" style={{ color: 'var(--success)' }}>
              {formatNaira(verifiedRevenue)}
            </div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">Low Raw Materials</div>
            <div
              className="kpi-value"
              style={{ color: lowStockCount > 0 ? 'var(--danger)' : 'var(--success)' }}
            >
              {lowStockCount}
            </div>
          </div>
        </div>

        {/* Staff Role Tabs */}
        <div className="category-tabs" style={{ marginBottom: 22 }}>
          <button
            type="button"
            className={`cat-tab ${subTab === 'cashier' ? 'active' : ''}`}
            onClick={() => setSubTab('cashier')}
          >
            <CreditCard size={14} style={{ verticalAlign: '-2px', marginRight: 6 }} />
            Cashier Verification ({cashierQueue.length})
          </button>
          <button
            type="button"
            className={`cat-tab ${subTab === 'kitchen' ? 'active' : ''}`}
            onClick={() => setSubTab('kitchen')}
          >
            <ChefHat size={14} style={{ verticalAlign: '-2px', marginRight: 6 }} />
            Kitchen Board ({kitchenQueue.length})
          </button>
          <button
            type="button"
            className={`cat-tab ${subTab === 'stock' ? 'active' : ''}`}
            onClick={() => setSubTab('stock')}
          >
            <PackageCheck size={14} style={{ verticalAlign: '-2px', marginRight: 6 }} />
            Menu In Stock / Sold Out
          </button>
          <button
            type="button"
            className={`cat-tab ${subTab === 'inventory' ? 'active' : ''}`}
            onClick={() => setSubTab('inventory')}
          >
            <Boxes size={14} style={{ verticalAlign: '-2px', marginRight: 6 }} />
            Raw Materials {lowStockCount > 0 ? `(${lowStockCount} Low)` : ''}
          </button>
          <button
            type="button"
            className={`cat-tab ${subTab === 'whatsapp_review' ? 'active' : ''}`}
            onClick={() => setSubTab('whatsapp_review')}
          >
            <MessageSquareWarning size={14} style={{ verticalAlign: '-2px', marginRight: 6 }} />
            WhatsApp Review
          </button>
          <button
            type="button"
            className={`cat-tab ${subTab === 'admin_setup' ? 'active' : ''}`}
            onClick={() => setSubTab('admin_setup')}
          >
            <Settings size={14} style={{ verticalAlign: '-2px', marginRight: 6 }} />
            Admin Setup
          </button>
        </div>

        {/* 1. Cashier Queue */}
        {subTab === 'cashier' && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            {cashierQueue.length === 0 ? (
              <div className="panel-card" style={{ textAlign: 'center', padding: 40 }}>
                <CheckCircle2 size={36} color="var(--success)" style={{ margin: '0 auto 10px' }} />
                <h3 style={{ margin: '0 0 6px' }}>All transfers verified!</h3>
                <p style={{ margin: 0, color: 'var(--text-muted)', fontSize: '0.88rem' }}>
                  Place an order on the Storefront and upload a receipt to watch it land here live.
                </p>
              </div>
            ) : (
              cashierQueue.map((order) => (
                <div key={order.id} className="panel-card">
                  <div className="two-col-grid" style={{ gap: 20 }}>
                    <div>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 10 }}>
                        <strong style={{ fontSize: '1.15rem', fontFamily: 'var(--font-display)' }}>
                          {order.orderCode}
                        </strong>
                        <span className="badge badge-warning">Awaiting Verification</span>
                        <span className="badge badge-info" style={{ textTransform: 'uppercase' }}>
                          {order.source === 'whatsapp_ai' ? 'WhatsApp AI' : 'Web Order'}
                        </span>
                      </div>

                      <div style={{ fontSize: '0.88rem', marginBottom: 12 }}>
                        <strong>{order.customerName}</strong> · {order.customerPhone}
                        <div style={{ color: 'var(--text-muted)', fontSize: '0.82rem', marginTop: 2 }}>
                          {order.deliveryZoneName ? `${order.deliveryZoneName} · ` : ''}
                          {order.deliveryAddress}
                        </div>
                      </div>

                      <div
                        style={{
                          background: 'var(--bg-cream)',
                          borderRadius: 12,
                          padding: 12,
                          fontSize: '0.84rem',
                        }}
                      >
                        {order.items.map((item, idx) => (
                          <div
                            key={`${item.name}-${idx}`}
                            style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 6 }}
                          >
                            <span>
                              <strong>{item.quantity}×</strong> {item.name}
                            </span>
                            <span>{formatNaira(item.lineTotal)}</span>
                          </div>
                        ))}
                        <div
                          style={{
                            borderTop: '1px solid var(--border)',
                            paddingTop: 8,
                            marginTop: 6,
                            display: 'flex',
                            justifyContent: 'space-between',
                            fontWeight: 800,
                            fontSize: '1rem',
                          }}
                        >
                          <span>Expected Transfer</span>
                          <span style={{ color: 'var(--accent)' }}>{formatNaira(order.totalAmount)}</span>
                        </div>
                      </div>
                    </div>

                    <div
                      style={{
                        background: '#1a1411',
                        color: '#fff',
                        borderRadius: 14,
                        padding: 16,
                        display: 'flex',
                        flexDirection: 'column',
                        justifyContent: 'space-between',
                        gap: 14,
                      }}
                    >
                      <div>
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                          <span style={{ fontSize: '0.74rem', color: '#f8c668', fontWeight: 700, textTransform: 'uppercase' }}>
                            <Receipt size={13} style={{ verticalAlign: '-2px', marginRight: 5 }} />
                            Uploaded Receipt Proof
                          </span>
                          <span style={{ fontSize: '0.74rem', color: '#bfb2a8' }}>
                            {order.receiptMock?.time || order.createdAt}
                          </span>
                        </div>

                        {order.receiptMock?.previewUrl ? (
                          <img
                            src={order.receiptMock.previewUrl}
                            alt="Uploaded transfer receipt"
                            style={{
                              width: '100%',
                              maxHeight: 170,
                              objectFit: 'contain',
                              borderRadius: 10,
                              marginTop: 10,
                              background: '#0e0b0a',
                            }}
                          />
                        ) : (
                          <div
                            style={{
                              marginTop: 10,
                              padding: 14,
                              borderRadius: 10,
                              background: 'rgba(255,255,255,0.07)',
                              border: '1px solid rgba(255,255,255,0.12)',
                              fontSize: '0.84rem',
                            }}
                          >
                            <div style={{ color: '#bfb2a8', fontSize: '0.74rem' }}>Sender / File</div>
                            <div style={{ fontWeight: 700, marginBottom: 8 }}>
                              {order.receiptMock?.bankSender || 'Uploaded Receipt'}
                            </div>
                            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                              <span style={{ color: '#bfb2a8' }}>
                                Ref: {order.receiptMock?.reference || order.orderCode}
                              </span>
                              <strong style={{ color: '#30d17b' }}>
                                {formatNaira(order.receiptMock?.amountShown || order.totalAmount)}
                              </strong>
                            </div>
                          </div>
                        )}
                      </div>

                      <div style={{ display: 'flex', gap: 10 }}>
                        <button
                          type="button"
                          className="btn btn-success"
                          style={{ flex: 1 }}
                          onClick={() => verifyOrderTransfer(order.id, 'approve')}
                        >
                          <CheckCircle2 size={16} /> Approve → Kitchen
                        </button>
                        <button
                          type="button"
                          className="btn btn-danger-soft"
                          onClick={() =>
                            verifyOrderTransfer(
                              order.id,
                              'reject',
                              'Transfer not yet reflected on bank statement. Please re-upload.',
                            )
                          }
                        >
                          <XCircle size={16} /> Reject
                        </button>
                      </div>
                    </div>
                  </div>
                </div>
              ))
            )}
          </div>
        )}

        {/* 2. Kitchen Board */}
        {subTab === 'kitchen' && (
          <div className="menu-grid">
            {kitchenQueue.length === 0 ? (
              <div className="panel-card" style={{ gridColumn: '1 / -1', textAlign: 'center', padding: 36 }}>
                <p style={{ margin: 0, color: 'var(--text-muted)' }}>
                  No verified orders on the kitchen screen yet.
                </p>
              </div>
            ) : (
              kitchenQueue.map((order) => {
                const meta = KITCHEN_STATUS_META[order.status] || KITCHEN_STATUS_META.preparing
                const nextBtnLabel =
                  order.status === 'ready' && order.fulfillmentType === 'pickup'
                    ? 'Mark Picked Up / Delivered'
                    : meta.nextLabel
                return (
                  <div key={order.id} className="panel-card" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                      <strong style={{ fontFamily: 'var(--font-display)', fontSize: '1.15rem' }}>
                        {order.orderCode}
                      </strong>
                      <span className={`badge ${meta.badge}`}>{meta.label}</span>
                    </div>

                    <div style={{ fontSize: '0.82rem', color: 'var(--text-muted)', display: 'flex', gap: 8, alignItems: 'center' }}>
                      <Clock size={14} /> {order.createdAt} ·{' '}
                      <strong style={{ color: 'var(--text-dark)' }}>
                        {order.fulfillmentType === 'delivery' ? order.deliveryZoneName : 'Pickup'}
                      </strong>
                    </div>

                    <div style={{ display: 'flex', flexDirection: 'column', gap: 8, flex: 1 }}>
                      {order.items.map((item, idx) => (
                        <div
                          key={`${item.name}-${idx}`}
                          style={{ background: 'var(--bg-cream)', padding: '10px 12px', borderRadius: 10 }}
                        >
                          <div style={{ fontWeight: 700, fontSize: '0.9rem' }}>
                            {item.quantity}× {item.name}
                          </div>
                          {item.modifiers?.length > 0 && (
                            <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginTop: 2 }}>
                              {item.modifiers.map((m) => m.name).join(' · ')}
                            </div>
                          )}
                          {item.specialInstructions && (
                            <div
                              style={{
                                fontSize: '0.76rem',
                                fontWeight: 700,
                                color: '#9e6508',
                                background: 'var(--gold-soft)',
                                padding: '4px 8px',
                                borderRadius: 6,
                                marginTop: 6,
                              }}
                            >
                              Note: {item.specialInstructions}
                            </div>
                          )}
                        </div>
                      ))}
                    </div>

                    {nextBtnLabel ? (
                      <button
                        type="button"
                        className="btn btn-dark"
                        style={{ width: '100%' }}
                        onClick={() => advanceKitchenStatus(order.id)}
                      >
                        {nextBtnLabel} <ArrowRight size={16} />
                      </button>
                    ) : (
                      <div style={{ textAlign: 'center', fontSize: '0.82rem', fontWeight: 700, color: 'var(--success)' }}>
                        Completed &amp; Logged
                      </div>
                    )}
                  </div>
                )
              })
            )}
          </div>
        )}

        {/* 3. Live Menu Stock Toggles */}
        {subTab === 'stock' && (
          <div className="panel-card">
            <div style={{ marginBottom: 14 }}>
              <h3 style={{ margin: '0 0 4px' }}>Branch Stock Toggles ({activeBranch.name})</h3>
              <p style={{ margin: 0, fontSize: '0.84rem', color: 'var(--text-muted)' }}>
                Flip any item to <strong>Sold Out</strong> to immediately disable it on the Storefront.
              </p>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              {menu.map((item) => {
                const available = isItemAvailable(item.id)
                return (
                  <div
                    key={item.id}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      gap: 12,
                      padding: '12px 14px',
                      borderRadius: 12,
                      border: '1px solid var(--border)',
                    }}
                  >
                    <div>
                      <div style={{ fontWeight: 700, fontSize: '0.94rem' }}>{item.name}</div>
                      <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                        {item.category} · {formatNaira(item.basePrice)}
                      </div>
                    </div>

                    <button
                      type="button"
                      className={`switch-btn ${available ? 'in-stock' : 'sold-out'}`}
                      onClick={() => toggleItemStock(item.id)}
                    >
                      {available ? <ToggleRight size={20} /> : <ToggleLeft size={20} />}
                      {available ? 'In Stock' : 'Sold Out'}
                    </button>
                  </div>
                )
              })}
            </div>
          </div>
        )}

        {/* 4. Raw Material Inventory & Ledger */}
        {subTab === 'inventory' && <RawMaterialInventoryPanel />}

        {/* 5. WhatsApp AI Human Review Inbox */}
        {subTab === 'whatsapp_review' && <WhatsAppReviewPanel />}

        {/* 6. Admin Setup (Branches, Zones, Menu, Recipes, Staff) */}
        {subTab === 'admin_setup' && <AdminManagementPanel />}
      </div>
    </section>
  )
}
