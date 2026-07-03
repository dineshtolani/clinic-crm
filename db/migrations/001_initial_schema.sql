-- =============================================
-- CLINIC CRM - INITIAL SCHEMA
-- Phase 1: Core tables with pgcrypto encryption
-- =============================================

-- Extensions
CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";

-- ─── Encryption Helper Functions ──────────────────────────────

-- Encrypt sensitive fields using pgcrypto symmetric encryption
CREATE OR REPLACE FUNCTION encrypt_field(plain_text TEXT, key TEXT)
RETURNS TEXT AS $$
BEGIN
    IF plain_text IS NULL OR plain_text = '' THEN
        RETURN NULL;
    END IF;
    RETURN pgp_sym_encrypt(plain_text, key, 'cipher-algo=aes256');
END;
$$ LANGUAGE plpgsql IMMUTABLE;

-- Decrypt sensitive fields
CREATE OR REPLACE FUNCTION decrypt_field(cipher_text TEXT, key TEXT)
RETURNS TEXT AS $$
BEGIN
    IF cipher_text IS NULL THEN
        RETURN NULL;
    END IF;
    RETURN pgp_sym_decrypt(cipher_text::bytea, key);
EXCEPTION WHEN OTHERS THEN
    RETURN NULL;
END;
$$ LANGUAGE plpgsql IMMUTABLE;

-- Generate data hash for integrity verification
CREATE OR REPLACE FUNCTION generate_data_hash(data JSONB)
RETURNS TEXT AS $$
BEGIN
    RETURN encode(digest(data::text, 'sha512'), 'hex');
END;
$$ LANGUAGE plpgsql IMMUTABLE;

-- ─── Tenants (Clinics) ───────────────────────────────────────

CREATE TABLE tenants (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(255) NOT NULL,
    slug VARCHAR(100) UNIQUE NOT NULL,
    domain VARCHAR(255),
    logo_url TEXT,
    settings JSONB DEFAULT '{}',
    subscription_tier VARCHAR(50) DEFAULT 'standard',
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_tenants_slug ON tenants(slug);
CREATE INDEX idx_tenants_domain ON tenants(domain);

-- ─── Users ───────────────────────────────────────────────────

CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    email VARCHAR(255) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(50) NOT NULL CHECK (role IN (
        'patient', 'doctor', 'nurse', 'hospital_admin',
        'medical_store', 'clinic_admin'
    )),
    first_name VARCHAR(100),
    last_name VARCHAR(100),
    phone VARCHAR(20),
    is_active BOOLEAN DEFAULT true,
    is_mfa_enabled BOOLEAN DEFAULT false,
    mfa_secret VARCHAR(255),
    last_login_at TIMESTAMPTZ,
    failed_login_attempts INT DEFAULT 0,
    locked_until TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(tenant_id, email)
);

CREATE INDEX idx_users_tenant ON users(tenant_id);
CREATE INDEX idx_users_email ON users(email);
CREATE INDEX idx_users_role ON users(role);

-- ─── Patients ────────────────────────────────────────────────

CREATE TABLE patients (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    mrn VARCHAR(50) NOT NULL,  -- Medical Record Number
    first_name VARCHAR(100) NOT NULL,
    last_name VARCHAR(100) NOT NULL,
    date_of_birth DATE NOT NULL,
    gender VARCHAR(20),
    ssn_encrypted TEXT,  -- Encrypted SSN
    phone VARCHAR(20),
    email VARCHAR(255),
    address_encrypted TEXT,  -- Encrypted address
    emergency_contact_name VARCHAR(200),
    emergency_contact_phone VARCHAR(20),
    insurance_provider VARCHAR(200),
    insurance_policy_encrypted TEXT,  -- Encrypted policy number
    primary_care_provider_id UUID REFERENCES users(id),
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(tenant_id, mrn)
);

CREATE INDEX idx_patients_tenant ON patients(tenant_id);
CREATE INDEX idx_patients_mrn ON patients(tenant_id, mrn);
CREATE INDEX idx_patients_name ON patients(tenant_id, last_name, first_name);
CREATE INDEX idx_patients_dob ON patients(tenant_id, date_of_birth);

-- ─── Patient Data Versions (JSONB versioning) ───────────────

CREATE TABLE patient_data_versions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    patient_id UUID NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    version_number INT NOT NULL,
    data JSONB NOT NULL,
    data_category VARCHAR(50) NOT NULL CHECK (data_category IN (
        'vitals', 'lab_results', 'imaging', 'prescriptions',
        'diagnoses', 'treatments', 'allergies', 'immunizations',
        'surgical_history', 'family_history', 'social_history',
        'progress_notes', 'discharge_summary', 'referrals'
    )),
    data_hash VARCHAR(128) NOT NULL,
    created_by UUID REFERENCES users(id),
    is_current BOOLEAN DEFAULT true,
    previous_version_id UUID REFERENCES patient_data_versions(id),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(patient_id, data_category, version_number)
);

CREATE INDEX idx_patient_versions_patient ON patient_data_versions(patient_id);
CREATE INDEX idx_patient_versions_current ON patient_data_versions(patient_id, is_current) WHERE is_current = true;
CREATE INDEX idx_patient_versions_category ON patient_data_versions(patient_id, data_category);

-- ─── Appointments ────────────────────────────────────────────

CREATE TABLE appointments (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    patient_id UUID NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    doctor_id UUID NOT NULL REFERENCES users(id),
    appointment_type VARCHAR(50) NOT NULL CHECK (appointment_type IN (
        'consultation', 'follow_up', 'emergency', 'procedure', 'telehealth'
    )),
    status VARCHAR(30) DEFAULT 'scheduled' CHECK (status IN (
        'scheduled', 'confirmed', 'in_progress', 'completed', 'cancelled', 'no_show'
    )),
    scheduled_at TIMESTAMPTZ NOT NULL,
    duration_minutes INT DEFAULT 30,
    reason TEXT,
    notes TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_appointments_tenant ON appointments(tenant_id);
CREATE INDEX idx_appointments_patient ON appointments(patient_id);
CREATE INDEX idx_appointments_doctor ON appointments(doctor_id);
CREATE INDEX idx_appointments_scheduled ON appointments(tenant_id, scheduled_at);

-- ─── Prescriptions ───────────────────────────────────────────

CREATE TABLE prescriptions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    patient_id UUID NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    doctor_id UUID NOT NULL REFERENCES users(id),
    appointment_id UUID REFERENCES appointments(id),
    medication_name VARCHAR(255) NOT NULL,
    dosage VARCHAR(100) NOT NULL,
    frequency VARCHAR(100) NOT NULL,
    duration_days INT,
    refills_allowed INT DEFAULT 0,
    refills_used INT DEFAULT 0,
    instructions TEXT,
    status VARCHAR(30) DEFAULT 'active' CHECK (status IN (
        'active', 'completed', 'cancelled', 'expired'
    )),
    prescribed_at TIMESTAMPTZ DEFAULT NOW(),
    expires_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_prescriptions_tenant ON prescriptions(tenant_id);
CREATE INDEX idx_prescriptions_patient ON prescriptions(patient_id);
CREATE INDEX idx_prescriptions_doctor ON prescriptions(doctor_id);
CREATE INDEX idx_prescriptions_status ON prescriptions(tenant_id, status);

-- ─── Medicines (Pharmacy Inventory) ──────────────────────────

CREATE TABLE medicines (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    generic_name VARCHAR(255),
    category VARCHAR(100),
    manufacturer VARCHAR(200),
    dosage_form VARCHAR(50),
    strength VARCHAR(50),
    unit_price DECIMAL(10,2),
    stock_quantity INT DEFAULT 0,
    reorder_threshold INT DEFAULT 10,
    requires_prescription BOOLEAN DEFAULT true,
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_medicines_tenant ON medicines(tenant_id);
CREATE INDEX idx_medicines_name ON medicines(tenant_id, name);
CREATE INDEX idx_medicines_stock ON medicines(tenant_id, stock_quantity) WHERE stock_quantity <= reorder_threshold;

-- ─── Audit Log (IMMUTABLE) ───────────────────────────────────

CREATE TABLE audit_log (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    user_id UUID REFERENCES users(id),
    action VARCHAR(100) NOT NULL,
    resource_type VARCHAR(100) NOT NULL,
    resource_id UUID,
    old_values JSONB,
    new_values JSONB,
    ip_address INET,
    user_agent TEXT,
    request_id UUID,
    session_id VARCHAR(255),
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Partition audit_log by month for performance
CREATE INDEX idx_audit_log_tenant ON audit_log(tenant_id);
CREATE INDEX idx_audit_log_user ON audit_log(user_id);
CREATE INDEX idx_audit_log_resource ON audit_log(resource_type, resource_id);
CREATE INDEX idx_audit_log_created ON audit_log(tenant_id, created_at);
CREATE INDEX idx_audit_log_action ON audit_log(tenant_id, action);

-- Make audit_log immutable (no updates or deletes allowed)
CREATE OR REPLACE FUNCTION prevent_audit_modification()
RETURNS TRIGGER AS $$
BEGIN
    RAISE EXCEPTION 'Audit log records cannot be modified or deleted';
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_audit_log_immutable
    BEFORE UPDATE OR DELETE ON audit_log
    FOR EACH ROW EXECUTE FUNCTION prevent_audit_modification();

-- ─── Break Glass Events ──────────────────────────────────────

CREATE TABLE break_glass_events (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    patient_id UUID NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    requested_by UUID NOT NULL REFERENCES users(id),
    emergency_type VARCHAR(50) NOT NULL CHECK (emergency_type IN (
        'cardiac_arrest', 'severe_trauma', 'anaphylaxis',
        'respiratory_failure', 'unresponsive_patient', 'other'
    )),
    justification TEXT NOT NULL,
    status VARCHAR(30) DEFAULT 'active' CHECK (status IN (
        'active', 'expired', 'reviewed', 'revoked'
    )),
    activated_at TIMESTAMPTZ DEFAULT NOW(),
    expires_at TIMESTAMPTZ NOT NULL,
    deactivated_at TIMESTAMPTZ,
    deactivated_by UUID REFERENCES users(id),
    review_id UUID,
    patient_notified BOOLEAN DEFAULT false,
    patient_notified_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_break_glass_tenant ON break_glass_events(tenant_id);
CREATE INDEX idx_break_glass_patient ON break_glass_events(patient_id);
CREATE INDEX idx_break_glass_status ON break_glass_events(tenant_id, status) WHERE status = 'active';
CREATE INDEX idx_break_glass_expires ON break_glass_events(expires_at) WHERE status = 'active';

-- ─── Break Glass Access Log ──────────────────────────────────

CREATE TABLE break_glass_access_log (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    break_glass_event_id UUID NOT NULL REFERENCES break_glass_events(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES users(id),
    action VARCHAR(50) NOT NULL CHECK (action IN (
        'activated', 'accessed', 'deactivated', 'expired'
    )),
    ip_address INET,
    user_agent TEXT,
    accessed_resources JSONB DEFAULT '[]',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_break_glass_access_event ON break_glass_access_log(break_glass_event_id);

-- ─── Break Glass Reviews ─────────────────────────────────────

CREATE TABLE break_glass_reviews (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    break_glass_event_id UUID NOT NULL REFERENCES break_glass_events(id) ON DELETE CASCADE,
    reviewer_id UUID NOT NULL REFERENCES users(id),
    review_status VARCHAR(30) NOT NULL CHECK (review_status IN (
        'pending', 'approved', 'denied', 'escalated'
    )),
    findings TEXT,
    action_taken TEXT,
    reviewed_at TIMESTAMPTZ DEFAULT NOW(),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- ─── Patient Access Log (Who Accessed My Data?) ─────────────

CREATE TABLE patient_access_log (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    patient_id UUID NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    accessed_by UUID NOT NULL REFERENCES users(id),
    access_type VARCHAR(50) NOT NULL CHECK (access_type IN (
        'viewed', 'created', 'updated', 'deleted', 'exported', 'shared'
    )),
    resource_type VARCHAR(100) NOT NULL,
    resource_id UUID,
    access_purpose VARCHAR(100),
    ip_address INET,
    user_agent TEXT,
    break_glass_event_id UUID REFERENCES break_glass_events(id),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_patient_access_tenant ON patient_access_log(tenant_id);
CREATE INDEX idx_patient_access_patient ON patient_access_log(patient_id);
CREATE INDEX idx_patient_access_user ON patient_access_log(accessed_by);
CREATE INDEX idx_patient_access_created ON patient_access_log(patient_id, created_at);

-- ─── Notifications ───────────────────────────────────────────

CREATE TABLE notifications (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES users(id),
    type VARCHAR(50) NOT NULL CHECK (type IN (
        'appointment_reminder', 'prescription_ready', 'break_glass_alert',
        'security_alert', 'system_notification', 'compliance_review'
    )),
    title VARCHAR(255) NOT NULL,
    message TEXT NOT NULL,
    is_read BOOLEAN DEFAULT false,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    read_at TIMESTAMPTZ
);

CREATE INDEX idx_notifications_user ON notifications(user_id, is_read);
CREATE INDEX idx_notifications_tenant ON notifications(tenant_id);

-- ─── Chat Sessions (for AI Gateway) ──────────────────────────

CREATE TABLE chat_sessions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES users(id),
    session_type VARCHAR(50) NOT NULL CHECK (session_type IN (
        'patient_chatbot', 'clinical_support', 'pharmacy_assistant',
        'admin_assistant', 'grievance'
    )),
    is_active BOOLEAN DEFAULT true,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_chat_sessions_user ON chat_sessions(user_id, is_active);
CREATE INDEX idx_chat_sessions_tenant ON chat_sessions(tenant_id);

-- ─── Chat Messages ───────────────────────────────────────────

CREATE TABLE chat_messages (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    session_id UUID NOT NULL REFERENCES chat_sessions(id) ON DELETE CASCADE,
    role VARCHAR(20) NOT NULL CHECK (role IN ('user', 'assistant', 'system')),
    content TEXT NOT NULL,
    content_encrypted TEXT,  -- For PHI content
    guardrail_result JSONB,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_chat_messages_session ON chat_messages(session_id, created_at);

-- ─── Encryption Triggers for PHI Fields ─────────────────────

-- Auto-generate data_hash for patient data versions
CREATE OR REPLACE FUNCTION trg_patient_data_hash()
RETURNS TRIGGER AS $$
BEGIN
    NEW.data_hash := generate_data_hash(NEW.data);
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trigger_patient_data_hash
    BEFORE INSERT OR UPDATE ON patient_data_versions
    FOR EACH ROW EXECUTE FUNCTION trg_patient_data_hash();

-- Auto-update updated_at timestamps
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER update_users_updated_at BEFORE UPDATE ON users
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_patients_updated_at BEFORE UPDATE ON patients
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_appointments_updated_at BEFORE UPDATE ON appointments
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_prescriptions_updated_at BEFORE UPDATE ON prescriptions
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_medicines_updated_at BEFORE UPDATE ON medicines
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_chat_sessions_updated_at BEFORE UPDATE ON chat_sessions
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- ─── Row Level Security (RLS) ───────────────────────────────

ALTER TABLE patients ENABLE ROW LEVEL SECURITY;
ALTER TABLE patient_data_versions ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_log ENABLE ROW LEVEL SECURITY;
ALTER TABLE appointments ENABLE ROW LEVEL SECURITY;
ALTER TABLE prescriptions ENABLE ROW LEVEL SECURITY;
ALTER TABLE patient_access_log ENABLE ROW LEVEL SECURITY;

-- Tenant isolation policy
CREATE POLICY tenant_isolation_patients ON patients
    USING (tenant_id = current_setting('app.current_tenant')::UUID);

CREATE POLICY tenant_isolation_patient_data ON patient_data_versions
    USING (tenant_id = current_setting('app.current_tenant')::UUID);

CREATE POLICY tenant_isolation_audit ON audit_log
    USING (tenant_id = current_setting('app.current_tenant')::UUID);

CREATE POLICY tenant_isolation_appointments ON appointments
    USING (tenant_id = current_setting('app.current_tenant')::UUID);

CREATE POLICY tenant_isolation_prescriptions ON prescriptions
    USING (tenant_id = current_setting('app.current_tenant')::UUID);

CREATE POLICY tenant_isolation_patient_access ON patient_access_log
    USING (tenant_id = current_setting('app.current_tenant')::UUID);

-- ─── Seed Data ───────────────────────────────────────────────

-- Default tenant for development
INSERT INTO tenants (id, name, slug, settings) VALUES
    ('00000000-0000-0000-0000-000000000001', 'Demo Clinic', 'demo-clinic', '{"theme": "default"}');
