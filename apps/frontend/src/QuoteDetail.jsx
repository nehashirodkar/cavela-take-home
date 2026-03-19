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
        </>
      )}
    </div>
  )
}
