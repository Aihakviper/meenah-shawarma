import { useCallback, useEffect, useState } from 'react'
import {
  Building2,
  Link2,
  MapPin,
  Plus,
  Save,
  Settings,
  Trash2,
  Users,
  UtensilsCrossed,
  X,
} from 'lucide-react'
import { useStore } from '../context/StoreContext'
import {
  createAdminBranch,
  createAdminMenuItem,
  createAdminStaffUser,
  createDeliveryZoneApi,
  fetchAdminBranches,
  fetchAdminMenuItems,
  fetchAdminStaffUsers,
  fetchMenuItemRecipe,
  replaceMenuItemRecipe,
  updateAdminBranch,
  updateAdminMenuItem,
  updateAdminStaffUser,
  updateDeliveryZoneApi,
} from '../services/api'

export default function AdminManagementPanel() {
  const {
    apiMode,
    staffToken,
    staffUser,
    activeBranch,
    rawMaterials,
    loadLiveBranches,
    showToast,
  } = useStore()

  const [section, setSection] = useState('zones')
  const [adminBranches, setAdminBranches] = useState([])
  const [menuItems, setMenuItems] = useState([])
  const [staffUsers, setStaffUsers] = useState([])
  const [error, setError] = useState('')

  // Forms
  const [zoneForm, setZoneForm] = useState({ name: '', fee: '' })
  const [zoneFeeEdits, setZoneFeeEdits] = useState({})
  const [menuForm, setMenuForm] = useState({
    category: 'Shawarma',
    name: '',
    description: '',
    base_price: '',
    image_url: '/images/classic-shawarma.jpg',
  })
  const [priceEdits, setPriceEdits] = useState({})
  const [recipeModalItem, setRecipeModalItem] = useState(null)
  const [recipeRows, setRecipeRows] = useState([])
  const [branchEdit, setBranchEdit] = useState(null)
  const [newBranchForm, setNewBranchForm] = useState({
    name: '',
    state: '',
    slug: '',
    address: '',
    phone: '',
    bank_name: '',
    account_number: '',
    account_name: '',
  })
  const [staffForm, setStaffForm] = useState({
    name: '',
    email: '',
    phone: '',
    password: '',
    role: 'cashier',
  })

  const canAdmin =
    apiMode === 'live' && ['super_admin', 'branch_manager'].includes(staffUser?.role)
  const isSuperAdmin = staffUser?.role === 'super_admin'

  const loadAll = useCallback(async () => {
    if (!canAdmin || !staffToken) return
    try {
      const [brList, itemList, userList] = await Promise.all([
        fetchAdminBranches(staffToken),
        fetchAdminMenuItems(staffToken),
        fetchAdminStaffUsers(staffToken),
      ])
      setAdminBranches(brList)
      setMenuItems(itemList)
      setStaffUsers(userList)
      const current = brList.find((b) => b.id === activeBranch.id) || brList[0]
      if (current) {
        setBranchEdit({
          id: current.id,
          name: current.name,
          address: current.address,
          phone: current.phone,
          bank_name: current.bank_name,
          account_number: current.account_number,
          account_name: current.account_name,
        })
      }
    } catch (err) {
      setError(err.message || 'Failed to load admin management data.')
    }
  }, [canAdmin, staffToken, activeBranch.id])

  useEffect(() => {
    loadAll()
  }, [loadAll])

  if (apiMode !== 'live') {
    return (
      <div className="panel-card" style={{ textAlign: 'center', padding: 36 }}>
        <Settings size={32} color="var(--accent)" style={{ margin: '0 auto 10px' }} />
        <h3 style={{ margin: '0 0 6px' }}>Admin Setup (Branches, Zones, Menu &amp; Staff)</h3>
        <p style={{ margin: 0, color: 'var(--text-muted)', fontSize: '0.86rem' }}>
          Start the FastAPI backend and sign in as Branch Manager or Super Admin to edit live
          delivery zone prices, menu items, raw-material recipes, bank details, and staff accounts.
        </p>
      </div>
    )
  }

  if (!canAdmin) {
    return (
      <div className="panel-card" style={{ textAlign: 'center', padding: 32 }}>
        <p style={{ margin: 0, color: 'var(--text-muted)' }}>
          Only Branch Managers and Super Admins can access Admin Setup.
        </p>
      </div>
    )
  }

  const currentAdminBranch =
    adminBranches.find((b) => b.id === activeBranch.id) || adminBranches[0] || null

  const handleAddZone = async (e) => {
    e.preventDefault()
    if (!currentAdminBranch || !zoneForm.name.trim() || !zoneForm.fee) return
    setError('')
    try {
      await createDeliveryZoneApi(staffToken, currentAdminBranch.id, {
        name: zoneForm.name.trim(),
        fee: Number(zoneForm.fee),
        is_active: true,
      })
      setZoneForm({ name: '', fee: '' })
      showToast(`Added delivery zone: ${zoneForm.name.trim()}`)
      await Promise.all([loadAll(), loadLiveBranches()])
    } catch (err) {
      setError(err.message)
    }
  }

  const handleUpdateZone = async (zone, overrides) => {
    setError('')
    try {
      await updateDeliveryZoneApi(staffToken, currentAdminBranch.id, zone.id, overrides)
      showToast(`Updated zone: ${zone.name}`)
      await Promise.all([loadAll(), loadLiveBranches()])
    } catch (err) {
      setError(err.message)
    }
  }

  const handleAddMenuItem = async (e) => {
    e.preventDefault()
    if (!menuForm.name.trim() || !menuForm.base_price) return
    setError('')
    try {
      await createAdminMenuItem(staffToken, {
        category: menuForm.category.trim(),
        name: menuForm.name.trim(),
        description: menuForm.description.trim() || null,
        base_price: Number(menuForm.base_price),
        image_url: menuForm.image_url.trim() || null,
      })
      setMenuForm({
        category: 'Shawarma',
        name: '',
        description: '',
        base_price: '',
        image_url: '/images/classic-shawarma.jpg',
      })
      showToast('Created menu item across all active branches')
      await Promise.all([loadAll(), loadLiveBranches()])
    } catch (err) {
      setError(err.message)
    }
  }

  const handleSaveMenuPrice = async (item) => {
    const nextPrice = priceEdits[item.id]
    if (!nextPrice) return
    setError('')
    try {
      await updateAdminMenuItem(staffToken, item.id, { base_price: Number(nextPrice) })
      showToast(`Updated price for ${item.name}`)
      await Promise.all([loadAll(), loadLiveBranches()])
    } catch (err) {
      setError(err.message)
    }
  }

  const openRecipeModal = async (item) => {
    setError('')
    setRecipeModalItem(item)
    try {
      const existing = await fetchMenuItemRecipe(staffToken, item.id)
      setRecipeRows(
        existing.map((r) => ({
          raw_material_id: r.raw_material_id,
          quantity_required: String(r.quantity_required),
        })),
      )
    } catch {
      setRecipeRows([])
    }
  }

  const handleSaveRecipe = async () => {
    if (!recipeModalItem) return
    setError('')
    try {
      const cleaned = recipeRows
        .filter((r) => r.raw_material_id && Number(r.quantity_required) > 0)
        .map((r) => ({
          raw_material_id: r.raw_material_id,
          quantity_required: Number(r.quantity_required),
        }))
      await replaceMenuItemRecipe(staffToken, recipeModalItem.id, cleaned)
      showToast(`Saved recipe for ${recipeModalItem.name}`)
      setRecipeModalItem(null)
      loadAll()
    } catch (err) {
      setError(err.message)
    }
  }

  const handleSaveBranch = async (e) => {
    e.preventDefault()
    if (!branchEdit) return
    setError('')
    try {
      const { id, ...payload } = branchEdit
      await updateAdminBranch(staffToken, id, payload)
      showToast('Updated branch bank & contact details')
      await Promise.all([loadAll(), loadLiveBranches()])
    } catch (err) {
      setError(err.message)
    }
  }

  const handleCreateBranch = async (e) => {
    e.preventDefault()
    setError('')
    try {
      await createAdminBranch(staffToken, newBranchForm)
      setNewBranchForm({
        name: '',
        state: '',
        slug: '',
        address: '',
        phone: '',
        bank_name: '',
        account_number: '',
        account_name: '',
      })
      showToast('New state branch launched!')
      await Promise.all([loadAll(), loadLiveBranches()])
    } catch (err) {
      setError(err.message)
    }
  }

  const handleCreateStaff = async (e) => {
    e.preventDefault()
    setError('')
    try {
      await createAdminStaffUser(staffToken, {
        ...staffForm,
        branch_id: staffForm.role === 'super_admin' ? null : currentAdminBranch?.id || null,
      })
      setStaffForm({ name: '', email: '', phone: '', password: '', role: 'cashier' })
      showToast('Staff account created')
      loadAll()
    } catch (err) {
      setError(err.message)
    }
  }

  const handleToggleStaffActive = async (user) => {
    setError('')
    try {
      await updateAdminStaffUser(staffToken, user.id, { is_active: !user.is_active })
      showToast(`${user.name} ${!user.is_active ? 'activated' : 'deactivated'}`)
      loadAll()
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      {error && (
        <div
          style={{
            background: 'var(--danger-soft)',
            color: 'var(--danger)',
            padding: '10px 14px',
            borderRadius: 12,
            fontSize: '0.84rem',
            fontWeight: 600,
          }}
        >
          {error}
        </div>
      )}

      {/* Sub-navigation */}
      <div className="category-tabs">
        <button
          type="button"
          className={`cat-tab ${section === 'zones' ? 'active' : ''}`}
          onClick={() => setSection('zones')}
        >
          <MapPin size={14} style={{ verticalAlign: '-2px', marginRight: 5 }} />
          Delivery Zones &amp; Prices
        </button>
        <button
          type="button"
          className={`cat-tab ${section === 'menu' ? 'active' : ''}`}
          onClick={() => setSection('menu')}
        >
          <UtensilsCrossed size={14} style={{ verticalAlign: '-2px', marginRight: 5 }} />
          Menu &amp; Recipes
        </button>
        <button
          type="button"
          className={`cat-tab ${section === 'branches' ? 'active' : ''}`}
          onClick={() => setSection('branches')}
        >
          <Building2 size={14} style={{ verticalAlign: '-2px', marginRight: 5 }} />
          Branches &amp; Bank Accounts
        </button>
        <button
          type="button"
          className={`cat-tab ${section === 'staff' ? 'active' : ''}`}
          onClick={() => setSection('staff')}
        >
          <Users size={14} style={{ verticalAlign: '-2px', marginRight: 5 }} />
          Staff Accounts ({staffUsers.length})
        </button>
      </div>

      {/* 1. Delivery Zones */}
      {section === 'zones' && currentAdminBranch && (
        <div className="panel-card">
          <h3 style={{ marginTop: 0 }}>
            Location Delivery Pricing — {currentAdminBranch.name}
          </h3>
          <form
            onSubmit={handleAddZone}
            style={{ display: 'flex', gap: 10, flexWrap: 'wrap', marginBottom: 16 }}
          >
            <input
              className="input-control"
              style={{ flex: 1, minWidth: 200 }}
              placeholder="Location name (e.g. Hotoro, Nasarawa GRA)"
              value={zoneForm.name}
              onChange={(e) => setZoneForm((p) => ({ ...p, name: e.target.value }))}
            />
            <input
              type="number"
              min="0"
              className="input-control"
              style={{ width: 150 }}
              placeholder="Rider fee (₦)"
              value={zoneForm.fee}
              onChange={(e) => setZoneForm((p) => ({ ...p, fee: e.target.value }))}
            />
            <button type="submit" className="btn btn-sm btn-primary">
              <Plus size={15} /> Add Zone
            </button>
          </form>

          <table className="invoice-table" style={{ margin: 0 }}>
            <thead>
              <tr>
                <th>Zone Name</th>
                <th>Fee (₦)</th>
                <th>Status</th>
                <th style={{ textAlign: 'right' }}>Actions</th>
              </tr>
            </thead>
            <tbody>
              {(currentAdminBranch.delivery_zones || []).map((z) => (
                <tr key={z.id}>
                  <td>
                    <strong>{z.name}</strong>
                  </td>
                  <td>
                    <input
                      type="number"
                      min="0"
                      className="input-control"
                      style={{ width: 120, padding: '6px 9px' }}
                      value={zoneFeeEdits[z.id] ?? String(Number(z.fee))}
                      onChange={(e) =>
                        setZoneFeeEdits((p) => ({ ...p, [z.id]: e.target.value }))
                      }
                    />
                  </td>
                  <td>
                    <span className={`badge ${z.is_active ? 'badge-success' : 'badge-danger'}`}>
                      {z.is_active ? 'Active' : 'Disabled'}
                    </span>
                  </td>
                  <td style={{ textAlign: 'right', whiteSpace: 'nowrap' }}>
                    <div style={{ display: 'inline-flex', gap: 6 }}>
                      <button
                        type="button"
                        className="btn btn-sm btn-dark"
                        onClick={() =>
                          handleUpdateZone(z, { fee: Number(zoneFeeEdits[z.id] ?? z.fee) })
                        }
                      >
                        <Save size={13} /> Save Fee
                      </button>
                      <button
                        type="button"
                        className="btn btn-sm btn-outline"
                        onClick={() => handleUpdateZone(z, { is_active: !z.is_active })}
                      >
                        {z.is_active ? 'Disable' : 'Enable'}
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* 2. Menu Items & Recipes */}
      {section === 'menu' && (
        <div className="panel-card">
          <h3 style={{ marginTop: 0 }}>Master Menu Catalog &amp; Raw-Material Recipes</h3>
          <form
            onSubmit={handleAddMenuItem}
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))',
              gap: 10,
              marginBottom: 18,
              background: 'var(--bg-cream)',
              padding: 14,
              borderRadius: 12,
            }}
          >
            <input
              className="input-control"
              placeholder="Category (Shawarma, Drinks...)"
              value={menuForm.category}
              onChange={(e) => setMenuForm((p) => ({ ...p, category: e.target.value }))}
            />
            <input
              className="input-control"
              placeholder="Item name"
              value={menuForm.name}
              onChange={(e) => setMenuForm((p) => ({ ...p, name: e.target.value }))}
            />
            <input
              type="number"
              min="0"
              className="input-control"
              placeholder="Price (₦)"
              value={menuForm.base_price}
              onChange={(e) => setMenuForm((p) => ({ ...p, base_price: e.target.value }))}
            />
            <input
              className="input-control"
              placeholder="Short description"
              value={menuForm.description}
              onChange={(e) => setMenuForm((p) => ({ ...p, description: e.target.value }))}
            />
            <button type="submit" className="btn btn-sm btn-primary">
              <Plus size={15} /> Add Menu Item
            </button>
          </form>

          <table className="invoice-table" style={{ margin: 0 }}>
            <thead>
              <tr>
                <th>Item</th>
                <th>Base Price (₦)</th>
                <th>Recipe Links</th>
                <th style={{ textAlign: 'right' }}>Actions</th>
              </tr>
            </thead>
            <tbody>
              {menuItems.map((item) => (
                <tr key={item.id}>
                  <td>
                    <strong>{item.name}</strong>
                    <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                      {item.category}
                    </div>
                  </td>
                  <td>
                    <input
                      type="number"
                      min="0"
                      className="input-control"
                      style={{ width: 120, padding: '6px 9px' }}
                      value={priceEdits[item.id] ?? String(Number(item.base_price))}
                      onChange={(e) =>
                        setPriceEdits((p) => ({ ...p, [item.id]: e.target.value }))
                      }
                    />
                  </td>
                  <td>
                    <span className="badge badge-info">
                      {item.recipe_count} raw material{item.recipe_count === 1 ? '' : 's'}
                    </span>
                  </td>
                  <td style={{ textAlign: 'right', whiteSpace: 'nowrap' }}>
                    <div style={{ display: 'inline-flex', gap: 6 }}>
                      <button
                        type="button"
                        className="btn btn-sm btn-dark"
                        onClick={() => handleSaveMenuPrice(item)}
                      >
                        <Save size={13} /> Save
                      </button>
                      <button
                        type="button"
                        className="btn btn-sm btn-outline"
                        onClick={() => openRecipeModal(item)}
                      >
                        <Link2 size={13} /> Edit Recipe
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Recipe Editor Modal */}
      {recipeModalItem && (
        <div className="overlay" onClick={() => setRecipeModalItem(null)}>
          <div className="modal-card" style={{ maxWidth: 520 }} onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <div>
                <div className="menu-card-cat">Auto-Deduction Recipe</div>
                <h3 style={{ margin: 0 }}>{recipeModalItem.name}</h3>
              </div>
              <button
                type="button"
                className="icon-btn"
                onClick={() => setRecipeModalItem(null)}
              >
                <X size={18} />
              </button>
            </div>
            <div className="modal-body">
              <p style={{ marginTop: 0, fontSize: '0.84rem', color: 'var(--text-muted)' }}>
                Each time 1× <strong>{recipeModalItem.name}</strong> is verified, these raw materials
                deduct automatically from branch stock.
              </p>

              <div style={{ display: 'flex', flexDirection: 'column', gap: 8, marginBottom: 14 }}>
                {recipeRows.map((row, idx) => (
                  <div
                    key={idx}
                    style={{ display: 'grid', gridTemplateColumns: '1fr 110px 34px', gap: 8 }}
                  >
                    <select
                      className="input-control"
                      value={row.raw_material_id}
                      onChange={(e) =>
                        setRecipeRows((prev) =>
                          prev.map((r, i) =>
                            i === idx ? { ...r, raw_material_id: e.target.value } : r,
                          ),
                        )
                      }
                    >
                      <option value="">Select raw material...</option>
                      {rawMaterials.map((rm) => (
                        <option key={rm.rawMaterialId} value={rm.rawMaterialId}>
                          {rm.name} ({rm.unit})
                        </option>
                      ))}
                    </select>
                    <input
                      type="number"
                      step="0.001"
                      min="0.001"
                      className="input-control"
                      placeholder="Qty/unit"
                      value={row.quantity_required}
                      onChange={(e) =>
                        setRecipeRows((prev) =>
                          prev.map((r, i) =>
                            i === idx ? { ...r, quantity_required: e.target.value } : r,
                          ),
                        )
                      }
                    />
                    <button
                      type="button"
                      className="icon-btn"
                      onClick={() => setRecipeRows((prev) => prev.filter((_, i) => i !== idx))}
                    >
                      <Trash2 size={14} />
                    </button>
                  </div>
                ))}
              </div>

              <button
                type="button"
                className="btn btn-sm btn-outline"
                onClick={() =>
                  setRecipeRows((prev) => [
                    ...prev,
                    { raw_material_id: rawMaterials[0]?.rawMaterialId || '', quantity_required: '1' },
                  ])
                }
              >
                <Plus size={14} /> Add Ingredient
              </button>
            </div>
            <div className="modal-footer">
              <button
                type="button"
                className="btn btn-primary"
                style={{ width: '100%' }}
                onClick={handleSaveRecipe}
              >
                Save Auto-Deduction Recipe
              </button>
            </div>
          </div>
        </div>
      )}

      {/* 3. Branches & Bank Accounts */}
      {section === 'branches' && (
        <div className="two-col-grid">
          {branchEdit && (
            <form className="panel-card" onSubmit={handleSaveBranch}>
              <h3 style={{ marginTop: 0 }}>Edit Active Branch &amp; Bank Details</h3>
              <div className="field-group">
                <label className="field-label">Branch Name</label>
                <input
                  className="input-control"
                  value={branchEdit.name}
                  onChange={(e) => setBranchEdit((p) => ({ ...p, name: e.target.value }))}
                />
              </div>
              <div className="field-group">
                <label className="field-label">Address</label>
                <input
                  className="input-control"
                  value={branchEdit.address}
                  onChange={(e) => setBranchEdit((p) => ({ ...p, address: e.target.value }))}
                />
              </div>
              <div className="field-group">
                <label className="field-label">Phone</label>
                <input
                  className="input-control"
                  value={branchEdit.phone}
                  onChange={(e) => setBranchEdit((p) => ({ ...p, phone: e.target.value }))}
                />
              </div>
              <div className="field-group">
                <label className="field-label">Bank Name</label>
                <input
                  className="input-control"
                  value={branchEdit.bank_name}
                  onChange={(e) => setBranchEdit((p) => ({ ...p, bank_name: e.target.value }))}
                />
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
                <div className="field-group">
                  <label className="field-label">Account Number</label>
                  <input
                    className="input-control"
                    value={branchEdit.account_number}
                    onChange={(e) =>
                      setBranchEdit((p) => ({ ...p, account_number: e.target.value }))
                    }
                  />
                </div>
                <div className="field-group">
                  <label className="field-label">Account Name</label>
                  <input
                    className="input-control"
                    value={branchEdit.account_name}
                    onChange={(e) =>
                      setBranchEdit((p) => ({ ...p, account_name: e.target.value }))
                    }
                  />
                </div>
              </div>
              <button type="submit" className="btn btn-primary" style={{ width: '100%' }}>
                <Save size={15} /> Save Branch Details
              </button>
            </form>
          )}

          {isSuperAdmin && (
            <form className="panel-card" onSubmit={handleCreateBranch}>
              <h3 style={{ marginTop: 0 }}>Launch New State Branch (Super Admin)</h3>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
                <div className="field-group">
                  <label className="field-label">Branch Name</label>
                  <input
                    className="input-control"
                    placeholder="Meenah Zaria — Samaru"
                    value={newBranchForm.name}
                    onChange={(e) => setNewBranchForm((p) => ({ ...p, name: e.target.value }))}
                  />
                </div>
                <div className="field-group">
                  <label className="field-label">State / Region</label>
                  <input
                    className="input-control"
                    placeholder="Kaduna (Zaria)"
                    value={newBranchForm.state}
                    onChange={(e) => setNewBranchForm((p) => ({ ...p, state: e.target.value }))}
                  />
                </div>
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
                <div className="field-group">
                  <label className="field-label">URL Slug</label>
                  <input
                    className="input-control"
                    placeholder="zaria-main"
                    value={newBranchForm.slug}
                    onChange={(e) => setNewBranchForm((p) => ({ ...p, slug: e.target.value }))}
                  />
                </div>
                <div className="field-group">
                  <label className="field-label">Phone</label>
                  <input
                    className="input-control"
                    placeholder="+234809..."
                    value={newBranchForm.phone}
                    onChange={(e) => setNewBranchForm((p) => ({ ...p, phone: e.target.value }))}
                  />
                </div>
              </div>
              <div className="field-group">
                <label className="field-label">Address</label>
                <input
                  className="input-control"
                  value={newBranchForm.address}
                  onChange={(e) => setNewBranchForm((p) => ({ ...p, address: e.target.value }))}
                />
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 8 }}>
                <div className="field-group">
                  <label className="field-label">Bank</label>
                  <input
                    className="input-control"
                    value={newBranchForm.bank_name}
                    onChange={(e) => setNewBranchForm((p) => ({ ...p, bank_name: e.target.value }))}
                  />
                </div>
                <div className="field-group">
                  <label className="field-label">Account #</label>
                  <input
                    className="input-control"
                    value={newBranchForm.account_number}
                    onChange={(e) =>
                      setNewBranchForm((p) => ({ ...p, account_number: e.target.value }))
                    }
                  />
                </div>
                <div className="field-group">
                  <label className="field-label">Account Name</label>
                  <input
                    className="input-control"
                    value={newBranchForm.account_name}
                    onChange={(e) =>
                      setNewBranchForm((p) => ({ ...p, account_name: e.target.value }))
                    }
                  />
                </div>
              </div>
              <button type="submit" className="btn btn-dark" style={{ width: '100%' }}>
                <Plus size={15} /> Create State Branch
              </button>
            </form>
          )}
        </div>
      )}

      {/* 4. Staff Accounts */}
      {section === 'staff' && (
        <div className="panel-card">
          <h3 style={{ marginTop: 0 }}>Staff Accounts</h3>
          <form
            onSubmit={handleCreateStaff}
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))',
              gap: 10,
              marginBottom: 18,
              background: 'var(--bg-cream)',
              padding: 14,
              borderRadius: 12,
            }}
          >
            <input
              className="input-control"
              placeholder="Full name"
              value={staffForm.name}
              onChange={(e) => setStaffForm((p) => ({ ...p, name: e.target.value }))}
            />
            <input
              type="email"
              className="input-control"
              placeholder="Email"
              value={staffForm.email}
              onChange={(e) => setStaffForm((p) => ({ ...p, email: e.target.value }))}
            />
            <input
              className="input-control"
              placeholder="Phone"
              value={staffForm.phone}
              onChange={(e) => setStaffForm((p) => ({ ...p, phone: e.target.value }))}
            />
            <input
              type="password"
              className="input-control"
              placeholder="Temp password (8+ chars)"
              value={staffForm.password}
              onChange={(e) => setStaffForm((p) => ({ ...p, password: e.target.value }))}
            />
            <select
              className="input-control"
              value={staffForm.role}
              onChange={(e) => setStaffForm((p) => ({ ...p, role: e.target.value }))}
            >
              <option value="cashier">Cashier</option>
              <option value="kitchen">Kitchen</option>
              {isSuperAdmin && <option value="branch_manager">Branch Manager</option>}
              {isSuperAdmin && <option value="super_admin">Super Admin</option>}
            </select>
            <button type="submit" className="btn btn-sm btn-primary">
              <Plus size={15} /> Create Staff
            </button>
          </form>

          <table className="invoice-table" style={{ margin: 0 }}>
            <thead>
              <tr>
                <th>Staff</th>
                <th>Role</th>
                <th>Status</th>
                <th style={{ textAlign: 'right' }}>Action</th>
              </tr>
            </thead>
            <tbody>
              {staffUsers.map((u) => (
                <tr key={u.id}>
                  <td>
                    <strong>{u.name}</strong>
                    <div style={{ fontSize: '0.76rem', color: 'var(--text-muted)' }}>
                      {u.email} · {u.phone}
                    </div>
                  </td>
                  <td>
                    <span className="badge badge-info" style={{ textTransform: 'capitalize' }}>
                      {u.role.replaceAll('_', ' ')}
                    </span>
                  </td>
                  <td>
                    <span className={`badge ${u.is_active ? 'badge-success' : 'badge-danger'}`}>
                      {u.is_active ? 'Active' : 'Disabled'}
                    </span>
                  </td>
                  <td style={{ textAlign: 'right' }}>
                    {u.id !== staffUser?.id && (
                      <button
                        type="button"
                        className="btn btn-sm btn-outline"
                        onClick={() => handleToggleStaffActive(u)}
                      >
                        {u.is_active ? 'Deactivate' : 'Activate'}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
