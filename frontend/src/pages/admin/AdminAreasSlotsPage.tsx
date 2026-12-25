import { FormEvent, useCallback, useEffect, useState } from "react";
import { api, ApiError } from "../../api/client";
import { ConfirmDialog } from "../../components/ConfirmDialog";
import { SlotGrid } from "../../components/SlotGrid";
import type { AreaOut, AreaSlotsResponse, SlotOut, VehicleType } from "../../types/vpms";
import { formatPKR } from "../../utils/format";

export function AdminAreasSlotsPage() {
  const [areas, setAreas] = useState<AreaOut[]>([]);
  const [selectedAreaId, setSelectedAreaId] = useState<number | null>(null);
  const [grid, setGrid] = useState<AreaSlotsResponse | null>(null);

  // Create area form
  const [areaName, setAreaName] = useState("");
  const [areaLoc, setAreaLoc] = useState("");
  const [areaRate, setAreaRate] = useState("100.00");

  // Edit area & rate form
  const [editName, setEditName] = useState("");
  const [editLoc, setEditLoc] = useState("");
  const [newRate, setNewRate] = useState("");

  // Create slot form
  const [slotNum, setSlotNum] = useState("");
  const [slotType, setSlotType] = useState<VehicleType>("car");

  // Edit slot inline
  const [editingSlot, setEditingSlot] = useState<SlotOut | null>(null);
  const [editSlotNum, setEditSlotNum] = useState("");
  const [editSlotType, setEditSlotType] = useState<VehicleType>("car");

  // Confirmation dialogs
  const [confirmAction, setConfirmAction] = useState<{
    title: string;
    message: string;
    danger: boolean;
    run: () => Promise<void>;
  } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const loadAreas = useCallback(
    async (keepId?: number) => {
      try {
        const list = await api.listAreas();
        setAreas(list);
        const targetId =
          keepId ??
          (selectedAreaId && list.some((a) => a.area_id === selectedAreaId)
            ? selectedAreaId
            : list[0]?.area_id ?? null);
        setSelectedAreaId(targetId);
        if (targetId !== null) {
          const g = await api.getAreaSlots(targetId);
          setGrid(g);
          setEditName(g.area.name);
          setEditLoc(g.area.location);
          setNewRate(Number(g.area.current_hourly_rate).toFixed(2));
        } else {
          setGrid(null);
        }
      } catch (err) {
        setError(err instanceof ApiError ? err.message : "Failed to load areas.");
      }
    },
    [selectedAreaId]
  );

  useEffect(() => {
    loadAreas();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleCreateArea = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    setBusy(true);
    try {
      const created = await api.adminCreateArea({
        name: areaName,
        location: areaLoc,
        hourly_rate: areaRate,
      });
      setSuccess(`Created parking area "${created.name}" at ${formatPKR(created.current_hourly_rate)}/hr.`);
      setAreaName("");
      setAreaLoc("");
      setAreaRate("100.00");
      await loadAreas(created.area_id);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not create parking area.");
    } finally {
      setBusy(false);
    }
  };

  const handleUpdateArea = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedAreaId) return;
    setError(null);
    setSuccess(null);
    setBusy(true);
    try {
      await api.adminUpdateArea(selectedAreaId, { name: editName, location: editLoc });
      setSuccess("Updated area details. Historical tickets retain original area snapshots.");
      await loadAreas(selectedAreaId);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not update area.");
    } finally {
      setBusy(false);
    }
  };

  const handleUpdateRate = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedAreaId) return;
    setError(null);
    setSuccess(null);
    setBusy(true);
    try {
      const updated = await api.adminUpdateAreaRate(selectedAreaId, newRate);
      setSuccess(
        `Hourly rate updated to ${formatPKR(updated.current_hourly_rate)}/hr for future entries. Open sessions keep their entry rate.`
      );
      await loadAreas(selectedAreaId);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not update hourly rate.");
    } finally {
      setBusy(false);
    }
  };

  const handleCreateSlot = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedAreaId) return;
    setError(null);
    setSuccess(null);
    setBusy(true);
    try {
      const created = await api.adminCreateSlot(selectedAreaId, {
        slot_number: slotNum,
        vehicle_type: slotType,
      });
      setSuccess(`Added ${created.vehicle_type} slot ${created.slot_number}.`);
      setSlotNum("");
      await loadAreas(selectedAreaId);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not create slot.");
    } finally {
      setBusy(false);
    }
  };

  const handleSaveSlotEdit = async (e: FormEvent) => {
    e.preventDefault();
    if (!editingSlot || !selectedAreaId) return;
    setError(null);
    setSuccess(null);
    setBusy(true);
    try {
      await api.adminUpdateSlot(editingSlot.slot_id, {
        slot_number: editSlotNum,
        vehicle_type: editSlotType,
      });
      setSuccess(`Updated slot ${editSlotNum.toUpperCase()}.`);
      setEditingSlot(null);
      await loadAreas(selectedAreaId);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not update slot.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Areas, Hourly Rates &amp; Slots</h1>
          <p className="page-subtitle">
            Configure parking areas, nonnegative hourly rates, and Car/Motorcycle slots. Deactivation is guarded against
            live bookings and sessions.
          </p>
        </div>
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

      <section className="card">
        <h2>Create New Parking Area</h2>
        <form className="form-inline" onSubmit={handleCreateArea}>
          <div className="field" style={{ flex: "1 1 180px" }}>
            <label htmlFor="new-area-name">Area name *</label>
            <input
              id="new-area-name"
              type="text"
              required
              minLength={2}
              value={areaName}
              onChange={(e) => setAreaName(e.target.value)}
            />
          </div>
          <div className="field" style={{ flex: "1 1 220px" }}>
            <label htmlFor="new-area-loc">Location *</label>
            <input
              id="new-area-loc"
              type="text"
              required
              minLength={2}
              value={areaLoc}
              onChange={(e) => setAreaLoc(e.target.value)}
            />
          </div>
          <div className="field" style={{ flex: "0 1 150px" }}>
            <label htmlFor="new-area-rate">Hourly rate (PKR) *</label>
            <input
              id="new-area-rate"
              type="number"
              step="0.01"
              min="0"
              required
              value={areaRate}
              onChange={(e) => setAreaRate(e.target.value)}
            />
          </div>
          <button type="submit" className="btn btn-primary" disabled={busy}>
            Create Area
          </button>
        </form>
      </section>

      {areas.length > 0 && grid && (
        <>
          <section className="card">
            <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: "0.75rem", marginBottom: "1rem" }}>
              <div className="field" style={{ minWidth: "240px" }}>
                <label htmlFor="sel-area">Select area to configure</label>
                <select
                  id="sel-area"
                  value={selectedAreaId ?? ""}
                  onChange={(e) => loadAreas(Number(e.target.value))}
                >
                  {areas.map((a) => (
                    <option key={a.area_id} value={a.area_id}>
                      {a.name} ({a.is_active ? "Active" : "Inactive"}) — {formatPKR(a.current_hourly_rate)}/hr
                    </option>
                  ))}
                </select>
              </div>
              <div className="btn-row" style={{ alignSelf: "flex-end" }}>
                <button
                  type="button"
                  className={`btn btn-sm ${grid.area.is_active ? "btn-danger" : "btn-success"}`}
                  onClick={() =>
                    setConfirmAction({
                      title: grid.area.is_active ? "Deactivate parking area?" : "Activate parking area?",
                      message: grid.area.is_active
                        ? `Deactivate "${grid.area.name}"? This is only permitted when no live bookings or parking sessions exist.`
                        : `Reactivate "${grid.area.name}" so drivers and attendants can use its active slots?`,
                      danger: grid.area.is_active,
                      run: async () => {
                        await api.adminToggleAreaStatus(grid.area.area_id, !grid.area.is_active);
                        setSuccess(
                          `Area "${grid.area.name}" is now ${!grid.area.is_active ? "active" : "inactive"}.`
                        );
                        await loadAreas(grid.area.area_id);
                      },
                    })
                  }
                >
                  {grid.area.is_active ? "Deactivate Area" : "Reactivate Area"}
                </button>
              </div>
            </div>

            <div className="grid-2">
              <form className="form-stack" onSubmit={handleUpdateArea}>
                <h3>Area Details</h3>
                <div className="field">
                  <label htmlFor="edit-area-name">Name *</label>
                  <input
                    id="edit-area-name"
                    type="text"
                    required
                    value={editName}
                    onChange={(e) => setEditName(e.target.value)}
                  />
                </div>
                <div className="field">
                  <label htmlFor="edit-area-loc">Location *</label>
                  <input
                    id="edit-area-loc"
                    type="text"
                    required
                    value={editLoc}
                    onChange={(e) => setEditLoc(e.target.value)}
                  />
                </div>
                <button type="submit" className="btn btn-secondary" disabled={busy}>
                  Save Area Details
                </button>
              </form>

              <form className="form-stack" onSubmit={handleUpdateRate}>
                <h3>Hourly Rate Configuration</h3>
                <div className="field">
                  <label htmlFor="edit-rate">New hourly rate (PKR, nonnegative) *</label>
                  <input
                    id="edit-rate"
                    type="number"
                    step="0.01"
                    min="0"
                    required
                    value={newRate}
                    onChange={(e) => setNewRate(e.target.value)}
                  />
                  <span className="field-hint">
                    Current rate: {formatPKR(grid.area.current_hourly_rate)}/hr. Changes apply only to future entries.
                  </span>
                </div>
                <button type="submit" className="btn btn-primary" disabled={busy}>
                  Update Hourly Rate
                </button>
              </form>
            </div>
          </section>

          <section className="card">
            <h2>Manage Slots in {grid.area.name}</h2>
            <form className="form-inline" style={{ marginBottom: "1rem" }} onSubmit={handleCreateSlot}>
              <div className="field">
                <label htmlFor="slot-num">Slot number *</label>
                <input
                  id="slot-num"
                  type="text"
                  required
                  placeholder="e.g., A-05"
                  value={slotNum}
                  onChange={(e) => setSlotNum(e.target.value)}
                />
              </div>
              <div className="field">
                <label htmlFor="slot-type">Vehicle type *</label>
                <select
                  id="slot-type"
                  value={slotType}
                  onChange={(e) => setSlotType(e.target.value as VehicleType)}
                >
                  <option value="car">Car</option>
                  <option value="motorcycle">Motorcycle</option>
                </select>
              </div>
              <button type="submit" className="btn btn-primary" disabled={busy}>
                Add Slot
              </button>
            </form>

            {editingSlot && (
              <form
                className="form-inline slot-editor"
                style={{ background: "var(--surface-muted)" }}
                onSubmit={handleSaveSlotEdit}
              >
                <div className="field">
                  <label htmlFor="ed-slot-num">Edit slot number</label>
                  <input
                    id="ed-slot-num"
                    type="text"
                    required
                    value={editSlotNum}
                    onChange={(e) => setEditSlotNum(e.target.value)}
                  />
                </div>
                <div className="field">
                  <label htmlFor="ed-slot-type">Vehicle type</label>
                  <select
                    id="ed-slot-type"
                    value={editSlotType}
                    onChange={(e) => setEditSlotType(e.target.value as VehicleType)}
                  >
                    <option value="car">Car</option>
                    <option value="motorcycle">Motorcycle</option>
                  </select>
                </div>
                <button type="submit" className="btn btn-primary btn-sm" disabled={busy}>
                  Save Slot
                </button>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => setEditingSlot(null)}
                >
                  Cancel
                </button>
              </form>
            )}

            <SlotGrid
              slots={grid.slots}
              renderFooter={(slot) => {
                const claimed = slot.status === "reserved" || slot.status === "occupied";
                return (
                  <div className="btn-row" style={{ marginTop: "0.25rem" }}>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      disabled={claimed}
                      onClick={() => {
                        setEditingSlot(slot);
                        setEditSlotNum(slot.slot_number);
                        setEditSlotType(slot.vehicle_type);
                      }}
                    >
                      Edit
                    </button>
                    <button
                      type="button"
                      className={`btn btn-sm ${slot.is_active ? "btn-danger" : "btn-success"}`}
                      disabled={claimed && slot.is_active}
                      onClick={() =>
                        setConfirmAction({
                          title: slot.is_active ? `Deactivate slot ${slot.slot_number}?` : `Reactivate slot ${slot.slot_number}?`,
                          message: slot.is_active
                            ? `Mark slot ${slot.slot_number} inactive? Unclaimed slots only.`
                            : `Reactivate slot ${slot.slot_number}? Parent area must be active.`,
                          danger: slot.is_active,
                          run: async () => {
                            await api.adminToggleSlotStatus(slot.slot_id, !slot.is_active);
                            setSuccess(
                              `Slot ${slot.slot_number} is now ${!slot.is_active ? "active" : "inactive"}.`
                            );
                            await loadAreas(grid.area.area_id);
                          },
                        })
                      }
                    >
                      {slot.is_active ? "Deactivate" : "Reactivate"}
                    </button>
                  </div>
                );
              }}
            />
          </section>
        </>
      )}

      <ConfirmDialog
        open={Boolean(confirmAction)}
        title={confirmAction?.title ?? ""}
        message={confirmAction?.message ?? ""}
        danger={confirmAction?.danger}
        busy={busy}
        onCancel={() => setConfirmAction(null)}
        onConfirm={async () => {
          if (!confirmAction) return;
          setBusy(true);
          setError(null);
          setSuccess(null);
          try {
            await confirmAction.run();
          } catch (err) {
            setError(err instanceof ApiError ? err.message : "Action could not be completed.");
          } finally {
            setBusy(false);
            setConfirmAction(null);
          }
        }}
      />
    </div>
  );
}
