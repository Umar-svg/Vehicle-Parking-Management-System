import { useEffect, useState } from "react";
import { api, ApiError } from "../../api/client";
import { ReceiptModal } from "../../components/ReceiptModal";
import { TicketModal } from "../../components/TicketModal";
import type { ReceiptOut, TicketOut } from "../../types/vpms";
import { formatDuration, formatLocalDateTime, formatPKR } from "../../utils/format";

export function DriverHistoryPage() {
  const [sessions, setSessions] = useState<TicketOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [ticketModal, setTicketModal] = useState<TicketOut | null>(null);
  const [receiptModal, setReceiptModal] = useState<ReceiptOut | null>(null);

  useEffect(() => {
    api
      .driverHistory()
      .then(setSessions)
      .catch((err) => setError(err instanceof ApiError ? err.message : "Failed to load history."))
      .finally(() => setLoading(false));
  }, []);

  const openReceipt = async (sessionId: number) => {
    setError(null);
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
          <h1>Parking History &amp; Receipts</h1>
          <p className="page-subtitle">
            Historical ticket, hourly rate, duration, and payment details are preserved permanently.
          </p>
        </div>
      </div>

      {error && (
        <div className="alert alert-error" role="alert">
          {error}
        </div>
      )}

      <section className="card">
        {loading ? (
          <p className="field-hint">Loading parking history...</p>
        ) : sessions.length === 0 ? (
          <div className="empty-state">No parking sessions recorded yet.</div>
        ) : (
          <div className="table-wrapper" tabIndex={0} role="region" aria-labelledby="hist-cap">
            <table className="data-table">
              <caption id="hist-cap">Your parking sessions</caption>
              <thead>
                <tr>
                  <th scope="col">Ticket</th>
                  <th scope="col">Area / Slot</th>
                  <th scope="col">Plate</th>
                  <th scope="col">Entry (PKT)</th>
                  <th scope="col">Duration</th>
                  <th scope="col">Fee</th>
                  <th scope="col">Status</th>
                  <th scope="col">Documents</th>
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
                    <td data-label="Documents">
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

      <TicketModal ticket={ticketModal} onClose={() => setTicketModal(null)} />
      <ReceiptModal receipt={receiptModal} onClose={() => setReceiptModal(null)} />
    </div>
  );
}
