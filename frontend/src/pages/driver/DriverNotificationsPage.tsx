import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "../../api/client";
import type { NotificationOut } from "../../types/vpms";
import { formatLocalDateTime } from "../../utils/format";

export function DriverNotificationsPage() {
  const [items, setItems] = useState<NotificationOut[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const res = await api.listNotifications(false);
      setItems(res.items);
      setUnreadCount(res.unread_count);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load notifications.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const markRead = async (id: number) => {
    try {
      await api.markNotificationRead(id);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update notification.");
    }
  };

  const markAllRead = async () => {
    try {
      await api.markAllNotificationsRead();
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to mark all as read.");
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>In-App Notifications</h1>
          <p className="page-subtitle">
            Updates for reservation confirmation, cancellation, expiry, and completed parking ({unreadCount} unread).
          </p>
        </div>
        <div className="btn-row">
          <button type="button" className="btn btn-secondary" onClick={load}>
            Refresh
          </button>
          {unreadCount > 0 && (
            <button type="button" className="btn btn-primary" onClick={markAllRead}>
              Mark All Read
            </button>
          )}
        </div>
      </div>

      {error && (
        <div className="alert alert-error" role="alert">
          {error}
        </div>
      )}

      <section className="card">
        {loading ? (
          <p className="field-hint">Loading notifications...</p>
        ) : items.length === 0 ? (
          <div className="empty-state">No notifications yet.</div>
        ) : (
          <div className="form-stack">
            {items.map((n) => (
              <div
                key={n.notice_id}
                style={{
                  padding: "0.85rem 1rem",
                  borderRadius: "8px",
                  border: "1px solid var(--border)",
                  background: n.is_read ? "var(--surface)" : "var(--primary-soft)",
                  display: "flex",
                  flexWrap: "wrap",
                  justifyContent: "space-between",
                  alignItems: "center",
                  gap: "0.75rem",
                }}
              >
                <div>
                  <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", flexWrap: "wrap" }}>
                    <span className={`badge ${n.is_read ? "badge-inactive" : "badge-active"}`}>
                      {n.is_read ? "Read" : "Unread"}
                    </span>
                    <span className="field-hint">{formatLocalDateTime(n.created_at)}</span>
                  </div>
                  <p style={{ margin: "0.4rem 0 0", fontWeight: n.is_read ? 400 : 600 }}>{n.message}</p>
                </div>
                {!n.is_read && (
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => markRead(n.notice_id)}
                  >
                    Mark as Read
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
