import { FormEvent, useState } from "react";
import { Link } from "react-router-dom";
import { api, ApiError } from "../../api/client";
import { useAuth } from "../../context/AuthContext";
import { formatLocalDateTime } from "../../utils/format";

export function AttendantProfilePage() {
  const { user, refreshUser } = useAuth();

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPasswords, setShowPasswords] = useState(false);
  const [pwMsg, setPwMsg] = useState<string | null>(null);
  const [pwErr, setPwErr] = useState<string | null>(null);
  const [savingPw, setSavingPw] = useState(false);

  if (!user) return null;

  const handlePasswordChange = async (e: FormEvent) => {
    e.preventDefault();
    setPwMsg(null);
    setPwErr(null);

    if (newPassword !== confirmPassword) {
      setPwErr("New password and confirmation password do not match.");
      return;
    }

    setSavingPw(true);
    try {
      const res = await api.changePassword({
        current_password: currentPassword,
        new_password: newPassword,
      });
      setPwMsg(res.message);
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      await refreshUser();
    } catch (err) {
      setPwErr(err instanceof ApiError ? err.message : "Failed to change password.");
    } finally {
      setSavingPw(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Attendant Profile</h1>
          <p className="page-subtitle">
            View your personal account details, assigned parking areas, and update your password.
          </p>
        </div>
        <div className="btn-row">
          <Link to="/attendant" className="btn btn-secondary">
            Back to Dashboard
          </Link>
          <Link to="/attendant/operations" className="btn btn-primary">
            Entry &amp; Checkout
          </Link>
        </div>
      </div>

      <div className="grid-2">
        <section className="card" aria-labelledby="att-account-heading">
          <h2 id="att-account-heading">Account Information</h2>
          <div className="slip-box">
            <div className="slip-row">
              <strong>Full Name</strong>
              <span>{user.name}</span>
            </div>
            <div className="slip-row">
              <strong>Email Address</strong>
              <span>{user.email}</span>
            </div>
            <div className="slip-row">
              <strong>Phone Number</strong>
              <span>{user.phone || "Not provided"}</span>
            </div>
            <div className="slip-row">
              <strong>Account Role</strong>
              <span className="badge badge-active">Parking Attendant</span>
            </div>
            <div className="slip-row">
              <strong>Account Status</strong>
              <span className={`badge ${user.is_active ? "badge-available" : "badge-inactive"}`}>
                {user.is_active ? "Active" : "Inactive"}
              </span>
            </div>
            <div className="slip-row">
              <strong>Account Created (PKT)</strong>
              <span>{formatLocalDateTime(user.created_at)}</span>
            </div>
          </div>

          <p className="field-hint" style={{ marginTop: "0.75rem" }}>
            Per VPMS access rules (FR-05 &amp; FR-34), attendant account details and parking area assignments are managed
            by an Administrator. Contact an administrator if your name, email, phone, or assigned areas need to change.
          </p>

          <h3 style={{ marginTop: "1rem" }}>Assigned Parking Areas ({user.assigned_areas.length})</h3>
          {user.assigned_areas.length === 0 ? (
            <div className="empty-state">No parking areas are currently assigned to your account.</div>
          ) : (
            <div className="form-stack">
              {user.assigned_areas.map((area) => (
                <div
                  key={area.area_id}
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    gap: "0.5rem",
                    flexWrap: "wrap",
                    padding: "0.65rem 0.85rem",
                    border: "1px solid var(--border)",
                    borderRadius: "8px",
                    background: "var(--surface-muted)",
                  }}
                >
                  <div>
                    <strong>{area.name}</strong>
                    <div className="field-hint">{area.location}</div>
                  </div>
                  <span className={`badge ${area.is_active ? "badge-available" : "badge-inactive"}`}>
                    {area.is_active ? "Active" : "Inactive"}
                  </span>
                </div>
              ))}
            </div>
          )}
        </section>

        <section className="card" aria-labelledby="att-pw-heading">
          <h2 id="att-pw-heading">Change Password</h2>
          {pwMsg && (
            <div className="alert alert-success" role="status">
              {pwMsg}
            </div>
          )}
          {pwErr && (
            <div className="alert alert-error" role="alert">
              {pwErr}
            </div>
          )}
          <form className="form-stack" onSubmit={handlePasswordChange}>
            <div className="field">
              <label htmlFor="att-cur-pw">Current password *</label>
              <input
                id="att-cur-pw"
                type={showPasswords ? "text" : "password"}
                autoComplete="current-password"
                required
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="att-new-pw">New password *</label>
              <input
                id="att-new-pw"
                type={showPasswords ? "text" : "password"}
                autoComplete="new-password"
                required
                minLength={8}
                aria-describedby="att-pw-hint"
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
              />
              <span id="att-pw-hint" className="field-hint">
                Must be at least 8 characters and different from your current password. Other active sessions will be
                signed out immediately.
              </span>
            </div>
            <div className="field">
              <label htmlFor="att-confirm-pw">Confirm new password *</label>
              <input
                id="att-confirm-pw"
                type={showPasswords ? "text" : "password"}
                autoComplete="new-password"
                required
                minLength={8}
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
              />
            </div>
            <label className="radio-option">
              <input
                type="checkbox"
                checked={showPasswords}
                onChange={(e) => setShowPasswords(e.target.checked)}
              />
              Show passwords
            </label>
            <button type="submit" className="btn btn-primary" disabled={savingPw}>
              {savingPw ? "Updating..." : "Update Password"}
            </button>
          </form>
        </section>
      </div>
    </div>
  );
}
