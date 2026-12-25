import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";

const marks: Record<string,string> = {
 Dashboard:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
 'Areas & Slots':'M20 10c0 6-8 12-8 12S4 16 4 10a8 8 0 1 1 16 0 M15 10a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
 'Accounts & Settings':'M2 21v-2a6 5 0 0 1 12 0v2 M12 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0 M16 4a4 4 0 0 1 0 7 M17 15q5 0 5 6',
 Records:'M5 3h14v18H5z M9 8h6 M9 12h6 M9 16h4',
 Reports:'M3 3v18h18 M8 16v-4 M13 16V5 M18 16V9',
 Password:'M5 10h14v11H5z M8 10V7a4 4 0 0 1 8 0v3 M12 14v3',
 'Find Parking':'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0 M15 15l6 6',
 'My Bookings':'M3 5h18v16H3z M7 3v4 M17 3v4 M3 10h18 M8 15l3 3 5-5',
 'My Vehicles':'M3 18v-6l3-7h12l3 7v6H3z M3 12h18 M6 15h2 M16 15h2 M5 19v2 M19 19v2',
 Notifications:'M4 17h16l-2-4V9a6 6 0 0 0-12 0v4z M10 20q2 3 4 0',
 Profile:'M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0 M4 21a8 7 0 0 1 16 0',
 'Entry & Checkout':'M3 7h17l-4-4 M21 17H4l4 4',
 'Slot Grid':'M3 4h18v16H3z M9 4v11 M15 4v11',
 Logout:'M10 3H4v18h6 M10 12h11l-4-4 M21 12l-4 4'
}
function SymbolMark({name}:{name:string}){
 return <svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"><path d={marks[name] ?? 'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0 M12 7v6l3 2'}/></svg>
}

interface NavItem {
  to: string;
  label: string;
  end?: boolean;
  badge?: number;
}

export function Layout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [unreadCount, setUnreadCount] = useState(0);

  useEffect(() => {
    if (!user || user.role !== "driver") return;
    let cancelled = false;
    const poll = async (isBackground: boolean) => {
      try {
        const res = await api.listNotifications(isBackground);
        if (!cancelled) setUnreadCount(res.unread_count);
      } catch {
        // ignore poll failure
      }
    };
    poll(false);
    // Background polling uses X-Background-Poll: 1 so it NEVER defeats the 30-min idle timeout!
    const id = window.setInterval(() => poll(true), 30000);
    return () => {
      cancelled = true;
      window.clearInterval(id);
    };
  }, [user]);

  if (!user) return null;

  let navItems: NavItem[] = [];
  let homePath = "/";

  if (user.role === "driver") {
    homePath = "/driver";
    navItems = [
      { to: "/driver", label: "Find Parking", end: true },
      { to: "/driver/bookings", label: "My Bookings" },
      { to: "/driver/vehicles", label: "My Vehicles" },
      { to: "/driver/history", label: "History" },
      { to: "/driver/notifications", label: "Notifications", badge: unreadCount },
      { to: "/profile", label: "Profile" },
    ];
  } else if (user.role === "attendant") {
    homePath = "/attendant";
    navItems = [
      { to: "/attendant", label: "Entry & Checkout", end: true },
      { to: "/attendant/slots", label: "Slot Grid" },
      { to: "/attendant/activity", label: "My Activity" },
      { to: "/profile", label: "Password" },
    ];
  } else {
    homePath = "/admin";
    navItems = [
      { to: "/admin", label: "Dashboard", end: true },
      { to: "/admin/areas", label: "Areas & Slots" },
      { to: "/admin/accounts", label: "Accounts & Settings" },
      { to: "/admin/records", label: "Records" },
      { to: "/admin/reports", label: "Reports" },
      { to: "/profile", label: "Password" },
    ];
  }

  const handleLogout = async () => {
    await logout();
    navigate("/login", { replace: true });
  };

  return (
    <>
      <a href="#main-content" className="skip-link">
        Skip to main content
      </a>
      <header className="app-header">
        
          <Link to={homePath} className="brand">
            <span className="brand-mark" aria-hidden="true">
              P
            </span>
            <span>VPMS</span>
            <span className="role-pill">{user.role}</span>
          </Link>
          <nav className="primary-nav" aria-label="Primary">
          <ul>
            {navItems.map((item) => (
              <li key={item.to}>
                <NavLink to={item.to} end={item.end}>
                  <SymbolMark name={item.label}/><span>{item.label}</span>
                  {item.badge !== undefined && item.badge > 0 && (
                    <span className="nav-badge" aria-label={`${item.badge} unread`}>
                      {item.badge}
                    </span>
                  )}
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>
        <div className="header-user">
            <span className="user-label">
              <strong>{user.name}</strong><small>{user.email}</small>
            </span>
            <button type="button" className="btn btn-nav" onClick={handleLogout}>
              <SymbolMark name="Logout"/>Logout
            </button>
          </div>
      </header>
      <main id="main-content" className="app-main" tabIndex={-1}>
        <Outlet />
      </main>
    </>
  );
}
