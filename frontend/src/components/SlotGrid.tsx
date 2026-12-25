import type { SlotOut } from "../types/vpms";

interface SlotGridProps {
  slots: SlotOut[];
  actionLabel?: string;
  canActOnSlot?: (slot: SlotOut) => boolean;
  onSlotAction?: (slot: SlotOut) => void;
  busySlotId?: number | null;
  renderFooter?: (slot: SlotOut) => React.ReactNode;
}

const STATUS_LABELS: Record<string, string> = {
  available: "Available",
  reserved: "Reserved",
  occupied: "Occupied",
  inactive: "Inactive",
};

export function SlotGrid({
  slots,
  actionLabel,
  canActOnSlot,
  onSlotAction,
  busySlotId,
  renderFooter,
}: SlotGridProps) {
  if (slots.length === 0) {
    return <div className="empty-state">No parking slots match the selected filter.</div>;
  }

  return (
    <div className="slot-grid" role="list" aria-label="Parking slots">
      {slots.map((slot) => {
        const actionable = Boolean(onSlotAction && canActOnSlot && canActOnSlot(slot));
        return (
          <div key={slot.slot_id} role="listitem" className={`slot-tile status-${slot.status}`}>
            <div className="slot-number">
              <span>{slot.slot_number}</span>
              <span className={`badge badge-${slot.status}`}>{STATUS_LABELS[slot.status] ?? slot.status}</span>
            </div>
            <div className="vehicle-line">
              <svg aria-hidden="true" width="27" height="22" viewBox="0 0 32 22" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round">
                <path d={slot.vehicle_type === "car" ? "M3 17V9l4-6h18l4 6v8z M3 10h26 M6 14h5m10 0h5 M6 17v4m20-4v4" : "M10 15a4 4 0 1 1-8 0 4 4 0 1 1 8 0 M30 15a4 4 0 1 1-8 0 4 4 0 1 1 8 0 M6 15l6-8h9l-6 8H6 M26 15L20 3h-4 M12 7H5"}/>
              </svg> <strong>{slot.vehicle_type === "car" ? "Car" : "Motorcycle"}</strong>
            </div>
            {slot.claimed_plate && (
              <div className="slot-meta">
                Plate: <strong>{slot.claimed_plate}</strong>
              </div>
            )}
            {actionable && onSlotAction && (
              <button
                type="button"
                className="btn btn-primary btn-sm"
                disabled={busySlotId === slot.slot_id}
                onClick={() => onSlotAction(slot)}
              >
                {busySlotId === slot.slot_id ? "Working..." : actionLabel ?? "Select"}
              </button>
            )}
            {renderFooter && renderFooter(slot)}
          </div>
        );
      })}
    </div>
  );
}
