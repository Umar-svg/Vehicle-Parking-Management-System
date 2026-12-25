import { FormEvent, useCallback, useEffect, useState } from "react";
import { api, ApiError } from "../../api/client";
import type { AdminReportResponse, AreaOut } from "../../types/vpms";
import { formatLocalDateTime, formatPKR, todayKarachiIso } from "../../utils/format";
import { useLiveRefresh } from "../../utils/liveSync";

export function AdminReportsPage() {
  const today = todayKarachiIso();
  const [dateFrom, setDateFrom] = useState(today);
  const [dateTo, setDateTo] = useState(today);
  const [areaId, setAreaId] = useState("");
  const [areas, setAreas] = useState<AreaOut[]>([]);
  const [report, setReport] = useState<AdminReportResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadReport = useCallback(
    async (backgroundPoll = false) => {
      if (!backgroundPoll) {
        setError(null);
        setLoading(true);
      }
      try {
        setReport(
          await api.adminReports({
            date_from: dateFrom,
            date_to: dateTo,
            area_id: areaId || undefined,
            backgroundPoll,
          })
        );
      } catch (err) {
        if (!backgroundPoll) {
          setError(err instanceof ApiError ? err.message : "Failed to generate report.");
        }
      } finally {
        setLoading(false);
      }
    },
    [dateFrom, dateTo, areaId]
  );

  useEffect(() => {
    api.listAreas().then(setAreas).catch(() => {});
    loadReport(false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useLiveRefresh(() => {
    loadReport(true);
  }, 5000);

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    loadReport(false);
  };

  const handleExportCsv = async () => {
    setError(null);
    try {
      await api.downloadAdminReportCsv({
        date_from: dateFrom,
        date_to: dateTo,
        area_id: areaId || undefined,
      });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "CSV export failed.");
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Parking Reports</h1>
          <p className="page-subtitle">
            Historical entries, completions, and paid revenue (filtered by Asia/Karachi dates) alongside current live
            occupancy.
          </p>
        </div>
        {report && (
          <button type="button" className="btn btn-secondary" onClick={handleExportCsv}>
            Export CSV (Optional)
          </button>
        )}
      </div>

      {error && (
        <div className="alert alert-error" role="alert">
          {error}
        </div>
      )}

      <section className="card">
        <form className="form-inline" onSubmit={handleSubmit}>
          <div className="field">
            <label htmlFor="rep-from">From date (PKT)</label>
            <input
              id="rep-from"
              type="date"
              required
              value={dateFrom}
              onChange={(e) => setDateFrom(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="rep-to">To date (PKT)</label>
            <input
              id="rep-to"
              type="date"
              required
              value={dateTo}
              onChange={(e) => setDateTo(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="rep-area">Area</label>
            <select id="rep-area" value={areaId} onChange={(e) => setAreaId(e.target.value)}>
              <option value="">All areas</option>
              {areas.map((a) => (
                <option key={a.area_id} value={a.area_id}>
                  {a.name}
                </option>
              ))}
            </select>
          </div>
          <button type="submit" className="btn btn-primary" disabled={loading}>
            Generate Report
          </button>
        </form>
      </section>

      {loading || !report ? (
        <p className="field-hint">Generating report...</p>
      ) : (
        <>
          <section className="card">
            <h2>
              Historical Totals ({report.date_from} to {report.date_to}, {report.display_timezone})
            </h2>
            <div className="kpi-grid">
              <div className="report-stat">
                <div className="kpi-label">Total Entries</div>
                <div className="kpi-value">{report.entries_count}</div>
              </div>
              <div className="report-stat">
                <div className="kpi-label">Completed Sessions</div>
                <div className="kpi-value">{report.completions_count}</div>
              </div>
              <div className="report-stat">
                <div className="kpi-label">Total Paid Revenue</div>
                <div className="kpi-value" style={{ color: "var(--primary)" }}>
                  {formatPKR(report.paid_revenue_total)}
                </div>
                <div className="kpi-sub">{report.paid_transactions_count} paid settlement(s)</div>
              </div>
              <div className="report-stat">
                <div className="kpi-label">Cash Revenue</div>
                <div className="kpi-value">{formatPKR(report.cash_revenue)}</div>
              </div>
              <div className="report-stat">
                <div className="kpi-label">Simulated Digital</div>
                <div className="kpi-value">{formatPKR(report.simulated_digital_revenue)}</div>
              </div>
              <div className="report-stat">
                <div className="kpi-label">Zero-Fee Settlements</div>
                <div className="kpi-value">{report.zero_fee_count}</div>
              </div>
            </div>
          </section>

          <section className="card">
            <h2>Current Live Occupancy Snapshot (As of {formatLocalDateTime(report.generated_at_utc)})</h2>
            <p className="field-hint" style={{ marginTop: 0 }}>
              Live occupancy reflects real-time slot state independently of the historical date range selected above.
            </p>
            <div className="kpi-grid">
              <div className="report-stat">
                <div className="kpi-label">Live Utilization</div>
                <div className="kpi-value">{report.occupancy_percent}%</div>
              </div>
              <div className="report-stat">
                <div className="kpi-label">Available Now</div>
                <div className="kpi-value" style={{ color: "var(--success)" }}>
                  {report.current_live_occupancy.available}
                </div>
              </div>
              <div className="report-stat">
                <div className="kpi-label">Reserved Now</div>
                <div className="kpi-value" style={{ color: "var(--warn)" }}>
                  {report.current_live_occupancy.reserved}
                </div>
              </div>
              <div className="report-stat">
                <div className="kpi-label">Occupied Now</div>
                <div className="kpi-value" style={{ color: "var(--danger)" }}>
                  {report.current_live_occupancy.occupied}
                </div>
              </div>
              <div className="report-stat">
                <div className="kpi-label">Inactive Slots</div>
                <div className="kpi-value">{report.current_live_occupancy.inactive}</div>
              </div>
            </div>

            <div className="table-wrapper" tabIndex={0} role="region" aria-labelledby="rep-tbl-cap">
              <table className="data-table">
                <caption id="rep-tbl-cap">Area breakdown (period totals vs live occupancy)</caption>
                <thead>
                  <tr>
                    <th scope="col">Area</th>
                    <th scope="col">Entries (Period)</th>
                    <th scope="col">Completions (Period)</th>
                    <th scope="col">Paid Revenue (Period)</th>
                    <th scope="col">Live Avail</th>
                    <th scope="col">Live Res</th>
                    <th scope="col">Live Occ</th>
                    <th scope="col">Inactive</th>
                  </tr>
                </thead>
                <tbody>
                  {report.by_area.map((row) => (
                    <tr key={row.area_id}>
                      <th scope="row">
                        {row.area_name}{" "}
                        {!row.is_active && <span className="badge badge-inactive">Inactive</span>}
                      </th>
                      <td data-label="Entries">{row.entries_count}</td>
                      <td data-label="Completions">{row.completions_count}</td>
                      <td data-label="Paid Revenue">
                        <strong>{formatPKR(row.paid_revenue)}</strong>
                      </td>
                      <td data-label="Live Avail">{row.current_available}</td>
                      <td data-label="Live Res">{row.current_reserved}</td>
                      <td data-label="Live Occ">{row.current_occupied}</td>
                      <td data-label="Inactive">{row.current_inactive}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </div>
  );
}
