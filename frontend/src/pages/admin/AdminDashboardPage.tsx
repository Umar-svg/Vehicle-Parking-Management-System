import { Capacity, Availability } from "../../components/Capacity";
import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, ApiError } from "../../api/client";
import type { AdminDashboardResponse } from "../../types/vpms";
import { formatPKR, todayKarachiIso } from "../../utils/format";
import { useLiveRefresh } from "../../utils/liveSync";

export function AdminDashboardPage() {
  const [selectedDate, setSelectedDate] = useState(todayKarachiIso);
  const [data, setData] = useState<AdminDashboardResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async (dateStr: string, backgroundPoll = false) => {
    if (!backgroundPoll) setError(null);
    try {
      setData(await api.adminDashboard(dateStr, backgroundPoll));
    } catch (err) {
      if (!backgroundPoll) {
        setError(err instanceof ApiError ? err.message : "Failed to load admin dashboard.");
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load(selectedDate, false);
  }, [load, selectedDate]);

  useLiveRefresh(() => {
    load(selectedDate, true);
  }, 5000);

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Administrator Dashboard</h1>
          <p className="page-subtitle">
            Live occupancy and revenue by payment date (Asia/Karachi).
          </p>
        </div>
        <div className="form-inline">
          <div className="field">
            <label htmlFor="dash-date">Revenue date (PKT)</label>
            <input
              id="dash-date"
              type="date"
              value={selectedDate}
              onChange={(e) => setSelectedDate(e.target.value)}
            />
          </div>
          <button type="button" className="btn btn-secondary" onClick={() => load(selectedDate)}>
            Refresh
          </button>
        </div>
      </div>

      {error && (
        <div className="alert alert-error" role="alert">
          {error}
        </div>
      )}

      {loading || !data ? (
        <p className="field-hint">Loading dashboard totals...</p>
      ) : (
        <>
          <section className="overview">
            <div className="occupancy">
              <h2>Parking availability <small>{data.slot_totals.total} slots</small></h2>
              <Availability counts={data.slot_totals}/>
              <p>{data.slot_totals.available_car} car spaces and {data.slot_totals.available_motorcycle} motorcycle spaces available</p>
            </div>
            <div className="totals">
              <div><span>Paid revenue</span><strong>{formatPKR(data.paid_revenue_for_date)}</strong>
              <small>{data.paid_transactions_for_date} payments on {data.selected_date}</small></div>
              <div><span>Live sessions</span><strong>{data.live_sessions_count}</strong>
              <small>{data.awaiting_payment_count} awaiting payment</small></div>
            </div>
          </section>

          <section className="card">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "0.5rem", marginBottom: "0.75rem" }}>
              <h2 style={{ margin: 0 }}>Parking Areas Overview</h2>
              <div className="btn-row">
                <Link to="/admin/areas" className="btn btn-primary btn-sm">
                  Manage Areas &amp; Slots
                </Link>
                <Link to="/admin/reports" className="btn btn-secondary btn-sm">
                  Generate Report
                </Link>
              </div>
            </div>

            {data.areas.length === 0 ? (
              <div className="empty-state">No parking areas configured yet.</div>
            ) : (
              <div className="lot-list">
                {data.areas.map((a) => (
                  <article key={a.area_id} className="lot-row">
                    <div style={{ display: "flex", justifyContent: "space-between", gap: "0.5rem", flexWrap: "wrap" }}>
                      <div>
                        <h3 style={{ margin: 0 }}>{a.name}</h3>
                        <div className="field-hint">{a.location}</div>
                      </div>
                      <span className={`badge ${a.is_active ? "badge-available" : "badge-inactive"}`}>
                        {a.is_active ? "Active" : "Inactive"}
                      </span>
                    </div>
                    <p>
                      <strong>{formatPKR(a.current_hourly_rate)}/hr</strong>
                    </p>
                    <div className="distribution"><Capacity counts={a.counts}/><div className="btn-row">
                      <span className="badge badge-available">Available: {a.counts.available}</span>
                      <span className="badge badge-reserved">Reserved: {a.counts.reserved}</span>
                      <span className="badge badge-occupied">Occupied: {a.counts.occupied}</span>
                      <span className="badge badge-inactive">Inactive: {a.counts.inactive}</span>
                    </div>
                  </div></article>
                ))}
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
}
