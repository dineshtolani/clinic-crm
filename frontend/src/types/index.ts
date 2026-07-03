export type UserRole = 'patient' | 'doctor' | 'nurse' | 'admin' | 'pharmacy' | 'clinic_admin';

export interface User {
  id: string;
  tenant_id: string;
  email: string;
  role: UserRole;
  first_name: string;
  last_name: string;
  phone: string;
  is_active: boolean;
  is_mfa_enabled: boolean;
  created_at: string;
}

export interface AuthResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}

export interface Patient {
  id: string;
  tenant_id: string;
  first_name: string;
  last_name: string;
  email: string;
  phone: string;
  date_of_birth: string;
  gender: string;
  address: string;
  blood_group: string;
  allergies: string[];
  emergency_contact_name: string;
  emergency_contact_phone: string;
  insurance_provider: string;
  insurance_policy_number: string;
  is_active: boolean;
  created_at: string;
}

export interface Appointment {
  id: string;
  tenant_id: string;
  patient_id: string;
  doctor_id: string;
  appointment_date: string;
  status: 'scheduled' | 'confirmed' | 'in_progress' | 'completed' | 'cancelled';
  type: string;
  reason: string;
  notes: string;
  patient_name?: string;
  doctor_name?: string;
}

export interface Prescription {
  id: string;
  tenant_id: string;
  patient_id: string;
  doctor_id: string;
  encounter_id: string;
  medication_name: string;
  dosage: string;
  frequency: string;
  duration_days: number;
  instructions: string;
  status: 'active' | 'completed' | 'discontinued';
  prescribed_date: string;
  patient_name?: string;
  doctor_name?: string;
}

export interface Medicine {
  id: string;
  tenant_id: string;
  name: string;
  generic_name: string;
  category: string;
  dosage_form: string;
  strength: string;
  manufacturer: string;
  unit_price: number;
  stock_quantity: number;
  reorder_level: number;
  is_active: boolean;
}

export interface Notification {
  id: string;
  tenant_id: string;
  user_id: string;
  title: string;
  message: string;
  type: 'info' | 'warning' | 'error' | 'success';
  is_read: boolean;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface AccessLogEntry {
  id: string;
  tenant_id: string;
  user_id: string;
  action: string;
  resource_type: string;
  resource_id: string;
  ip_address: string;
  user_agent: string;
  metadata: Record<string, unknown>;
  created_at: string;
  accessor_name?: string;
  accessor_role?: string;
}

export interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
  timestamp: Date;
  guardrails_applied?: GuardrailResult[];
  disclaimer?: string;
}

export interface GuardrailResult {
  category: string;
  action: string;
  reason: string;
  confidence: number;
}

export interface ChatResponse {
  session_id: string;
  message_id: string;
  response: string;
  guardrails_applied: GuardrailResult[];
  model_used: string;
  tokens_used: number;
  processing_time_ms: number;
  disclaimer: string;
}

export interface DashboardStats {
  total_patients?: number;
  total_appointments?: number;
  total_doctors?: number;
  total_medicines?: number;
  active_prescriptions?: number;
  pending_appointments?: number;
  today_appointments?: number;
  low_stock_medicines?: number;
}
