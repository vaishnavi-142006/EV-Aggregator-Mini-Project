export type UserRole = 'ev_user' | 'charging_host' | 'admin';

export interface User {
  id: number;
  public_id: string;
  email: string;
  role: UserRole;
  is_active: boolean;
  is_suspended: boolean;
  is_email_verified: boolean;
  full_name: string;
  phone?: string | null;
  city?: string | null;
  state?: string | null;
  address?: string | null;
  preferred_language: 'en' | 'kn' | 'hi';
  prefer_solar: boolean;
  theme_preference: 'dark' | 'light';
  host_id?: number | null;
  host_verification_status?: string | null;
  created_at: string;
}

export interface Vehicle {
  id: number;
  user_id: number;
  nickname?: string | null;
  vehicle_category: 'scooter' | 'motorcycle' | 'car' | 'three_wheeler' | 'commercial';
  manufacturer: string;
  model: string;
  registration_number?: string | null;
  battery_capacity_kwh: number;
  current_battery_pct: number;
  target_battery_pct: number;
  max_charging_power_kw: number;
  supported_connectors: string;
  estimated_range_km: number;
  energy_consumption_kwh_per_km: number;
  estimated_remaining_range_km: number;
  is_primary: boolean;
  created_at: string;
}

export interface Connector {
  id: number;
  connector_type: string;
  current_type: 'AC' | 'DC';
  max_power_kw: number;
  port_count: number;
  status: string;
}

export interface AvailabilityRule {
  id: number;
  day_of_week: number;
  start_time: string;
  end_time: string;
  is_available: boolean;
}

export interface ChargingStation {
  id: number;
  host_id: number;
  host_name: string;
  host_verified: boolean;
  name: string;
  property_type: string;
  charger_category: string;
  current_type: 'AC' | 'DC';
  power_rating_kw: number;
  electricity_cost_per_kwh?: number | null;
  price_per_kwh: number;
  address: string;
  address_masked: boolean;
  approx_area: string;
  city: string;
  state: string;
  latitude: number;
  longitude: number;
  distance_km?: number | null;
  available_days: string;
  open_time: string;
  close_time: string;
  max_booking_minutes: number;
  parking_info?: string | null;
  has_solar: boolean;
  solar_capacity_kw: number;
  supported_vehicles: string;
  amenities?: string | null;
  image_url?: string | null;
  availability_status: 'available' | 'busy' | 'offline' | 'maintenance';
  is_active: boolean;
  is_demo_sample: boolean;
  average_rating: number;
  review_count: number;
  is_favorite: boolean;
  connectors: Connector[];
  availability_rules: AvailabilityRule[];
  created_at: string;
}

export interface Booking {
  final_cost_inr?: number;
  id: number;
  booking_reference: string;
  user_id: number;
  user_name?: string | null;
  host_id: number;
  host_name?: string | null;
  station_id: number;
  station_name: string;
  station_city: string;
  station_address: string;
  connector_id: number;
  connector_type: string;
  vehicle_id: number;
  vehicle_label: string;
  start_time: string;
  end_time: string;
  duration_minutes: number;
  initial_battery_pct: number;
  target_battery_pct: number;
  estimated_energy_kwh: number;
  agreed_price_per_kwh: number;
  estimated_cost_inr: number;
  status: string;
  host_remarks?: string | null;
  cancellation_reason?: string | null;
  session_id?: number | null;
  payment_id?: number | null;
  payment_status?: string | null;
  created_at: string;
}

export interface ChargingSession {
  id: number;
  session_code: string;
  booking_id: number;
  booking_reference: string;
  user_id: number;
  station_id: number;
  station_name: string;
  station_city: string;
  vehicle_id: number;
  vehicle_label: string;
  battery_capacity_kwh: number;
  status: 'active' | 'completed' | 'aborted';
  is_simulated: boolean;
  hardware_source: string;
  started_at: string;
  ended_at?: string | null;
  elapsed_seconds: number;
  remaining_estimated_seconds: number;
  initial_battery_pct: number;
  current_battery_pct: number;
  target_battery_pct: number;
  progress_pct: number;
  effective_power_kw: number;
  charging_efficiency: number;
  energy_delivered_kwh: number;
  billable_energy_kwh: number;
  rate_per_kwh: number;
  total_cost_inr: number;
  carbon_saved_kg: number;
  has_solar: boolean;
  payment_status?: string | null;
}

export interface PaymentRecord {
  id: number;
  transaction_id: string;
  invoice_number: string;
  booking_id: number;
  booking_reference: string;
  session_id?: number | null;
  user_id: number;
  host_id: number;
  station_name: string;
  station_city: string;
  customer_name: string;
  payment_method: string;
  gateway_mode: string;
  gateway_order_id?: string | null;
  energy_kwh: number;
  rate_per_kwh: number;
  gross_amount_inr: number;
  platform_commission_inr: number;
  host_net_amount_inr: number;
  currency: string;
  status: 'pending' | 'completed' | 'failed' | 'refunded';
  failure_reason?: string | null;
  paid_at?: string | null;
  created_at: string;
}

export interface NotificationItem {
  id: number;
  event_type: string;
  title: string;
  message: string;
  related_entity_type?: string | null;
  related_entity_id?: number | null;
  is_read: boolean;
  created_at: string;
}

export interface ReviewItem {
  id: number;
  booking_id: number;
  booking_reference: string;
  station_id: number;
  station_name: string;
  reviewer_user_id: number;
  reviewer_name: string;
  target_user_id: number;
  target_name: string;
  review_direction: 'user_to_host' | 'host_to_user';
  rating: number;
  comment?: string | null;
  is_verified_booking: boolean;
  is_reported: boolean;
  report_reason?: string | null;
  is_hidden: boolean;
  created_at: string;
}
