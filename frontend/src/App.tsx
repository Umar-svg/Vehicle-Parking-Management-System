import { LandingPage } from "./pages/LandingPage";
import { Link, Navigate, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { useAuth } from "./context/AuthContext";
import { LoginPage } from "./pages/LoginPage";
import { ProfilePage } from "./pages/ProfilePage";
import { AdminAccountsPage } from "./pages/admin/AdminAccountsPage";
import { AdminAreasSlotsPage } from "./pages/admin/AdminAreasSlotsPage";
import { AdminDashboardPage } from "./pages/admin/AdminDashboardPage";
import { AdminRecordsPage } from "./pages/admin/AdminRecordsPage";
import { AdminReportsPage } from "./pages/admin/AdminReportsPage";
import { AttendantActivityPage } from "./pages/attendant/AttendantActivityPage";
import { AttendantConsolePage } from "./pages/attendant/AttendantConsolePage";
import { AttendantDashboardPage } from "./pages/attendant/AttendantDashboardPage";
import { AttendantProfilePage } from "./pages/attendant/AttendantProfilePage";
import { AttendantSlotsPage } from "./pages/attendant/AttendantSlotsPage";
import { DriverBookingsPage } from "./pages/driver/DriverBookingsPage";
import { DriverDashboardPage } from "./pages/driver/DriverDashboardPage";
import { DriverHistoryPage } from "./pages/driver/DriverHistoryPage";
import { DriverNotificationsPage } from "./pages/driver/DriverNotificationsPage";
import { DriverVehiclesPage } from "./pages/driver/DriverVehiclesPage";
import type { UserRole } from "./types/vpms";

function homeForRole(role: UserRole): string {
  if (role === "admin") return "/admin";
  if (role === "attendant") return "/attendant";
  return "/driver";
}

function RequireRole({ roles, children }: { roles: UserRole[]; children: React.ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <main className="app-main">
        <p className="field-hint">Checking session...</p>
      </main>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  if (!roles.includes(user.role)) {
    return (
      <div className="card">
        <h1>Access Denied</h1>
        <div className="alert alert-error" role="alert">
          Your current signed-in account (<strong>{user.email}</strong>, role: <strong>{user.role}</strong>) is not
          permitted to view this page.
        </div>
        <div className="btn-row" style={{ marginTop: "0.75rem" }}>
          <Link to={homeForRole(user.role)} className="btn btn-primary">
            Go to My Dashboard
          </Link>
        </div>
      </div>
    );
  }
  return <>{children}</>;
}

export function App() {
  const { user, loading } = useAuth();

  return (
    <Routes>
      <Route path="/" element={<LandingPage dashboard={user ? homeForRole(user.role) : undefined} />} />
      <Route
        path="/login"
        element={!loading && user ? <Navigate to={homeForRole(user.role)} replace /> : <LoginPage />}
      />

      <Route
        element={
          <RequireRole roles={["driver", "attendant", "admin"]}>
            <Layout />
          </RequireRole>
        }
      >

        <Route path="/profile" element={<ProfilePage />} />

        {/* Driver Routes */}
        <Route
          path="/driver"
          element={
            <RequireRole roles={["driver"]}>
              <DriverDashboardPage />
            </RequireRole>
          }
        />
        <Route
          path="/driver/vehicles"
          element={
            <RequireRole roles={["driver"]}>
              <DriverVehiclesPage />
            </RequireRole>
          }
        />
        <Route
          path="/driver/bookings"
          element={
            <RequireRole roles={["driver"]}>
              <DriverBookingsPage />
            </RequireRole>
          }
        />
        <Route
          path="/driver/history"
          element={
            <RequireRole roles={["driver"]}>
              <DriverHistoryPage />
            </RequireRole>
          }
        />
        <Route
          path="/driver/notifications"
          element={
            <RequireRole roles={["driver"]}>
              <DriverNotificationsPage />
            </RequireRole>
          }
        />

        {/* Attendant Routes */}
        <Route
          path="/attendant"
          element={
            <RequireRole roles={["attendant"]}>
              <AttendantDashboardPage />
            </RequireRole>
          }
        />
        <Route
          path="/attendant/operations"
          element={
            <RequireRole roles={["attendant"]}>
              <AttendantConsolePage />
            </RequireRole>
          }
        />
        <Route
          path="/attendant/slots"
          element={
            <RequireRole roles={["attendant"]}>
              <AttendantSlotsPage />
            </RequireRole>
          }
        />
        <Route
          path="/attendant/activity"
          element={
            <RequireRole roles={["attendant"]}>
              <AttendantActivityPage />
            </RequireRole>
          }
        />
        <Route
          path="/attendant/profile"
          element={
            <RequireRole roles={["attendant"]}>
              <AttendantProfilePage />
            </RequireRole>
          }
        />

        {/* Admin Routes */}
        <Route
          path="/admin"
          element={
            <RequireRole roles={["admin"]}>
              <AdminDashboardPage />
            </RequireRole>
          }
        />
        <Route
          path="/admin/areas"
          element={
            <RequireRole roles={["admin"]}>
              <AdminAreasSlotsPage />
            </RequireRole>
          }
        />
        <Route
          path="/admin/accounts"
          element={
            <RequireRole roles={["admin"]}>
              <AdminAccountsPage />
            </RequireRole>
          }
        />
        <Route
          path="/admin/records"
          element={
            <RequireRole roles={["admin"]}>
              <AdminRecordsPage />
            </RequireRole>
          }
        />
        <Route
          path="/admin/reports"
          element={
            <RequireRole roles={["admin"]}>
              <AdminReportsPage />
            </RequireRole>
          }
        />
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
