import { useEffect, useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'

const FIELDS = [
  { key: 'id',                    label: 'ID' },
  { key: 'status',                label: 'Status' },
  { key: 'supplier_name',         label: 'Supplier name' },
  { key: 'product_name',          label: 'Product name' },
  { key: 'unit_cost',             label: 'Unit cost',              format: fmtCost },
  { key: 'shipping_cost',         label: 'Shipping cost',          format: fmtCost },
  { key: 'sample_cost',           label: 'Sample cost',            format: fmtCost },
  { key: 'minimum_order_quantity', label: 'Minimum order quantity' },
  { key: 'production_time',       label: 'Production time',        format: v => v != null ? `${v} days` : '—' },
  { key: 'created_at',            label: 'Created',                format: fmtDate },
  { key: 'updated_at',            label: 'Updated',                format: fmtDate },
]

function fmtCost(v) { return v != null ? `$${Number(v).toFixed(2)}` : '—' }
function fmtDate(v) { return v ? new Date(v).toLocaleString() : '—' }

export default function QuoteDetail() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [quote, setQuote] = useState(null)
  const [error, setError] = useState(null)
  const [creating, setCreating] = useState(false)
  const [orderId, setOrderId] = useState(null)
  const [units, setUnits] = useState('')
  const [editText, setEditText] = useState('')
  const [editing, setEditing] = useState(false)
  const [editError, setEditError] = useState(null)
  const [lastEdit, setLastEdit] = useState(null) // { changes, orders_affected }

  useEffect(() => {
    fetch(`/api/quotes/${id}/`)
      .then(res => { if (!res.ok) throw new Error('Not found'); return res.json() })
      .then(setQuote)
      .catch(() => setError('Quote not found.'))
  }, [id])

  function createOrder() {
    setCreating(true)
    fetch('/api/orders/', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ quote_id: id, units: units !== '' ? Number(units) : null }),
    })
      .then(res => { if (!res.ok) throw new Error('Failed to create order'); return res.json() })
      .then(data => setOrderId(data.order_id))
      .catch(() => setError('Failed to create order.'))
      .finally(() => setCreating(false))
  }

  async function submitEdit(e) {
  e.preventDefault()
  if (!editText.trim()) return
  setEditing(true)
  setEditError(null)
  setLastEdit(null)
  try {
    const res = await fetch(`/api/quotes/${id}/edit/`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text: editText }),
    })
    const data = await res.json()
    if (!res.ok) {
      setEditError(data.detail || data.error || 'Edit failed.')
      return
    }
    setQuote(data.quote)
    setLastEdit({ changes: data.changes, orders_affected: data.orders_affected })
    setEditText('')
  } catch (err) {
    setEditError('Network error while applying edit.')
    } finally {
      setEditing(false)
    }
  } 

  return (
    <div style={{ fontFamily: 'sans-serif', padding: '2rem', maxWidth: '600px' }}>
      <button onClick={() => navigate('/')} style={{ marginBottom: '1.5rem', cursor: 'pointer' }}>
        ← Back
      </button>

      <h1>Quote detail</h1>

      {error ? (
        <p>{error}</p>
      ) : !quote ? (
        <p>Loading...</p>
      ) : (
        <>
          <table style={{ borderCollapse: 'collapse', width: '100%' }}>
            <tbody>
              {FIELDS.map(({ key, label, format }) => (
                <tr key={key} style={{ borderBottom: '1px solid #eee' }}>
                  <td style={{ padding: '0.6rem 1rem', color: '#666', whiteSpace: 'nowrap' }}>{label}</td>
                  <td style={{ padding: '0.6rem 1rem' }}>
                    {format ? format(quote[key]) : (quote[key] ?? '—')}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <div style={{ marginTop: '1.5rem' }}>
            <input
              type="number"
              min="1"
              placeholder="Units (optional)"
              value={units}
              onChange={e => setUnits(e.target.value)}
              style={{ marginRight: '0.75rem', padding: '0.3rem 0.5rem' }}
            />
            <button onClick={createOrder} disabled={creating} style={{ cursor: creating ? 'not-allowed' : 'pointer' }}>
              {creating ? 'Creating...' : 'Create Order'}
            </button>
            {orderId && <p style={{ marginTop: '0.75rem', color: '#2a6' }}>Order created: {orderId}</p>}
          </div>
                    <div style={{ marginTop: '2rem', paddingTop: '1.5rem', borderTop: '1px solid #eee' }}>
            <h3 style={{ marginTop: 0 }}>Edit with AI</h3>
            <p style={{ color: '#666', marginTop: 0, fontSize: '0.9rem' }}>
              Describe the change in plain English. e.g. <em>"Unit cost is now $3.20 and MOQ went up to 1000."</em>
              {' '}Changes also propagate to every order created from this quote.
            </p>
            <form onSubmit={submitEdit}>
              <textarea
                rows={3}
                value={editText}
                onChange={e => setEditText(e.target.value)}
                placeholder="Describe the edit..."
                disabled={editing}
                style={{ width: '100%', padding: '0.5rem', fontFamily: 'inherit', fontSize: '0.95rem', boxSizing: 'border-box' }}
              />
              <button
                type="submit"
                disabled={editing || !editText.trim()}
                style={{ marginTop: '0.5rem', cursor: editing ? 'not-allowed' : 'pointer' }}
              >
                {editing ? 'Applying edit...' : 'Apply edit'}
              </button>
            </form>
            {editError && <p style={{ color: '#c22', marginTop: '0.5rem' }}>{editError}</p>}
            {lastEdit && (
              <div style={{ marginTop: '0.75rem', padding: '0.75rem', background: '#f6fbf6', border: '1px solid #cfe5cf', borderRadius: '4px' }}>
                <div style={{ color: '#2a6', fontWeight: 500 }}>
                  Edit applied. Propagated to {lastEdit.orders_affected} order{lastEdit.orders_affected === 1 ? '' : 's'}.
                </div>
                <div style={{ marginTop: '0.5rem', fontSize: '0.85rem', color: '#555' }}>
                  Changed: {Object.entries(lastEdit.changes).map(([k, v]) => `${k}=${v}`).join(', ')}
                </div>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  )
}
