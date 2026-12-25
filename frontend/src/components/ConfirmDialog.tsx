import { useEffect, useId, useRef } from "react";

interface ConfirmDialogProps {
  open: boolean;
  title: string;
  message: string;
  confirmLabel?: string;
  cancelLabel?: string;
  danger?: boolean;
  busy?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}

export function ConfirmDialog({
  open,
  title,
  message,
  confirmLabel = "Confirm",
  cancelLabel = "Cancel",
  danger = false,
  busy = false,
  onConfirm,
  onCancel,
}: ConfirmDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const titleId = useId();

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (open && !dialog.open) {
      if (typeof dialog.showModal === "function") {
        dialog.showModal();
      } else {
        dialog.setAttribute("open", "");
      }
    } else if (!open && dialog.open) {
      dialog.close();
    }
  }, [open]);

  if (!open) {
    return <dialog ref={dialogRef} className="vpms-dialog" aria-labelledby={titleId} />;
  }

  return (
    <dialog
      ref={dialogRef}
      className="vpms-dialog"
      aria-labelledby={titleId}
      onCancel={(e) => {
        e.preventDefault();
        if (!busy) onCancel();
      }}
    >
      <div className="dialog-body">
        <h1 id={titleId}>{title}</h1>
        <p style={{ margin: 0, color: "var(--text-muted)" }}>{message}</p>
        <div className="dialog-actions">
          <button
            type="button"
            className="btn btn-secondary"
            autoFocus={danger}
            disabled={busy}
            onClick={onCancel}
          >
            {cancelLabel}
          </button>
          <button
            type="button"
            className={`btn ${danger ? "btn-danger" : "btn-primary"}`}
            autoFocus={!danger}
            disabled={busy}
            onClick={onConfirm}
          >
            {busy ? "Processing..." : confirmLabel}
          </button>
        </div>
      </div>
    </dialog>
  );
}
