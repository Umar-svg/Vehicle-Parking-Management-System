import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { SlotGrid } from "../components/SlotGrid";
import { AuthProvider } from "../context/AuthContext";
import { LoginPage } from "../pages/LoginPage";
import { AttendantDashboardPage } from "../pages/attendant/AttendantDashboardPage";
import { AttendantProfilePage } from "../pages/attendant/AttendantProfilePage";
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

describe("Parking Attendant Dashboard & Profile Pages", () => {
  const mockAttendantUser = {
    user_id: 2,
    name: "Bilal Ahmed",
    email: "attendant@vpms.local",
    phone: "0301-5550101",
    role: "attendant" as const,
    is_active: true,
    created_at: "2026-12-25T05:00:00Z",
    assigned_areas: [
      {
        area_id: 1,
        name: "Central Parking",
        location: "Jinnah Avenue, Sector F-6",
        is_active: true,
      },
    ],
  };

  it("renders AttendantProfilePage with account info, assigned areas, and password change form", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => ({
          user: mockAttendantUser,
          csrf_token: "test-csrf",
          server_time_utc: "2026-12-25T10:00:00Z",
          idle_timeout_minutes: 30,
        }),
      })
    );

    render(
      <MemoryRouter>
        <AuthProvider>
          <AttendantProfilePage />
        </AuthProvider>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Attendant Profile" })).toBeInTheDocument();
    });
    expect(screen.getByText("Bilal Ahmed")).toBeInTheDocument();
    expect(screen.getByText("attendant@vpms.local")).toBeInTheDocument();
    expect(screen.getByText("Parking Attendant")).toBeInTheDocument();
    expect(screen.getByText("Central Parking")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Update Password" })).toBeInTheDocument();
  });

  it("renders AttendantDashboardPage with assigned areas, live sessions, and navigation", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => ({
          attendant: mockAttendantUser,
          summary: {
            assigned_area_count: 1,
            available_slots_total: 4,
            reserved_slots_total: 1,
            occupied_slots_total: 1,
            active_sessions_count: 1,
            awaiting_payment_count: 0,
            my_activity_count: 1,
            my_completed_count: 0,
          },
          assigned_areas: [
            {
              area_id: 1,
              name: "Central Parking",
              location: "Jinnah Avenue, Sector F-6",
              is_active: true,
              current_hourly_rate: "100.00",
              counts: {
                total: 6,
                available: 4,
                reserved: 1,
                occupied: 1,
                inactive: 0,
                available_car: 2,
                available_motorcycle: 2,
              },
              created_at: "2026-12-25T05:00:00Z",
            },
          ],
          active_sessions: [],
          awaiting_payment_sessions: [],
          recent_activity: [],
          server_time_utc: "2026-12-25T10:00:00Z",
        }),
      })
    );

    render(
      <MemoryRouter>
        <AuthProvider>
          <AttendantDashboardPage />
        </AuthProvider>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Parking Attendant Dashboard" })).toBeInTheDocument();
    });
    expect(screen.getByText("Central Parking")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Entry & Checkout Console/i })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /My Profile/i })).toBeInTheDocument();
  });
});
