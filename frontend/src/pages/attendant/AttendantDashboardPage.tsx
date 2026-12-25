import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, ApiError } from "../../api/client";
import { ReceiptModal } from "../../components/ReceiptModal";
import { TicketModal } from "../../components/TicketModal";
import type { AttendantDashboardResponse, ReceiptOut, TicketOut } from "../../types/vpms";
import { formatDuration, formatLocalDateTime, formatPKR } from "../../utils/format";
import { useLiveRefresh } from "../../utils/liveSync";

export function AttendantDashboardPage() {
  const [data, setData] = useState<AttendantDashboardResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [ticketModal, setTicketModal] = useState<TicketOut | null>(null);
  const [receiptModal, setReceiptModal] = useState<ReceiptOut | null>(null);

  const load = useCallback(async (backgroundPoll = false) => {
    if (!backgroundPoll) setError(null);
    try {
      setData(await api.attendantDashboard(backgroundPoll));
    } catch (err) {
      if (!backgroundPoll) {
        setError(err instanceof ApiError ? err.message : "Failed to load attendant dashboard.");
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load(false);
  }, [load]);

  useLiveRefresh(() => {
    load(true);
  }, 5000);

  const openReceipt = async (sessionId: number) => {
    setError(null);
    try {
      setReceiptModal(await api.getReceipt(sessionId));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load receipt.");
    }
  };

  if (loading) {
    return <p className="field-hint">Loading parking attendant dashboard...</p>;
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Parking Attendant Dashboard</h1>
          {data && (
            <p className="page-subtitle">
              Welcome, <strong>{data.attendant.name}</strong> ({data.attendant.email}) ·{" "}
              <span className={`badge ${data.attendant.is_active ? "badge-available" : "badge-inactive"}`}>
                {data.attendant.is_active ? "Active Attendant" : "Inactive"}
              </span>
            </p>
          )}
        </div>
        <div className="btn-row">
          <Link to="/attendant/operations" className="btn btn-primary">
            Entry &amp; Checkout Console
          </Link>
          <Link to="/attendant/profile" className="btn btn-secondary">
            My Profile
          </Link>
          <button type="button" className="btn btn-secondary" onClick={() => load(false)}>
            Refresh
          </button>
        </div>
      </div>

      {error && (
        <div className="alert alert-error" role="alert">
          {error}
        </div>
      )}

      {data && (
        <>
          {/* Operational KPIs */}
          <div className="kpi-grid">
            <div className="kpi-card">
              <div className="kpi-label">Assigned Areas</div>
              <div className="kpi-value">{data.summary.assigned_area_count}</div>
              <div className="kpi-sub">Authorized scope</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Available Slots</div>
              <div className="kpi-value" style={{ color: "var(--success)" }}>
                {data.summary.available_slots_total}
              </div>
              <div className="kpi-sub">
                {data.summary.reserved_slots_total} reserved · {data.summary.occupied_slots_total} occupied
              </div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Active Sessions</div>
              <div className="kpi-value" style={{ color: "var(--primary)" }}>
                {data.summary.active_sessions_count}
              </div>
              <div className="kpi-sub">Currently parked</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Awaiting Payment</div>
              <div className="kpi-value" style={{ color: "var(--warn)" }}>
                {data.summary.awaiting_payment_count}
              </div>
              <div className="kpi-sub">Frozen checkout pending</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">My Completed Work</div>
              <div className="kpi-value">{data.summary.my_completed_count}</div>
              <div className="kpi-sub">of {data.summary.my_activity_count} handled sessions</div>
            </div>
          </div>

          {/* Assigned Parking Areas */}
          <section className="card">
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                flexWrap: "wrap",
                gap: "0.5rem",
                marginBottom: "0.75rem",
              }}
            >
              <h2 style={{ margin: 0 }}>My Assigned Parking Areas</h2>
              <Link to="/attendant/slots" className="btn btn-secondary btn-sm">
                View Slot Grid
              </Link>
            </div>

            {data.assigned_areas.length === 0 ? (
              <div className="alert alert-warn">
                No parking areas are currently assigned to your account. Contact an administrator to receive an active
                area assignment.
              </div>
            ) : (
              <div className="grid-2">
                {data.assigned_areas.map((area) => (
                  <article key={area.area_id} className="card" style={{ margin: 0 }}>
                    <div style={{ display: "flex", justifyContent: "space-between", gap: "0.5rem", flexWrap: "wrap" }}>
                      <div>
                        <h3 style={{ margin: 0 }}>{area.name}</h3>
                        <div className="field-hint">{area.location}</div>
                      </div>
                      <span className={`badge ${area.is_active ? "badge-available" : "badge-inactive"}`}>
                        {area.is_active ? "Active" : "Inactive"}
                      </span>
                    </div>
                    <p style={{ margin: "0.5rem 0" }}>
                      Hourly Rate: <strong>{formatPKR(area.current_hourly_rate)}/hr</strong>
                    </p>
                    <div className="btn-row" style={{ marginBottom: "0.75rem" }}>
                      <span className="badge badge-available">Available: {area.counts.available}</span>
                      <span className="badge badge-reserved">Reserved: {area.counts.reserved}</span>
                      <span className="badge badge-occupied">Occupied: {area.counts.occupied}</span>
                      <span className="badge badge-inactive">Inactive: {area.counts.inactive}</span>
                    </div>
                    <div className="btn-row">
                      <Link
                        to={`/attendant/operations?area=${area.area_id}`}
                        className="btn btn-primary btn-sm"
                      >
                        Process Entry / Checkout
                      </Link>
                      <Link
                        to={`/attendant/slots?area=${area.area_id}`}
                        className="btn btn-secondary btn-sm"
                      >
                        Slot Grid
                      </Link>
                    </div>
                  </article>
                ))}
              </div>
            )}
          </section>

          {/* Vehicles Requiring Checkout or Payment */}
          <section className="card">
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                flexWrap: "wrap",
                gap: "0.5rem",
                marginBottom: "0.75rem",
              }}
            >
              <h2 style={{ margin: 0 }}>Current Parking Sessions &amp; Pending Settlements</h2>
              <Link to="/attendant/operations" className="btn btn-secondary btn-sm">
                Open Operations Console
              </Link>
            </div>

            {data.awaiting_payment_sessions.length === 0 && data.active_sessions.length === 0 ? (
              <div className="empty-state">
                No vehicles are currently parked or awaiting payment in your assigned areas.
              </div>
            ) : (
              <div className="table-wrapper" tabIndex={0} role="region" aria-labelledby="att-live-cap">
                <table className="data-table">
                  <caption id="att-live-cap">
                    Live sessions in assigned areas ({data.awaiting_payment_sessions.length} awaiting payment,{" "}
                    {data.active_sessions.length} active)
                  </caption>
                  <thead>
                    <tr>
                      <th scope="col">Ticket</th>
                      <th scope="col">Area / Slot</th>
                      <th scope="col">Vehicle</th>
                      <th scope="col">Entry (PKT)</th>
                      <th scope="col">Status &amp; Fee</th>
                      <th scope="col">Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {[...data.awaiting_payment_sessions, ...data.active_sessions].map((s) => (
                      <tr key={s.session_id}>
                        <th scope="row">{s.reference}</th>
                        <td data-label="Area / Slot">
                          {s.area_name} · Slot {s.slot_number}
                        </td>
                        <td data-label="Vehicle">
                          {s.vehicle_plate} ({s.vehicle_type})
                        </td>
                        <td data-label="Entry">{formatLocalDateTime(s.entry_time)}</td>
                        <td data-label="Status">
                          <span className={`badge badge-${s.status}`}>{s.status.replace("_", " ")}</span>
                          {s.fee_amount !== null && (
                            <div className="field-hint">Payable: {formatPKR(s.fee_amount)}</div>
                          )}
                        </td>
                        <td data-label="Actions">
                          <div className="btn-row">
                            <button
                              type="button"
                              className="btn btn-secondary btn-sm"
                              onClick={() => setTicketModal(s)}
                            >
                              Ticket
                            </button>
                            <Link
                              to={`/attendant/operations?area=${s.area_id}&plate=${encodeURIComponent(s.vehicle_plate)}`}
                              className="btn btn-primary btn-sm"
                            >
                              {s.status === "awaiting_payment" ? "Settle Payment" : "Checkout"}
                            </Link>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          {/* Recent Activity */}
          <section className="card">
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                flexWrap: "wrap",
                gap: "0.5rem",
                marginBottom: "0.75rem",
              }}
            >
              <h2 style={{ margin: 0 }}>My Recent Activity</h2>
              <Link to="/attendant/activity" className="btn btn-secondary btn-sm">
                View Full Activity History
              </Link>
            </div>

            {data.recent_activity.length === 0 ? (
              <div className="empty-state">No recent entries, checkouts, or payments recorded yet.</div>
            ) : (
              <div className="table-wrapper" tabIndex={0} role="region" aria-labelledby="att-recent-cap">
                <table className="data-table">
                  <caption id="att-recent-cap">Your latest handled parking sessions</caption>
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
                    {data.recent_activity.map((s) => (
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
            )}
          </section>
        </>
      )}

      <TicketModal ticket={ticketModal} onClose={() => setTicketModal(null)} />
      <ReceiptModal receipt={receiptModal} onClose={() => setReceiptModal(null)} />
    </div>
  );
}
