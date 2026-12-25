import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { SlotGrid } from "../components/SlotGrid";
import { AuthProvider } from "../context/AuthContext";
import { LoginPage } from "../pages/LoginPage";
import type { SlotOut } from "../types/vpms";
import { formatCountdown, formatDuration, formatPKR, normalizePlatePreview } from "../utils/format";

describe("VPMS Frontend Utilities", () => {
  it("normalizes registration plates identically for ABC-123 and ABC123", () => {
    expect(normalizePlatePreview("ABC-123")).toBe("ABC123");
    expect(normalizePlatePreview("  abc 123 ")).toBe("ABC123");
    expect(normalizePlatePreview("MTR_404")).toBe("MTR404");
  });

  it("formats PKR amounts, countdowns, and durations cleanly", () => {
    expect(formatPKR("200.00")).toContain("200.00");
    expect(formatCountdown(905)).toBe("15:05");
    expect(formatCountdown(-5)).toBe("00:00");
    expect(formatDuration(0)).toContain("0 min");
    expect(formatDuration(5400)).toContain("1h 30m");
  });
});

describe("SlotGrid accessibility and explicit status labels", () => {
  const sampleSlots: SlotOut[] = [
    {
      slot_id: 1,
      area_id: 1,
      slot_number: "A-01",
      vehicle_type: "car",
      is_active: true,
      status: "available",
      claim_type: null,
      reservation_id: null,
      session_id: null,
      claimed_plate: null,
    },
    {
      slot_id: 2,
      area_id: 1,
      slot_number: "A-02",
      vehicle_type: "car",
      is_active: true,
      status: "reserved",
      claim_type: "reservation",
      reservation_id: 10,
      session_id: null,
      claimed_plate: "ABC123",
    },
    {
      slot_id: 3,
      area_id: 1,
      slot_number: "M-01",
      vehicle_type: "motorcycle",
      is_active: true,
      status: "occupied",
      claim_type: "session",
      reservation_id: null,
      session_id: 20,
      claimed_plate: "MTR404",
    },
    {
      slot_id: 4,
      area_id: 1,
      slot_number: "A-04",
      vehicle_type: "car",
      is_active: false,
      status: "inactive",
      claim_type: null,
      reservation_id: null,
      session_id: null,
      claimed_plate: null,
    },
  ];

  it("renders text labels for all four slot states in addition to color styling", async () => {
    const onReserve = vi.fn();
    render(
      <SlotGrid
        slots={sampleSlots}
        actionLabel="Reserve Slot"
        canActOnSlot={(s) => s.status === "available"}
        onSlotAction={onReserve}
      />
    );

    expect(screen.getByText("Available")).toBeInTheDocument();
    expect(screen.getByText("Reserved")).toBeInTheDocument();
    expect(screen.getByText("Occupied")).toBeInTheDocument();
    expect(screen.getByText("Inactive")).toBeInTheDocument();

    const reserveButtons = screen.getAllByRole("button", { name: "Reserve Slot" });
    expect(reserveButtons).toHaveLength(1);
    await userEvent.click(reserveButtons[0]);
    expect(onReserve).toHaveBeenCalledWith(sampleSlots[0]);
  });
});

describe("LoginPage (P-01)", () => {
  it("switches between Sign In and Driver Registration tabs without exposing admin/attendant role choices", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: false,
        status: 401,
        json: async () => ({ detail: "Authentication required." }),
      })
    );

    render(
      <MemoryRouter>
        <AuthProvider>
          <LoginPage />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(screen.getByRole("heading", { name: /Vehicle Parking Management System/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Log in" })).toBeInTheDocument();

    await userEvent.click(screen.getByRole("tab", { name: "Register as Driver" }));
    expect(screen.getByLabelText(/Full name/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Create Driver Account" })).toBeInTheDocument();
    expect(screen.queryByText(/Select role/i)).not.toBeInTheDocument();
  });
});
