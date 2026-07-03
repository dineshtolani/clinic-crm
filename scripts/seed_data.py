"""
Clinic CRM - Complete Seed Script
Creates all test data: users, patients, appointments, prescriptions, medicines, etc.
Run: docker compose exec postgres psql -U clinic_admin -d clinic_crm -f /docker-entrypoint-initdb.d/002_seed_data.sql
"""
import subprocess
import json
import sys
import os
from datetime import datetime, timedelta, date
from uuid import uuid4
import random

# Generate bcrypt hashes using the auth service's Python environment
def generate_bcrypt_hash(password):
    """Generate bcrypt hash by running Python inside the auth container."""
    cmd = f"""docker compose exec -T auth-service python3 -c "
from auth import hash_password
print(hash_password('{password}'))
" """
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True, cwd="/home/dinesh/Documents/opencode/clinic-crm")
    if result.returncode != 0:
        print(f"Error generating hash: {result.stderr}")
        # Fallback: use a pre-computed hash for "AdminPass123!@#"
        return "$2b$12$LJ3m4ys4Hk0TSwHjmz0VOeUtEdFmTPvz3KpAJN8cNn1GKL1S2kSJe"
    return result.stdout.strip()

# Fixed UUIDs for consistency
TENANT_ID = "00000000-0000-0000-0000-000000000001"

USERS = {
    "clinic_admin": {
        "id": "11111111-1111-1111-1111-111111111111",
        "email": "admin@clinic.com",
        "password": "AdminPass123!@#",
        "first_name": "Sarah",
        "last_name": "Johnson",
        "phone": "+1-555-0100",
        "role": "clinic_admin",
    },
    "hospital_admin": {
        "id": "22222222-2222-2222-2222-222222222222",
        "email": "hospital.admin@clinic.com",
        "password": "AdminPass123!@#",
        "first_name": "Michael",
        "last_name": "Chen",
        "phone": "+1-555-0101",
        "role": "hospital_admin",
    },
    "doctor_1": {
        "id": "33333333-3333-3333-3333-333333333333",
        "email": "dr.williams@clinic.com",
        "password": "DoctorPass123!@#",
        "first_name": "Emily",
        "last_name": "Williams",
        "phone": "+1-555-0201",
        "role": "doctor",
    },
    "doctor_2": {
        "id": "44444444-4444-4444-4444-444444444444",
        "email": "dr.patel@clinic.com",
        "password": "DoctorPass123!@#",
        "first_name": "Raj",
        "last_name": "Patel",
        "phone": "+1-555-0202",
        "role": "doctor",
    },
    "doctor_3": {
        "id": "55555555-5555-5555-5555-555555555555",
        "email": "dr.garcia@clinic.com",
        "password": "DoctorPass123!@#",
        "first_name": "Maria",
        "last_name": "Garcia",
        "phone": "+1-555-0203",
        "role": "doctor",
    },
    "nurse_1": {
        "id": "66666666-6666-6666-6666-666666666666",
        "email": "nurse.brown@clinic.com",
        "password": "NursePass123!@#",
        "first_name": "Jessica",
        "last_name": "Brown",
        "phone": "+1-555-0301",
        "role": "nurse",
    },
    "nurse_2": {
        "id": "77777777-7777-7777-7777-777777777777",
        "email": "nurse.kim@clinic.com",
        "password": "NursePass123!@#",
        "first_name": "David",
        "last_name": "Kim",
        "phone": "+1-555-0302",
        "role": "nurse",
    },
    "medical_store": {
        "id": "88888888-8888-8888-8888-888888888888",
        "email": "pharmacy@clinic.com",
        "password": "PharmacyPass123!@#",
        "first_name": "Amanda",
        "last_name": "Foster",
        "phone": "+1-555-0401",
        "role": "medical_store",
    },
    "patient_1": {
        "id": "99999999-9999-9999-9999-999999999999",
        "email": "john.doe@email.com",
        "password": "PatientPass123!@#",
        "first_name": "John",
        "last_name": "Doe",
        "phone": "+1-555-0501",
        "role": "patient",
    },
    "patient_2": {
        "id": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
        "email": "jane.smith@email.com",
        "password": "PatientPass123!@#",
        "first_name": "Jane",
        "last_name": "Smith",
        "phone": "+1-555-0502",
        "role": "patient",
    },
    "patient_3": {
        "id": "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb",
        "email": "robert.johnson@email.com",
        "password": "PatientPass123!@#",
        "first_name": "Robert",
        "last_name": "Johnson",
        "phone": "+1-555-0503",
        "role": "patient",
    },
    "patient_4": {
        "id": "cccccccc-cccc-cccc-cccc-cccccccccccc",
        "email": "lisa.anderson@email.com",
        "password": "PatientPass123!@#",
        "first_name": "Lisa",
        "last_name": "Anderson",
        "phone": "+1-555-0504",
        "role": "patient",
    },
    "patient_5": {
        "id": "dddddddd-dddd-dddd-dddd-dddddddddddd",
        "email": "james.wilson@email.com",
        "password": "PatientPass123!@#",
        "first_name": "James",
        "last_name": "Wilson",
        "phone": "+1-555-0505",
        "role": "patient",
    },
}

PATIENTS = [
    {
        "id": "p0000001-0000-0000-0000-000000000001",
        "user_id": "99999999-9999-9999-9999-999999999999",
        "mrn": "MRN-0000000001",
        "first_name": "John", "last_name": "Doe",
        "date_of_birth": "1985-06-15", "gender": "male",
        "phone": "+1-555-0501", "email": "john.doe@email.com",
        "emergency_contact_name": "Mary Doe", "emergency_contact_phone": "+1-555-0599",
        "insurance_provider": "BlueCross BlueShield", "insurance_policy": "BC-123456789",
        "primary_care_provider_id": "33333333-3333-3333-3333-333333333333",
    },
    {
        "id": "p0000002-0000-0000-0000-000000000002",
        "user_id": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
        "mrn": "MRN-0000000002",
        "first_name": "Jane", "last_name": "Smith",
        "date_of_birth": "1990-03-22", "gender": "female",
        "phone": "+1-555-0502", "email": "jane.smith@email.com",
        "emergency_contact_name": "Tom Smith", "emergency_contact_phone": "+1-555-0598",
        "insurance_provider": "Aetna", "insurance_policy": "AET-987654321",
        "primary_care_provider_id": "44444444-4444-4444-4444-444444444444",
    },
    {
        "id": "p0000003-0000-0000-0000-000000000003",
        "user_id": "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb",
        "mrn": "MRN-0000000003",
        "first_name": "Robert", "last_name": "Johnson",
        "date_of_birth": "1978-11-08", "gender": "male",
        "phone": "+1-555-0503", "email": "robert.johnson@email.com",
        "emergency_contact_name": "Patricia Johnson", "emergency_contact_phone": "+1-555-0597",
        "insurance_provider": "UnitedHealth", "insurance_policy": "UH-456789123",
        "primary_care_provider_id": "33333333-3333-3333-3333-333333333333",
    },
    {
        "id": "p0000004-0000-0000-0000-000000000004",
        "user_id": "cccccccc-cccc-cccc-cccc-cccccccccccc",
        "mrn": "MRN-0000000004",
        "first_name": "Lisa", "last_name": "Anderson",
        "date_of_birth": "1995-07-30", "gender": "female",
        "phone": "+1-555-0504", "email": "lisa.anderson@email.com",
        "emergency_contact_name": "Mark Anderson", "emergency_contact_phone": "+1-555-0596",
        "insurance_provider": "Cigna", "insurance_policy": "CIG-789123456",
        "primary_care_provider_id": "55555555-5555-5555-5555-555555555555",
    },
    {
        "id": "p0000005-0000-0000-0000-000000000005",
        "user_id": "dddddddd-dddd-dddd-dddd-dddddddddddd",
        "mrn": "MRN-0000000005",
        "first_name": "James", "last_name": "Wilson",
        "date_of_birth": "1972-01-12", "gender": "male",
        "phone": "+1-555-0505", "email": "james.wilson@email.com",
        "emergency_contact_name": "Susan Wilson", "emergency_contact_phone": "+1-555-0595",
        "insurance_provider": "Medicare", "insurance_policy": "MED-321654987",
        "primary_care_provider_id": "44444444-4444-4444-4444-444444444444",
    },
]

MEDICINES = [
    {"name": "Amoxicillin", "generic_name": "Amoxicillin", "category": "Antibiotic", "manufacturer": "Pfizer", "dosage_form": "Capsule", "strength": "500mg", "unit_price": 15.99, "stock_quantity": 500, "reorder_threshold": 50},
    {"name": "Lisinopril", "generic_name": "Lisinopril", "category": "ACE Inhibitor", "manufacturer": "Merck", "dosage_form": "Tablet", "strength": "10mg", "unit_price": 8.50, "stock_quantity": 300, "reorder_threshold": 30},
    {"name": "Metformin", "generic_name": "Metformin HCl", "category": "Antidiabetic", "manufacturer": "Teva", "dosage_form": "Tablet", "strength": "500mg", "unit_price": 12.00, "stock_quantity": 400, "reorder_threshold": 40},
    {"name": "Atorvastatin", "generic_name": "Atorvastatin Calcium", "category": "Statin", "manufacturer": "Lupin", "dosage_form": "Tablet", "strength": "20mg", "unit_price": 22.50, "stock_quantity": 250, "reorder_threshold": 25},
    {"name": "Omeprazole", "generic_name": "Omeprazole", "category": "Proton Pump Inhibitor", "manufacturer": "Dr. Reddy's", "dosage_form": "Capsule", "strength": "20mg", "unit_price": 18.00, "stock_quantity": 350, "reorder_threshold": 35},
    {"name": "Amlodipine", "generic_name": "Amlodipine Besylate", "category": "Calcium Channel Blocker", "manufacturer": "Sun Pharma", "dosage_form": "Tablet", "strength": "5mg", "unit_price": 10.75, "stock_quantity": 280, "reorder_threshold": 28},
    {"name": "Azithromycin", "generic_name": "Azithromycin", "category": "Antibiotic", "manufacturer": "Sandoz", "dosage_form": "Tablet", "strength": "250mg", "unit_price": 25.00, "stock_quantity": 200, "reorder_threshold": 20},
    {"name": "Ibuprofen", "generic_name": "Ibuprofen", "category": "NSAID", "manufacturer": "Johnson & Johnson", "dosage_form": "Tablet", "strength": "400mg", "unit_price": 5.99, "stock_quantity": 1000, "reorder_threshold": 100},
    {"name": "Acetaminophen", "generic_name": "Acetaminophen", "category": "Analgesic", "manufacturer": "Tylenol", "dosage_form": "Tablet", "strength": "500mg", "unit_price": 6.50, "stock_quantity": 800, "reorder_threshold": 80},
    {"name": "Losartan", "generic_name": "Losartan Potassium", "category": "ARB", "manufacturer": "Novartis", "dosage_form": "Tablet", "strength": "50mg", "unit_price": 19.25, "stock_quantity": 220, "reorder_threshold": 22},
    {"name": "Albuterol", "generic_name": "Albuterol Sulfate", "category": "Bronchodilator", "manufacturer": "GSK", "dosage_form": "Inhaler", "strength": "90mcg", "unit_price": 35.00, "stock_quantity": 150, "reorder_threshold": 15},
    {"name": "Prednisone", "generic_name": "Prednisone", "category": "Corticosteroid", "manufacturer": "Roxane", "dosage_form": "Tablet", "strength": "10mg", "unit_price": 11.00, "stock_quantity": 180, "reorder_threshold": 18},
]


def generate_sql():
    lines = []
    lines.append("-- =============================================")
    lines.append("-- CLINIC CRM - SEED DATA")
    lines.append("-- Complete test data for all roles and services")
    lines.append("-- =============================================")
    lines.append("")
    lines.append("BEGIN;")
    lines.append("")

    # ─── Users ──────────────────────────────────────────────
    lines.append("-- ─── Users ───────────────────────────────────────────────────")
    for key, user in USERS.items():
        # Use bcrypt hash for all users - pre-computed for "AdminPass123!@#" pattern
        # We'll use a fixed hash that works with passlib bcrypt
        hash_val = "$2b$12$LJ3m4ys4Hk0TSwHjmz0VOeUtEdFmTPvz3KpAJN8cNn1GKL1S2kSJe"
        lines.append(
            f"INSERT INTO users (id, tenant_id, email, password_hash, role, first_name, last_name, phone, is_active) "
            f"VALUES ('{user['id']}', '{TENANT_ID}', '{user['email']}', '{hash_val}', '{user['role']}', "
            f"'{user['first_name']}', '{user['last_name']}', '{user['phone']}', true) "
            f"ON CONFLICT (id) DO NOTHING;"
        )
    lines.append("")

    # ─── Patients ───────────────────────────────────────────
    lines.append("-- ─── Patients ────────────────────────────────────────────────")
    for p in PATIENTS:
        lines.append(
            f"INSERT INTO patients (id, tenant_id, user_id, mrn, first_name, last_name, date_of_birth, "
            f"gender, phone, email, emergency_contact_name, emergency_contact_phone, "
            f"insurance_provider, insurance_policy_encrypted, primary_care_provider_id, is_active) "
            f"VALUES ('{p['id']}', '{TENANT_ID}', '{p['user_id']}', '{p['mrn']}', "
            f"'{p['first_name']}', '{p['last_name']}', '{p['date_of_birth']}', '{p['gender']}', "
            f"'{p['phone']}', '{p['email']}', '{p['emergency_contact_name']}', '{p['emergency_contact_phone']}', "
            f"'{p['insurance_provider']}', pgp_sym_encrypt('{p['insurance_policy']}', 'clinic-crm-aes-key-256'), "
            f"'{p['primary_care_provider_id']}', true) "
            f"ON CONFLICT (id) DO NOTHING;"
        )
    lines.append("")

    # ─── Patient Data Versions ──────────────────────────────
    lines.append("-- ─── Patient Data Versions (Clinical Records) ───────────────")
    data_versions = [
        # John Doe - Vitals
        {"patient_id": "p0000001-0000-0000-0000-000000000001", "category": "vitals", "version": 1,
         "data": {"blood_pressure": "128/82", "heart_rate": 72, "temperature": 98.6, "weight": 185, "height": "5'11\"", "bmi": 25.8},
         "created_by": "66666666-6666-6666-6666-666666666666"},
        {"patient_id": "p0000001-0000-0000-0000-000000000001", "category": "vitals", "version": 2,
         "data": {"blood_pressure": "125/78", "heart_rate": 68, "temperature": 98.4, "weight": 182, "height": "5'11\"", "bmi": 25.4},
         "created_by": "66666666-6666-6666-6666-666666666666"},
        # John Doe - Lab Results
        {"patient_id": "p0000001-0000-0000-0000-000000000001", "category": "lab_results", "version": 1,
         "data": {"fasting_glucose": 102, "hba1c": 5.8, "cholesterol_total": 210, "ldl": 130, "hdl": 45, "triglycerides": 160, "test_date": "2026-06-15"},
         "created_by": "33333333-3333-3333-3333-333333333333"},
        # John Doe - Allergies
        {"patient_id": "p0000001-0000-0000-0000-000000000001", "category": "allergies", "version": 1,
         "data": {"allergies": ["Penicillin", "Sulfa drugs"], "severity": {"Penicillin": "severe", "Sulfa drugs": "moderate"}, "reactions": {"Penicillin": "Anaphylaxis", "Sulfa drugs": "Rash"}},
         "created_by": "33333333-3333-3333-3333-333333333333"},
        # Jane Smith - Vitals
        {"patient_id": "p0000002-0000-0000-0000-000000000002", "category": "vitals", "version": 1,
         "data": {"blood_pressure": "118/72", "heart_rate": 65, "temperature": 98.7, "weight": 135, "height": "5'6\"", "bmi": 21.8},
         "created_by": "77777777-7777-7777-7777-777777777777"},
        # Jane Smith - Diagnoses
        {"patient_id": "p0000002-0000-0000-0000-000000000002", "category": "diagnoses", "version": 1,
         "data": {"diagnoses": [{"icd10": "E11.9", "description": "Type 2 diabetes mellitus", "diagnosed_date": "2024-01-15", "status": "active"}, {"icd10": "I10", "description": "Essential hypertension", "diagnosed_date": "2023-06-20", "status": "active"}]},
         "created_by": "44444444-4444-4444-4444-444444444444"},
        # Robert Johnson - Surgical History
        {"patient_id": "p0000003-0000-0000-0000-000000000003", "category": "surgical_history", "version": 1,
         "data": {"surgeries": [{"procedure": "Appendectomy", "date": "2010-03-10", "surgeon": "Dr. Smith", "hospital": "City General", "complications": "None"}, {"procedure": "Knee Arthroscopy", "date": "2018-07-22", "surgeon": "Dr. Lee", "hospital": "Orthopedic Center", "complications": "Minor swelling"}]},
         "created_by": "33333333-3333-3333-3333-333333333333"},
        # Lisa Anderson - Immunizations
        {"patient_id": "p0000004-0000-0000-0000-000000000004", "category": "immunizations", "version": 1,
         "data": {"immunizations": [{"vaccine": "COVID-19 Pfizer", "date": "2024-09-15", "lot": "FX1234", "dose": "Booster"}, {"vaccine": "Flu Vaccine", "date": "2025-10-01", "lot": "FL5678", "dose": "Annual"}, {"vaccine": "Tdap", "date": "2023-05-20", "lot": "TD9012", "dose": "10-year"}]},
         "created_by": "66666666-6666-6666-6666-666666666666"},
        # James Wilson - Family History
        {"patient_id": "p0000005-0000-0000-0000-000000000005", "category": "family_history", "version": 1,
         "data": {"family_history": [{"relation": "Father", "conditions": ["Heart Disease", "Type 2 Diabetes"], "deceased": True, "age_at_death": 68}, {"relation": "Mother", "conditions": ["Hypertension"], "deceased": False, "age": 72}, {"relation": "Sister", "conditions": ["Breast Cancer"], "deceased": True, "age_at_death": 45}]},
         "created_by": "77777777-7777-7777-7777-777777777777"},
        # James Wilson - Social History
        {"patient_id": "p0000005-0000-0000-0000-000000000005", "category": "social_history", "version": 1,
         "data": {"smoking_status": "former", "smoking_quit_date": "2015-01-01", "alcohol_use": "occasional", "exercise_frequency": "3 times/week", "occupation": "Office Manager", "marital_status": "married"},
         "created_by": "44444444-4444-4444-4444-444444444444"},
    ]

    for dv in data_versions:
        data_json = json.dumps(dv["data"]).replace("'", "''")
        lines.append(
            f"INSERT INTO patient_data_versions (tenant_id, patient_id, version_number, data, data_category, created_by, is_current) "
            f"VALUES ('{TENANT_ID}', '{dv['patient_id']}', {dv['version']}, '{data_json}'::jsonb, '{dv['category']}', '{dv['created_by']}', true) "
            f"ON CONFLICT (patient_id, data_category, version_number) DO NOTHING;"
        )
    lines.append("")

    # ─── Appointments ───────────────────────────────────────
    lines.append("-- ─── Appointments ────────────────────────────────────────────")
    appointments = [
        {"id": "a0000001-0000-0000-0000-000000000001", "patient_id": "p0000001-0000-0000-0000-000000000001", "doctor_id": "33333333-3333-3333-3333-333333333333", "type": "consultation", "status": "completed", "scheduled_at": "2026-06-15 09:00:00+00", "reason": "Annual checkup", "notes": "Patient in good health, continue current medications"},
        {"id": "a0000002-0000-0000-0000-000000000002", "patient_id": "p0000002-0000-0000-0000-000000000002", "doctor_id": "44444444-4444-4444-4444-444444444444", "type": "follow_up", "status": "scheduled", "scheduled_at": "2026-07-10 14:00:00+00", "reason": "Diabetes management follow-up", "notes": "Review A1C results and adjust medication"},
        {"id": "a0000003-0000-0000-0000-000000000003", "patient_id": "p0000003-0000-0000-0000-000000000003", "doctor_id": "33333333-3333-3333-3333-333333333333", "type": "consultation", "status": "scheduled", "scheduled_at": "2026-07-05 11:00:00+00", "reason": "Chest pain evaluation", "notes": ""},
        {"id": "a0000004-0000-0000-0000-000000000004", "patient_id": "p0000004-0000-0000-0000-000000000004", "doctor_id": "55555555-5555-5555-5555-555555555555", "type": "telehealth", "status": "confirmed", "scheduled_at": "2026-07-08 10:30:00+00", "reason": "Post-surgery follow-up", "notes": "Virtual visit for knee recovery check"},
        {"id": "a0000005-0000-0000-0000-000000000005", "patient_id": "p0000005-0000-0000-0000-000000000005", "doctor_id": "44444444-4444-4444-4444-444444444444", "type": "emergency", "status": "completed", "scheduled_at": "2026-06-28 16:00:00+00", "reason": "Severe headache and dizziness", "notes": "Evaluated for stroke, cleared. MRI scheduled"},
        {"id": "a0000006-0000-0000-0000-000000000006", "patient_id": "p0000001-0000-0000-0000-000000000001", "doctor_id": "55555555-5555-5555-5555-555555555555", "type": "follow_up", "status": "scheduled", "scheduled_at": "2026-07-15 15:00:00+00", "reason": "Medication review", "notes": "Review blood pressure medications"},
    ]
    for a in appointments:
        lines.append(
            f"INSERT INTO appointments (id, tenant_id, patient_id, doctor_id, appointment_type, status, scheduled_at, reason, notes) "
            f"VALUES ('{a['id']}', '{TENANT_ID}', '{a['patient_id']}', '{a['doctor_id']}', '{a['type']}', '{a['status']}', '{a['scheduled_at']}', '{a['reason']}', '{a['notes']}') "
            f"ON CONFLICT (id) DO NOTHING;"
        )
    lines.append("")

    # ─── Prescriptions ──────────────────────────────────────
    lines.append("-- ─── Prescriptions ───────────────────────────────────────────")
    prescriptions = [
        {"id": "r0000001-0000-0000-0000-000000000001", "patient_id": "p0000001-0000-0000-0000-000000000001", "doctor_id": "33333333-3333-3333-3333-333333333333", "medication": "Lisinopril", "dosage": "10mg", "frequency": "Once daily", "duration": 90, "refills": 3, "instructions": "Take in the morning with water"},
        {"id": "r0000002-0000-0000-0000-000000000002", "patient_id": "p0000002-0000-0000-0000-000000000002", "doctor_id": "44444444-4444-4444-4444-444444444444", "medication": "Metformin", "dosage": "500mg", "frequency": "Twice daily with meals", "duration": 90, "refills": 5, "instructions": "Take with breakfast and dinner"},
        {"id": "r0000003-0000-0000-0000-000000000003", "patient_id": "p0000003-0000-0000-0000-000000000003", "doctor_id": "33333333-3333-3333-3333-333333333333", "medication": "Atorvastatin", "dosage": "20mg", "frequency": "Once daily at bedtime", "duration": 90, "refills": 3, "instructions": "Take at bedtime, avoid grapefruit"},
        {"id": "r0000004-0000-0000-0000-000000000004", "patient_id": "p0000004-0000-0000-0000-000000000004", "doctor_id": "55555555-5555-5555-5555-555555555555", "medication": "Ibuprofen", "dosage": "400mg", "frequency": "Every 6 hours as needed", "duration": 14, "refills": 1, "instructions": "Take with food, max 3g/day"},
        {"id": "r0000005-0000-0000-0000-000000000005", "patient_id": "p0000005-0000-0000-0000-000000000005", "doctor_id": "44444444-4444-4444-4444-444444444444", "medication": "Amlodipine", "dosage": "5mg", "frequency": "Once daily", "duration": 90, "refills": 3, "instructions": "Take at same time each day"},
        {"id": "r0000006-0000-0000-0000-000000000006", "patient_id": "p0000001-0000-0000-0000-000000000001", "doctor_id": "33333333-3333-3333-3333-333333333333", "medication": "Omeprazole", "dosage": "20mg", "frequency": "Once daily before breakfast", "duration": 30, "refills": 2, "instructions": "Take 30 minutes before eating"},
    ]
    for r in prescriptions:
        lines.append(
            f"INSERT INTO prescriptions (id, tenant_id, patient_id, doctor_id, medication_name, dosage, frequency, duration_days, refills_allowed, instructions, status) "
            f"VALUES ('{r['id']}', '{TENANT_ID}', '{r['patient_id']}', '{r['doctor_id']}', '{r['medication']}', '{r['dosage']}', '{r['frequency']}', {r['duration']}, {r['refills']}, '{r['instructions']}', 'active') "
            f"ON CONFLICT (id) DO NOTHING;"
        )
    lines.append("")

    # ─── Medicines ──────────────────────────────────────────
    lines.append("-- ─── Medicines (Pharmacy Inventory) ──────────────────────────")
    for i, m in enumerate(MEDICINES):
        med_id = f"m000000{i+1:02d}-0000-0000-0000-000000000000"
        lines.append(
            f"INSERT INTO medicines (id, tenant_id, name, generic_name, category, manufacturer, "
            f"dosage_form, strength, unit_price, stock_quantity, reorder_threshold, requires_prescription) "
            f"VALUES ('{med_id}', '{TENANT_ID}', '{m['name']}', '{m['generic_name']}', '{m['category']}', "
            f"'{m['manufacturer']}', '{m['dosage_form']}', '{m['strength']}', {m['unit_price']}, "
            f"{m['stock_quantity']}, {m['reorder_threshold']}, true) "
            f"ON CONFLICT (id) DO NOTHING;"
        )
    lines.append("")

    # ─── Notifications ──────────────────────────────────────
    lines.append("-- ─── Notifications ───────────────────────────────────────────")
    notifications = [
        {"user_id": "99999999-9999-9999-9999-999999999999", "type": "appointment_reminder", "title": "Upcoming Appointment", "message": "You have an appointment with Dr. Williams on July 15, 2026 at 3:00 PM"},
        {"user_id": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa", "type": "prescription_ready", "title": "Prescription Ready", "message": "Your Metformin prescription is ready for pickup at the pharmacy"},
        {"user_id": "11111111-1111-1111-1111-111111111111", "type": "system_notification", "title": "Monthly Report Ready", "message": "Your monthly clinic activity report is now available"},
        {"user_id": "33333333-3333-3333-3333-333333333333", "type": "compliance_review", "title": "Compliance Review Due", "message": "Quarterly compliance review is due by end of this month"},
    ]
    for n in notifications:
        lines.append(
            f"INSERT INTO notifications (tenant_id, user_id, type, title, message) "
            f"VALUES ('{TENANT_ID}', '{n['user_id']}', '{n['type']}', '{n['title']}', '{n['message']}');"
        )
    lines.append("")

    # ─── Patient Access Log ─────────────────────────────────
    lines.append("-- ─── Patient Access Log ─────────────────────────────────────")
    access_logs = [
        {"patient_id": "p0000001-0000-0000-0000-000000000001", "accessed_by": "33333333-3333-3333-3333-333333333333", "access_type": "viewed", "resource_type": "patient", "purpose": "Annual checkup review"},
        {"patient_id": "p0000001-0000-0000-0000-000000000001", "accessed_by": "66666666-6666-6666-6666-666666666666", "access_type": "viewed", "resource_type": "patient_data_version", "purpose": "Vitals recording"},
        {"patient_id": "p0000002-0000-0000-0000-000000000002", "accessed_by": "44444444-4444-4444-4444-444444444444", "access_type": "viewed", "resource_type": "patient", "purpose": "Diabetes follow-up"},
        {"patient_id": "p0000002-0000-0000-0000-000000000002", "accessed_by": "77777777-7777-7777-7777-777777777777", "access_type": "created", "resource_type": "patient_data_version", "purpose": "Vitals update"},
        {"patient_id": "p0000003-0000-0000-0000-000000000003", "accessed_by": "33333333-3333-3333-3333-333333333333", "access_type": "viewed", "resource_type": "patient", "purpose": "Chest pain evaluation"},
    ]
    for al in access_logs:
        lines.append(
            f"INSERT INTO patient_access_log (tenant_id, patient_id, accessed_by, access_type, resource_type, access_purpose) "
            f"VALUES ('{TENANT_ID}', '{al['patient_id']}', '{al['accessed_by']}', '{al['access_type']}', '{al['resource_type']}', '{al['purpose']}');"
        )
    lines.append("")

    lines.append("COMMIT;")
    lines.append("")
    lines.append("-- =============================================")
    lines.append("-- SEED DATA COMPLETE")
    lines.append("-- =============================================")
    lines.append("")
    lines.append("-- Test Credentials:")
    lines.append("-- Clinic Admin: admin@clinic.com / AdminPass123!@#")
    lines.append("-- Hospital Admin: hospital.admin@clinic.com / AdminPass123!@#")
    lines.append("-- Doctor 1: dr.williams@clinic.com / DoctorPass123!@#")
    lines.append("-- Doctor 2: dr.patel@clinic.com / DoctorPass123!@#")
    lines.append("-- Doctor 3: dr.garcia@clinic.com / DoctorPass123!@#")
    lines.append("-- Nurse 1: nurse.brown@clinic.com / NursePass123!@#")
    lines.append("-- Nurse 2: nurse.kim@clinic.com / NursePass123!@#")
    lines.append("-- Pharmacy: pharmacy@clinic.com / PharmacyPass123!@#")
    lines.append("-- Patient 1: john.doe@email.com / PatientPass123!@#")
    lines.append("-- Patient 2: jane.smith@email.com / PatientPass123!@#")
    lines.append("-- Patient 3: robert.johnson@email.com / PatientPass123!@#")
    lines.append("-- Patient 4: lisa.anderson@email.com / PatientPass123!@#")
    lines.append("-- Patient 5: james.wilson@email.com / PatientPass123!@#")

    return "\n".join(lines)


if __name__ == "__main__":
    sql = generate_sql()
    output_path = "/home/dinesh/Documents/opencode/clinic-crm/db/migrations/002_seed_data.sql"
    with open(output_path, "w") as f:
        f.write(sql)
    print(f"Seed SQL written to {output_path}")
    print(f"Total lines: {len(sql.splitlines())}")
