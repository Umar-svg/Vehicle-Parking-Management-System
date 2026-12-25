import { FormEvent, useCallback, useEffect, useState } from "react";
import { api, ApiError } from "../../api/client";
import { ConfirmDialog } from "../../components/ConfirmDialog";
import type { AdminUserOut, AreaOut, SettingsOut, UserRole } from "../../types/vpms";

export function AdminAccountsPage() {
  const [users, setUsers] = useState<AdminUserOut[]>([]);
  const [areas, setAreas] = useState<AreaOut[]>([]);
  const [roleFilter, setRoleFilter] = useState<UserRole | "">("");
  const [searchQ, setSearchQ] = useState("");
  const [settings, setSettings] = useState<SettingsOut | null>(null);
  const [holdMinutes, setHoldMinutes] = useState("15");

  // Create attendant form
  const [attName, setAttName] = useState("");
  const [attEmail, setAttEmail] = useState("");
  const [attPhone, setAttPhone] = useState("");
  const [attPassword, setAttPassword] = useState("");
  const [attAreas, setAttAreas] = useState<number[]>([]);

  // Edit attendant areas
  const [editingAtt, setEditingAtt] = useState<AdminUserOut | null>(null);
  const [editAreaIds, setEditAreaIds] = useState<number[]>([]);

  const [confirmUser, setConfirmUser] = useState<AdminUserOut | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [uList, aList, sData] = await Promise.all([
        api.adminListUsers({ role: roleFilter, q: searchQ }),
        api.listAreas(),
        api.adminGetSettings(),
      ]);
      setUsers(uList);
      setAreas(aList);
      setSettings(sData);
      setHoldMinutes(String(sData.reservation_hold_minutes));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load accounts & settings.");
    }
  }, [roleFilter, searchQ]);

  useEffect(() => {
    load();
  }, [load]);

  const activeAreas = areas.filter((a) => a.is_active);

  const toggleId = (list: number[], id: number) =>
    list.includes(id) ? list.filter((x) => x !== id) : [...list, id];

  const handleCreateAttendant = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    if (attAreas.length === 0) {
      setError("Select at least one active parking area for the new attendant.");
      return;
    }
    setBusy(true);
    try {
      const created = await api.adminCreateAttendant({
        name: attName,
        email: attEmail,
        phone: attPhone.trim() || undefined,
        password: attPassword,
        area_ids: attAreas,
      });
      setSuccess(`Created attendant ${created.name} (${created.email}).`);
      setAttName("");
      setAttEmail("");
      setAttPhone("");
      setAttPassword("");
      setAttAreas([]);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not create attendant.");
    } finally {
      setBusy(false);
    }
  };

  const handleSaveAttendantAreas = async (e: FormEvent) => {
    e.preventDefault();
    if (!editingAtt) return;
    setError(null);
    setSuccess(null);
    setBusy(true);
    try {
      await api.adminUpdateAttendantAreas(editingAtt.user_id, editAreaIds);
      setSuccess(`Updated assigned areas for ${editingAtt.name}.`);
      setEditingAtt(null);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not update attendant assignments.");
    } finally {
      setBusy(false);
    }
  };

  const handleSaveHoldMinutes = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    setBusy(true);
    try {
      const updated = await api.adminUpdateHoldMinutes(Number(holdMinutes));
      setSettings(updated);
      setSuccess(
        `Reservation hold duration updated to ${updated.reservation_hold_minutes} minutes for all new bookings.`
      );
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not update hold duration.");
    } finally {
      setBusy(false);
    }
  };

  const handleConfirmToggleUser = async () => {
    if (!confirmUser) return;
    setBusy(true);
    setError(null);
    setSuccess(null);
    try {
      const next = !confirmUser.is_active;
      await api.adminToggleUserStatus(confirmUser.user_id, next);
      setSuccess(
        `Account ${confirmUser.email} is now ${next ? "active" : "inactive"}. Historical parking records remain preserved.`
      );
      setConfirmUser(null);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not update account status.");
      setConfirmUser(null);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Accounts &amp; System Settings</h1>
          <p className="page-subtitle">
            Provision parking attendants, manage area assignments, toggle account status, and configure reservation hold
            duration.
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

      <div className="grid-2">
        <section className="card">
          <h2>Create Attendant Account</h2>
          <form className="form-stack" onSubmit={handleCreateAttendant}>
            <div className="field">
              <label htmlFor="att-name">Full name *</label>
              <input
                id="att-name"
                type="text"
                required
                minLength={2}
                value={attName}
                onChange={(e) => setAttName(e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="att-email">Email *</label>
              <input
                id="att-email"
                type="email"
                required
                value={attEmail}
                onChange={(e) => setAttEmail(e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="att-phone">Phone (optional)</label>
              <input
                id="att-phone"
                type="tel"
                value={attPhone}
                onChange={(e) => setAttPhone(e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="att-pw">Initial password (min 8 chars) *</label>
              <input
                id="att-pw"
                type="password"
                required
                minLength={8}
                value={attPassword}
                onChange={(e) => setAttPassword(e.target.value)}
              />
            </div>
            <fieldset className="radio-group">
              <legend>Assign active parking area(s) *</legend>
              {activeAreas.length === 0 ? (
                <span className="field-hint">No active parking areas available.</span>
              ) : (
                activeAreas.map((a) => (
                  <label key={a.area_id} className="radio-option">
                    <input
                      type="checkbox"
                      checked={attAreas.includes(a.area_id)}
                      onChange={() => setAttAreas((prev) => toggleId(prev, a.area_id))}
                    />
                    {a.name}
                  </label>
                ))
              )}
            </fieldset>
            <button type="submit" className="btn btn-primary" disabled={busy}>
              Create Attendant
            </button>
          </form>
        </section>

        <section className="card">
          <h2>Reservation Hold Setting (FR-36)</h2>
          <form className="form-stack" onSubmit={handleSaveHoldMinutes}>
            <div className="field">
              <label htmlFor="hold-min">Immediate reservation hold duration (5–60 minutes) *</label>
              <input
                id="hold-min"
                type="number"
                min={5}
                max={60}
                required
                value={holdMinutes}
                onChange={(e) => setHoldMinutes(e.target.value)}
              />
              <span className="field-hint">
                Applies to new bookings only. Existing confirmed bookings keep their original expiry time.
              </span>
            </div>
            <button type="submit" className="btn btn-primary" disabled={busy}>
              Save Hold Duration
            </button>
          </form>

          {settings && (
            <div className="slip-box" style={{ marginTop: "1rem" }}>
              <div className="slip-row">
                <strong>Display Timezone</strong>
                <span>{settings.display_timezone}</span>
              </div>
              <div className="slip-row">
                <strong>Idle Session Timeout</strong>
                <span>{settings.session_idle_timeout_minutes} minutes (server enforced)</span>
              </div>
            </div>
          )}
        </section>
      </div>

      {editingAtt && (
        <section className="card" style={{ borderColor: "var(--primary)", borderWidth: "2px" }}>
          <h2>Edit Assigned Areas — {editingAtt.name}</h2>
          <form className="form-stack" onSubmit={handleSaveAttendantAreas}>
            <fieldset className="radio-group">
              <legend>Assigned active areas (uncheck all to revoke access)</legend>
              {activeAreas.map((a) => (
                <label key={a.area_id} className="radio-option">
                  <input
                    type="checkbox"
                    checked={editAreaIds.includes(a.area_id)}
                    onChange={() => setEditAreaIds((prev) => toggleId(prev, a.area_id))}
                  />
                  {a.name}
                </label>
              ))}
            </fieldset>
            <div className="btn-row">
              <button type="submit" className="btn btn-primary" disabled={busy}>
                Save Assignments
              </button>
              <button type="button" className="btn btn-secondary" onClick={() => setEditingAtt(null)}>
                Cancel
              </button>
            </div>
          </form>
        </section>
      )}

      <section className="card">
        <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: "0.75rem", marginBottom: "0.75rem" }}>
          <h2 style={{ margin: 0 }}>User Accounts</h2>
          <div className="form-inline">
            <div className="field">
              <label htmlFor="flt-role" className="visually-hidden">
                Filter by role
              </label>
              <select
                id="flt-role"
                value={roleFilter}
                onChange={(e) => setRoleFilter(e.target.value as UserRole | "")}
              >
                <option value="">All roles</option>
                <option value="driver">Drivers</option>
                <option value="attendant">Attendants</option>
                <option value="admin">Admins</option>
              </select>
            </div>
            <div className="field">
              <label htmlFor="flt-user-q" className="visually-hidden">
                Search by name or email
              </label>
              <input
                id="flt-user-q"
                type="search"
                placeholder="Search name or email..."
                value={searchQ}
                onChange={(e) => setSearchQ(e.target.value)}
              />
            </div>
          </div>
        </div>

        <div className="table-wrapper" tabIndex={0} role="region" aria-labelledby="usr-cap">
          <table className="data-table">
            <caption id="usr-cap">System accounts</caption>
            <thead>
              <tr>
                <th scope="col">Name</th>
                <th scope="col">Email</th>
                <th scope="col">Role</th>
                <th scope="col">Details</th>
                <th scope="col">Status</th>
                <th scope="col">Actions</th>
              </tr>
            </thead>
            <tbody>
              {users.map((u) => (
                <tr key={u.user_id}>
                  <th scope="row">{u.name}</th>
                  <td data-label="Email">{u.email}</td>
                  <td data-label="Role">
                    <span className="badge badge-active">{u.role}</span>
                  </td>
                  <td data-label="Details">
                    {u.role === "attendant"
                      ? u.assigned_areas.length > 0
                        ? u.assigned_areas.map((a) => a.name).join(", ")
                        : "No assigned areas"
                      : u.role === "driver"
                        ? `${u.vehicle_count} vehicle(s)${u.has_live_claim ? " · Live claim" : ""}`
                        : "System admin"}
                  </td>
                  <td data-label="Status">
                    <span className={`badge ${u.is_active ? "badge-available" : "badge-inactive"}`}>
                      {u.is_active ? "Active" : "Inactive"}
                    </span>
                  </td>
                  <td data-label="Actions">
                    {u.role !== "admin" ? (
                      <div className="btn-row">
                        {u.role === "attendant" && (
                          <button
                            type="button"
                            className="btn btn-secondary btn-sm"
                            onClick={() => {
                              setEditingAtt(u);
                              setEditAreaIds(u.assigned_areas.map((a) => a.area_id));
                            }}
                          >
                            Areas
                          </button>
                        )}
                        <button
                          type="button"
                          className={`btn btn-sm ${u.is_active ? "btn-danger" : "btn-success"}`}
                          disabled={u.role === "driver" && u.is_active && u.has_live_claim}
                          onClick={() => setConfirmUser(u)}
                        >
                          {u.is_active ? "Deactivate" : "Reactivate"}
                        </button>
                      </div>
                    ) : (
                      "—"
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <ConfirmDialog
        open={Boolean(confirmUser)}
        title={confirmUser?.is_active ? "Deactivate account?" : "Reactivate account?"}
        message={
          confirmUser?.is_active
            ? `Deactivate ${confirmUser.name} (${confirmUser.email})? Active sessions will be revoked immediately, while historical parking records remain intact.`
            : `Reactivate ${confirmUser?.name} (${confirmUser?.email})?`
        }
        danger={Boolean(confirmUser?.is_active)}
        busy={busy}
        onConfirm={handleConfirmToggleUser}
        onCancel={() => setConfirmUser(null)}
      />
    </div>
  );
}
