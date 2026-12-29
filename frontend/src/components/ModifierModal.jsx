import { useMemo, useState } from 'react'
import { Check, Minus, Plus, X } from 'lucide-react'
import { useStore } from '../context/StoreContext'
import { formatNaira } from '../services/api'

export default function ModifierModal({ item, onClose }) {
  const { modifiers, addToCart } = useStore()
  const [quantity, setQuantity] = useState(1)
  const [selectedIds, setSelectedIds] = useState(() => {
    const defaultSpice = modifiers.find(
      (m) => m.groupName === 'Spice Level' && m.name.includes('Medium') && m.applicableCategory === item.category,
    )
    return defaultSpice ? [defaultSpice.id] : []
  })
  const [instructions, setInstructions] = useState('')

  const applicableModifiers = useMemo(
    () =>
      modifiers.filter(
        (m) => m.applicableCategory === null || m.applicableCategory === item.category,
      ),
    [modifiers, item.category],
  )

  const groupedModifiers = useMemo(() => {
    const groups = {}
    applicableModifiers.forEach((mod) => {
      if (!groups[mod.groupName]) {
        groups[mod.groupName] = {
          selectionType: mod.selectionType,
          items: [],
        }
      }
      groups[mod.groupName].items.push(mod)
    })
    return Object.entries(groups)
  }, [applicableModifiers])

  const toggleModifier = (mod) => {
    setSelectedIds((prev) => {
      if (mod.selectionType === 'single') {
        const sameGroupIds = applicableModifiers
          .filter((m) => m.groupName === mod.groupName)
          .map((m) => m.id)
        return [...prev.filter((id) => !sameGroupIds.includes(id)), mod.id]
      }
      return prev.includes(mod.id) ? prev.filter((id) => id !== mod.id) : [...prev, mod.id]
    })
  }

  const chosenModifiers = applicableModifiers.filter((m) => selectedIds.includes(m.id))
  const modifiersSum = chosenModifiers.reduce((sum, m) => sum + m.price, 0)
  const lineTotal = (item.basePrice + modifiersSum) * quantity

  const handleAdd = () => {
    addToCart({
      menuItemId: item.id,
      name: item.name,
      unitPrice: item.basePrice,
      quantity,
      modifiers: chosenModifiers.map((m) => ({ id: m.id, name: m.name, price: m.price })),
      specialInstructions: instructions.trim(),
      lineTotal,
    })
    onClose()
  }

  return (
    <div className="overlay" onClick={onClose}>
      <div className="modal-card" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <div>
            <div className="menu-card-cat">{item.category}</div>
            <h3 style={{ margin: 0, fontSize: '1.15rem' }}>{item.name}</h3>
          </div>
          <button type="button" className="icon-btn" onClick={onClose} aria-label="Close">
            <X size={18} />
          </button>
        </div>

        <div className="modal-body">
          <p style={{ marginTop: 0, color: 'var(--text-muted)', fontSize: '0.88rem', lineHeight: 1.55 }}>
            {item.description}
          </p>

          {groupedModifiers.map(([groupName, group]) => (
            <div key={groupName} className="field-group" style={{ marginTop: 18 }}>
              <div
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  marginBottom: 8,
                }}
              >
                <span className="field-label" style={{ margin: 0 }}>
                  {groupName}
                </span>
                <span style={{ fontSize: '0.74rem', color: 'var(--text-muted)' }}>
                  {group.selectionType === 'single' ? 'Choose 1' : 'Optional · Pick any'}
                </span>
              </div>

              {group.items.map((mod) => {
                const isSelected = selectedIds.includes(mod.id)
                return (
                  <div
                    key={mod.id}
                    className={`option-row ${isSelected ? 'selected' : ''}`}
                    onClick={() => toggleModifier(mod)}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                      <div
                        style={{
                          width: 20,
                          height: 20,
                          borderRadius: mod.selectionType === 'single' ? '50%' : 6,
                          border: `2px solid ${isSelected ? 'var(--accent)' : '#cabdb0'}`,
                          background: isSelected ? 'var(--accent)' : '#fff',
                          display: 'grid',
                          placeItems: 'center',
                          color: '#fff',
                        }}
                      >
                        {isSelected && <Check size={12} strokeWidth={3} />}
                      </div>
                      <span style={{ fontWeight: 600, fontSize: '0.88rem' }}>{mod.name}</span>
                    </div>
                    <span style={{ fontWeight: 700, fontSize: '0.84rem', color: 'var(--text-muted)' }}>
                      {mod.price > 0 ? `+${formatNaira(mod.price)}` : 'Included'}
                    </span>
                  </div>
                )
              })}
            </div>
          ))}

          <div className="field-group" style={{ marginTop: 18 }}>
            <label className="field-label" htmlFor="special-note">
              Kitchen Note (optional)
            </label>
            <textarea
              id="special-note"
              rows={2}
              className="input-control"
              placeholder="e.g. No cabbage, extra toasted, cut into 2 halves..."
              value={instructions}
              onChange={(e) => setInstructions(e.target.value)}
            />
          </div>
        </div>

        <div
          className="modal-footer"
          style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 12 }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <button
              type="button"
              className="icon-btn"
              onClick={() => setQuantity((q) => Math.max(1, q - 1))}
              aria-label="Decrease quantity"
            >
              <Minus size={16} />
            </button>
            <strong style={{ minWidth: 20, textAlign: 'center', fontSize: '1rem' }}>{quantity}</strong>
            <button
              type="button"
              className="icon-btn"
              onClick={() => setQuantity((q) => q + 1)}
              aria-label="Increase quantity"
            >
              <Plus size={16} />
            </button>
          </div>

          <button type="button" className="btn btn-primary" style={{ flex: 1 }} onClick={handleAdd}>
            Add to Bag · {formatNaira(lineTotal)}
          </button>
        </div>
      </div>
    </div>
  )
}
