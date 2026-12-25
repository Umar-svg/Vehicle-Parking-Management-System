import type {
  AdminDashboardResponse,
  AdminReportResponse,
  AdminUserOut,
  AreaOut,
  AreaSlotsResponse,
  AttendantDashboardResponse,
  AttendantVehicleLookupResponse,
  AuthSessionResponse,
  NotificationOut,
  NotificationsListResponse,
  PaymentMethod,
  PaymentRecordOut,
  ReceiptOut,
  ReservationOut,
  SettingsOut,
  SlotOut,
  TicketOut,
  UserOut,
  UserRole,
  VehicleOut,
  VehicleType,
} from "../types/vpms";
import { broadcastDataChange } from "../utils/liveSync";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

const TAB_ID_STORAGE_KEY = "vpms_tab_id";
let memoryTabId = "";

/**
 * Return a per-tab non-secret identifier stored in sessionStorage.
 * sessionStorage is isolated per browser tab and persists across tab refreshes,
 * allowing each tab to own its own HttpOnly server session cookie without storing
 * any credentials or session tokens in JavaScript-readable storage.
 */
export function getTabId(): string {
  try {
    const existing = window.sessionStorage.getItem(TAB_ID_STORAGE_KEY);
    if (existing && /^t_[a-f0-9]{8,16}$/.test(existing)) {
      return existing;
    }
    const bytes = new Uint8Array(6);
    if (typeof crypto !== "undefined" && crypto.getRandomValues) {
      crypto.getRandomValues(bytes);
    } else {
      for (let i = 0; i < bytes.length; i++) bytes[i] = Math.floor(Math.random() * 256);
    }
    const hex = Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
    const created = `t_${hex}`;
    window.sessionStorage.setItem(TAB_ID_STORAGE_KEY, created);
    return created;
  } catch {
    if (!memoryTabId) {
      memoryTabId = `t_${Math.floor(Math.random() * 0xffffffff)
        .toString(16)
        .padStart(8, "0")}`;
    }
    return memoryTabId;
  }
}

let csrfTokenStore = "";
let onUnauthorizedCallback: ((message: string) => void) | null = null;

export function setCsrfToken(token: string) {
  csrfTokenStore = token;
}

export function setUnauthorizedHandler(cb: ((message: string) => void) | null) {
  onUnauthorizedCallback = cb;
}

interface RequestOptions {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
  backgroundPoll?: boolean;
  suppressUnauthorizedEvent?: boolean;
}

async function apiFetch<T>(path: string, opts: RequestOptions = {}): Promise<T> {
  const method = opts.method ?? "GET";
  const headers: Record<string, string> = {
    "X-VPMS-Tab-Id": getTabId(),
  };
  if (opts.body !== undefined) {
    headers["Content-Type"] = "application/json";
  }
  if (method !== "GET" && csrfTokenStore) {
    headers["X-CSRF-Token"] = csrfTokenStore;
  }
  if (opts.backgroundPoll && method === "GET") {
    headers["X-Background-Poll"] = "1";
  }

  const res = await fetch(`/api${path}`, {
    method,
    credentials: "include",
    headers,
    body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
  });

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (typeof data?.detail === "string") {
        message = data.detail;
      } else if (Array.isArray(data?.detail) && data.detail.length > 0) {
        message = data.detail.map((d: { msg?: string }) => d.msg || "Validation error").join("; ");
      }
    } catch {
      // non-JSON response
    }
    if (res.status === 401 && !opts.suppressUnauthorizedEvent && onUnauthorizedCallback) {
      onUnauthorizedCallback(message);
    }
    throw new ApiError(res.status, message);
  }

  const data = (await res.json()) as T;
  if (method !== "GET" && !path.startsWith("/auth/")) {
    broadcastDataChange(path);
  }
  return data;
}

export const api = {
  // Auth & Profile
  registerDriver: (payload: { name: string; email: string; phone?: string; password: string }) =>
    apiFetch<UserOut>("/auth/register", { method: "POST", body: payload, suppressUnauthorizedEvent: true }),
  login: (payload: { email: string; password: string }) =>
    apiFetch<AuthSessionResponse>("/auth/login", { method: "POST", body: payload, suppressUnauthorizedEvent: true }),
  logout: () => apiFetch<{ message: string }>("/auth/logout", { method: "POST" }),
  me: (backgroundPoll = false) =>
    apiFetch<AuthSessionResponse>("/auth/me", {
      backgroundPoll,
      suppressUnauthorizedEvent: true,
    }),
  updateProfile: (payload: { name: string; phone: string | null }) =>
    apiFetch<UserOut>("/profile", { method: "PATCH", body: payload }),
  changePassword: (payload: { current_password: string; new_password: string }) =>
    apiFetch<{ message: string }>("/profile/change-password", { method: "POST", body: payload }),

  // Vehicles (Driver)
  listVehicles: (backgroundPoll = false) =>
    apiFetch<VehicleOut[]>("/vehicles", { backgroundPoll }),
  createVehicle: (payload: { plate_display: string; vehicle_type: VehicleType }) =>
    apiFetch<VehicleOut>("/vehicles", { method: "POST", body: payload }),
  updateVehicle: (vehicleId: number, payload: { plate_display?: string; vehicle_type: VehicleType }) =>
    apiFetch<VehicleOut>(`/vehicles/${vehicleId}`, { method: "PATCH", body: payload }),
  deactivateVehicle: (vehicleId: number) =>
    apiFetch<VehicleOut>(`/vehicles/${vehicleId}/deactivate`, { method: "POST" }),
  reactivateVehicle: (vehicleId: number) =>
    apiFetch<VehicleOut>(`/vehicles/${vehicleId}/reactivate`, { method: "POST" }),

  // Areas & Slots
  listAreas: (params?: { q?: string; vehicle_type?: VehicleType | ""; backgroundPoll?: boolean }) => {
    const qs = new URLSearchParams();
    if (params?.q?.trim()) qs.set("q", params.q.trim());
    if (params?.vehicle_type) qs.set("vehicle_type", params.vehicle_type);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return apiFetch<AreaOut[]>(`/areas${suffix}`, { backgroundPoll: params?.backgroundPoll });
  },
  getAreaSlots: (areaId: number, vehicleType?: VehicleType | "", backgroundPoll = false) => {
    const suffix = vehicleType ? `?vehicle_type=${vehicleType}` : "";
    return apiFetch<AreaSlotsResponse>(`/areas/${areaId}/slots${suffix}`, { backgroundPoll });
  },

  // Reservations (Driver)
  listReservations: (backgroundPoll = false) =>
    apiFetch<ReservationOut[]>("/reservations", { backgroundPoll }),
  createReservation: (payload: { vehicle_id: number; slot_id: number }) =>
    apiFetch<ReservationOut>("/reservations", { method: "POST", body: payload }),
  cancelReservation: (reservationId: number) =>
    apiFetch<ReservationOut>(`/reservations/${reservationId}/cancel`, { method: "POST" }),

  // Attendant Entry, Sessions & Settlement
  lookupVehicleForEntry: (plate: string, areaId: number) =>
    apiFetch<AttendantVehicleLookupResponse>(
      `/attendant/vehicles/lookup?plate=${encodeURIComponent(plate)}&area_id=${areaId}`
    ),
  registerWalkinVehicle: (payload: { plate_display: string; vehicle_type: VehicleType }) =>
    apiFetch<VehicleOut>("/attendant/vehicles/walk-in", { method: "POST", body: payload }),
  createEntry: (payload: { area_id: number; vehicle_id: number; slot_id?: number | null }) =>
    apiFetch<TicketOut>("/attendant/entries", { method: "POST", body: payload }),
  listAttendantSessions: (params?: { area_id?: number; q?: string; backgroundPoll?: boolean }) => {
    const qs = new URLSearchParams();
    if (params?.area_id) qs.set("area_id", String(params.area_id));
    if (params?.q?.trim()) qs.set("q", params.q.trim());
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return apiFetch<TicketOut[]>(`/attendant/sessions${suffix}`, {
      backgroundPoll: params?.backgroundPoll,
    });
  },
  lookupSessions: (params?: { q?: string; live_only?: boolean; area_id?: number; backgroundPoll?: boolean }) => {
    const qs = new URLSearchParams();
    if (params?.q?.trim()) qs.set("q", params.q.trim());
    if (params?.live_only !== undefined) qs.set("live_only", String(params.live_only));
    if (params?.area_id) qs.set("area_id", String(params.area_id));
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return apiFetch<TicketOut[]>(`/sessions/lookup${suffix}`, {
      backgroundPoll: params?.backgroundPoll,
    });
  },
  getTicketByRef: (ref: string) =>
    apiFetch<TicketOut>(`/tickets/${encodeURIComponent(ref)}`),
  checkoutSession: (sessionId: number) =>
    apiFetch<TicketOut>(`/sessions/${sessionId}/checkout`, { method: "POST" }),
  recordPayment: (
    sessionId: number,
    payload: { method: PaymentMethod; amount: string; local_reference?: string | null }
  ) => apiFetch<ReceiptOut>(`/sessions/${sessionId}/payments`, { method: "POST", body: payload }),
  getReceipt: (sessionId: number) => apiFetch<ReceiptOut>(`/sessions/${sessionId}/receipt`),

  // History, Activity, Notifications
  driverHistory: (backgroundPoll = false) =>
    apiFetch<TicketOut[]>("/driver/history", { backgroundPoll }),
  attendantDashboard: (backgroundPoll = false) =>
    apiFetch<AttendantDashboardResponse>("/attendant/dashboard", { backgroundPoll }),
  attendantActivity: (backgroundPoll = false) =>
    apiFetch<TicketOut[]>("/attendant/activity", { backgroundPoll }),
  listNotifications: (backgroundPoll = false) =>
    apiFetch<NotificationsListResponse>("/notifications", { backgroundPoll }),
  markNotificationRead: (noticeId: number) =>
    apiFetch<NotificationOut>(`/notifications/${noticeId}/read`, { method: "POST" }),
  markAllNotificationsRead: () =>
    apiFetch<{ message: string }>("/notifications/read-all", { method: "POST" }),

  // Admin Inventory & Accounts
  adminCreateArea: (payload: { name: string; location: string; hourly_rate: string }) =>
    apiFetch<AreaOut>("/admin/areas", { method: "POST", body: payload }),
  adminUpdateArea: (areaId: number, payload: { name: string; location: string }) =>
    apiFetch<AreaOut>(`/admin/areas/${areaId}`, { method: "PATCH", body: payload }),
  adminToggleAreaStatus: (areaId: number, is_active: boolean) =>
    apiFetch<AreaOut>(`/admin/areas/${areaId}/status`, { method: "POST", body: { is_active } }),
  adminUpdateAreaRate: (areaId: number, hourly_rate: string) =>
    apiFetch<AreaOut>(`/admin/areas/${areaId}/rate`, { method: "POST", body: { hourly_rate } }),
  adminCreateSlot: (areaId: number, payload: { slot_number: string; vehicle_type: VehicleType }) =>
    apiFetch<SlotOut>(`/admin/areas/${areaId}/slots`, { method: "POST", body: payload }),
  adminUpdateSlot: (slotId: number, payload: { slot_number: string; vehicle_type: VehicleType }) =>
    apiFetch<SlotOut>(`/admin/slots/${slotId}`, { method: "PATCH", body: payload }),
  adminToggleSlotStatus: (slotId: number, is_active: boolean) =>
    apiFetch<SlotOut>(`/admin/slots/${slotId}/status`, { method: "POST", body: { is_active } }),
  adminListUsers: (params?: { role?: UserRole | ""; q?: string }) => {
    const qs = new URLSearchParams();
    if (params?.role) qs.set("role", params.role);
    if (params?.q?.trim()) qs.set("q", params.q.trim());
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return apiFetch<AdminUserOut[]>(`/admin/users${suffix}`);
  },
  adminCreateAttendant: (payload: {
    name: string;
    email: string;
    phone?: string;
    password: string;
    area_ids: number[];
  }) => apiFetch<AdminUserOut>("/admin/attendants", { method: "POST", body: payload }),
  adminUpdateAttendantAreas: (userId: number, area_ids: number[]) =>
    apiFetch<AdminUserOut>(`/admin/attendants/${userId}/areas`, {
      method: "PUT",
      body: { area_ids },
    }),
  adminToggleUserStatus: (userId: number, is_active: boolean) =>
    apiFetch<AdminUserOut>(`/admin/users/${userId}/status`, {
      method: "POST",
      body: { is_active },
    }),

  // Admin Settings, Dashboard, Records, Reports
  adminGetSettings: () => apiFetch<SettingsOut>("/admin/settings"),
  adminUpdateHoldMinutes: (reservation_hold_minutes: number) =>
    apiFetch<SettingsOut>("/admin/settings/hold-minutes", {
      method: "PATCH",
      body: { reservation_hold_minutes },
    }),
  adminDashboard: (date?: string, backgroundPoll = false) =>
    apiFetch<AdminDashboardResponse>(
      date ? `/admin/dashboard?date=${encodeURIComponent(date)}` : "/admin/dashboard",
      { backgroundPoll }
    ),
  adminRecords: (params: {
    record_type: "sessions" | "reservations" | "payments";
    area_id?: string;
    status?: string;
    date_from?: string;
    date_to?: string;
    q?: string;
    backgroundPoll?: boolean;
  }) => {
    const qs = new URLSearchParams({ record_type: params.record_type });
    if (params.area_id) qs.set("area_id", params.area_id);
    if (params.status) qs.set("status", params.status);
    if (params.date_from) qs.set("date_from", params.date_from);
    if (params.date_to) qs.set("date_to", params.date_to);
    if (params.q?.trim()) qs.set("q", params.q.trim());
    return apiFetch<TicketOut[] | ReservationOut[] | PaymentRecordOut[]>(
      `/admin/records?${qs.toString()}`,
      { backgroundPoll: params.backgroundPoll }
    );
  },
  adminReports: (params: {
    date_from?: string;
    date_to?: string;
    area_id?: string;
    backgroundPoll?: boolean;
  }) => {
    const qs = new URLSearchParams();
    if (params.date_from) qs.set("date_from", params.date_from);
    if (params.date_to) qs.set("date_to", params.date_to);
    if (params.area_id) qs.set("area_id", params.area_id);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return apiFetch<AdminReportResponse>(`/admin/reports${suffix}`, {
      backgroundPoll: params.backgroundPoll,
    });
  },
  downloadAdminReportCsv: async (params: {
    date_from?: string;
    date_to?: string;
    area_id?: string;
  }) => {
    const qs = new URLSearchParams();
    if (params.date_from) qs.set("date_from", params.date_from);
    if (params.date_to) qs.set("date_to", params.date_to);
    if (params.area_id) qs.set("area_id", params.area_id);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    const res = await fetch(`/api/admin/reports/export.csv${suffix}`, {
      method: "GET",
      credentials: "include",
      headers: { "X-VPMS-Tab-Id": getTabId() },
    });
    if (!res.ok) {
      throw new ApiError(res.status, `CSV export failed (${res.status})`);
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `vpms_report_${params.date_from || "all"}_${params.date_to || "all"}.csv`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  },
};
