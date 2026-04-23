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

function renderEventPayload(ev) {
  if (ev.event_type === 'OrderCreatedEvent') {
    const p = ev.payload || {}
    return (
      <div style={{ fontSize: '0.9rem', color: '#444' }}>
        <div>{p.supplier_name} — {p.product_name}</div>
        <div style={{ color: '#666', marginTop: '0.2rem' }}>
          unit {fmtCost(p.unit_cost)} · MOQ {p.minimum_order_quantity ?? '—'} · lead {p.production_time != null ? `${p.production_time}d` : '—'}
          {p.units != null && <> · {p.units} units</>}
        </div>
      </div>
    )
  }
  if (ev.event_type === 'OrderUpdatedFromQuoteEvent') {
    const changes = (ev.payload && ev.payload.changes) || {}
    return (
      <div style={{ fontSize: '0.9rem', color: '#444' }}>
        {Object.entries(changes).map(([k, v]) => (
          <div key={k}><code>{k}</code> → {typeof v === 'number' || typeof v === 'string' ? String(v) : JSON.stringify(v)}</div>
        ))}
      </div>
    )
  }
  // Unknown event type — dump raw payload, don't crash.
  return <pre style={{ fontSize: '0.8rem', color: '#666' }}>{JSON.stringify(ev.payload, null, 2)}</pre>
}

export default function OrderDetail() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [order, setOrder] = useState(null)
  const [error, setError] = useState(null)
  const [history, setHistory] = useState(null)
  const [historyError, setHistoryError] = useState(null)

  useEffect(() => {
    fetch(`/api/orders/${id}/`)
      .then(res => { if (!res.ok) throw new Error('Not found'); return res.json() })
      .then(setOrder)
      .catch(() => setError('Order not found.'))
  }, [id])

  useEffect(() => {
    fetch(`/api/orders/${id}/history/`)
      .then(res => { if (!res.ok) throw new Error('History failed'); return res.json() })
      .then(setHistory)
      .catch(() => setHistoryError('Could not load history.'))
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
        <>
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

          <div style={{ marginTop: '2rem', paddingTop: '1.5rem', borderTop: '1px solid #eee' }}>
            <h3 style={{ marginTop: 0 }}>History</h3>
            <p style={{ color: '#666', marginTop: 0, fontSize: '0.9rem' }}>
              Every event in this order's lifecycle, oldest first. Rebuilt from the event store on every load.
            </p>
            {historyError ? (
              <p style={{ color: '#c22' }}>{historyError}</p>
            ) : !history ? (
              <p style={{ color: '#888' }}>Loading history...</p>
            ) : (
              <ol style={{ listStyle: 'none', padding: 0, margin: 0 }}>
                {history.map(ev => (
                  <li
                    key={ev.sequence}
                    style={{
                      borderLeft: '3px solid #9cf',
                      paddingLeft: '0.9rem',
                      marginBottom: '1rem',
                    }}
                  >
                    <div style={{ fontWeight: 500 }}>{ev.description}</div>
                    <div style={{ fontSize: '0.75rem', color: '#888', marginTop: '0.15rem' }}>
                      seq {ev.sequence} · {fmtDate(ev.occurred_at)}
                    </div>
                    <div style={{ marginTop: '0.4rem' }}>
                      {renderEventPayload(ev)}
                    </div>
                  </li>
                ))}
              </ol>
            )}
          </div>
        </>
      )}
    </div>
  )
}