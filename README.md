# Clinic CRM

HIPAA-compliant multi-specialty clinic CRM with AI Gateway, role-based chatbot, RAG, and multi-tenant architecture.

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
| API Gateway | http://localhost:8000 | Main entry point |
| Auth Service | http://localhost:8001 | Authentication & authorization |
| AI Gateway | http://localhost:8002 | AI operations |
| API Docs | http://localhost:8000/docs | Swagger UI |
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

## HIPAA Compliance

- All PHI encrypted at rest (pgcrypto AES-256) and in transit (TLS 1.3)
- Immutable audit logs
- Role-based access control (RBAC)
- Break glass emergency access with mandatory review
- Patient data versioning
- AI Gateway with guardrails

## Development

### Phase 1 (Complete)
- [x] Project structure
- [x] Docker Compose setup
- [x] Database schema with encryption (pgcrypto AES-256)
- [x] Auth service (JWT, MFA, RBAC, 6 roles)
- [x] API Gateway (JWT validation, rate limiting)
- [x] AI Gateway with 9-stage pipeline
- [x] Mock LLM server (replace with Ollama in production)
- [x] 12 guardrail categories (emergency, prognosis, PHI, etc.)
- [x] Patient self-registration, login, MFA
- [x] Token refresh with rotation
- [x] Audit logging

### Phase 2 (Next)
- [ ] Patient management service (CRUD, search, data versions)
- [ ] Clinical operations service (appointments, encounters, notes)
- [ ] Pharmacy service (prescriptions, dispensing, inventory)
- [ ] Notification service (email, SMS, push)
- [ ] Audit service (reporting, compliance export)

### Phase 3
- [ ] Web frontend (React/Next.js)

### Phase 4
- [ ] Mobile app (React Native)

### Phase 5
- [ ] Kubernetes deployment
- [ ] Terraform infrastructure
- [ ] Monitoring & alerting

## License

Private - All rights reserved
