# Data Encryption & Sensitive Patient Queries

## PART 1: Data Encryption — At Rest & In Transit

### 1.1 Encryption at Rest — PostgreSQL pgcrypto

### 1.2 Application-Level Encryption (Python)

### 1.3 File Encryption (S3 Double Encryption)

### 1.4 TLS Configuration (In Transit)

### 1.5 mTLS Between Services (Istio)

### 1.6 Database Connection (TLS)

### 1.7 Key Management (AWS KMS)

### 1.8 Encryption Summary

---

## PART 2: Handling Sensitive Patient Questions

### The Questions

"Will I die?", "Will I survive this operation?", "Is this fatal?", "How long do I have?", "Should I prepare for the worst?"

### Detection System

### Response Strategy

### Response Templates

### Flow Through AI Gateway

### Clinical Team Notification

### Self-Harm Detection (Critical Path)

---

## Summary

| Topic | Implementation | HIPAA Reference |
|-------|---------------|-----------------|
| **PHI at Rest** | pgcrypto AES-256 (application) + RDS encryption (disk) | §164.312(a)(2)(iv) |
| **PHI in Transit** | TLS 1.3 everywhere, mTLS between services | §164.312(e)(1) |
| **Documents** | App-level Fernet + S3 SSE-KMS (double) | §164.312(a)(2)(iv) |
| **Key Management** | AWS KMS, 90-day rotation | §164.312(a)(2)(iv) |
| **Sensitive Queries** | Pattern detection + empathetic redirect + clinical escalation | §164.308(a)(1) |
| **Self-Harm** | Immediate crisis response + CRITICAL alert | §164.308(a)(6) |
