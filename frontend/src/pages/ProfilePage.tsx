import { FormEvent, useState } from "react";
import { Navigate } from "react-router-dom";
import { api, ApiError } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { formatLocalDateTime } from "../utils/format";

export function ProfilePage() {
  const { user, refreshUser } = useAuth();
  const [name, setName] = useState(user?.name ?? "");
  const [phone, setPhone] = useState(user?.phone ?? "");
  const [profileMsg, setProfileMsg] = useState<string | null>(null);
  const [profileErr, setProfileErr] = useState<string | null>(null);
  const [savingProfile, setSavingProfile] = useState(false);

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [pwMsg, setPwMsg] = useState<string | null>(null);
  const [pwErr, setPwErr] = useState<string | null>(null);
  const [savingPw, setSavingPw] = useState(false);

  if (!user) return null;
  if (user.role === "attendant") {
    return <Navigate to="/attendant/profile" replace />;
  }

  const handleProfileSave = async (e: FormEvent) => {
    e.preventDefault();
    setProfileMsg(null);
    setProfileErr(null);
    setSavingProfile(true);
    try {
      await api.updateProfile({ name, phone: phone.trim() || null });
      await refreshUser();
      setProfileMsg("Profile details updated.");
    } catch (err) {
      setProfileErr(err instanceof ApiError ? err.message : "Failed to update profile.");
    } finally {
      setSavingProfile(false);
    }
  };

  const handlePasswordChange = async (e: FormEvent) => {
    e.preventDefault();
    setPwMsg(null);
    setPwErr(null);
    setSavingPw(true);
    try {
      const res = await api.changePassword({
        current_password: currentPassword,
        new_password: newPassword,
      });
      setPwMsg(res.message);
      setCurrentPassword("");
      setNewPassword("");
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
          <h1>Account &amp; Security</h1>
          <p className="page-subtitle">
            Signed in as <strong>{user.email}</strong> ({user.role})
          </p>
        </div>
      </div>

      <div className="grid-2">
        {user.role === "admin" && (
          <section className="card">
            <h2>Administrator Account</h2>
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
                <strong>Role</strong>
                <span className="badge badge-active">Administrator</span>
              </div>
              <div className="slip-row">
                <strong>Status</strong>
                <span className={`badge ${user.is_active ? "badge-available" : "badge-inactive"}`}>
                  {user.is_active ? "Active" : "Inactive"}
                </span>
              </div>
              <div className="slip-row">
                <strong>Created (PKT)</strong>
                <span>{formatLocalDateTime(user.created_at)}</span>
              </div>
            </div>
          </section>
        )}

        {user.role === "driver" && (
          <section className="card">
            <h2>Driver Profile</h2>
            {profileMsg && (
              <div className="alert alert-success" role="status">
                {profileMsg}
              </div>
            )}
            {profileErr && (
              <div className="alert alert-error" role="alert">
                {profileErr}
              </div>
            )}
            <form className="form-stack" onSubmit={handleProfileSave}>
              <div className="field">
                <label htmlFor="prof-name">Full name *</label>
                <input
                  id="prof-name"
                  type="text"
                  required
                  minLength={2}
                  maxLength={120}
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                />
              </div>
              <div className="field">
                <label htmlFor="prof-phone">Phone number</label>
                <input
                  id="prof-phone"
                  type="tel"
                  maxLength={32}
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                />
              </div>
              <button type="submit" className="btn btn-primary" disabled={savingProfile}>
                {savingProfile ? "Saving..." : "Save Profile"}
              </button>
            </form>
          </section>
        )}

        <section className="card">
          <h2>Change Password</h2>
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
              <label htmlFor="cur-pw">Current password *</label>
              <input
                id="cur-pw"
                type="password"
                autoComplete="current-password"
                required
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="new-pw">New password *</label>
              <input
                id="new-pw"
                type="password"
                autoComplete="new-password"
                required
                minLength={8}
                aria-describedby="new-pw-hint"
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
              />
              <span id="new-pw-hint" className="field-hint">
                Minimum 8 characters. Other active sessions will be signed out.
              </span>
            </div>
            <button type="submit" className="btn btn-primary" disabled={savingPw}>
              {savingPw ? "Updating..." : "Update Password"}
            </button>
          </form>
        </section>
      </div>
    </div>
  );
}
