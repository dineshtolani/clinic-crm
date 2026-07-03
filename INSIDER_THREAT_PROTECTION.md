# Insider Threat Protection — Admin Access Controls

## The Problem

---

## Defense-in-Depth Strategy

---

## Layer 1: Cryptographic Boundary

Admin can manage infrastructure but CANNOT decrypt patient data. Encryption keys are split.

---

## Layer 2: Separation of Duties

---

## Layer 3: Access Justification (Just-in-Time Access)

---

## Layer 4: Behavioral Monitoring (AI-Powered)

---

## Layer 5: Cryptographic Audit Trail

---

## Layer 6: Legal & Organizational Deterrents

---

## Implementation Summary

---

## Access Flow Diagram

---

## Real Example: Curiosity Access Attempt

---

## Key Design Principles

| Principle | Implementation |
|-----------|---------------|
| **Zero Trust for Admins** | Admins treated as untrusted for PHI access |
| **Least Privilege** | Admin manages infra, NOT patient data |
| **Separation of Duties** | No single person can access data + modify audit |
| **Just-in-Time** | PHI access requires approval, time-limited |
| **Cryptographic Boundary** | Encryption keys held by different role than admin |
| **Behavioral Monitoring** | AI detects anomalies in real-time |
| **Immutable Audit** | Tamper-proof evidence trail |
| **Legal Deterrent** | Signed agreements + published consequences |
| **Defense in Depth** | 6 layers, no single point of failure |
