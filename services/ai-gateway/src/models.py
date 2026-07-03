from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from uuid import UUID
from enum import Enum


class SessionType(str, Enum):
    PATIENT_CHATBOT = "patient_chatbot"
    CLINICAL_SUPPORT = "clinical_support"
    PHARMACY_ASSISTANT = "pharmacy_assistant"
    ADMIN_ASSISTANT = "admin_assistant"
    GRIEVANCE = "grievance"


class ChatMessage(BaseModel):
    role: str = Field(..., pattern=r"^(user|assistant|system)$")
    content: str = Field(..., min_length=1, max_length=10000)


class ChatRequest(BaseModel):
    session_id: Optional[UUID] = None
    session_type: SessionType
    message: str = Field(..., min_length=1, max_length=10000)
    patient_id: Optional[UUID] = None
    context: Optional[Dict[str, Any]] = None


class GuardrailResult(BaseModel):
    category: str
    action: str  # ALLOW, DISCLAIMER, EXPLAIN_ONLY, DECLINE, EMERGENCY, CRISIS, REJECT
    reason: Optional[str] = None
    confidence: float = 1.0


class AIResponse(BaseModel):
    session_id: UUID
    message_id: UUID
    response: str
    guardrails_applied: List[GuardrailResult]
    model_used: str
    tokens_used: int
    processing_time_ms: float
    disclaimer: Optional[str] = None


class RAGQuery(BaseModel):
    query: str
    collection: str = "clinic_sops"
    top_k: int = 5
    filter_metadata: Optional[Dict[str, Any]] = None


class RAGResult(BaseModel):
    content: str
    metadata: Dict[str, Any]
    score: float


class PolicyCheckRequest(BaseModel):
    content: str
    session_type: SessionType
    user_role: str
    patient_id: Optional[UUID] = None


class PolicyCheckResponse(BaseModel):
    allowed: bool
    guardrails: List[GuardrailResult]
    modified_content: Optional[str] = None
    disclaimer: Optional[str] = None
