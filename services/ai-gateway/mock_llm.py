"""Mock Ollama server for testing the AI Gateway pipeline."""
from fastapi import FastAPI
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import uvicorn
import random

app = FastAPI(title="Mock Ollama")


class GenerateRequest(BaseModel):
    model: str
    prompt: str
    stream: bool = False
    system: Optional[str] = None
    options: Optional[Dict[str, Any]] = None


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    model: str
    messages: List[ChatMessage]
    stream: bool = False
    options: Optional[Dict[str, Any]] = None


MOCK_RESPONSES = {
    "default": [
        "I understand your question. As a healthcare assistant, I can help you with appointment scheduling, understanding your medical records, and navigating our patient portal. For specific medical advice, please consult your healthcare provider.",
        "Thank you for reaching out. I'm here to help you with general health information and clinic services. If you have urgent medical concerns, please contact your healthcare provider or call 911.",
        "I'd be happy to assist you with that. For prescription refills or appointment scheduling, you can use our patient portal or contact our clinic directly. Is there anything specific I can help you with?",
    ],
    "patient_chatbot": [
        "Hello! I'm your healthcare assistant. I can help you with:\n\n- Appointment scheduling\n- Understanding your medical records\n- Prescription refill requests\n- Navigating the patient portal\n\nHow can I assist you today?",
        "I understand you'd like to know about your upcoming appointment. Please log into the patient portal for the most up-to-date information, or call our clinic at (555) 123-4567.",
        "For prescription refills, you can:\n1. Use the patient portal\n2. Call your pharmacy directly\n3. Contact our clinic\n\nWould you like help with any of these options?",
    ],
    "clinical_support": [
        "Based on the clinical guidelines, I recommend reviewing the patient's history and current medications before proceeding. Would you like me to check for any drug interactions?",
        "The standard protocol for this condition includes initial assessment, diagnostic testing, and treatment planning. I can provide the detailed guidelines if needed.",
    ],
}


@app.get("/")
async def root():
    return {"status": "ok", "service": "mock-ollama"}


@app.get("/api/tags")
async def list_models():
    return {
        "models": [
            {
                "name": "llama3.1:latest",
                "size": 4700000000,
                "digest": "mock-digest-123",
                "modified_at": "2024-01-01T00:00:00Z",
            }
        ]
    }


@app.post("/api/generate")
async def generate(request: GenerateRequest):
    responses = MOCK_RESPONSES.get("default")
    response_text = random.choice(responses)

    return {
        "model": request.model,
        "response": response_text,
        "done": True,
        "total_duration": 50000000,
        "load_duration": 10000000,
        "prompt_eval_count": len(request.prompt.split()),
        "eval_count": len(response_text.split()),
    }


@app.post("/api/chat")
async def chat(request: ChatRequest):
    session_type = "default"
    if request.messages:
        last_msg = request.messages[-1].content.lower()
        if "emergency" in last_msg or "chest pain" in last_msg:
            response_text = "EMERGENCY DETECTED. If you are experiencing a medical emergency, please call 911 immediately or go to the nearest emergency room."
        elif any(w in last_msg for w in ["appointment", "schedule", "booking"]):
            session_type = "patient_chatbot"
            response_text = "I can help you schedule an appointment. Our clinic hours are Monday-Friday, 8 AM - 5 PM. Would you like to schedule a consultation, follow-up, or telehealth visit?"
        elif any(w in last_msg for w in ["prescription", "refill", "medication"]):
            session_type = "patient_chatbot"
            response_text = "For prescription refills, please contact your pharmacy or use the patient portal. If you need a new prescription, you'll need to schedule an appointment with your provider."
        elif any(w in last_msg for w in ["drug interaction", "clinical", "treatment"]):
            session_type = "clinical_support"
            response_text = "I can help with clinical decision support. Please provide the specific medications or conditions you'd like me to review, and I'll check for interactions or provide relevant guidelines."
        else:
            responses = MOCK_RESPONSES.get(session_type, MOCK_RESPONSES["default"])
            response_text = random.choice(responses)

    return {
        "model": request.model,
        "message": {"role": "assistant", "content": response_text},
        "done": True,
        "total_duration": 50000000,
        "load_duration": 10000000,
        "prompt_eval_count": 10,
        "eval_count": len(response_text.split()),
    }


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=11434)
