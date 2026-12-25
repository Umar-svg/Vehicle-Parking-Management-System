import { FormEvent, useCallback, useEffect, useState } from "react";
import { api, ApiError } from "../../api/client";
import { ConfirmDialog } from "../../components/ConfirmDialog";
import type { VehicleOut, VehicleType } from "../../types/vpms";
import { normalizePlatePreview } from "../../utils/format";

export function DriverVehiclesPage() {
  const [vehicles, setVehicles] = useState<VehicleOut[]>([]);
  const [plate, setPlate] = useState("");
  const [vehicleType, setVehicleType] = useState<VehicleType>("car");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [toggleTarget, setToggleTarget] = useState<VehicleOut | null>(null);
  const [toggling, setToggling] = useState(false);

  const load = useCallback(async () => {
    try {
      setVehicles(await api.listVehicles());
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load vehicles.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const handleAdd = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    setSaving(true);
    try {
      const created = await api.createVehicle({
        plate_display: plate,
        vehicle_type: vehicleType,
      });
      setSuccess(`Registered ${created.plate_display} (normalized: ${created.plate_normalized}).`);
      setPlate("");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not register vehicle.");
    } finally {
      setSaving(false);
    }
  };

  const handleChangeType = async (v: VehicleOut, nextType: VehicleType) => {
    setError(null);
    setSuccess(null);
    try {
      await api.updateVehicle(v.vehicle_id, { vehicle_type: nextType });
      setSuccess(`Updated ${v.plate_normalized} type to ${nextType}.`);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not update vehicle.");
      await load();
    }
  };

  const handleConfirmToggle = async () => {
    if (!toggleTarget) return;
    setToggling(true);
    setError(null);
    setSuccess(null);
    try {
      if (toggleTarget.is_active) {
        await api.deactivateVehicle(toggleTarget.vehicle_id);
        setSuccess(`Deactivated vehicle ${toggleTarget.plate_normalized}.`);
      } else {
        await api.reactivateVehicle(toggleTarget.vehicle_id);
        setSuccess(`Reactivated vehicle ${toggleTarget.plate_normalized}.`);
      }
      setToggleTarget(null);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not update vehicle status.");
      setToggleTarget(null);
      await load();
    } finally {
      setToggling(false);
    }
  };

  const normalized = normalizePlatePreview(plate);

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>My Vehicles</h1>
          <p className="page-subtitle">
            Register vehicles by unique plate. Plates like ABC-123 and ABC123 normalize to the same identity.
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
        <h2>Register a Vehicle</h2>
        <form className="form-inline" onSubmit={handleAdd}>
          <div className="field" style={{ flex: "1 1 220px" }}>
            <label htmlFor="veh-plate">Registration plate *</label>
            <input
              id="veh-plate"
              type="text"
              required
              minLength={2}
              maxLength={32}
              placeholder="e.g., ABC-123"
              aria-describedby="plate-norm-hint"
              value={plate}
              onChange={(e) => setPlate(e.target.value)}
            />
            <span id="plate-norm-hint" className="field-hint">
              Normalized ID: <strong>{normalized || "—"}</strong>
            </span>
          </div>

          <fieldset className="radio-group">
            <legend>Vehicle type *</legend>
            <label className="radio-option">
              <input
                type="radio"
                name="vehicle_type"
                value="car"
                checked={vehicleType === "car"}
                onChange={() => setVehicleType("car")}
              />
              Car
            </label>
            <label className="radio-option">
              <input
                type="radio"
                name="vehicle_type"
                value="motorcycle"
                checked={vehicleType === "motorcycle"}
                onChange={() => setVehicleType("motorcycle")}
              />
              Motorcycle
            </label>
          </fieldset>

          <button type="submit" className="btn btn-primary" disabled={saving}>
            {saving ? "Adding..." : "Add Vehicle"}
          </button>
        </form>
      </section>

      <section className="card">
        <h2>Registered Vehicles</h2>
        {loading ? (
          <p className="field-hint">Loading vehicles...</p>
        ) : vehicles.length === 0 ? (
          <div className="empty-state">No vehicles registered yet.</div>
        ) : (
          <div className="table-wrapper" tabIndex={0} role="region" aria-labelledby="veh-table-cap">
            <table className="data-table">
              <caption id="veh-table-cap">Your registered vehicles</caption>
              <thead>
                <tr>
                  <th scope="col">Plate</th>
                  <th scope="col">Normalized</th>
                  <th scope="col">Type</th>
                  <th scope="col">Status</th>
                  <th scope="col">Actions</th>
                </tr>
              </thead>
              <tbody>
                {vehicles.map((v) => (
                  <tr key={v.vehicle_id}>
                    <th scope="row">{v.plate_display}</th>
                    <td data-label="Normalized">{v.plate_normalized}</td>
                    <td data-label="Type">
                      <select
                        aria-label={`Vehicle type for ${v.plate_normalized}`}
                        value={v.vehicle_type}
                        disabled={v.has_live_claim}
                        onChange={(e) => handleChangeType(v, e.target.value as VehicleType)}
                      >
                        <option value="car">Car</option>
                        <option value="motorcycle">Motorcycle</option>
                      </select>
                    </td>
                    <td data-label="Status">
                      {v.has_live_claim ? (
                        <span className="badge badge-reserved">Live Booking / Parked</span>
                      ) : v.is_active ? (
                        <span className="badge badge-available">Active</span>
                      ) : (
                        <span className="badge badge-inactive">Inactive</span>
                      )}
                    </td>
                    <td data-label="Actions">
                      <button
                        type="button"
                        className={`btn btn-sm ${v.is_active ? "btn-secondary" : "btn-primary"}`}
                        disabled={v.has_live_claim && v.is_active}
                        onClick={() => setToggleTarget(v)}
                      >
                        {v.is_active ? "Deactivate" : "Reactivate"}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <ConfirmDialog
        open={Boolean(toggleTarget)}
        title={toggleTarget?.is_active ? "Deactivate vehicle?" : "Reactivate vehicle?"}
        message={
          toggleTarget?.is_active
            ? `Deactivate ${toggleTarget.plate_normalized}? You will not be able to reserve or park with it until reactivated. Historical records remain preserved.`
            : `Reactivate ${toggleTarget?.plate_normalized} for reservations and parking?`
        }
        confirmLabel={toggleTarget?.is_active ? "Deactivate" : "Reactivate"}
        danger={Boolean(toggleTarget?.is_active)}
        busy={toggling}
        onConfirm={handleConfirmToggle}
        onCancel={() => setToggleTarget(null)}
      />
    </div>
  );
}
