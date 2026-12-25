import { useEffect, useId, useRef } from "react";
import type { TicketOut } from "../types/vpms";
import { formatDuration, formatLocalDateTime, formatPKR } from "../utils/format";

interface TicketModalProps {
  ticket: TicketOut | null;
  onClose: () => void;
}

export function TicketModal({ ticket, onClose }: TicketModalProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const titleId = useId();

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (ticket && !dialog.open) {
      if (typeof dialog.showModal === "function") dialog.showModal();
      else dialog.setAttribute("open", "");
    } else if (!ticket && dialog.open) {
      dialog.close();
    }
  }, [ticket]);

  return (
    <dialog
      ref={dialogRef}
      className="vpms-dialog"
      aria-labelledby={titleId}
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
    >
      {ticket && (
        <div className="dialog-body">
          <h1 id={titleId}>Parking Ticket — {ticket.reference}</h1>
          <div className="slip-box">
            <div className="slip-row">
              <strong>Ticket Reference</strong>
              <span>{ticket.reference}</span>
            </div>
            <div className="slip-row">
              <strong>Status</strong>
              <span className={`badge badge-${ticket.status}`}>{ticket.status.replace("_", " ")}</span>
            </div>
            <div className="slip-row">
              <strong>Parking Area</strong>
              <span>
                {ticket.area_name} ({ticket.area_location})
              </span>
            </div>
            <div className="slip-row">
              <strong>Assigned Slot</strong>
              <span>
                {ticket.slot_number} ({ticket.vehicle_type})
              </span>
            </div>
            <div className="slip-row">
              <strong>Vehicle Plate</strong>
              <span>{ticket.vehicle_plate}</span>
            </div>
            {ticket.reservation_reference && (
              <div className="slip-row">
                <strong>Reservation</strong>
                <span>{ticket.reservation_reference}</span>
              </div>
            )}
            <div className="slip-row">
              <strong>Saved Hourly Rate</strong>
              <span>{formatPKR(ticket.hourly_rate_snapshot)}/hr</span>
            </div>
            <div className="slip-row">
              <strong>Entry Time (PKT)</strong>
              <span>{formatLocalDateTime(ticket.entry_time)}</span>
            </div>
            {ticket.checkout_time && (
              <>
                <div className="slip-row">
                  <strong>Checkout Time (PKT)</strong>
                  <span>{formatLocalDateTime(ticket.checkout_time)}</span>
                </div>
                <div className="slip-row">
                  <strong>Duration / Billed</strong>
                  <span>
                    {formatDuration(ticket.duration_seconds)} — {ticket.billed_hours ?? 0} started hr(s)
                  </span>
                </div>
                <div className="slip-row">
                  <strong>Calculated Fee</strong>
                  <strong>{formatPKR(ticket.fee_amount)}</strong>
                </div>
              </>
            )}
          </div>
          <div className="dialog-actions">
            <button type="button" className="btn btn-secondary" onClick={() => window.print()}>
              Print Ticket
            </button>
            <button type="button" className="btn btn-primary" autoFocus onClick={onClose}>
              Close
            </button>
          </div>
        </div>
      )}
    </dialog>
  );
}
