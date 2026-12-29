import { useState } from 'react'
import {
  AlertTriangle,
  ArrowDownRight,
  ArrowUpRight,
  Boxes,
  History,
  Plus,
  X,
} from 'lucide-react'
import { useStore } from '../context/StoreContext'
import { formatNaira, formatQty } from '../services/api'

const MOVEMENT_LABELS = {
  restock: { label: 'Restock', badge: 'badge-success' },
  order_deduction: { label: 'Auto Order Deduction', badge: 'badge-info' },
  usage: { label: 'Kitchen Usage', badge: 'badge-warning' },
  wastage: { label: 'Wastage', badge: 'badge-danger' },
  adjustment: { label: 'Count Adjustment', badge: 'badge-dark' },
}

export default function RawMaterialInventoryPanel() {
  const {
    activeBranch,
    apiMode,
    staffUser,
    rawMaterials,
    inventoryMovements,
    addRawMaterial,
    recordRawMaterialMovement,
  } = useStore()

  const [lowStockOnly, setLowStockOnly] = useState(false)
  const [showAddForm, setShowAddForm] = useState(false)
  const [activeMovementItem, setActiveMovementItem] = useState(null)
  const [formError, setFormError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  // Add raw material form state
  const [newItem, setNewItem] = useState({
    name: '',
    category: 'Proteins',
    unit: 'kg',
    initialQty: '',
    reorderLevel: '',
    unitCost: '',
  })

  // Record movement state
  const [movementForm, setMovementForm] = useState({
    movementType: 'restock',
    quantity: '',
    unitCost: '',
    note: '',
  })

  const canManage =
    apiMode !== 'live' || ['super_admin', 'branch_manager'].includes(staffUser?.role)
  const canLogUsage =
    canManage || (apiMode === 'live' && staffUser?.role === 'kitchen')

  const branchMaterials = rawMaterials.filter((r) => r.branchId === activeBranch.id || apiMode === 'live')
  const lowStockItems = branchMaterials.filter((r) => r.isLowStock)
  const displayed = lowStockOnly ? lowStockItems : branchMaterials

  const handleAddMaterial = async (e) => {
    e.preventDefault()
    setFormError('')
    if (!newItem.name.trim() || !newItem.unit.trim()) {
      setFormError('Material name and unit are required.')
      return
    }
    setSubmitting(true)
    try {
      await addRawMaterial(newItem)
      setNewItem({
        name: '',
        category: 'Proteins',
        unit: 'kg',
        initialQty: '',
        reorderLevel: '',
        unitCost: '',
      })
      setShowAddForm(false)
    } catch (err) {
      setFormError(err.message || 'Could not add raw material.')
    } finally {
      setSubmitting(false)
    }
  }

  const openMovementFor = (item, defaultType) => {
    setFormError('')
    setActiveMovementItem(item)
    setMovementForm({
      movementType: defaultType,
      quantity: '',
      unitCost: item.unitCost ? String(item.unitCost) : '',
      note: '',
    })
  }

  const handleSubmitMovement = async (e) => {
    e.preventDefault()
    if (!activeMovementItem) return
    setFormError('')
    if (!movementForm.quantity || Number(movementForm.quantity) === 0) {
      setFormError('Enter a non-zero quantity.')
      return
    }
    setSubmitting(true)
    try {
      await recordRawMaterialMovement(activeMovementItem.rawMaterialId, movementForm)
      setActiveMovementItem(null)
    } catch (err) {
      setFormError(err.message || 'Could not log stock movement.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
      {/* Low Stock Alert Banner */}
      {lowStockItems.length > 0 && (
        <div
          style={{
            background: 'var(--danger-soft)',
            border: '1px solid #f4b7b0',
            color: '#991f14',
            padding: '14px 16px',
            borderRadius: 14,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: 12,
            flexWrap: 'wrap',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <AlertTriangle size={20} />
            <div>
              <strong>Low Stock Alert ({lowStockItems.length}):</strong>{' '}
              {lowStockItems
                .map((i) => `${i.name} (${formatQty(i.currentQty)} ${i.unit})`)
                .join(' · ')}
            </div>
          </div>
          <button
            type="button"
            className="btn btn-sm btn-outline"
            onClick={() => setLowStockOnly((v) => !v)}
          >
            {lowStockOnly ? 'Show All' : 'Filter Low Stock'}
          </button>
        </div>
      )}

      {/* Header Controls */}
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
              <Boxes size={19} color="var(--accent)" />
              Raw Material Stock — {activeBranch.name}
            </h3>
            <p style={{ margin: 0, fontSize: '0.83rem', color: 'var(--text-muted)' }}>
              Verified orders auto-deduct linked recipe ingredients. Log daily restocks, kitchen usage,
              and wastage below.
            </p>
          </div>

          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            <button
              type="button"
              className={`btn btn-sm ${lowStockOnly ? 'btn-dark' : 'btn-outline'}`}
              onClick={() => setLowStockOnly((v) => !v)}
            >
              Low Stock Only ({lowStockItems.length})
            </button>
            {canManage && (
              <button
                type="button"
                className="btn btn-sm btn-primary"
                onClick={() => {
                  setFormError('')
                  setShowAddForm((v) => !v)
                }}
              >
                {showAddForm ? <X size={15} /> : <Plus size={15} />}
                {showAddForm ? 'Cancel' : 'Add Raw Material'}
              </button>
            )}
          </div>
        </div>

        {/* Add Raw Material Form */}
        {showAddForm && canManage && (
          <form
            onSubmit={handleAddMaterial}
            style={{
              background: 'var(--bg-cream)',
              padding: 16,
              borderRadius: 14,
              border: '1px solid var(--border)',
              marginBottom: 18,
            }}
          >
            <div style={{ fontWeight: 800, marginBottom: 12, fontSize: '0.94rem' }}>
              New Raw Material ({activeBranch.state} Branch)
            </div>
            <div
              style={{
                display: 'grid',
                gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))',
                gap: 10,
              }}
            >
              <div>
                <label className="field-label">Material Name</label>
                <input
                  className="input-control"
                  placeholder="e.g. Cooking Gas"
                  value={newItem.name}
                  onChange={(e) => setNewItem((p) => ({ ...p, name: e.target.value }))}
                />
              </div>
              <div>
                <label className="field-label">Category</label>
                <select
                  className="input-control"
                  value={newItem.category}
                  onChange={(e) => setNewItem((p) => ({ ...p, category: e.target.value }))}
                >
                  <option>Proteins</option>
                  <option>Bakery</option>
                  <option>Sauces</option>
                  <option>Dairy</option>
                  <option>Produce</option>
                  <option>Packaging</option>
                  <option>Utilities</option>
                </select>
              </div>
              <div>
                <label className="field-label">Unit</label>
                <select
                  className="input-control"
                  value={newItem.unit}
                  onChange={(e) => setNewItem((p) => ({ ...p, unit: e.target.value }))}
                >
                  <option value="kg">kg</option>
                  <option value="pcs">pcs</option>
                  <option value="litres">litres</option>
                  <option value="packs">packs</option>
                  <option value="bottles">bottles</option>
                </select>
              </div>
              <div>
                <label className="field-label">Opening Qty</label>
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  className="input-control"
                  placeholder="25"
                  value={newItem.initialQty}
                  onChange={(e) => setNewItem((p) => ({ ...p, initialQty: e.target.value }))}
                />
              </div>
              <div>
                <label className="field-label">Reorder Alert At</label>
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  className="input-control"
                  placeholder="5"
                  value={newItem.reorderLevel}
                  onChange={(e) => setNewItem((p) => ({ ...p, reorderLevel: e.target.value }))}
                />
              </div>
              <div>
                <label className="field-label">Unit Cost (₦, optional)</label>
                <input
                  type="number"
                  min="0"
                  className="input-control"
                  placeholder="1400"
                  value={newItem.unitCost}
                  onChange={(e) => setNewItem((p) => ({ ...p, unitCost: e.target.value }))}
                />
              </div>
            </div>

            {formError && (
              <div style={{ color: 'var(--danger)', fontSize: '0.82rem', fontWeight: 600, marginTop: 10 }}>
                {formError}
              </div>
            )}

            <div style={{ marginTop: 12, display: 'flex', justifyContent: 'flex-end' }}>
              <button type="submit" className="btn btn-sm btn-primary" disabled={submitting}>
                {submitting ? 'Saving...' : 'Save Material'}
              </button>
            </div>
          </form>
        )}

        {/* Inventory Table */}
        <div style={{ overflowX: 'auto' }}>
          <table className="invoice-table" style={{ margin: 0 }}>
            <thead>
              <tr>
                <th>Raw Material</th>
                <th>Current Stock</th>
                <th>Reorder Level</th>
                <th>Unit Cost</th>
                <th>Status</th>
                <th style={{ textAlign: 'right' }}>Actions</th>
              </tr>
            </thead>
            <tbody>
              {displayed.length === 0 ? (
                <tr>
                  <td colSpan={6} style={{ textAlign: 'center', color: 'var(--text-muted)', padding: 24 }}>
                    No raw materials recorded yet for this branch.
                  </td>
                </tr>
              ) : (
                displayed.map((item) => (
                  <tr key={item.rawMaterialId}>
                    <td>
                      <div style={{ fontWeight: 700 }}>{item.name}</div>
                      <div style={{ fontSize: '0.74rem', color: 'var(--text-muted)' }}>
                        {item.category} · Updated {item.updatedAt}
                      </div>
                    </td>
                    <td>
                      <strong
                        style={{
                          fontSize: '0.98rem',
                          color: item.isLowStock ? 'var(--danger)' : 'var(--text-dark)',
                        }}
                      >
                        {formatQty(item.currentQty)} {item.unit}
                      </strong>
                    </td>
                    <td style={{ color: 'var(--text-muted)' }}>
                      {formatQty(item.reorderLevel)} {item.unit}
                    </td>
                    <td>{item.unitCost ? formatNaira(item.unitCost) : '—'}</td>
                    <td>
                      {item.isLowStock ? (
                        <span className="badge badge-danger">Low Stock</span>
                      ) : (
                        <span className="badge badge-success">Healthy</span>
                      )}
                    </td>
                    <td style={{ textAlign: 'right', whiteSpace: 'nowrap' }}>
                      <div style={{ display: 'inline-flex', gap: 6 }}>
                        {canManage && (
                          <button
                            type="button"
                            className="btn btn-sm btn-success"
                            style={{ padding: '6px 10px', fontSize: '0.76rem' }}
                            onClick={() => openMovementFor(item, 'restock')}
                          >
                            + Restock
                          </button>
                        )}
                        {canLogUsage && (
                          <button
                            type="button"
                            className="btn btn-sm btn-outline"
                            style={{ padding: '6px 10px', fontSize: '0.76rem' }}
                            onClick={() => openMovementFor(item, 'usage')}
                          >
                            - Usage / Waste
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Stock Movement Modal */}
      {activeMovementItem && (
        <div className="overlay" onClick={() => setActiveMovementItem(null)}>
          <div className="modal-card" style={{ maxWidth: 460 }} onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <div>
                <div className="menu-card-cat">Log Inventory Movement</div>
                <h3 style={{ margin: 0 }}>{activeMovementItem.name}</h3>
              </div>
              <button
                type="button"
                className="icon-btn"
                onClick={() => setActiveMovementItem(null)}
              >
                <X size={18} />
              </button>
            </div>

            <form className="modal-body" onSubmit={handleSubmitMovement}>
              <div
                style={{
                  background: 'var(--bg-cream)',
                  padding: '10px 12px',
                  borderRadius: 10,
                  fontSize: '0.84rem',
                  marginBottom: 14,
                }}
              >
                Current Balance:{' '}
                <strong>
                  {formatQty(activeMovementItem.currentQty)} {activeMovementItem.unit}
                </strong>
              </div>

              <div className="field-group">
                <label className="field-label">Movement Type</label>
                <select
                  className="input-control"
                  value={movementForm.movementType}
                  onChange={(e) =>
                    setMovementForm((p) => ({ ...p, movementType: e.target.value }))
                  }
                >
                  {canManage && <option value="restock">Restock (+ Add Stock)</option>}
                  <option value="usage">Daily Kitchen Usage (- Deduct)</option>
                  <option value="wastage">Spoilage / Wastage (- Deduct)</option>
                  {canManage && (
                    <option value="adjustment">Audit Count Adjustment (+/- Signed Delta)</option>
                  )}
                </select>
              </div>

              <div className="field-group">
                <label className="field-label">
                  Quantity ({activeMovementItem.unit})
                </label>
                <input
                  type="number"
                  step="0.01"
                  className="input-control"
                  placeholder={movementForm.movementType === 'adjustment' ? '-2 or +5' : '10'}
                  value={movementForm.quantity}
                  onChange={(e) => setMovementForm((p) => ({ ...p, quantity: e.target.value }))}
                />
              </div>

              {movementForm.movementType === 'restock' && (
                <div className="field-group">
                  <label className="field-label">Latest Purchase Unit Cost (₦, optional)</label>
                  <input
                    type="number"
                    min="0"
                    className="input-control"
                    value={movementForm.unitCost}
                    onChange={(e) => setMovementForm((p) => ({ ...p, unitCost: e.target.value }))}
                  />
                </div>
              )}

              <div className="field-group">
                <label className="field-label">Note / Supplier / Reason</label>
                <input
                  className="input-control"
                  placeholder="e.g. Morning supplier delivery, evening shift prep..."
                  value={movementForm.note}
                  onChange={(e) => setMovementForm((p) => ({ ...p, note: e.target.value }))}
                />
              </div>

              {formError && (
                <div style={{ color: 'var(--danger)', fontSize: '0.82rem', fontWeight: 600, marginBottom: 12 }}>
                  {formError}
                </div>
              )}

              <button
                type="submit"
                className="btn btn-primary"
                style={{ width: '100%' }}
                disabled={submitting}
              >
                {submitting ? 'Recording...' : 'Record Movement'}
              </button>
            </form>
          </div>
        </div>
      )}

      {/* Immutable Movement Audit Ledger */}
      {canManage && (
        <div className="panel-card">
          <h3 style={{ margin: '0 0 12px', display: 'flex', alignItems: 'center', gap: 8 }}>
            <History size={18} color="var(--accent)" />
            Recent Raw Material Movements (Audit Ledger)
          </h3>

          {inventoryMovements.length === 0 ? (
            <p style={{ margin: 0, color: 'var(--text-muted)', fontSize: '0.85rem' }}>
              No stock movements logged yet. Approving orders or recording restocks will appear here.
            </p>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              {inventoryMovements.slice(0, 12).map((mov) => {
                const meta = MOVEMENT_LABELS[mov.movementType] || {
                  label: mov.movementType,
                  badge: 'badge-dark',
                }
                const positive = mov.quantityDelta > 0
                return (
                  <div
                    key={mov.id}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      gap: 12,
                      padding: '10px 12px',
                      borderRadius: 10,
                      background: 'var(--bg-cream)',
                      flexWrap: 'wrap',
                    }}
                  >
                    <div>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                        <strong>{mov.rawMaterialName}</strong>
                        <span className={`badge ${meta.badge}`}>{meta.label}</span>
                      </div>
                      <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginTop: 2 }}>
                        {mov.note || 'Logged movement'} · {mov.createdAt}
                      </div>
                    </div>

                    <div style={{ textAlign: 'right' }}>
                      <div
                        style={{
                          fontWeight: 800,
                          color: positive ? 'var(--success)' : 'var(--danger)',
                          display: 'inline-flex',
                          alignItems: 'center',
                          gap: 3,
                        }}
                      >
                        {positive ? <ArrowUpRight size={15} /> : <ArrowDownRight size={15} />}
                        {positive ? '+' : ''}
                        {formatQty(mov.quantityDelta)} {mov.unit}
                      </div>
                      <div style={{ fontSize: '0.74rem', color: 'var(--text-muted)' }}>
                        Bal: {formatQty(mov.balanceAfter)} {mov.unit}
                      </div>
                    </div>
                  </div>
                )
              })}
            </div>
          )}
        </div>
      )}
    </div>
  )
}
