import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "../../api/client";
import { ConfirmDialog } from "../../components/ConfirmDialog";
import { TicketModal } from "../../components/TicketModal";
import type { ReservationOut, TicketOut } from "../../types/vpms";
import { formatCountdown, formatLocalDateTime, formatPKR } from "../../utils/format";
import { useLiveRefresh } from "../../utils/liveSync";

export function DriverBookingsPage() {
  const [reservations, setReservations] = useState<ReservationOut[]>([]);
  const [activeTickets, setActiveTickets] = useState<TicketOut[]>([]);
  const [serverOffsetMs, setServerOffsetMs] = useState(0);
  const [tickNow, setTickNow] = useState(() => Date.now());
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [cancelTarget, setCancelTarget] = useState<ReservationOut | null>(null);
  const [cancelling, setCancelling] = useState(false);
  const [selectedTicket, setSelectedTicket] = useState<TicketOut | null>(null);

  const load = useCallback(async (backgroundPoll = false) => {
    if (!backgroundPoll) setError(null);
    try {
      const [resList, sessList] = await Promise.all([
        api.listReservations(backgroundPoll),
        api.lookupSessions({ live_only: true, backgroundPoll }),
      ]);
      setReservations(resList);
      setActiveTickets(sessList);
      if (resList[0]?.server_time_utc) {
        setServerOffsetMs(new Date(resList[0].server_time_utc).getTime() - Date.now());
      }
    } catch (err) {
      if (!backgroundPoll) {
        setError(err instanceof ApiError ? err.message : "Failed to load bookings.");
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load(false);
    const id = window.setInterval(() => setTickNow(Date.now()), 1000);
    return () => window.clearInterval(id);
  }, [load]);

  useLiveRefresh(() => {
    load(true);
  }, 5000);

  const handleConfirmCancel = async () => {
    if (!cancelTarget) return;
    setCancelling(true);
    setError(null);
    try {
      const out = await api.cancelReservation(cancelTarget.reservation_id);
      setSuccess(`Cancelled reservation ${out.reference}. Slot ${out.slot_number} is now available.`);
      setCancelTarget(null);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not cancel reservation.");
      setCancelTarget(null);
      await load();
    } finally {
      setCancelling(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>My Bookings &amp; Active Tickets</h1>
          <p className="page-subtitle">
            Track live reservation holds (with server countdown) and currently active parking tickets.
          </p>
        </div>
        <button type="button" className="btn btn-secondary" onClick={() => load(false)}>
          Refresh
        </button>
      </div>

      {error && (
        <div className="alert alert-error" role="alert">
          {error}
        </div>
      )}
      {success && (
        <div className="alert alert-success" role="status">
          {success}
        </div>
      )}

      {activeTickets.length > 0 && (
        <section className="card">
          <h2>Active Parking Ticket(s)</h2>
          <div className="grid-2">
            {activeTickets.map((t) => (
              <div key={t.session_id} className="slip-box">
                <div className="slip-row">
                  <strong>Ticket</strong>
                  <span>
                    <strong>{t.reference}</strong>{" "}
                    <span className={`badge badge-${t.status}`}>{t.status.replace("_", " ")}</span>
                  </span>
                </div>
                <div className="slip-row">
                  <strong>Area / Slot</strong>
                  <span>
                    {t.area_name} · Slot {t.slot_number}
                  </span>
                </div>
                <div className="slip-row">
                  <strong>Vehicle &amp; Rate</strong>
                  <span>
                    {t.vehicle_plate} ({formatPKR(t.hourly_rate_snapshot)}/hr)
                  </span>
                </div>
                <div className="slip-row">
                  <strong>Entry Time (PKT)</strong>
                  <span>{formatLocalDateTime(t.entry_time)}</span>
                </div>
                <div style={{ marginTop: "0.75rem" }}>
                  <button
                    type="button"
                    className="btn btn-primary btn-sm"
                    onClick={() => setSelectedTicket(t)}
                  >
                    View / Print Ticket
                  </button>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      <section className="card">
        <h2>Reservations</h2>
        {loading ? (
          <p className="field-hint">Loading reservations...</p>
        ) : reservations.length === 0 ? (
          <div className="empty-state">You have no reservations yet.</div>
        ) : (
          <div className="table-wrapper" tabIndex={0} role="region" aria-labelledby="res-cap">
            <table className="data-table">
              <caption id="res-cap">Your parking reservations</caption>
              <thead>
                <tr>
                  <th scope="col">Reference</th>
                  <th scope="col">Area / Slot</th>
                  <th scope="col">Vehicle</th>
                  <th scope="col">Expires (PKT)</th>
                  <th scope="col">Status / Countdown</th>
                  <th scope="col">Action</th>
                </tr>
              </thead>
              <tbody>
                {reservations.map((r) => {
                  const remSec =
                    r.status === "confirmed"
                      ? Math.max(
                          0,
                          Math.floor((new Date(r.expires_at).getTime() - (tickNow + serverOffsetMs)) / 1000)
                        )
                      : 0;
                  return (
                    <tr key={r.reservation_id}>
                      <th scope="row">{r.reference}</th>
                      <td data-label="Area / Slot">
                        {r.area_name} · Slot {r.slot_number}
                      </td>
                      <td data-label="Vehicle">
                        {r.vehicle_plate} ({r.vehicle_type})
                      </td>
                      <td data-label="Expires (PKT)">{formatLocalDateTime(r.expires_at)}</td>
                      <td data-label="Status">
                        <span className={`badge badge-${r.status}`}>{r.status}</span>
                        {r.status === "confirmed" && (
                          <span style={{ marginInlineStart: "0.4rem", fontWeight: 700 }}>
                            {remSec > 0 ? formatCountdown(remSec) : "00:00"}
                          </span>
                        )}
                      </td>
                      <td data-label="Action">
                        {r.status === "confirmed" && remSec > 0 ? (
                          <button
                            type="button"
                            className="btn btn-danger btn-sm"
                            onClick={() => setCancelTarget(r)}
                          >
                            Cancel
                          </button>
                        ) : (
                          "—"
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <ConfirmDialog
        open={Boolean(cancelTarget)}
        title="Cancel reservation?"
        message={
          cancelTarget
            ? `Cancel ${cancelTarget.reference} (${cancelTarget.area_name}, Slot ${cancelTarget.slot_number})?`
            : ""
        }
        confirmLabel="Cancel Reservation"
        cancelLabel="Keep"
        danger
        busy={cancelling}
        onConfirm={handleConfirmCancel}
        onCancel={() => setCancelTarget(null)}
      />
      <TicketModal ticket={selectedTicket} onClose={() => setSelectedTicket(null)} />
    </div>
  );
}
