import "./parking-areas.css";
import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { api, ApiError } from "../../api/client";
import { ConfirmDialog } from "../../components/ConfirmDialog";
import { SlotGrid } from "../../components/SlotGrid";
import type { AreaOut, AreaSlotsResponse, ReservationOut, SlotOut, VehicleOut, VehicleType } from "../../types/vpms";
import { formatCountdown, formatLocalDateTime, formatPKR } from "../../utils/format";
import { useLiveRefresh } from "../../utils/liveSync";

export function DriverDashboardPage() {
  const [vehicles, setVehicles] = useState<VehicleOut[]>([]);
  const [selectedVehicleId, setSelectedVehicleId] = useState<string>("");
  const [searchText, setSearchText] = useState("");
  const [typeFilter, setTypeFilter] = useState<VehicleType | "">("");
  const [areas, setAreas] = useState<AreaOut[]>([]);
  const [selectedAreaSlots, setSelectedAreaSlots] = useState<AreaSlotsResponse | null>(null);
  const [activeReservations, setActiveReservations] = useState<ReservationOut[]>([]);
  const [serverOffsetMs, setServerOffsetMs] = useState(0);
  const [tickNow, setTickNow] = useState(() => Date.now());

  const [loading, setLoading] = useState(true);
  const [busySlotId, setBusySlotId] = useState<number | null>(null);
  const [cancelTarget, setCancelTarget] = useState<ReservationOut | null>(null);
  const [cancelling, setCancelling] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const activeVehicles = useMemo(() => vehicles.filter((v) => v.is_active), [vehicles]);
  const selectedVehicle = useMemo(
    () => activeVehicles.find((v) => String(v.vehicle_id) === selectedVehicleId) ?? null,
    [activeVehicles, selectedVehicleId]
  );

  const loadAll = useCallback(
    async (opts?: {
      q?: string;
      vType?: VehicleType | "";
      keepAreaId?: number;
      backgroundPoll?: boolean;
    }) => {
      const bg = Boolean(opts?.backgroundPoll);
      if (!bg) setError(null);
      try {
        const qVal = opts?.q ?? searchText;
        const vtVal = opts?.vType !== undefined ? opts.vType : typeFilter;
        const [vList, aList, rList] = await Promise.all([
          api.listVehicles(bg),
          api.listAreas({ q: qVal, vehicle_type: vtVal, backgroundPoll: bg }),
          api.listReservations(bg),
        ]);
        setVehicles(vList);
        setAreas(aList);
        const confirmed = rList.filter((r) => r.status === "confirmed");
        setActiveReservations(confirmed);
        if (confirmed[0]?.server_time_utc) {
          setServerOffsetMs(new Date(confirmed[0].server_time_utc).getTime() - Date.now());
        }

        const firstEligible = vList.find((v) => v.is_active && !v.has_live_claim) ?? vList.find((v) => v.is_active);
        setSelectedVehicleId((prev) => {
          if (prev && vList.some((v) => v.is_active && String(v.vehicle_id) === prev)) return prev;
          return firstEligible ? String(firstEligible.vehicle_id) : "";
        });

        const areaIdToRefresh = opts?.keepAreaId ?? selectedAreaSlots?.area.area_id;
        if (areaIdToRefresh && aList.some((a) => a.area_id === areaIdToRefresh)) {
          const grid = await api.getAreaSlots(areaIdToRefresh, vtVal, bg);
          setSelectedAreaSlots(grid);
          setServerOffsetMs(new Date(grid.server_time_utc).getTime() - Date.now());
        } else if (areaIdToRefresh && !aList.some((a) => a.area_id === areaIdToRefresh)) {
          setSelectedAreaSlots(null);
        }
      } catch (err) {
        if (!bg) {
          setError(err instanceof ApiError ? err.message : "Unable to load parking availability.");
        }
      } finally {
        setLoading(false);
      }
    },
    [searchText, typeFilter, selectedAreaSlots?.area.area_id]
  );

  useEffect(() => {
    loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useLiveRefresh(() => {
    loadAll({ backgroundPoll: true });
  }, 5000);

  useEffect(() => {
    if (activeReservations.length === 0) return;
    const id = window.setInterval(() => setTickNow(Date.now()), 1000);
    return () => window.clearInterval(id);
  }, [activeReservations.length]);

  const handleSearch = async (e: FormEvent) => {
    e.preventDefault();
    setLoading(true);
    await loadAll({ q: searchText, vType: typeFilter });
  };

  const handleViewSlots = async (areaId: number) => {
    setError(null);
    try {
      const grid = await api.getAreaSlots(areaId, typeFilter);
      setSelectedAreaSlots(grid);
      setServerOffsetMs(new Date(grid.server_time_utc).getTime() - Date.now());
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load area slots.");
    }
  };

  const handleReserveSlot = async (slot: SlotOut) => {
    if (!selectedVehicle) {
      setError("Register and select an active vehicle before reserving a slot.");
      return;
    }
    setError(null);
    setSuccess(null);
    setBusySlotId(slot.slot_id);
    try {
      const res = await api.createReservation({
        vehicle_id: selectedVehicle.vehicle_id,
        slot_id: slot.slot_id,
      });
      setSuccess(
        `Booking ${res.reference} confirmed for ${res.vehicle_plate} at ${res.area_name} (Slot ${res.slot_number}).`
      );
      await loadAll({ keepAreaId: slot.area_id });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not confirm booking.");
      await loadAll({ keepAreaId: slot.area_id });
    } finally {
      setBusySlotId(null);
    }
  };

  const handleConfirmCancel = async () => {
    if (!cancelTarget) return;
    setCancelling(true);
    setError(null);
    try {
      const cancelled = await api.cancelReservation(cancelTarget.reservation_id);
      setSuccess(`Reservation ${cancelled.reference} cancelled and slot ${cancelled.slot_number} released.`);
      setCancelTarget(null);
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not cancel reservation.");
      setCancelTarget(null);
      await loadAll();
    } finally {
      setCancelling(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Find Parking &amp; Reserve</h1>
          <p className="page-subtitle">
            Search active parking areas, check live rates and availability, and place an immediate hold.
          </p>
        </div>
        <button type="button" className="btn btn-secondary" onClick={() => loadAll()}>
          Refresh Live Availability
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

      {activeReservations.length > 0 && (
        <section className="card" aria-label="Active reservation hold">
          <h2>Active Reservation Hold</h2>
          {activeReservations.map((res) => {
            const remSec = Math.max(
              0,
              Math.floor((new Date(res.expires_at).getTime() - (tickNow + serverOffsetMs)) / 1000)
            );
            return (
              <div
                key={res.reservation_id}
                style={{
                  display: "flex",
                  flexWrap: "wrap",
                  justifyContent: "space-between",
                  alignItems: "center",
                  gap: "0.75rem",
                  padding: "0.75rem",
                  background: "var(--warn-soft)",
                  border: "1px solid var(--tone-11)",
                  borderRadius: "8px",
                }}
              >
                <div>
                  <strong>{res.reference}</strong> &middot; {res.area_name} · Slot{" "}
                  <strong>{res.slot_number}</strong> · Plate <strong>{res.vehicle_plate}</strong>
                  <div className="field-hint">
                    Expires at {formatLocalDateTime(res.expires_at)} (Asia/Karachi)
                  </div>
                </div>
                <div className="btn-row">
                  <span className="countdown-box" aria-live="off">
                    {remSec > 0 ? `Hold: ${formatCountdown(remSec)}` : "Expired — Refresh"}
                  </span>
                  <button
                    type="button"
                    className="btn btn-danger btn-sm"
                    onClick={() => setCancelTarget(res)}
                  >
                    Cancel Hold
                  </button>
                </div>
              </div>
            );
          })}
        </section>
      )}

      <section className="card">
        <h2>1. Select Your Vehicle &amp; Search Parking</h2>
        {activeVehicles.length === 0 ? (
          <div className="alert alert-info">
            You have no active vehicles registered yet.{" "}
            <Link to="/driver/vehicles">Register a vehicle first</Link> to place a reservation.
          </div>
        ) : null}

        <search>
          <form className="form-inline" onSubmit={handleSearch}>
            <div className="field" style={{ flex: "1 1 200px" }}>
              <label htmlFor="drv-vehicle">Vehicle to park</label>
              <select
                id="drv-vehicle"
                value={selectedVehicleId}
                onChange={(e) => {
                  const vid = e.target.value;
                  setSelectedVehicleId(vid);
                  const found = activeVehicles.find((v) => String(v.vehicle_id) === vid);
                  if (found) setTypeFilter(found.vehicle_type);
                }}
              >
                {activeVehicles.length === 0 && <option value="">No active vehicles</option>}
                {activeVehicles.map((v) => (
                  <option key={v.vehicle_id} value={v.vehicle_id}>
                    {v.plate_display} — {v.vehicle_type === "car" ? "Car" : "Motorcycle"}
                    {v.has_live_claim ? " (In use)" : ""}
                  </option>
                ))}
              </select>
            </div>

            <div className="field" style={{ flex: "1 1 200px" }}>
              <label htmlFor="drv-search">Area name or location</label>
              <input
                id="drv-search"
                type="search"
                placeholder="e.g., Central Parking or F-6"
                value={searchText}
                onChange={(e) => setSearchText(e.target.value)}
              />
            </div>

            <div className="field" style={{ flex: "0 1 170px" }}>
              <label htmlFor="drv-type">Slot vehicle type</label>
              <select
                id="drv-type"
                value={typeFilter}
                onChange={(e) => setTypeFilter(e.target.value as VehicleType | "")}
              >
                <option value="">All types</option>
                <option value="car">Car</option>
                <option value="motorcycle">Motorcycle</option>
              </select>
            </div>

            <button type="submit" className="btn btn-primary" disabled={loading}>
              Search Areas
            </button>
          </form>
        </search>
      </section>

      <section className="card">
        <h2>2. Active Parking Areas</h2>
        {loading ? (
          <p className="field-hint">Loading live availability…</p>
        ) : areas.length === 0 ? (
          <div className="empty-state">No active parking areas match your search criteria.</div>
        ) : (
          <div className="grid-2 search-results">
            {areas.map((area) => {
              const isSelected = selectedAreaSlots?.area.area_id === area.area_id;
              const c = area.counts;
              const states = ["available", "reserved", "occupied", "inactive"] as const;
              return (
                <article key={area.area_id} className="parking-pass" data-selected={isSelected}>
                  <div className="pass-place">
                    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
                      <path d="M20 10c0 5-8 12-8 12S4 15 4 10a8 8 0 1 1 16 0Z"/>
                      <circle cx="12" cy="10" r="2.7"/>
                    </svg>
                    <div>
                      <h3>{area.name}</h3>
                      <span>{area.location}</span>
                    </div>
                    <strong>{formatPKR(area.current_hourly_rate)}<small>/hr</small></strong>
                  </div>
                  <div className="pass-count">
                    {c.total ? <b>{c.available} of {c.total} available</b> : <b className="no-slots">No slots configured</b>}
                    {c.total > 0 && (
                      <span>
                        {c.available_car} {c.available_car === 1 ? "car" : "cars"} &middot;{" "}
                        {c.available_motorcycle} {c.available_motorcycle === 1 ? "motorcycle" : "motorcycles"}
                      </span>
                    )}
                  </div>
                  <div className="pass-bays" aria-hidden="true">
                    {states.map(state => c[state] > 0 && (
                      <div key={state} className={state} style={{flexGrow: c[state]}}>
                        {Array.from({length: c.total <= 20 ? c[state] : 1}, (_, i) => <i key={i}/>)}
                      </div>
                    ))}
                  </div>
                  <div className="pass-key">
                    {states.slice(1).map(state => <span key={state} className={state}>{state} {c[state]}</span>)}
                  </div>
                  <div className="pass-end">
                    {isSelected && <strong>Selected</strong>}
                    <button
                      type="button"
                      className={isSelected ? "btn btn-primary" : "btn btn-secondary"}
                      aria-label={`${isSelected ? "Refresh Slots" : "View Slots"} for ${area.name}`}
                      onClick={() => handleViewSlots(area.area_id)}
                    >
                      {isSelected ? "Refresh Slots" : "View Slots"}
                      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
                        <path d={isSelected ? "M20 10a8 8 0 1 0-1 7M20 4v6h-6" : "M4 12h16m-6-6 6 6-6 6"}/>
                      </svg>
                    </button>
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </section>

      {selectedAreaSlots && (
        <section className="card">
          <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: "0.5rem", marginBottom: "0.75rem" }}>
            <div>
              <h2 style={{ margin: 0 }}>
                3. Slots at {selectedAreaSlots.area.name} ({formatPKR(selectedAreaSlots.area.current_hourly_rate)}/hr)
              </h2>
              <p className="field-hint" style={{ margin: "0.2rem 0 0" }}>
                {selectedVehicle
                  ? `Showing reserve buttons for available ${selectedVehicle.vehicle_type} slots matching ${selectedVehicle.plate_normalized}.`
                  : "Select an eligible active vehicle above to reserve a slot."}
              </p>
            </div>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => handleViewSlots(selectedAreaSlots.area.area_id)}
            >
              Refresh Grid
            </button>
          </div>
          <SlotGrid
            slots={selectedAreaSlots.slots}
            actionLabel="Reserve Slot"
            busySlotId={busySlotId}
            canActOnSlot={(slot) =>
              Boolean(
                selectedVehicle &&
                  !selectedVehicle.has_live_claim &&
                  slot.status === "available" &&
                  slot.vehicle_type === selectedVehicle.vehicle_type
              )
            }
            onSlotAction={handleReserveSlot}
          />
        </section>
      )}

      <ConfirmDialog
        open={Boolean(cancelTarget)}
        title="Cancel reservation hold?"
        message={
          cancelTarget
            ? `Cancel booking ${cancelTarget.reference} for slot ${cancelTarget.slot_number} at ${cancelTarget.area_name}? The slot will immediately become available to other drivers.`
            : ""
        }
        confirmLabel="Cancel Reservation"
        cancelLabel="Keep Hold"
        danger
        busy={cancelling}
        onConfirm={handleConfirmCancel}
        onCancel={() => setCancelTarget(null)}
      />
    </div>
  );
}
