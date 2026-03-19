import { useEffect, useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'

const FIELDS = [
  { key: 'id',                     label: 'Order ID' },
  { key: 'quote_id',               label: 'Quote ID' },
  { key: 'supplier_name',          label: 'Supplier name' },
  { key: 'product_name',           label: 'Product name' },
  { key: 'unit_cost',              label: 'Unit cost',              format: fmtCost },
  { key: 'shipping_cost',          label: 'Shipping cost',          format: fmtCost },
  { key: 'sample_cost',            label: 'Sample cost',            format: fmtCost },
  { key: 'units',                  label: 'Units' },
  { key: 'minimum_order_quantity', label: 'Minimum order quantity' },
  { key: 'production_time',        label: 'Production time',        format: v => v != null ? `${v} days` : '—' },
  { key: 'created_at',             label: 'Created',                format: fmtDate },
]

function fmtCost(v) { return v != null ? `$${Number(v).toFixed(2)}` : '—' }
function fmtDate(v) { return v ? new Date(v).toLocaleString() : '—' }

export default function OrderDetail() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [order, setOrder] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    fetch(`/api/orders/${id}/`)
      .then(res => { if (!res.ok) throw new Error('Not found'); return res.json() })
      .then(setOrder)
      .catch(() => setError('Order not found.'))
  }, [id])

  return (
    <div style={{ fontFamily: 'sans-serif', padding: '2rem', maxWidth: '600px' }}>
      <button onClick={() => navigate('/')} style={{ marginBottom: '1.5rem', cursor: 'pointer' }}>
        ← Back
      </button>

      <h1>Order detail</h1>

      {error ? (
        <p>{error}</p>
      ) : !order ? (
        <p>Loading...</p>
      ) : (
        <table style={{ borderCollapse: 'collapse', width: '100%' }}>
          <tbody>
            {FIELDS.map(({ key, label, format }) => (
              <tr key={key} style={{ borderBottom: '1px solid #eee' }}>
                <td style={{ padding: '0.6rem 1rem', color: '#666', whiteSpace: 'nowrap' }}>{label}</td>
                <td style={{ padding: '0.6rem 1rem' }}>
                  {format ? format(order[key]) : (order[key] ?? '—')}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  )
}
