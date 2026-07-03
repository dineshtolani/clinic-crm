# Clinic CRM — System Architecture

## 1. System Overview

A HIPAA-aware, multi-tenant CRM for distributed multi-specialty clinics. Core capabilities: appointment management, role-based chatbot with RAG, patient/doctor portals, medical store operations, and comprehensive audit logging.

---

## 2. Role-Based Access Control (RBAC) Matrix

### 2.1 Role Definitions

| Role | Description | Tenant Scope | MFA Required |
|------|-------------|--------------|--------------|
| `clinic_admin` | Superadmin for a clinic. Manages all operations, staff, config. | Own clinic only | Yes + Device Trust |
| `hospital_admin` | Admin across multiple clinics in a hospital network. | All clinics in network | Yes + Device Trust |
| `doctor` | Medical professional. Access to assigned patients only. | Own clinic | Yes |
| `nurse` | Clinical support. Limited patient access (vitals, meds, notes). | Own clinic | Yes |
| `medical_store` | Pharmacist / inventory manager. Prescriptions + stock. | Own clinic | Yes |
| `patient` | End user. Own records, appointments, chatbot. | Own profile only | Yes (SMS/TOTP) |

### 2.2 Permission Matrix

### 2.3 Access Enforcement Layers

---

## 3. Multi-Tenant Architecture

### 3.1 Isolation Strategy

**Recommendation**: Schema-per-tenant for PHI tables, RLS as secondary defense.

### 3.2 Tenant Context Flow

---

## 4. Database Schema (Core Tables)

### 4.1 Shared Schema (Public)

### 4.2 Per-Tenant Schema (e.g., `clinic_abc`)

### 4.3 Users Table (Shared)

---

## 5. Authentication & Authorization Flow

### 5.1 Login Flow

### 5.2 JWT Token Structure

### 5.3 Doctor-Patient Relationship Enforcement

---

## 6. RAG Pipeline Architecture

### 6.1 Two-Pipeline Design

### 6.2 Chatbot Query Flow

### 6.3 Role-Based RAG Access

---

## 7. Prompt Injection Protection & Guardrails

### 7.1 Multi-Layer Defense

### 7.2 System Prompt Template

### 7.3 PII Detection Patterns

---

## 8. Audit Logging Architecture

### 8.1 Audit Event Schema

### 8.2 Audit Actions Matrix

### 8.3 Immutable Audit Log Implementation

### 8.4 Audit Log Retention

---

## 9. Chatbot Conversation Flow (Per Role)

### 9.1 Patient Chatbot Experience

### 9.2 Doctor Chatbot Experience

### 9.3 Medical Store Chatbot Experience

---

## 10. API Surface

### 10.1 API Endpoints

### 10.2 Request/Response Examples

---

## 11. Security Controls Summary

---

## 12. Tech Stack

| Component | Technology | Justification |
|-----------|-----------|---------------|
| Frontend | React + TypeScript | SPA, role-based routing |
| API Gateway | Kong / Nginx | Rate limiting, JWT validation |
| Auth Service | Keycloak / Custom (FastAPI) | OAuth 2.0, OIDC, MFA |
| Backend Services | Python (FastAPI) | Async, type-safe, ML ecosystem |
| Primary DB | PostgreSQL 16 + pgcrypto | PHI encryption, RLS, schema isolation |
| Cache | Redis Cluster | Sessions, rate limiting, OTPs |
| Vector DB | pgvector (in PostgreSQL) | Single DB, no data movement |
| LLM | Llama 3.1 8B (self-hosted) | No PHI leaves infrastructure |
| Embeddings | all-MiniLM-L6-v2 (local) | Fast, accurate, no API calls |
| NER (PII) | spaCy + scispaCy | Medical entity recognition |
| Audit Store | TimescaleDB (on PostgreSQL) | Time-series optimized |
| Object Storage | S3 / MinIO (encrypted) | PHI documents, backups |
| Orchestration | Docker Compose (dev) / K8s (prod) | Container isolation |
| Monitoring | Prometheus + Grafana | Metrics, alerting |
| CI/CD | GitHub Actions | Automated testing, deployment |

---

## 13. Deployment Topology

---

## 14. Project Structure

---

## 15. Development Phases

---

*Document Version: 1.0*
*Last Updated: 2025-07-02*
*Classification: Internal - Confidential*
