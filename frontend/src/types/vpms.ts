export type UserRole = "driver" | "attendant" | "admin";
export type VehicleType = "car" | "motorcycle";
export type ReservationStatus = "confirmed" | "cancelled" | "expired" | "consumed";
export type SessionStatus = "active" | "awaiting_payment" | "completed";
export type PaymentMethod = "cash" | "simulated_digital" | "zero_fee";
export type SlotStatus = "available" | "reserved" | "occupied" | "inactive";

export interface AssignedAreaBrief {
  area_id: number;
  name: string;
  location: string;
  is_active: boolean;
}

export interface UserOut {
  user_id: number;
  name: string;
  email: string;
  phone: string | null;
  role: UserRole;
  is_active: boolean;
  created_at: string;
  assigned_areas: AssignedAreaBrief[];
}

export interface AuthSessionResponse {
  user: UserOut;
  csrf_token: string;
  server_time_utc: string;
  idle_timeout_minutes: number;
}

export interface VehicleOut {
  vehicle_id: number;
  owner_id: number | null;
  plate_display: string;
  plate_normalized: string;
  vehicle_type: VehicleType;
  is_active: boolean;
  has_live_claim: boolean;
  created_at: string;
}

export interface SlotCountsOut {
  total: number;
  available: number;
  reserved: number;
  occupied: number;
  inactive: number;
  available_car: number;
  available_motorcycle: number;
}

export interface AreaOut {
  area_id: number;
  name: string;
  location: string;
  is_active: boolean;
  current_hourly_rate: string;
  counts: SlotCountsOut;
  created_at: string;
}

export interface SlotOut {
  slot_id: number;
  area_id: number;
  slot_number: string;
  vehicle_type: VehicleType;
  is_active: boolean;
  status: SlotStatus;
  claim_type: string | null;
  reservation_id: number | null;
  session_id: number | null;
  claimed_plate: string | null;
}

export interface AreaSlotsResponse {
  area: AreaOut;
  slots: SlotOut[];
  server_time_utc: string;
}

export interface ReservationOut {
  reservation_id: number;
  reference: string;
  user_id: number;
  vehicle_id: number;
  slot_id: number;
  area_id: number;
  area_name: string;
  area_location: string;
  slot_number: string;
  vehicle_plate: string;
  vehicle_type: VehicleType;
  confirmed_at: string;
  expires_at: string;
  closed_at: string | null;
  status: ReservationStatus;
  remaining_seconds: number;
  server_time_utc: string;
}

export interface AttendantVehicleLookupResponse {
  found: boolean;
  normalized_plate: string;
  vehicle: VehicleOut | null;
  matching_reservation: ReservationOut | null;
  other_area_reservation: ReservationOut | null;
  active_session_id: number | null;
  active_ticket_reference: string | null;
  can_register_walkin: boolean;
  can_check_in: boolean;
  conflict_reason: string | null;
  compatible_available_slots: SlotOut[];
  server_time_utc: string;
}

export interface TicketOut {
  ticket_id: number;
  session_id: number;
  reference: string;
  issued_at: string;
  area_id: number;
  area_name: string;
  area_location: string;
  slot_number: string;
  vehicle_plate: string;
  vehicle_type: VehicleType;
  hourly_rate_snapshot: string;
  entry_time: string;
  checkout_time: string | null;
  duration_seconds: number | null;
  billed_hours: number | null;
  fee_amount: string | null;
  status: SessionStatus;
  reservation_reference: string | null;
  payment_method: string | null;
  payment_amount: string | null;
  payment_local_reference: string | null;
  paid_at: string | null;
}

export interface ReceiptOut {
  payment_id: number;
  session_id: number;
  ticket_reference: string;
  area_name: string;
  area_location: string;
  slot_number: string;
  vehicle_plate: string;
  vehicle_type: VehicleType;
  hourly_rate_snapshot: string;
  entry_time: string;
  checkout_time: string;
  duration_seconds: number;
  billed_hours: number;
  fee_amount: string;
  amount_paid: string;
  payment_method: PaymentMethod;
  payment_method_label: string;
  local_reference: string | null;
  paid_at: string;
  recorded_by_name: string;
}

export interface NotificationOut {
  notice_id: number;
  event_type: string;
  message: string;
  is_read: boolean;
  created_at: string;
  read_at: string | null;
}

export interface NotificationsListResponse {
  unread_count: number;
  items: NotificationOut[];
}

export interface AdminUserOut {
  user_id: number;
  name: string;
  email: string;
  phone: string | null;
  role: UserRole;
  is_active: boolean;
  created_at: string;
  assigned_areas: AssignedAreaBrief[];
  vehicle_count: number;
  has_live_claim: boolean;
}

export interface SettingsOut {
  reservation_hold_minutes: number;
  display_timezone: string;
  session_idle_timeout_minutes: number;
}

export interface AdminDashboardResponse {
  selected_date: string;
  display_timezone: string;
  slot_totals: SlotCountsOut;
  live_sessions_count: number;
  awaiting_payment_count: number;
  paid_revenue_for_date: string;
  paid_transactions_for_date: number;
  areas: AreaOut[];
  server_time_utc: string;
}

export interface PaymentRecordOut {
  payment_id: number;
  session_id: number;
  ticket_reference: string;
  area_id: number;
  area_name: string;
  slot_number: string;
  vehicle_plate: string;
  amount: string;
  method: PaymentMethod;
  method_label: string;
  local_reference: string | null;
  paid_at: string;
  recorded_by_name: string;
}

export interface AreaReportRow {
  area_id: number;
  area_name: string;
  is_active: boolean;
  entries_count: number;
  completions_count: number;
  paid_revenue: string;
  current_available: number;
  current_reserved: number;
  current_occupied: number;
  current_inactive: number;
}

export interface AdminReportResponse {
  date_from: string;
  date_to: string;
  display_timezone: string;
  area_id: number | null;
  entries_count: number;
  completions_count: number;
  paid_transactions_count: number;
  paid_revenue_total: string;
  cash_revenue: string;
  simulated_digital_revenue: string;
  zero_fee_count: number;
  current_live_occupancy: SlotCountsOut;
  occupancy_percent: number;
  by_area: AreaReportRow[];
  generated_at_utc: string;
}

export interface AttendantDashboardSummary {
  assigned_area_count: number;
  available_slots_total: number;
  reserved_slots_total: number;
  occupied_slots_total: number;
  active_sessions_count: number;
  awaiting_payment_count: number;
  my_activity_count: number;
  my_completed_count: number;
}

export interface AttendantDashboardResponse {
  attendant: UserOut;
  summary: AttendantDashboardSummary;
  assigned_areas: AreaOut[];
  active_sessions: TicketOut[];
  awaiting_payment_sessions: TicketOut[];
  recent_activity: TicketOut[];
  server_time_utc: string;
}
