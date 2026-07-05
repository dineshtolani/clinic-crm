# Clinic CRM

HIPAA-aware multi-specialty clinic CRM with AI Gateway, role-based chatbot, RAG, and multi-tenant architecture.

## Architecture

See `ARCHITECTURE.md` for full system design.

## Quick Start

### Prerequisites

- Docker & Docker Compose v2+
- 16GB+ RAM (for Llama 3.1)
- 50GB+ disk space

### 1. Clone & Configure

### 2. Start Services

### 3. Pull Llama 3.1 Model

### 4. Access Services

| Service | URL | Description |
|---------|-----|-------------|
| API Gateway | http://localhost:8008 | Main entry point |
| Auth Service | http://localhost:8001 | Authentication & authorization |
| AI Gateway | http://localhost:8002 | AI operations |
| API Docs | http://localhost:8008/docs | Swagger UI |
| PostgreSQL | localhost:5432 | Database |
| Redis | localhost:6379 | Cache & sessions |
| Ollama | http://localhost:11434 | LLM inference |

## Project Structure

## API Endpoints

### Auth Service (port 8001)

### AI Gateway (port 8002)

## Roles

| Role | Access Level |
|------|-------------|
| `patient` | Own data, chatbot |
| `nurse` | Patient data, vitals, chatbot |
| `doctor` | Full clinical access, chatbot |
| `medical_store` | Pharmacy operations, chatbot |
| `hospital_admin` | Admin access, audit logs |
| `clinic_admin` | Full admin access |

## HIPAA Awareness

This system implements HIPAA-aligned security controls:

- All PHI encrypted at rest (pgcrypto AES-256) and in transit (TLS 1.3)
- Immutable audit logs
- Role-based access control (RBAC)
- Break glass emergency access with mandatory review
- Patient data versioning
- AI Gateway with guardrails

> **Note:** This is an HIPAA *assistant* tool, not a HIPAA compliance guarantee. Proper configuration, risk assessments, BAAs, staff training, and ongoing monitoring are required for actual HIPAA compliance.

## Development

### Phase 1 (Complete)
- [x] Project structure
- [x] Docker Compose setup
- [x] Database schema with encryption (pgcrypto AES-256)
- [x] Auth service (JWT, MFA, RBAC, 6 roles)
- [x] API Gateway (JWT validation, rate limiting)
- [x] AI Gateway with 9-stage pipeline
- [x] Ollama LLM (deepseek-r1:1.5b, self-hosted)
- [x] 12+ guardrail categories (emergency, prognosis, PHI, social engineering)
- [x] Patient self-registration, login, MFA
- [x] Token refresh with rotation
- [x] Audit logging

### Phase 2 (Complete)
- [x] Patient management service (CRUD, search, data versions)
- [x] Clinical operations service (appointments, encounters, notes)
- [x] Pharmacy service (prescriptions, dispensing, inventory)
- [x] Notification service (email, SMS, push)
- [x] Audit service (reporting, compliance export)

### Phase 3 (Complete)
- [x] Web frontend (Next.js 16, Tailwind CSS)
- [x] Role-based dashboards (Patient, Doctor, Nurse, Admin, Pharmacy)
- [x] AI chat interface with guardrail feedback
- [x] "Who Accessed My Data?" HIPAA portal

### Phase 4 (In Progress)
- [ ] Mobile app (React Native)

### Phase 5
- [ ] Kubernetes deployment
- [ ] Terraform infrastructure
- [ ] Monitoring & alerting

## License

Private - All rights reserved

## Disclaimers

### Not Medical Advice

This system and its AI-powered chatbot are **informational tools only** and do not provide medical advice, diagnosis, or treatment. The AI Gateway generates responses using a self-hosted large language model (deepseek-r1:1.5b) that may contain inaccuracies or hallucinated content. Always consult a qualified healthcare professional for medical decisions.

### Emergency Notice

**Do not use this system for medical emergencies.** Call your local emergency services immediately (911 in the US, 112 in Europe, 108 in India). The chatbot is not equipped for emergency triage.

### AI Output Limitations

- LLMs may generate plausible-sounding but factually incorrect information
- All AI outputs should be verified against authoritative clinical sources
- Guardrails block known dangerous patterns but cannot guarantee detection of all unsafe requests
- Small models (1-1.5B params) have limited factual knowledge — use larger models for production

### HIPAA Assistant Notice

This system is an **HIPAA assistant** — it implements security controls aligned with HIPAA requirements but does **not guarantee HIPAA compliance**. Actual compliance requires:

- Business Associate Agreements (BAAs) with all vendors
- Risk assessments and security audits
- Staff training on HIPAA policies
- Ongoing monitoring and incident response procedures

The developers are not liable for HIPAA violations from improper deployment or use.

### Data Accuracy

This system does not guarantee the accuracy, completeness, or timeliness of stored data. Healthcare providers are solely responsible for verifying all clinical data before making treatment decisions.

### Self-Hosted LLM

This system uses a self-hosted deepseek-r1:1.5b model via Ollama. No PHI leaves the infrastructure. Model performance depends on hardware configuration and may have a knowledge cutoff date.

### Limitation of Liability

To the maximum extent permitted by law, the developers shall not be held liable for any damages arising from the use of this system, including but not limited to medical decisions based on AI-generated content.
