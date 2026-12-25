import { useEffect, useId, useRef } from "react";
import type { ReceiptOut } from "../types/vpms";
import { formatDuration, formatLocalDateTime, formatPKR } from "../utils/format";

interface ReceiptModalProps {
  receipt: ReceiptOut | null;
  onClose: () => void;
}

export function ReceiptModal({ receipt, onClose }: ReceiptModalProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const titleId = useId();

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (receipt && !dialog.open) {
      if (typeof dialog.showModal === "function") dialog.showModal();
      else dialog.setAttribute("open", "");
    } else if (!receipt && dialog.open) {
      dialog.close();
    }
  }, [receipt]);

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
      {receipt && (
        <div className="dialog-body">
          <h1 id={titleId}>Payment Receipt — {receipt.ticket_reference}</h1>
          <div className="slip-box">
            <div className="slip-row">
              <strong>Ticket Reference</strong>
              <span>{receipt.ticket_reference}</span>
            </div>
            <div className="slip-row">
              <strong>Parking Area</strong>
              <span>
                {receipt.area_name} ({receipt.area_location})
              </span>
            </div>
            <div className="slip-row">
              <strong>Slot / Vehicle</strong>
              <span>
                {receipt.slot_number} — {receipt.vehicle_plate} ({receipt.vehicle_type})
              </span>
            </div>
            <div className="slip-row">
              <strong>Entry Time (PKT)</strong>
              <span>{formatLocalDateTime(receipt.entry_time)}</span>
            </div>
            <div className="slip-row">
              <strong>Checkout Time (PKT)</strong>
              <span>{formatLocalDateTime(receipt.checkout_time)}</span>
            </div>
            <div className="slip-row">
              <strong>Duration &amp; Rate</strong>
              <span>
                {formatDuration(receipt.duration_seconds)} ({receipt.billed_hours} hr ×{" "}
                {formatPKR(receipt.hourly_rate_snapshot)})
              </span>
            </div>
            <div className="slip-row">
              <strong>Payment Method</strong>
              <span className="badge badge-completed">{receipt.payment_method_label}</span>
            </div>
            {receipt.local_reference && (
              <div className="slip-row">
                <strong>Local Reference</strong>
                <span>{receipt.local_reference}</span>
              </div>
            )}
            <div className="slip-row">
              <strong>Amount Paid</strong>
              <strong>{formatPKR(receipt.amount_paid)}</strong>
            </div>
            <div className="slip-row">
              <strong>Paid At (PKT)</strong>
              <span>{formatLocalDateTime(receipt.paid_at)}</span>
            </div>
            <div className="slip-row">
              <strong>Recorded By</strong>
              <span>{receipt.recorded_by_name}</span>
            </div>
          </div>
          <div className="dialog-actions">
            <button type="button" className="btn btn-secondary" onClick={() => window.print()}>
              Print Receipt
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
