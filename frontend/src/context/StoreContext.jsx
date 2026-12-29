import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import {
  INITIAL_BRANCHES,
  INITIAL_INVENTORY_MOVEMENTS,
  INITIAL_INVOICE,
  INITIAL_MENU,
  INITIAL_MODIFIERS,
  INITIAL_ORDERS,
  INITIAL_RAW_MATERIALS,
} from '../data/mockData'
import {
  API_BASE_URL,
  createBranchRawMaterial,
  createPublicOrder,
  fetchAdminOrders,
  fetchBranches,
  fetchBranchInventory,
  fetchBranchMenu,
  fetchCurrentStaff,
  fetchInventoryMovements,
  fetchPublicOrder,
  generateOrderCode,
  recordInventoryMovementApi,
  resolveAssetUrl,
  staffLogin,
  toggleBranchMenuStockApi,
  updateAdminOrderStatus,
  uploadReceiptFile,
  verifyAdminOrder,
} from '../services/api'

const StoreContext = createContext(null)
const TOKEN_STORAGE_KEY = 'meenah_staff_jwt'

function buildInitialStockMap() {
  const map = {}
  INITIAL_BRANCHES.forEach((branch) => {
    map[branch.id] = {}
    INITIAL_MENU.forEach((item) => {
      map[branch.id][item.id] = true
    })
  })
  return map
}

function defaultImageForMenuItem(item) {
  if (item.image_url) return resolveAssetUrl(item.image_url)
  const lower = `${item.name} ${item.category}`.toLowerCase()
  if (lower.includes('jumbo') || lower.includes('cheese')) return '/images/hero-shawarma.jpg'
  if (lower.includes('fries') || lower.includes('platter')) return '/images/loaded-fries.jpg'
  if (lower.includes('zobo') || lower.includes('drink') || lower.includes('water')) {
    return '/images/chilled-zobo.jpg'
  }
  return '/images/classic-shawarma.jpg'
}

function mapBranchFromApi(raw) {
  const hoursVal = raw.opening_hours_json
    ? Object.values(raw.opening_hours_json).join(' · ')
    : 'Open Daily · 10:00 AM – 10:00 PM'
  return {
    id: raw.id,
    slug: raw.slug,
    name: raw.name,
    state: raw.state,
    address: raw.address,
    phone: raw.phone,
    bankName: raw.bank_name,
    accountNumber: raw.account_number,
    accountName: raw.account_name,
    hours: `Open · ${hoursVal}`,
    deliveryZones: (raw.delivery_zones || []).map((z) => ({
      id: z.id,
      name: z.name,
      fee: Number(z.fee),
    })),
  }
}

function mapOrderFromApi(raw, branchFallback = null) {
  return {
    id: raw.id,
    orderCode: raw.order_code,
    branchId: raw.branch_id,
    source: raw.source,
    customerName: raw.customer_name || 'Customer',
    customerPhone: raw.customer_phone || raw.customer_phone_masked || '',
    fulfillmentType: raw.fulfillment_type,
    deliveryZoneName: raw.delivery_zone_name,
    deliveryAddress: raw.delivery_address || 'Kitchen Pickup',
    items: (raw.items || []).map((item) => ({
      menuItemId: item.menu_item_id,
      name: item.item_name_snapshot,
      quantity: item.quantity,
      unitPrice: Number(item.unit_price),
      modifiers: (item.modifiers_json || []).map((m) => ({
        id: m.id,
        name: m.name,
        price: Number(m.price || 0),
      })),
      specialInstructions: item.special_instructions || '',
      lineTotal: Number(item.line_total),
    })),
    subtotal: Number(raw.subtotal),
    deliveryFee: Number(raw.delivery_fee),
    totalAmount: Number(raw.total_amount),
    status: raw.status,
    paymentStatus: raw.payment_status,
    receiptUrl: resolveAssetUrl(raw.receipt_url),
    receiptMock: raw.receipt_url
      ? {
          bankSender: `${raw.customer_name || 'Customer'} Upload`,
          reference: raw.order_code,
          amountShown: Number(raw.total_amount),
          time: new Date(raw.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
          previewUrl: resolveAssetUrl(raw.receipt_url),
        }
      : null,
    rejectionReason: raw.rejection_reason || null,
    bankName: raw.bank_name || branchFallback?.bankName || '',
    accountNumber: raw.account_number || branchFallback?.accountNumber || '',
    accountName: raw.account_name || branchFallback?.accountName || '',
    createdAt: raw.created_at
      ? new Date(raw.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
      : 'Just now',
  }
}

function mapRawMaterialFromApi(raw) {
  return {
    rawMaterialId: raw.raw_material_id,
    branchId: raw.branch_id,
    name: raw.name,
    category: raw.category,
    unit: raw.unit,
    currentQty: Number(raw.current_qty),
    reorderLevel: Number(raw.reorder_level),
    unitCost: raw.unit_cost !== null && raw.unit_cost !== undefined ? Number(raw.unit_cost) : null,
    isLowStock: Boolean(raw.is_low_stock),
    updatedAt: raw.updated_at
      ? new Date(raw.updated_at).toLocaleString([], {
          month: 'short',
          day: 'numeric',
          hour: '2-digit',
          minute: '2-digit',
        })
      : 'Recently',
  }
}

function mapMovementFromApi(raw) {
  return {
    id: raw.id,
    rawMaterialId: raw.raw_material_id,
    rawMaterialName: raw.raw_material_name,
    unit: raw.unit,
    movementType: raw.movement_type,
    quantityDelta: Number(raw.quantity_delta),
    balanceAfter: Number(raw.balance_after),
    unitCost: raw.unit_cost !== null && raw.unit_cost !== undefined ? Number(raw.unit_cost) : null,
    referenceOrderId: raw.reference_order_id,
    note: raw.note || '',
    createdAt: raw.created_at
      ? new Date(raw.created_at).toLocaleString([], {
          month: 'short',
          day: 'numeric',
          hour: '2-digit',
          minute: '2-digit',
        })
      : 'Just now',
  }
}

export function StoreProvider({ children }) {
  const [apiMode, setApiMode] = useState(API_BASE_URL ? 'connecting' : 'demo')
  const [branches, setBranches] = useState(INITIAL_BRANCHES)
  const [activeBranchId, setActiveBranchId] = useState(INITIAL_BRANCHES[0].id)
  const [menu, setMenu] = useState(INITIAL_MENU)
  const [modifiers, setModifiers] = useState(INITIAL_MODIFIERS)
  const [stockByBranch, setStockByBranch] = useState(buildInitialStockMap)
  const [cart, setCart] = useState([])
  const [orders, setOrders] = useState(INITIAL_ORDERS)
  const [activeOrderCode, setActiveOrderCode] = useState(null)
  const [invoice, setInvoice] = useState(INITIAL_INVOICE)
  const [rawMaterials, setRawMaterials] = useState(INITIAL_RAW_MATERIALS)
  const [inventoryMovements, setInventoryMovements] = useState(INITIAL_INVENTORY_MOVEMENTS)
  const [staffToken, setStaffToken] = useState(() => sessionStorage.getItem(TOKEN_STORAGE_KEY) || '')
  const [staffUser, setStaffUser] = useState(null)
  const [toast, setToast] = useState(null)

  const activeBranch = useMemo(
    () => branches.find((b) => b.id === activeBranchId) || branches[0],
    [branches, activeBranchId],
  )

  const showToast = useCallback((message) => {
    setToast(message)
    window.clearTimeout(window.__meenahToastTimer)
    window.__meenahToastTimer = window.setTimeout(() => setToast(null), 3500)
  }, [])

  // 1. Connect to live FastAPI backend on mount (fallback cleanly to Demo Mode if offline)
  const loadLiveBranches = useCallback(async () => {
    if (!API_BASE_URL) {
      setApiMode('demo')
      return
    }
    try {
      const apiBranches = await fetchBranches()
      if (Array.isArray(apiBranches) && apiBranches.length > 0) {
        const mapped = apiBranches.map(mapBranchFromApi)
        setBranches(mapped)
        setActiveBranchId((prev) => (mapped.some((b) => b.id === prev) ? prev : mapped[0].id))
        setOrders([])
        setRawMaterials([])
        setInventoryMovements([])
        setApiMode('live')
      } else {
        setApiMode('demo')
      }
    } catch {
      setApiMode('demo')
    }
  }, [])

  useEffect(() => {
    loadLiveBranches()
  }, [loadLiveBranches])

  // 2. Fetch live menu & branch stock whenever active branch changes in Live Mode
  const refreshBranchMenu = useCallback(async () => {
    if (apiMode !== 'live' || !activeBranch?.slug) return
    try {
      const payload = await fetchBranchMenu(activeBranch.slug)
      const mappedMenu = (payload.items || []).map((item) => ({
        id: item.id,
        category: item.category,
        name: item.name,
        description: item.description || 'Freshly prepared to order.',
        basePrice: Number(item.base_price),
        tag: null,
        image: defaultImageForMenuItem(item),
        prepMins: item.category === 'Drinks' ? 2 : 12,
      }))
      const mappedModifiers = (payload.modifiers || []).map((mod) => ({
        id: mod.id,
        groupName: mod.group_name,
        name: mod.name,
        price: Number(mod.price),
        applicableCategory: mod.applicable_category,
        selectionType: mod.selection_type,
      }))
      const branchStock = {}
      ;(payload.items || []).forEach((item) => {
        branchStock[item.id] = Boolean(item.is_available)
      })
      setMenu(mappedMenu)
      setModifiers(mappedModifiers)
      setStockByBranch((prev) => ({ ...prev, [activeBranch.id]: branchStock }))
    } catch (err) {
      showToast(`Could not load live menu: ${err.message}`)
    }
  }, [apiMode, activeBranch, showToast])

  useEffect(() => {
    refreshBranchMenu()
  }, [refreshBranchMenu])

  // 3. Validate existing staff JWT when in Live Mode
  useEffect(() => {
    if (apiMode !== 'live' || !staffToken) {
      setStaffUser(null)
      return
    }
    let cancelled = false
    fetchCurrentStaff(staffToken)
      .then((profile) => {
        if (cancelled) return
        setStaffUser(profile)
        if (profile.branch_id) {
          setActiveBranchId(profile.branch_id)
        }
      })
      .catch(() => {
        if (cancelled) return
        sessionStorage.removeItem(TOKEN_STORAGE_KEY)
        setStaffToken('')
        setStaffUser(null)
      })
    return () => {
      cancelled = true
    }
  }, [apiMode, staffToken])

  // 4. Refresh staff orders & raw material inventory in Live Mode
  const refreshStaffData = useCallback(async () => {
    if (apiMode !== 'live' || !staffToken || !staffUser) return
    const targetBranchId = staffUser.branch_id || activeBranch?.id
    if (!targetBranchId) return

    try {
      const apiOrders = await fetchAdminOrders(staffToken, targetBranchId)
      setOrders((prev) => {
        const mapped = apiOrders.map((o) => mapOrderFromApi(o, activeBranch))
        // Keep any newly placed public order not yet in admin list (e.g., awaiting_transfer for kitchen)
        const existingIds = new Set(mapped.map((m) => m.orderCode))
        const preserved = prev.filter((p) => p.orderCode === activeOrderCode && !existingIds.has(p.orderCode))
        return [...mapped, ...preserved]
      })

      const invRows = await fetchBranchInventory(staffToken, targetBranchId)
      setRawMaterials(invRows.map(mapRawMaterialFromApi))

      if (['super_admin', 'branch_manager'].includes(staffUser.role)) {
        const movRows = await fetchInventoryMovements(staffToken, targetBranchId)
        setInventoryMovements(movRows.map(mapMovementFromApi))
      }
    } catch {
      // Quietly tolerate transient polling hiccups on slow networks
    }
  }, [apiMode, staffToken, staffUser, activeBranch, activeOrderCode])

  useEffect(() => {
    if (apiMode !== 'live' || !staffUser) return undefined
    refreshStaffData()
    const timer = window.setInterval(refreshStaffData, 15000)
    return () => window.clearInterval(timer)
  }, [apiMode, staffUser, refreshStaffData])

  // --- Staff Auth Actions ---
  const loginStaff = async (email, password) => {
    if (apiMode !== 'live') {
      throw new Error('Staff login connects to FastAPI. Start the backend server first.')
    }
    const res = await staffLogin(email, password)
    sessionStorage.setItem(TOKEN_STORAGE_KEY, res.access_token)
    setStaffToken(res.access_token)
    setStaffUser(res.user)
    if (res.user.branch_id) {
      setActiveBranchId(res.user.branch_id)
    }
    showToast(`Signed in as ${res.user.name} (${res.user.role.replaceAll('_', ' ')})`)
    return res.user
  }

  const logoutStaff = () => {
    sessionStorage.removeItem(TOKEN_STORAGE_KEY)
    setStaffToken('')
    setStaffUser(null)
    showToast('Signed out of Staff Ops')
  }

  // --- Stock Helpers ---
  const isItemAvailable = (itemId, branchId = activeBranchId) => {
    return stockByBranch[branchId]?.[itemId] ?? true
  }

  const toggleItemStock = async (itemId, branchId = activeBranchId) => {
    const nextVal = !(stockByBranch[branchId]?.[itemId] ?? true)
    const item = menu.find((m) => m.id === itemId)

    if (apiMode === 'live') {
      if (!staffToken) {
        showToast('Sign in as Kitchen, Manager, or Admin to toggle stock.')
        return
      }
      try {
        await toggleBranchMenuStockApi(staffToken, branchId, itemId, nextVal)
        setStockByBranch((prev) => ({
          ...prev,
          [branchId]: { ...(prev[branchId] || {}), [itemId]: nextVal },
        }))
        showToast(`${item?.name || 'Item'} marked ${nextVal ? 'In Stock' : 'Sold Out'}`)
      } catch (err) {
        showToast(err.message)
      }
      return
    }

    setStockByBranch((prev) => ({
      ...prev,
      [branchId]: { ...(prev[branchId] || {}), [itemId]: nextVal },
    }))
    showToast(`${item?.name || 'Item'} marked ${nextVal ? 'In Stock' : 'Sold Out'}`)
  }

  // --- Cart Helpers ---
  const addToCart = (entry) => {
    setCart((prev) => [
      ...prev,
      { ...entry, cartItemId: `${entry.menuItemId}-${Date.now()}-${Math.random()}` },
    ])
    showToast(`Added ${entry.quantity}× ${entry.name} to bag`)
  }

  const updateCartQuantity = (cartItemId, delta) => {
    setCart((prev) =>
      prev
        .map((item) => {
          if (item.cartItemId !== cartItemId) return item
          const nextQty = item.quantity + delta
          if (nextQty <= 0) return null
          const modSum = item.modifiers.reduce((acc, m) => acc + m.price, 0)
          return {
            ...item,
            quantity: nextQty,
            lineTotal: (item.unitPrice + modSum) * nextQty,
          }
        })
        .filter(Boolean),
    )
  }

  const removeFromCart = (cartItemId) => {
    setCart((prev) => prev.filter((item) => item.cartItemId !== cartItemId))
  }

  const clearCart = () => setCart([])

  // --- Order Actions ---
  const createOrder = async ({
    customerName,
    customerPhone,
    fulfillmentType,
    deliveryZone,
    deliveryAddress,
    items,
    source = 'web',
    orderCode = null,
  }) => {
    if (apiMode === 'live' && source === 'web') {
      const created = await createPublicOrder({
        branch_id: activeBranch.id,
        customer_name: customerName,
        customer_phone: customerPhone,
        fulfillment_type: fulfillmentType,
        delivery_zone_id: fulfillmentType === 'delivery' ? deliveryZone?.id || null : null,
        delivery_address: fulfillmentType === 'delivery' ? deliveryAddress : null,
        items: items.map((item) => ({
          menu_item_id: item.menuItemId,
          quantity: item.quantity,
          modifier_ids: (item.modifiers || []).map((m) => m.id).filter(Boolean),
          special_instructions: item.specialInstructions || null,
        })),
      })
      const mapped = mapOrderFromApi(created, activeBranch)
      setOrders((prev) => [mapped, ...prev.filter((o) => o.orderCode !== mapped.orderCode)])
      setActiveOrderCode(mapped.orderCode)
      clearCart()
      showToast(`Order ${mapped.orderCode} saved! Transfer exact total to verify.`)
      return mapped
    }

    // Demo Mode / WhatsApp simulation
    const subtotal = items.reduce((sum, item) => sum + item.lineTotal, 0)
    const deliveryFee = fulfillmentType === 'delivery' ? Number(deliveryZone?.fee || 0) : 0
    const totalAmount = subtotal + deliveryFee
    const code = orderCode || generateOrderCode()

    const newOrder = {
      id: `ord-${Date.now()}`,
      orderCode: code,
      branchId: activeBranch.id,
      source,
      customerName,
      customerPhone,
      fulfillmentType,
      deliveryZoneName: fulfillmentType === 'delivery' ? deliveryZone?.name || null : null,
      deliveryAddress:
        fulfillmentType === 'delivery' ? deliveryAddress : `Pickup at ${activeBranch.name}`,
      items,
      subtotal,
      deliveryFee,
      totalAmount,
      status: 'awaiting_transfer',
      paymentStatus: 'unpaid',
      receiptMock: null,
      rejectionReason: null,
      createdAt: 'Just now',
    }

    setOrders((prev) => [newOrder, ...prev.filter((o) => o.orderCode !== code)])
    setActiveOrderCode(code)
    if (source === 'web') clearCart()
    showToast(`Order ${code} created! Complete transfer to verify.`)
    return newOrder
  }

  const refreshPublicOrder = async (orderCode) => {
    if (apiMode !== 'live' || !orderCode) return
    try {
      const fresh = await fetchPublicOrder(orderCode)
      const mapped = mapOrderFromApi(fresh, activeBranch)
      setOrders((prev) => [mapped, ...prev.filter((o) => o.orderCode !== mapped.orderCode)])
    } catch {
      // Ignore if order is a demo-only WhatsApp draft
    }
  }

  const uploadOrderReceipt = async (orderCode, { file = null, fileName, previewUrl }) => {
    if (apiMode === 'live' && file) {
      const updated = await uploadReceiptFile(orderCode, file)
      const mapped = mapOrderFromApi(updated, activeBranch)
      setOrders((prev) => prev.map((o) => (o.orderCode === orderCode ? mapped : o)))
      showToast(`Receipt uploaded for ${orderCode} — sent to Cashier queue!`)
      refreshStaffData()
      return
    }

    setOrders((prev) =>
      prev.map((order) => {
        if (order.orderCode !== orderCode) return order
        return {
          ...order,
          status: 'awaiting_verification',
          paymentStatus: 'pending_verification',
          rejectionReason: null,
          receiptMock: {
            bankSender: `${order.customerName || 'Customer'} (${fileName || 'receipt.jpg'})`,
            reference: `TRF-${Math.floor(100000 + Math.random() * 900000)}`,
            amountShown: order.totalAmount,
            time: 'Just now',
            previewUrl,
          },
        }
      }),
    )
    showToast(`Receipt uploaded for ${orderCode} — sent to Cashier queue!`)
  }

  const verifyOrderTransfer = async (orderId, decision, reason = '') => {
    if (apiMode === 'live') {
      try {
        const res = await verifyAdminOrder(
          staffToken,
          orderId,
          decision === 'approve',
          decision === 'reject' ? reason : null,
        )
        const mapped = mapOrderFromApi(res.order, activeBranch)
        setOrders((prev) => prev.map((o) => (o.id === orderId ? mapped : o)))
        if (decision === 'approve') {
          const alerts = res.low_stock_alerts || []
          showToast(
            alerts.length > 0
              ? `Approved! Low stock alert: ${alerts.join(', ')}`
              : `Transfer approved — ${mapped.orderCode} sent to Kitchen!`,
          )
        } else {
          showToast(`Transfer rejected for ${mapped.orderCode}.`)
        }
        refreshStaffData()
      } catch (err) {
        showToast(err.message)
      }
      return
    }

    setOrders((prev) =>
      prev.map((order) => {
        if (order.id !== orderId) return order
        if (decision === 'approve') {
          showToast(`Transfer approved — ${order.orderCode} sent to Kitchen!`)
          return { ...order, status: 'preparing', paymentStatus: 'paid', rejectionReason: null }
        }
        showToast(`Transfer rejected for ${order.orderCode} — customer notified.`)
        return {
          ...order,
          status: 'awaiting_transfer',
          paymentStatus: 'rejected',
          rejectionReason: reason || 'Amount mismatch or unclear receipt. Please re-upload.',
        }
      }),
    )
  }

  const advanceKitchenStatus = async (orderId) => {
    const flow = ['preparing', 'ready', 'out_for_delivery', 'delivered']
    const current = orders.find((o) => o.id === orderId)
    if (!current) return
    const idx = flow.indexOf(current.status)
    if (idx === -1 || idx >= flow.length - 1) return

    // Pickup orders can jump directly from ready -> delivered
    const nextStatus =
      current.status === 'ready' && current.fulfillmentType === 'pickup'
        ? 'delivered'
        : flow[idx + 1]

    if (apiMode === 'live') {
      try {
        const updated = await updateAdminOrderStatus(staffToken, orderId, nextStatus)
        const mapped = mapOrderFromApi(updated, activeBranch)
        setOrders((prev) => prev.map((o) => (o.id === orderId ? mapped : o)))
        showToast(`${mapped.orderCode} moved to ${nextStatus.replaceAll('_', ' ').toUpperCase()}`)
      } catch (err) {
        showToast(err.message)
      }
      return
    }

    setOrders((prev) =>
      prev.map((o) => (o.id === orderId ? { ...o, status: nextStatus } : o)),
    )
    showToast(`${current.orderCode} moved to ${nextStatus.replaceAll('_', ' ').toUpperCase()}`)
  }

  // --- Raw Material Inventory Actions ---
  const addRawMaterial = async ({ name, category, unit, initialQty, reorderLevel, unitCost }) => {
    const branchId = staffUser?.branch_id || activeBranch.id
    if (apiMode === 'live') {
      const created = await createBranchRawMaterial(staffToken, branchId, {
        name,
        category,
        unit,
        initial_qty: Number(initialQty || 0),
        reorder_level: Number(reorderLevel || 0),
        unit_cost: unitCost ? Number(unitCost) : null,
      })
      const mapped = mapRawMaterialFromApi(created)
      setRawMaterials((prev) => [...prev, mapped])
      showToast(`Added raw material: ${mapped.name}`)
      refreshStaffData()
      return mapped
    }

    const newItem = {
      rawMaterialId: `rm-${Date.now()}`,
      branchId,
      name,
      category,
      unit,
      currentQty: Number(initialQty || 0),
      reorderLevel: Number(reorderLevel || 0),
      unitCost: unitCost ? Number(unitCost) : null,
      isLowStock: Number(initialQty || 0) <= Number(reorderLevel || 0),
      updatedAt: 'Just now',
    }
    setRawMaterials((prev) => [newItem, ...prev])
    if (newItem.currentQty > 0) {
      setInventoryMovements((prev) => [
        {
          id: `mov-${Date.now()}`,
          rawMaterialId: newItem.rawMaterialId,
          rawMaterialName: newItem.name,
          unit: newItem.unit,
          movementType: 'restock',
          quantityDelta: newItem.currentQty,
          balanceAfter: newItem.currentQty,
          note: 'Opening stock balance',
          createdAt: 'Just now',
        },
        ...prev,
      ])
    }
    showToast(`Added raw material: ${newItem.name}`)
    return newItem
  }

  const recordRawMaterialMovement = async (rawMaterialId, { movementType, quantity, unitCost, note }) => {
    const branchId = staffUser?.branch_id || activeBranch.id
    if (apiMode === 'live') {
      const mov = await recordInventoryMovementApi(staffToken, branchId, rawMaterialId, {
        movement_type: movementType,
        quantity: Number(quantity),
        unit_cost: unitCost ? Number(unitCost) : null,
        note: note || null,
      })
      const mappedMov = mapMovementFromApi(mov)
      setInventoryMovements((prev) => [mappedMov, ...prev])
      await refreshStaffData()
      showToast(`Logged ${movementType} for ${mappedMov.rawMaterialName}`)
      return mappedMov
    }

    const target = rawMaterials.find((r) => r.rawMaterialId === rawMaterialId)
    if (!target) return null
    const qtyNum = Number(quantity)
    const delta =
      movementType === 'restock'
        ? Math.abs(qtyNum)
        : movementType === 'adjustment'
          ? qtyNum
          : -Math.abs(qtyNum)
    const nextBalance = target.currentQty + delta
    if (nextBalance < 0) {
      throw new Error(`Insufficient stock (current: ${target.currentQty} ${target.unit}).`)
    }

    setRawMaterials((prev) =>
      prev.map((r) =>
        r.rawMaterialId === rawMaterialId
          ? {
              ...r,
              currentQty: nextBalance,
              unitCost: movementType === 'restock' && unitCost ? Number(unitCost) : r.unitCost,
              isLowStock: nextBalance <= r.reorderLevel,
              updatedAt: 'Just now',
            }
          : r,
      ),
    )
    const mov = {
      id: `mov-${Date.now()}`,
      rawMaterialId,
      rawMaterialName: target.name,
      unit: target.unit,
      movementType,
      quantityDelta: delta,
      balanceAfter: nextBalance,
      note: note || '',
      createdAt: 'Just now',
    }
    setInventoryMovements((prev) => [mov, ...prev])
    showToast(`Logged ${movementType} for ${target.name}`)
    return mov
  }

  const value = {
    apiMode,
    loadLiveBranches,
    branches,
    activeBranch,
    activeBranchId,
    setActiveBranchId,
    menu,
    modifiers,
    isItemAvailable,
    toggleItemStock,
    cart,
    addToCart,
    updateCartQuantity,
    removeFromCart,
    clearCart,
    orders,
    activeOrderCode,
    setActiveOrderCode,
    createOrder,
    refreshPublicOrder,
    uploadOrderReceipt,
    verifyOrderTransfer,
    advanceKitchenStatus,
    rawMaterials,
    inventoryMovements,
    addRawMaterial,
    recordRawMaterialMovement,
    staffUser,
    staffToken,
    loginStaff,
    logoutStaff,
    refreshStaffData,
    invoice,
    setInvoice,
    toast,
    showToast,
  }

  return <StoreContext.Provider value={value}>{children}</StoreContext.Provider>
}

export function useStore() {
  const ctx = useContext(StoreContext)
  if (!ctx) throw new Error('useStore must be used inside StoreProvider')
  return ctx
}
