import { FormEvent, useCallback, useEffect, useState } from "react";
import { api, ApiError } from "../../api/client";
import { ReceiptModal } from "../../components/ReceiptModal";
import { TicketModal } from "../../components/TicketModal";
import type { AreaOut, PaymentRecordOut, ReceiptOut, ReservationOut, TicketOut } from "../../types/vpms";
import { formatDuration, formatLocalDateTime, formatPKR } from "../../utils/format";
import { useLiveRefresh } from "../../utils/liveSync";

type RecordTab = "sessions" | "reservations" | "payments";

export function AdminRecordsPage() {
  const [tab, setTab] = useState<RecordTab>("sessions");
  const [areas, setAreas] = useState<AreaOut[]>([]);
  const [areaId, setAreaId] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [q, setQ] = useState("");

  const [sessions, setSessions] = useState<TicketOut[]>([]);
  const [reservations, setReservations] = useState<ReservationOut[]>([]);
  const [payments, setPayments] = useState<PaymentRecordOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [ticketModal, setTicketModal] = useState<TicketOut | null>(null);
  const [receiptModal, setReceiptModal] = useState<ReceiptOut | null>(null);

  const load = useCallback(
    async (activeTab: RecordTab, backgroundPoll = false) => {
      if (!backgroundPoll) {
        setError(null);
        setLoading(true);
      }
      try {
        const res = await api.adminRecords({
          record_type: activeTab,
          area_id: areaId || undefined,
          status: statusFilter || undefined,
          date_from: dateFrom || undefined,
          date_to: dateTo || undefined,
          q: q || undefined,
          backgroundPoll,
        });
        if (activeTab === "sessions") setSessions(res as TicketOut[]);
        else if (activeTab === "reservations") setReservations(res as ReservationOut[]);
        else setPayments(res as PaymentRecordOut[]);
      } catch (err) {
        if (!backgroundPoll) {
          setError(err instanceof ApiError ? err.message : "Failed to load records.");
        }
      } finally {
        setLoading(false);
      }
    },
    [areaId, statusFilter, dateFrom, dateTo, q]
  );

  useEffect(() => {
    api.listAreas().then(setAreas).catch(() => {});
  }, []);

  useEffect(() => {
    load(tab, false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tab]);

  useLiveRefresh(() => {
    load(tab, true);
  }, 5000);

  const handleFilter = (e: FormEvent) => {
    e.preventDefault();
    load(tab);
  };

  const openReceipt = async (sessionId: number) => {
    try {
      setReceiptModal(await api.getReceipt(sessionId));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load receipt.");
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Search &amp; Filter Records</h1>
          <p className="page-subtitle">
            Inspect parking sessions, reservations, and payment records filtered by area, status, local date, or plate.
          </p>
        </div>
      </div>

      {error && (
        <div className="alert alert-error" role="alert">
          {error}
        </div>
      )}

      <div className="btn-row" role="tablist" aria-label="Record type" style={{ marginBottom: "1rem" }}>
        {(["sessions", "reservations", "payments"] as RecordTab[]).map((t) => (
          <button
            key={t}
            type="button"
            role="tab"
            aria-selected={tab === t}
            className={`btn ${tab === t ? "btn-primary" : "btn-secondary"}`}
            onClick={() => {
              setStatusFilter("");
              setTab(t);
            }}
          >
            {t === "sessions" ? "Entry / Exit Sessions" : t === "reservations" ? "Bookings" : "Payments"}
          </button>
        ))}
      </div>

      <section className="card">
        <search>
          <form className="form-inline" onSubmit={handleFilter}>
            <div className="field">
              <label htmlFor="rec-area">Area</label>
              <select id="rec-area" value={areaId} onChange={(e) => setAreaId(e.target.value)}>
                <option value="">All areas</option>
                {areas.map((a) => (
                  <option key={a.area_id} value={a.area_id}>
                    {a.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="field">
              <label htmlFor="rec-status">{tab === "payments" ? "Method" : "Status"}</label>
              <select
                id="rec-status"
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
              >
                <option value="">All</option>
                {tab === "sessions" && (
                  <>
                    <option value="active">Active</option>
                    <option value="awaiting_payment">Awaiting Payment</option>
                    <option value="completed">Completed</option>
                  </>
                )}
                {tab === "reservations" && (
                  <>
                    <option value="confirmed">Confirmed</option>
                    <option value="consumed">Consumed</option>
                    <option value="cancelled">Cancelled</option>
                    <option value="expired">Expired</option>
                  </>
                )}
                {tab === "payments" && (
                  <>
                    <option value="cash">Cash</option>
                    <option value="simulated_digital">Simulated Digital</option>
                    <option value="zero_fee">Zero Fee</option>
                  </>
                )}
              </select>
            </div>
            <div className="field">
              <label htmlFor="rec-from">From (PKT)</label>
              <input id="rec-from" type="date" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} />
            </div>
            <div className="field">
              <label htmlFor="rec-to">To (PKT)</label>
              <input id="rec-to" type="date" value={dateTo} onChange={(e) => setDateTo(e.target.value)} />
            </div>
            <div className="field" style={{ flex: "1 1 180px" }}>
              <label htmlFor="rec-q">Plate / Ref</label>
              <input
                id="rec-q"
                type="search"
                placeholder="Ticket, booking, plate..."
                value={q}
                onChange={(e) => setQ(e.target.value)}
              />
            </div>
            <button type="submit" className="btn btn-primary" disabled={loading}>
              Filter
            </button>
          </form>
        </search>
      </section>

      <section className="card">
        {loading ? (
          <p className="field-hint">Loading records...</p>
        ) : tab === "sessions" ? (
          sessions.length === 0 ? (
            <div className="empty-state">No parking sessions match the current filters.</div>
          ) : (
            <div className="table-wrapper" tabIndex={0} role="region" aria-labelledby="adm-sess-cap">
              <table className="data-table">
                <caption id="adm-sess-cap">Parking session records ({sessions.length})</caption>
                <thead>
                  <tr>
                    <th scope="col">Ticket</th>
                    <th scope="col">Area / Slot</th>
                    <th scope="col">Plate</th>
                    <th scope="col">Entry (PKT)</th>
                    <th scope="col">Duration</th>
                    <th scope="col">Fee</th>
                    <th scope="col">Status</th>
                    <th scope="col">View</th>
                  </tr>
                </thead>
                <tbody>
                  {sessions.map((s) => (
                    <tr key={s.session_id}>
                      <th scope="row">{s.reference}</th>
                      <td data-label="Area / Slot">
                        {s.area_name} · {s.slot_number}
                      </td>
                      <td data-label="Plate">{s.vehicle_plate}</td>
                      <td data-label="Entry">{formatLocalDateTime(s.entry_time)}</td>
                      <td data-label="Duration">{formatDuration(s.duration_seconds)}</td>
                      <td data-label="Fee">{s.fee_amount !== null ? formatPKR(s.fee_amount) : "—"}</td>
                      <td data-label="Status">
                        <span className={`badge badge-${s.status}`}>{s.status.replace("_", " ")}</span>
                      </td>
                      <td data-label="View">
                        <div className="btn-row">
                          <button
                            type="button"
                            className="btn btn-secondary btn-sm"
                            onClick={() => setTicketModal(s)}
                          >
                            Ticket
                          </button>
                          {s.status === "completed" && (
                            <button
                              type="button"
                              className="btn btn-primary btn-sm"
                              onClick={() => openReceipt(s.session_id)}
                            >
                              Receipt
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )
        ) : tab === "reservations" ? (
          reservations.length === 0 ? (
            <div className="empty-state">No reservations match the current filters.</div>
          ) : (
            <div className="table-wrapper" tabIndex={0} role="region" aria-labelledby="adm-res-cap">
              <table className="data-table">
                <caption id="adm-res-cap">Reservation records ({reservations.length})</caption>
                <thead>
                  <tr>
                    <th scope="col">Reference</th>
                    <th scope="col">Area / Slot</th>
                    <th scope="col">Plate</th>
                    <th scope="col">Confirmed (PKT)</th>
                    <th scope="col">Expires (PKT)</th>
                    <th scope="col">Status</th>
                  </tr>
                </thead>
                <tbody>
                  {reservations.map((r) => (
                    <tr key={r.reservation_id}>
                      <th scope="row">{r.reference}</th>
                      <td data-label="Area / Slot">
                        {r.area_name} · {r.slot_number}
                      </td>
                      <td data-label="Plate">{r.vehicle_plate}</td>
                      <td data-label="Confirmed">{formatLocalDateTime(r.confirmed_at)}</td>
                      <td data-label="Expires">{formatLocalDateTime(r.expires_at)}</td>
                      <td data-label="Status">
                        <span className={`badge badge-${r.status}`}>{r.status}</span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )
        ) : payments.length === 0 ? (
          <div className="empty-state">No payments match the current filters.</div>
        ) : (
          <div className="table-wrapper" tabIndex={0} role="region" aria-labelledby="adm-pay-cap">
            <table className="data-table">
              <caption id="adm-pay-cap">Payment records ({payments.length})</caption>
              <thead>
                <tr>
                  <th scope="col">Ticket</th>
                  <th scope="col">Area / Slot</th>
                  <th scope="col">Plate</th>
                  <th scope="col">Method</th>
                  <th scope="col">Local Ref</th>
                  <th scope="col">Amount</th>
                  <th scope="col">Paid At (PKT)</th>
                  <th scope="col">Receipt</th>
                </tr>
              </thead>
              <tbody>
                {payments.map((p) => (
                  <tr key={p.payment_id}>
                    <th scope="row">{p.ticket_reference}</th>
                    <td data-label="Area / Slot">
                      {p.area_name} · {p.slot_number}
                    </td>
                    <td data-label="Plate">{p.vehicle_plate}</td>
                    <td data-label="Method">{p.method_label}</td>
                    <td data-label="Local Ref">{p.local_reference ?? "—"}</td>
                    <td data-label="Amount">
                      <strong>{formatPKR(p.amount)}</strong>
                    </td>
                    <td data-label="Paid At">{formatLocalDateTime(p.paid_at)}</td>
                    <td data-label="Receipt">
                      <button
                        type="button"
                        className="btn btn-primary btn-sm"
                        onClick={() => openReceipt(p.session_id)}
                      >
                        View
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <TicketModal ticket={ticketModal} onClose={() => setTicketModal(null)} />
      <ReceiptModal receipt={receiptModal} onClose={() => setReceiptModal(null)} />
    </div>
  );
}
