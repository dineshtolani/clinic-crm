# Clinic CRM — System Architecture

## 1. System Overview

A HIPAA-aware, multi-tenant CRM for distributed multi-specialty clinics. Core capabilities: appointment management, role-based chatbot with RAG, patient/doctor portals, medical store operations, and comprehensive audit logging.

### 1.1 High-Level Architecture

![System Architecture](docs/diagrams/system-architecture.svg)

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

| Role | Patient Data | Appointments | Prescriptions | Chatbot | Audit | Admin |
|------|:---:|:---:|:---:|:---:|:---:|:---:|
| `clinic_admin` | Read all | Full CRUD | Full | Yes | Read | Full |
| `hospital_admin` | Read all | Full CRUD | Full | Yes | Read | Cross-clinic |
| `doctor` | Own patients | Own patients | Write | Yes | Own | — |
| `nurse` | Limited | Assigned | Read | Yes | — | — |
| `medical_store` | — | — | Dispense | Yes | — | — |
| `patient` | Own only | Book own | View own | Yes | Own access | — |

### 2.3 Access Enforcement Layers

![Access Enforcement](docs/diagrams/access-enforcement.svg)

---

## 3. Multi-Tenant Architecture

### 3.1 Isolation Strategy

**Schema-per-tenant** for PHI tables + **RLS** as secondary defense.

### 3.2 Tenant Context Flow

![Tenant Flow](docs/diagrams/tenant-flow.svg)

### 3.3 Tenant Isolation Diagram

![Tenant Isolation](docs/diagrams/tenant-isolation.svg)

---

## 4. Database Schema (Core Tables)

### 4.1 Shared Schema (Public)

### 4.2 Per-Tenant Schema (e.g., `clinic_abc`)

### 4.3 Users Table (Shared)

### 4.4 Data Storage Overview

![Data Storage](docs/diagrams/data-storage.svg)

### 4.5 Patient Data Versioning

![Data Versioning](docs/diagrams/data-versioning.svg)

---

## 5. Authentication & Authorization Flow

### 5.1 Login Flow

![Auth Flow](docs/diagrams/auth-flow.svg)

### 5.2 JWT Token Structure

![Jwt Structure](docs/diagrams/jwt-structure.svg)

### 5.3 Doctor-Patient Relationship Enforcement

![Doctor Patient](docs/diagrams/doctor-patient.svg)

---

## 6. RAG Pipeline Architecture

### 6.1 Two-Pipeline Design

![Rag Pipeline Full](docs/diagrams/rag-pipeline-full.svg)

### 6.2 Chatbot Query Flow

![Data Flow](docs/diagrams/data-flow.svg)

### 6.3 Role-Based RAG Access

![Rag Access](docs/diagrams/rag-access.svg)

---

## 7. Prompt Injection Protection & Guardrails

### 7.1 Multi-Layer Defense

![Guardrails](docs/diagrams/guardrails.svg)

### 7.2 System Prompt Template

![Guardrails Prompt](docs/diagrams/guardrails-prompt.svg)

### 7.3 PII Detection Patterns

| Pattern | Regex | Action |
|---------|-------|--------|
| SSN | `\b\d{3}-\d{2}-\d{4}\b` | Redact |
| MRN | `\bMRN[:\s]*\w+\b` | Redact |
| Phone | `\b\d{3}[-.]?\d{3}[-.]?\d{4}\b` | Redact |
| Email | `\b[\w.-]+@[\w.-]+\.\w+\b` | Redact |
| DOB | `\b\d{2}/\d{2}/\d{4}\b` | Redact |

---

## 8. Audit Logging Architecture

### 8.1 Audit Event Schema

![Audit Schema](docs/diagrams/audit-schema.svg)

### 8.2 Audit Actions Matrix

| Action | Who | What | Retention |
|--------|-----|------|-----------|
| `LOGIN` | All users | Authentication events | 7 years |
| `LOGIN_FAILED` | All users | Failed attempts | 7 years |
| `VIEW_PATIENT` | Doctor, Nurse | Patient record access | 7 years |
| `VIEW_PATIENT_DATA` | Patient | "Who accessed my data?" | 7 years |
| `CREATE_APPOINTMENT` | Patient, Doctor | Appointment creation | 7 years |
| `PRESCRIBE` | Doctor | Prescription write | 7 years |
| `DISPENSE` | Medical Store | Drug dispensing | 7 years |
| `BREAK_GLASS` | Any user | Emergency access | 7 years |
| `EXPORT_DATA` | Admin | Data export | 7 years |
| `AI_QUERY` | All users | Chatbot interactions | 2 years |

### 8.3 Immutable Audit Log Implementation

![Immutable Audit](docs/diagrams/immutable-audit.svg)

### 8.4 Audit Log Retention

![Audit Retention](docs/diagrams/audit-retention.svg)

---

## 9. Chatbot Conversation Flow (Per Role)

### 9.1 Patient Chatbot Experience

![Chatbot Patient](docs/diagrams/chatbot-patient.svg)

### 9.2 Doctor Chatbot Experience

![Chatbot Doctor](docs/diagrams/chatbot-doctor.svg)

### 9.3 Medical Store Chatbot Experience

![Chatbot Pharmacy](docs/diagrams/chatbot-pharmacy.svg)

---

## 10. API Surface

### 10.1 API Endpoints

### 10.2 Request/Response Examples

---

## 11. Security Controls Summary

![Security Layers](docs/diagrams/security-layers.svg)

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

---

## 16. Disclaimers

### 16.1 Not Medical Advice

This system and its AI-powered chatbot are **informational tools only** and do not provide medical advice, diagnosis, or treatment recommendations. The AI Gateway, chatbot responses, and RAG-generated content are generated by a self-hosted large language model (Llama 3.1) and may contain inaccuracies, outdated information, or hallucinated content. Nothing in this system replaces the judgment of a qualified healthcare professional.

### 16.2 AI Output Limitations

- **Hallucination risk**: LLMs may generate plausible-sounding but factually incorrect medical information. All AI outputs should be verified against authoritative clinical sources before use.
- **No real-time data**: RAG context is based on stored clinic documents and patient records. It may not reflect the most recent clinical guidelines or a patient's current status.
- **Bias**: The underlying model may exhibit biases present in its training data, which could affect the quality or equity of AI-generated responses.
- **Guardrail bypass**: While the policy engine blocks known dangerous patterns, it cannot guarantee detection of all unsafe requests. Users should exercise caution.

### 16.3 Emergency Situations

This system **must not** be used for medical emergencies. If you are experiencing a medical emergency, call your local emergency services immediately (e.g., 911 in the US, 112 in Europe, 108 in India). The AI chatbot is not equipped to handle emergency triage and may provide delayed or inappropriate responses.

### 16.4 HIPAA Assistant Notice

This system is an **HIPAA assistant** — it implements security controls aligned with HIPAA requirements but does **not guarantee HIPAA compliance**. Actual compliance requires:

- Proper configuration of all security controls
- Regular risk assessments and audits
- Business Associate Agreements (BAAs) with all relevant parties
- Staff training on HIPAA policies and procedures
- Ongoing monitoring and incident response procedures
- Proper disposal of PHI when no longer needed

The developers of this system are not liable for any HIPAA violations that may result from improper deployment, configuration, or use.

### 16.5 Data Accuracy

This system does not guarantee the accuracy, completeness, or timeliness of any data stored within it, including but not limited to patient records, prescriptions, appointment details, or medication information. Healthcare providers are solely responsible for verifying all clinical data before making treatment decisions.

### 16.6 Limitation of Liability

To the maximum extent permitted by law, the developers and maintainers of this system shall not be held liable for any direct, indirect, incidental, special, exemplary, or consequential damages (including, but not limited to, procurement of substitute services, loss of use, data, or profits; or business interruption) arising out of or in connection with the use of this system, even if advised of the possibility of such damages.

### 16.7 Professional Medical Judgment

This system is intended to support, not replace, the professional medical judgment of qualified healthcare providers. All clinical decisions must be made by licensed professionals based on their individual assessment of each patient's condition, medical history, and specific circumstances.

### 16.8 Self-Hosted LLM Disclaimer

This system uses a self-hosted Llama 3.1 model for AI operations. While the model runs entirely on-premises and no PHI leaves the infrastructure:

- Model performance may vary based on hardware configuration
- Response quality depends on the prompt engineering and RAG context provided
- The model has a knowledge cutoff date and may not reflect the latest medical research
- Regular model updates and retraining may be needed to maintain accuracy

*Document Version: 1.0*
*Last Updated: 2025-07-02*
*Classification: Internal - Confidential*
