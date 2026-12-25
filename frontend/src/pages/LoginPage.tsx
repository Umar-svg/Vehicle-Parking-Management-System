import { FormEvent, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { api, ApiError } from "../api/client";
import { useAuth } from "../context/AuthContext";

export function LoginPage() {
  const { login, sessionNotice, clearSessionNotice } = useAuth();
  const navigate = useNavigate();

  const { search } = useLocation();
  const [mode, setMode] = useState<"login" | "register">(new URLSearchParams(search).get("mode") === "register" ? "register" : "login");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const routeForRole = (role: string) => {
    if (role === "admin") return "/admin";
    if (role === "attendant") return "/attendant";
    return "/driver";
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    clearSessionNotice();
    setBusy(true);

    try {
      if (mode === "login") {
        const user = await login(email, password);
        navigate(routeForRole(user.role), { replace: true });
      } else {
        await api.registerDriver({
          name,
          email,
          phone: phone.trim() || undefined,
          password,
        });
        setSuccess("Driver account created. You can now sign in.");
        setMode("login");
        setPassword("");
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unable to complete request.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <main className="auth-shell">
      <div className="garage" aria-hidden="true">
        <svg viewBox="0 0 500 640" preserveAspectRatio="xMidYMid slice" focusable="false">
          <defs>
            <g id="parked">
              <rect x="10" y="8" width="54" height="106" rx="15" fill="currentColor"/>
              <path d="M16 32Q37 25 58 32L54 49H20ZM20 81H54L57 95Q37 100 17 95ZM14 42L18 52V78L14 86ZM60 42L56 52V78L60 86Z" fill="var(--nav-bg)"/>
              <path d="M16 19l10-4m22 0 10 4M16 104l10 3m22 0 10-3" stroke="var(--surface)" strokeWidth="3"/>
            </g>
            <pattern id="bays" width="80" height="146" patternUnits="userSpaceOnUse">
              <path d="M1 145V1H80" fill="none" stroke="var(--road)" strokeWidth="3"/>
            </pattern>
          </defs>
          <g transform="rotate(-24 250 320)">
            {[-99,70,384,553].map((y,i)=><g key={y} transform={`translate(-150 ${y})`}>
              <rect width="880" height="146" fill="url(#bays)"/>
              {[0,1,2,3,4,5,6,7,8,9,10].map(j=>(j*3+i)%5<3 && <use key={j} href="#parked" x={j*80+3} y="10" color={(i+j)%4===0?"var(--mint)":(i+j)%3===0?"var(--surface)":"var(--steel)"}/>)}
            </g>)}
            <path d="M-140 300H750" stroke="var(--road)" strokeWidth="3" strokeDasharray="22 18"/>
            <path d="M144 262h65m-19-18 19 18-19 18m150 60h-65m19-18-19 18 19 18" stroke="var(--mint)" fill="none" strokeWidth="7"/>
          </g>
        </svg>
      </div>
      <div className="auth-card">
        <div style={{ display: "flex", alignItems: "center", gap: "0.7rem", marginBottom: "0.4rem" }}>
          <span className="brand-mark" aria-hidden="true">
            P
          </span>
          <div>
            <h1 style={{ margin: 0, fontSize: "1.35rem" }}>Vehicle Parking Management System</h1>
            <p className="page-subtitle" style={{ margin: 0 }}>
              {mode === "login" ? "Sign in to your account" : "Register a driver account"}
            </p>
          </div>
        </div>

        <div className="auth-tabs" role="tablist" aria-label="Authentication mode">
          <button
            type="button"
            role="tab"
            aria-selected={mode === "login"}
            className="auth-tab"
            onClick={() => {
              setMode("login");
              setError(null);
            }}
          >
            Sign In
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={mode === "register"}
            className="auth-tab"
            onClick={() => {
              setMode("register");
              setError(null);
              setSuccess(null);
            }}
          >
            Register as Driver
          </button>
        </div>

        {sessionNotice && (
          <div className="alert alert-warn" role="status">
            {sessionNotice}
          </div>
        )}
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

        <form className="form-stack" onSubmit={handleSubmit}>
          {mode === "register" && (
            <>
              <div className="field">
                <label htmlFor="auth-name">Full name *</label>
                <input
                  id="auth-name"
                  name="name"
                  type="text"
                  autoComplete="name"
                  required
                  minLength={2}
                  maxLength={120}
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                />
              </div>
              <div className="field">
                <label htmlFor="auth-phone">Phone number (optional)</label>
                <input
                  id="auth-phone"
                  name="phone"
                  type="tel"
                  autoComplete="tel"
                  maxLength={32}
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                />
              </div>
            </>
          )}

          <div className="field">
            <label htmlFor="auth-email">Email address *</label>
            <input
              id="auth-email"
              name="email"
              type="email"
              autoComplete="username"
              autoCapitalize="none"
              spellCheck={false}
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>

          <div className="field">
            <label htmlFor="auth-password">Password *</label>
            <div className="password-wrap">
              <input
                id="auth-password"
                name="password"
                type={showPassword ? "text" : "password"}
                autoComplete={mode === "login" ? "current-password" : "new-password"}
                required
                minLength={mode === "register" ? 8 : 1}
                aria-describedby={mode === "register" ? "pw-hint" : undefined}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                aria-pressed={showPassword}
                onClick={() => setShowPassword((v) => !v)}
              >
                {showPassword ? "Hide" : "Show"}
              </button>
            </div>
            {mode === "register" && (
              <span id="pw-hint" className="field-hint">
                At least 8 characters. Driver registration creates a driver account only.
              </span>
            )}
          </div>

          <button type="submit" className="btn btn-primary" disabled={busy}>
            {busy ? "Please wait..." : mode === "login" ? "Log in" : "Create Driver Account"}
          </button>
        </form>
      </div>
    </main>
  );
}
