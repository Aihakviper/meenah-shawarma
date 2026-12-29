import { createContext, useContext, useMemo, useState } from 'react'
import {
  INITIAL_BRANCHES,
  INITIAL_INVOICE,
  INITIAL_MENU,
  INITIAL_MODIFIERS,
  INITIAL_ORDERS,
} from '../data/mockData'
import { generateOrderCode } from '../services/api'

const StoreContext = createContext(null)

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

export function StoreProvider({ children }) {
  const [branches] = useState(INITIAL_BRANCHES)
  const [activeBranchId, setActiveBranchId] = useState(INITIAL_BRANCHES[0].id)
  const [menu] = useState(INITIAL_MENU)
  const [modifiers] = useState(INITIAL_MODIFIERS)
  const [stockByBranch, setStockByBranch] = useState(buildInitialStockMap)
  const [cart, setCart] = useState([])
  const [orders, setOrders] = useState(INITIAL_ORDERS)
  const [activeOrderCode, setActiveOrderCode] = useState(null)
  const [invoice, setInvoice] = useState(INITIAL_INVOICE)
  const [toast, setToast] = useState(null)

  const activeBranch = useMemo(
    () => branches.find((b) => b.id === activeBranchId) || branches[0],
    [branches, activeBranchId],
  )

  const showToast = (message) => {
    setToast(message)
    window.clearTimeout(window.__meenahToastTimer)
    window.__meenahToastTimer = window.setTimeout(() => setToast(null), 3200)
  }

  const isItemAvailable = (itemId, branchId = activeBranchId) => {
    return stockByBranch[branchId]?.[itemId] ?? true
  }

  const toggleItemStock = (itemId, branchId = activeBranchId) => {
    setStockByBranch((prev) => {
      const nextVal = !(prev[branchId]?.[itemId] ?? true)
      const item = menu.find((m) => m.id === itemId)
      showToast(`${item?.name || 'Item'} marked ${nextVal ? 'In Stock' : 'Sold Out'}`)
      return {
        ...prev,
        [branchId]: {
          ...(prev[branchId] || {}),
          [itemId]: nextVal,
        },
      }
    })
  }

  const addToCart = (entry) => {
    setCart((prev) => [...prev, { ...entry, cartItemId: `${entry.menuItemId}-${Date.now()}-${Math.random()}` }])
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

  const createOrder = ({
    customerName,
    customerPhone,
    fulfillmentType,
    deliveryZone,
    deliveryAddress,
    items,
    source = 'web',
    orderCode = null,
  }) => {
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

  const uploadOrderReceipt = (orderCode, { fileName, previewUrl }) => {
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

  const verifyOrderTransfer = (orderId, decision, reason = '') => {
    setOrders((prev) =>
      prev.map((order) => {
        if (order.id !== orderId) return order
        if (decision === 'approve') {
          showToast(`Transfer approved — ${order.orderCode} sent to Kitchen!`)
          return {
            ...order,
            status: 'preparing',
            paymentStatus: 'paid',
            rejectionReason: null,
          }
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

  const advanceKitchenStatus = (orderId) => {
    const flow = ['preparing', 'ready', 'out_for_delivery', 'delivered']
    setOrders((prev) =>
      prev.map((order) => {
        if (order.id !== orderId) return order
        const idx = flow.indexOf(order.status)
        if (idx === -1 || idx >= flow.length - 1) return order
        const nextStatus = flow[idx + 1]
        showToast(`${order.orderCode} moved to ${nextStatus.replaceAll('_', ' ').toUpperCase()}`)
        return { ...order, status: nextStatus }
      }),
    )
  }

  const value = {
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
    uploadOrderReceipt,
    verifyOrderTransfer,
    advanceKitchenStatus,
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
