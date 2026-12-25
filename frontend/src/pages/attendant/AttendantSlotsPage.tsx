import { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api, ApiError } from "../../api/client";
import { SlotGrid } from "../../components/SlotGrid";
import type { AreaOut, AreaSlotsResponse } from "../../types/vpms";
import { formatPKR } from "../../utils/format";
import { useLiveRefresh } from "../../utils/liveSync";

export function AttendantSlotsPage() {
  const [searchParams] = useSearchParams();
  const initialAreaParam = searchParams.get("area");
  const [areas, setAreas] = useState<AreaOut[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [grid, setGrid] = useState<AreaSlotsResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadGrid = useCallback(async (areaId: number, backgroundPoll = false) => {
    if (!backgroundPoll) setError(null);
    try {
      setGrid(await api.getAreaSlots(areaId, "", backgroundPoll));
    } catch (err) {
      if (!backgroundPoll) {
        setError(err instanceof ApiError ? err.message : "Failed to load slot grid.");
      }
    }
  }, []);

  const loadAll = useCallback(
    async (backgroundPoll = false) => {
      try {
        const list = await api.listAreas({ backgroundPoll });
        setAreas(list);
        const preferred =
          (selectedId && list.find((a) => a.area_id === selectedId)) ||
          (initialAreaParam && list.find((a) => a.area_id === Number(initialAreaParam))) ||
          list[0];
        if (preferred) {
          setSelectedId(preferred.area_id);
          await loadGrid(preferred.area_id, backgroundPoll);
        } else {
          setSelectedId(null);
          setGrid(null);
        }
      } catch (err) {
        if (!backgroundPoll) {
          setError(err instanceof ApiError ? err.message : "Failed to load areas.");
        }
      }
    },
    [initialAreaParam, loadGrid, selectedId]
  );

  useEffect(() => {
    loadAll(false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialAreaParam]);

  useLiveRefresh(() => {
    loadAll(true);
  }, 5000);

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Assigned Area Slot Grid</h1>
          <p className="page-subtitle">Live availability, reservations, and occupied slots in your assigned areas.</p>
        </div>
        {areas.length > 0 && (
          <div className="form-inline">
            <div className="field">
              <label htmlFor="grid-area">Area</label>
              <select
                id="grid-area"
                value={selectedId ?? ""}
                onChange={(e) => {
                  const id = Number(e.target.value);
                  setSelectedId(id);
                  loadGrid(id);
                }}
              >
                {areas.map((a) => (
                  <option key={a.area_id} value={a.area_id}>
                    {a.name}
                  </option>
                ))}
              </select>
            </div>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => selectedId && loadGrid(selectedId)}
            >
              Refresh
            </button>
          </div>
        )}
      </div>

      {error && (
        <div className="alert alert-error" role="alert">
          {error}
        </div>
      )}

      {grid ? (
        <section className="card">
          <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: "0.5rem", marginBottom: "0.85rem" }}>
            <h2 style={{ margin: 0 }}>
              {grid.area.name} — {formatPKR(grid.area.current_hourly_rate)}/hr
            </h2>
            <div className="btn-row">
              <span className="badge badge-available">Available: {grid.area.counts.available}</span>
              <span className="badge badge-reserved">Reserved: {grid.area.counts.reserved}</span>
              <span className="badge badge-occupied">Occupied: {grid.area.counts.occupied}</span>
              <span className="badge badge-inactive">Inactive: {grid.area.counts.inactive}</span>
            </div>
          </div>
          <SlotGrid slots={grid.slots} />
        </section>
      ) : (
        <div className="empty-state">No assigned areas to display.</div>
      )}
    </div>
  );
}
