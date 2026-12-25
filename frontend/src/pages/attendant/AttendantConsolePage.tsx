import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api, ApiError } from "../../api/client";
import { ReceiptModal } from "../../components/ReceiptModal";
import { TicketModal } from "../../components/TicketModal";
import type {
  AreaOut,
  AttendantVehicleLookupResponse,
  PaymentMethod,
  ReceiptOut,
  TicketOut,
  VehicleType,
} from "../../types/vpms";
import { formatDuration, formatLocalDateTime, formatPKR, normalizePlatePreview } from "../../utils/format";
import { useLiveRefresh } from "../../utils/liveSync";

export function AttendantConsolePage() {
  const [searchParams] = useSearchParams();
  const initialAreaParam = searchParams.get("area");
  const initialPlateParam = searchParams.get("plate") ?? "";

  const [areas, setAreas] = useState<AreaOut[]>([]);
  const [selectedAreaId, setSelectedAreaId] = useState<number | null>(
    initialAreaParam && !Number.isNaN(Number(initialAreaParam)) ? Number(initialAreaParam) : null
  );
  const [liveSessions, setLiveSessions] = useState<TicketOut[]>([]);
  const [sessionFilter, setSessionFilter] = useState(initialPlateParam);
  const [loading, setLoading] = useState(true);

  // Entry workflow state (P-04)
  const [plateQuery, setPlateQuery] = useState("");
  const [lookupResult, setLookupResult] = useState<AttendantVehicleLookupResponse | null>(null);
  const [walkinType, setWalkinType] = useState<VehicleType>("car");
  const [chosenSlotId, setChosenSlotId] = useState<string>("");
  const [entryBusy, setEntryBusy] = useState(false);

  // Checkout & payment workflow state (P-05)
  const [activeCheckoutSession, setActiveCheckoutSession] = useState<TicketOut | null>(null);
  const [payMethod, setPayMethod] = useState<PaymentMethod>("cash");
  const [payAmount, setPayAmount] = useState("");
  const [localRef, setLocalRef] = useState("");
  const [settleBusy, setSettleBusy] = useState(false);

  // Modals & banners
  const [ticketModal, setTicketModal] = useState<TicketOut | null>(null);
  const [receiptModal, setReceiptModal] = useState<ReceiptOut | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const selectedArea = useMemo(
    () => areas.find((a) => a.area_id === selectedAreaId) ?? null,
    [areas, selectedAreaId]
  );

  const loadWorkspace = useCallback(
    async (areaOverride?: number, qOverride?: string, backgroundPoll = false) => {
      if (!backgroundPoll) setError(null);
      try {
        const assignedAreas = await api.listAreas({ backgroundPoll });
        setAreas(assignedAreas);
        const preferredId = areaOverride ?? selectedAreaId;
        const activeId =
          preferredId !== null && assignedAreas.some((a) => a.area_id === preferredId)
            ? preferredId
            : assignedAreas[0]?.area_id ?? null;
        setSelectedAreaId(activeId);

        if (activeId !== null) {
          const sessions = await api.listAttendantSessions({
            area_id: activeId,
            q: qOverride !== undefined ? qOverride : sessionFilter,
            backgroundPoll,
          });
          setLiveSessions(sessions);
        } else {
          setLiveSessions([]);
        }
      } catch (err) {
        if (!backgroundPoll) {
          setError(err instanceof ApiError ? err.message : "Failed to load attendant workspace.");
        }
      } finally {
        setLoading(false);
      }
    },
    [selectedAreaId, sessionFilter]
  );

  useLiveRefresh(() => {
    loadWorkspace(undefined, undefined, true);
  }, 5000);

  useEffect(() => {
    loadWorkspace();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleLookupPlate = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedAreaId) return;
    setError(null);
    setSuccess(null);
    setEntryBusy(true);
    try {
      const res = await api.lookupVehicleForEntry(plateQuery, selectedAreaId);
      setLookupResult(res);
      setChosenSlotId(
        res.compatible_available_slots[0] ? String(res.compatible_available_slots[0].slot_id) : ""
      );
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Plate lookup failed.");
      setLookupResult(null);
    } finally {
      setEntryBusy(false);
    }
  };

  const handleRegisterWalkin = async () => {
    if (!selectedAreaId || !lookupResult) return;
    setError(null);
    setSuccess(null);
    setEntryBusy(true);
    try {
      const v = await api.registerWalkinVehicle({
        plate_display: plateQuery.trim() || lookupResult.normalized_plate,
        vehicle_type: walkinType,
      });
      setSuccess(`Registered walk-in vehicle ${v.plate_normalized} (${v.vehicle_type}). Now select a slot to check in.`);
      const refreshed = await api.lookupVehicleForEntry(v.plate_normalized, selectedAreaId);
      setLookupResult(refreshed);
      setChosenSlotId(
        refreshed.compatible_available_slots[0]
          ? String(refreshed.compatible_available_slots[0].slot_id)
          : ""
      );
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not register walk-in vehicle.");
    } finally {
      setEntryBusy(false);
    }
  };

  const handleConfirmEntry = async () => {
    if (!selectedAreaId || !lookupResult?.vehicle) return;
    setError(null);
    setSuccess(null);
    setEntryBusy(true);
    try {
      const slotId = lookupResult.matching_reservation
        ? lookupResult.matching_reservation.slot_id
        : chosenSlotId
          ? Number(chosenSlotId)
          : null;
      const ticket = await api.createEntry({
        area_id: selectedAreaId,
        vehicle_id: lookupResult.vehicle.vehicle_id,
        slot_id: slotId,
      });
      setSuccess(
        `Entry confirmed: Ticket ${ticket.reference} issued for ${ticket.vehicle_plate} on Slot ${ticket.slot_number}.`
      );
      setTicketModal(ticket);
      setLookupResult(null);
      setPlateQuery("");
      await loadWorkspace(selectedAreaId);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not confirm entry.");
      await loadWorkspace(selectedAreaId);
    } finally {
      setEntryBusy(false);
    }
  };

  const handleCheckout = async (sess: TicketOut) => {
    setError(null);
    setSuccess(null);
    setSettleBusy(true);
    try {
      const frozen = await api.checkoutSession(sess.session_id);
      setActiveCheckoutSession(frozen);
      const feeStr = frozen.fee_amount ?? "0.00";
      setPayAmount(Number(feeStr).toFixed(2));
      setPayMethod(Number(feeStr) === 0 ? "zero_fee" : "cash");
      setLocalRef("");
      setSuccess(
        `Checkout frozen for ${frozen.reference}: ${formatDuration(frozen.duration_seconds)}, fee ${formatPKR(feeStr)}. Slot ${frozen.slot_number} stays occupied until full payment.`
      );
      await loadWorkspace(selectedAreaId ?? undefined);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Checkout failed.");
    } finally {
      setSettleBusy(false);
    }
  };

  const handleRecordPayment = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeCheckoutSession) return;
    setError(null);
    setSuccess(null);
    setSettleBusy(true);
    try {
      const receipt = await api.recordPayment(activeCheckoutSession.session_id, {
        method: payMethod,
        amount: payAmount,
        local_reference: payMethod === "simulated_digital" ? localRef.trim() : null,
      });
      setSuccess(
        `Payment recorded (${receipt.payment_method_label}) for ${receipt.ticket_reference}. Session completed and Slot ${receipt.slot_number} is now Available.`
      );
      setReceiptModal(receipt);
      setActiveCheckoutSession(null);
      setLocalRef("");
      await loadWorkspace(selectedAreaId ?? undefined);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Payment could not be recorded.");
    } finally {
      setSettleBusy(false);
    }
  };

  if (loading) {
    return <p className="field-hint">Loading attendant console...</p>;
  }

  if (areas.length === 0) {
    return (
      <div className="card">
        <h1>Attendant Console</h1>
        <div className="alert alert-warn">
          No parking areas are currently assigned to your account. Contact an administrator to assign an active area.
        </div>
      </div>
    );
  }

  const isZeroFee = activeCheckoutSession && Number(activeCheckoutSession.fee_amount ?? 0) === 0;

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Attendant Operations Console</h1>
          <p className="page-subtitle">
            Process reserved or walk-in vehicle entries, freeze checkout, and record cash or simulated digital payments.
          </p>
        </div>
        <div className="form-inline">
          <div className="field">
            <label htmlFor="att-area">Assigned parking area</label>
            <select
              id="att-area"
              value={selectedAreaId ?? ""}
              onChange={(e) => {
                const nextId = Number(e.target.value);
                setSelectedAreaId(nextId);
                setLookupResult(null);
                setActiveCheckoutSession(null);
                loadWorkspace(nextId);
              }}
            >
              {areas.map((a) => (
                <option key={a.area_id} value={a.area_id}>
                  {a.name} {!a.is_active ? "(Inactive)" : ""}
                </option>
              ))}
            </select>
          </div>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => loadWorkspace(selectedAreaId ?? undefined)}
          >
            Refresh
          </button>
        </div>
      </div>

      {selectedArea && (
        <div className="kpi-grid">
          <div className="kpi-card">
            <div className="kpi-label">Current Rate</div>
            <div className="kpi-value">{formatPKR(selectedArea.current_hourly_rate)}</div>
            <div className="kpi-sub">Per started hour</div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">Available</div>
            <div className="kpi-value" style={{ color: "var(--success)" }}>
              {selectedArea.counts.available}
            </div>
            <div className="kpi-sub">
              {selectedArea.counts.available_car} Car · {selectedArea.counts.available_motorcycle} Moto
            </div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">Reserved</div>
            <div className="kpi-value" style={{ color: "var(--warn)" }}>
              {selectedArea.counts.reserved}
            </div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">Occupied</div>
            <div className="kpi-value" style={{ color: "var(--danger)" }}>
              {selectedArea.counts.occupied}
            </div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">Inactive</div>
            <div className="kpi-value">{selectedArea.counts.inactive}</div>
          </div>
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

      <div className="grid-2">
        {/* P-04: Vehicle Entry */}
        <section className="card">
          <h2>Vehicle Entry &amp; Ticket Issuance</h2>
          <search>
            <form className="form-inline" onSubmit={handleLookupPlate}>
              <div className="field" style={{ flex: "1 1 180px" }}>
                <label htmlFor="att-plate">Arriving vehicle plate *</label>
                <input
                  id="att-plate"
                  type="search"
                  required
                  minLength={2}
                  placeholder="e.g., ABC-123"
                  value={plateQuery}
                  onChange={(e) => setPlateQuery(e.target.value)}
                />
                <span className="field-hint">Normalized: {normalizePlatePreview(plateQuery) || "—"}</span>
              </div>
              <button type="submit" className="btn btn-primary" disabled={entryBusy}>
                Find Vehicle
              </button>
            </form>
          </search>

          {lookupResult && (
            <div style={{ marginTop: "1rem" }}>
              {!lookupResult.found ? (
                <div className="slip-box">
                  <p style={{ margin: "0 0 0.65rem" }}>
                    Plate <strong>{lookupResult.normalized_plate}</strong> is not registered yet. Register as a
                    walk-in vehicle:
                  </p>
                  <fieldset className="radio-group" style={{ marginBottom: "0.75rem" }}>
                    <legend>Vehicle type</legend>
                    <label className="radio-option">
                      <input
                        type="radio"
                        name="walkin_type"
                        checked={walkinType === "car"}
                        onChange={() => setWalkinType("car")}
                      />
                      Car
                    </label>
                    <label className="radio-option">
                      <input
                        type="radio"
                        name="walkin_type"
                        checked={walkinType === "motorcycle"}
                        onChange={() => setWalkinType("motorcycle")}
                      />
                      Motorcycle
                    </label>
                  </fieldset>
                  <button
                    type="button"
                    className="btn btn-primary"
                    disabled={!lookupResult.can_register_walkin || entryBusy}
                    onClick={handleRegisterWalkin}
                  >
                    Register Walk-in Vehicle
                  </button>
                </div>
              ) : (
                <div className="slip-box">
                  <div className="slip-row">
                    <strong>Vehicle</strong>
                    <span>
                      {lookupResult.vehicle?.plate_display} ({lookupResult.vehicle?.vehicle_type})
                    </span>
                  </div>

                  {lookupResult.conflict_reason && (
                    <div className="alert alert-error" style={{ margin: "0.65rem 0 0" }}>
                      {lookupResult.conflict_reason}
                    </div>
                  )}

                  {lookupResult.matching_reservation && (
                    <div className="alert alert-success" style={{ margin: "0.65rem 0" }}>
                      <strong>Confirmed Reservation Matched:</strong>{" "}
                      {lookupResult.matching_reservation.reference} · Reserved Slot{" "}
                      <strong>{lookupResult.matching_reservation.slot_number}</strong> (expires{" "}
                      {formatLocalDateTime(lookupResult.matching_reservation.expires_at)}).
                    </div>
                  )}

                  {lookupResult.can_check_in && !lookupResult.matching_reservation && (
                    <div className="field" style={{ marginTop: "0.75rem" }}>
                      <label htmlFor="walkin-slot">Assign compatible available slot *</label>
                      <select
                        id="walkin-slot"
                        value={chosenSlotId}
                        onChange={(e) => setChosenSlotId(e.target.value)}
                      >
                        {lookupResult.compatible_available_slots.map((s) => (
                          <option key={s.slot_id} value={s.slot_id}>
                            Slot {s.slot_number} ({s.vehicle_type})
                          </option>
                        ))}
                      </select>
                    </div>
                  )}

                  {lookupResult.can_check_in && (
                    <div style={{ marginTop: "0.85rem" }}>
                      <button
                        type="button"
                        className="btn btn-success"
                        disabled={entryBusy}
                        onClick={handleConfirmEntry}
                      >
                        {entryBusy ? "Issuing Ticket..." : "Confirm Entry & Issue Ticket"}
                      </button>
                    </div>
                  )}
                </div>
              )}
            </div>
          )}
        </section>

        {/* P-05: Checkout & Payment */}
        <section className="card">
          <h2>Checkout &amp; Payment Settlement</h2>
          {!activeCheckoutSession ? (
            <p className="field-hint">
              Select a live session below and click <strong>Checkout</strong> (or <strong>Settle Payment</strong>) to
              freeze exit time, verify the PKR fee, and record payment.
            </p>
          ) : (
            <div className="slip-box">
              <div className="slip-row">
                <strong>Ticket / Plate</strong>
                <span>
                  {activeCheckoutSession.reference} · <strong>{activeCheckoutSession.vehicle_plate}</strong>
                </span>
              </div>
              <div className="slip-row">
                <strong>Slot &amp; Saved Rate</strong>
                <span>
                  {activeCheckoutSession.slot_number} · {formatPKR(activeCheckoutSession.hourly_rate_snapshot)}/hr
                </span>
              </div>
              <div className="slip-row">
                <strong>Entry → Frozen Exit</strong>
                <span>
                  {formatLocalDateTime(activeCheckoutSession.entry_time)} →{" "}
                  {formatLocalDateTime(activeCheckoutSession.checkout_time)}
                </span>
              </div>
              <div className="slip-row">
                <strong>Duration &amp; Charge</strong>
                <strong>
                  {formatDuration(activeCheckoutSession.duration_seconds)} ({activeCheckoutSession.billed_hours}{" "}
                  started hr) = {formatPKR(activeCheckoutSession.fee_amount)}
                </strong>
              </div>

              <form className="form-stack" style={{ marginTop: "0.9rem" }} onSubmit={handleRecordPayment}>
                <fieldset className="radio-group">
                  <legend>Payment method *</legend>
                  {isZeroFee ? (
                    <>
                      <label className="radio-option">
                        <input
                          type="radio"
                          name="pay_method"
                          checked={payMethod === "zero_fee"}
                          onChange={() => setPayMethod("zero_fee")}
                        />
                        Zero Fee Settlement (PKR 0.00)
                      </label>
                      <label className="radio-option">
                        <input
                          type="radio"
                          name="pay_method"
                          checked={payMethod === "cash"}
                          onChange={() => setPayMethod("cash")}
                        />
                        Cash (PKR 0.00)
                      </label>
                    </>
                  ) : (
                    <>
                      <label className="radio-option">
                        <input
                          type="radio"
                          name="pay_method"
                          checked={payMethod === "cash"}
                          onChange={() => setPayMethod("cash")}
                        />
                        Cash
                      </label>
                      <label className="radio-option">
                        <input
                          type="radio"
                          name="pay_method"
                          checked={payMethod === "simulated_digital"}
                          onChange={() => setPayMethod("simulated_digital")}
                        />
                        Simulated Digital (Local Reference Only)
                      </label>
                    </>
                  )}
                </fieldset>

                <div className="field">
                  <label htmlFor="pay-amount">Amount received (PKR) *</label>
                  <input
                    id="pay-amount"
                    type="number"
                    step="0.01"
                    min="0"
                    required
                    value={payAmount}
                    onChange={(e) => setPayAmount(e.target.value)}
                  />
                  <span className="field-hint">
                    Must exactly match {formatPKR(activeCheckoutSession.fee_amount)}. No cards, bank details, or OTPs
                    are collected.
                  </span>
                </div>

                {payMethod === "simulated_digital" && (
                  <div className="field">
                    <label htmlFor="pay-ref">Unique local digital reference *</label>
                    <input
                      id="pay-ref"
                      type="text"
                      required
                      minLength={3}
                      maxLength={64}
                      placeholder="e.g., SIM-2026-001"
                      value={localRef}
                      onChange={(e) => setLocalRef(e.target.value)}
                    />
                  </div>
                )}

                <div className="btn-row">
                  <button type="submit" className="btn btn-success" disabled={settleBusy}>
                    {settleBusy ? "Recording..." : `Record Payment (${formatPKR(payAmount)})`}
                  </button>
                  <button
                    type="button"
                    className="btn btn-secondary"
                    onClick={() => setActiveCheckoutSession(null)}
                  >
                    Close Panel
                  </button>
                </div>
              </form>
            </div>
          )}
        </section>
      </div>

      {/* Live Sessions Table */}
      <section className="card">
        <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: "0.75rem", marginBottom: "0.75rem" }}>
          <h2 style={{ margin: 0 }}>Live Sessions in {selectedArea?.name}</h2>
          <search>
            <form
              className="form-inline"
              onSubmit={(e) => {
                e.preventDefault();
                loadWorkspace(selectedAreaId ?? undefined, sessionFilter);
              }}
            >
              <div className="field">
                <label htmlFor="att-sess-search" className="visually-hidden">
                  Filter live sessions by ticket or plate
                </label>
                <input
                  id="att-sess-search"
                  type="search"
                  placeholder="Ticket ref or plate..."
                  value={sessionFilter}
                  onChange={(e) => setSessionFilter(e.target.value)}
                />
              </div>
              <button type="submit" className="btn btn-secondary btn-sm">
                Find Ticket
              </button>
            </form>
          </search>
        </div>

        {liveSessions.length === 0 ? (
          <div className="empty-state">No active or awaiting-payment sessions in this area.</div>
        ) : (
          <div className="table-wrapper" tabIndex={0} role="region" aria-labelledby="live-sess-cap">
            <table className="data-table">
              <caption id="live-sess-cap">Live parking sessions</caption>
              <thead>
                <tr>
                  <th scope="col">Ticket</th>
                  <th scope="col">Plate</th>
                  <th scope="col">Slot</th>
                  <th scope="col">Entry (PKT)</th>
                  <th scope="col">Saved Rate</th>
                  <th scope="col">Status</th>
                  <th scope="col">Actions</th>
                </tr>
              </thead>
              <tbody>
                {liveSessions.map((s) => (
                  <tr key={s.session_id}>
                    <th scope="row">{s.reference}</th>
                    <td data-label="Plate">
                      {s.vehicle_plate} ({s.vehicle_type})
                    </td>
                    <td data-label="Slot">{s.slot_number}</td>
                    <td data-label="Entry">{formatLocalDateTime(s.entry_time)}</td>
                    <td data-label="Saved Rate">{formatPKR(s.hourly_rate_snapshot)}/hr</td>
                    <td data-label="Status">
                      <span className={`badge badge-${s.status}`}>{s.status.replace("_", " ")}</span>
                      {s.fee_amount !== null && (
                        <div className="field-hint">Fee: {formatPKR(s.fee_amount)}</div>
                      )}
                    </td>
                    <td data-label="Actions">
                      <div className="btn-row">
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => setTicketModal(s)}
                        >
                          Ticket
                        </button>
                        <button
                          type="button"
                          className="btn btn-primary btn-sm"
                          disabled={settleBusy}
                          onClick={() => handleCheckout(s)}
                        >
                          {s.status === "awaiting_payment" ? "Settle Payment" : "Checkout"}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <TicketModal ticket={ticketModal} onClose={() => setTicketModal(null)} />
      <ReceiptModal receipt={receiptModal} onClose={() => setReceiptModal(null)} />
    </div>
  );
}
