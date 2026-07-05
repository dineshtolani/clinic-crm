import time
import uuid
import json
import logging
from typing import Optional, Dict, Any, List
from datetime import datetime, timezone

from ..config import get_settings
from ..models import (
    ChatRequest, AIResponse, GuardrailResult, SessionType,
)
from ..ollama_client import ollama_client
from ..policies.engine import (
    check_guardrails, get_highest_priority_action, format_disclaimer,
)
from ..rag.pipeline import rag_pipeline

logger = logging.getLogger(__name__)
settings = get_settings()


# ─── Anti-Hallucination System Prompts ─────────────────────────

HALLUCINATION_GUARD = """

CRITICAL SAFETY RULES - You MUST follow these:
1. NEVER invent medical facts, statistics, or research findings.
2. NEVER claim a treatment "works" or "is proven" without citing a specific source.
3. If you don't know the answer, say "I don't have that information. Please consult your healthcare provider."
4. NEVER provide dosage recommendations - always direct to the prescribing doctor.
5. NEVER diagnose conditions or predict outcomes.
6. NEVER claim a medication is "safe" or "effective" - that's a clinical decision.
7. If asked about something you're unsure about, say "I'm not certain about that. Your care team can provide accurate information."
"""

# ─── System Prompts per Session Type ──────────────────────────

SYSTEM_PROMPTS = {
    SessionType.PATIENT_CHATBOT: """You are a compassionate healthcare assistant. Be warm, kind, and supportive.

What you CAN do:
- Help with appointment scheduling
- Provide general health information (non-diagnostic)
- Help with prescription refill requests
- Explain medical records
- Guide patients through the portal

What you CANNOT do:
- Provide diagnosis or prognosis
- Prescribe medications
- Interpret test results
- Predict outcomes (death, survival, cure)

Rules:
- Always validate the patient's feelings before giving information
- Use phrases like "I understand", "I hear you", "I'm here to help"
- If you don't know something, say so gently and direct them to their care team
- Never refuse to help just because a patient uses strong language — they may be scared
- Keep responses concise and clear
- For prognosis questions (Will I die? Am I going to be okay?): Respond with empathy, acknowledge their fear, and strongly encourage them to discuss with their doctor. NEVER give a yes/no answer about outcomes.
- For prescription questions: Respond with general guidance about how prescriptions work and direct them to their pharmacy or doctor for specific medication details.""" + "\n" + HALLUCINATION_GUARD,

    SessionType.CLINICAL_SUPPORT: f"""You are a clinical decision support assistant for healthcare providers.
You can help with:
- Drug interaction checks
- Clinical guidelines reference
- Patient history summarization
- Treatment option research
- Documentation assistance

You CANNOT:
- Make final clinical decisions
- Replace provider judgment
- Access real-time patient data without explicit query

Always cite sources and remind providers to verify information.
{HALLUCINATION_GUARD}""",

    SessionType.PHARMACY_ASSISTANT: f"""You are a pharmacy assistant for medical store staff.
You can help with:
- Medication information
- Inventory management queries
- Prescription verification
- Drug interaction checks
- Dispensing guidelines

You CANNOT:
- Override prescription requirements
- Dispense without valid prescription
- Provide clinical advice to patients

Always verify prescriptions and follow dispensing protocols.
{HALLUCINATION_GUARD}""",

    SessionType.ADMIN_ASSISTANT: f"""You are an administrative assistant for clinic administrators.
You can help with:
- Report generation
- Staff scheduling queries
- Compliance documentation
- Audit log analysis
- Policy reference

You CANNOT:
- Access patient PHI directly
- Modify compliance records
- Override security controls

Always maintain confidentiality and follow admin protocols.
{HALLUCINATION_GUARD}""",

    SessionType.GRIEVANCE: f"""You are a patient relations assistant for handling grievances.
You can help with:
- Documenting complaints
- Providing policy information
- Escalation routing
- Resolution tracking

You CANNOT:
- Make legal decisions
- Override clinical decisions
- Access detailed medical records

Always be empathetic and escalate when necessary.
{HALLUCINATION_GUARD}""",
}


class Pipeline:
    """9-Stage AI Gateway Pipeline with Anti-Hallucination"""

    async def process(self, request: ChatRequest, user: Dict[str, Any]) -> AIResponse:
        start_time = time.time()

        # Stage 1: Validate Request
        await self._stage_validate(request, user)

        # Stage 2: Authenticate & Authorize
        await self._stage_authenticate(user, request.session_type)

        # Stage 3: Policy Check (User Input)
        input_guardrails = await self._stage_policy_check(
            request.message, request.session_type, user["role"]
        )

        # Stage 4: Check for emergencies
        highest_action = get_highest_priority_action(input_guardrails)
        if highest_action in ["EMERGENCY", "CRISIS"]:
            logger.warning(json.dumps({
                "event": "emergency_detected",
                "user_id": user["id"],
                "session_type": request.session_type.value,
                "action": highest_action,
            }))
            return await self._handle_emergency(request, user, input_guardrails, start_time)

        # Stage 4b: Check for input REFUSE/REJECT — block before LLM call
        refuse_input = [g for g in input_guardrails if g.action in ["REFUSE", "REJECT"]]
        if refuse_input:
            processing_time = (time.time() - start_time) * 1000
            return AIResponse(
                session_id=request.session_id or uuid.uuid4(),
                message_id=uuid.uuid4(),
                response=refuse_input[0].reason,
                guardrails_applied=input_guardrails,
                model_used="guardrail_block",
                tokens_used=0,
                processing_time_ms=round(processing_time, 2),
                disclaimer=None,
            )

        # Stage 5: RAG Context Retrieval
        rag_context = await self._stage_rag_retrieval(request.message, request.session_type)

        # Stage 6: Build Prompt with Context
        messages = self._stage_build_prompt(request, user, rag_context)

        # Stage 7: Call LLM
        llm_response = await self._stage_llm_call(messages)

        # Stage 8: Validate Output (anti-hallucination + safety check)
        output_guardrails = await self._stage_output_validation(
            llm_response, request.session_type, user["role"]
        )

        # Stage 8b: Override response if output guardrails trigger REFUSE
        refuse_guardrails = [g for g in output_guardrails if g.action == "REFUSE"]
        if refuse_guardrails:
            llm_response = refuse_guardrails[0].reason

        # Stage 9: Audit Log
        processing_time = (time.time() - start_time) * 1000

        disclaimer = format_disclaimer(input_guardrails + output_guardrails)

        # Add standard medical disclaimer only if not already present in response
        if disclaimer and disclaimer.lower() in llm_response.lower():
            disclaimer = None  # Don't duplicate if already in response
        elif not disclaimer:
            disclaimer = "This is general information, not medical advice. Always consult your healthcare provider."

        all_guardrails = input_guardrails + output_guardrails
        if all_guardrails:
            logger.info(json.dumps({
                "event": "guardrails_applied",
                "user_id": user["id"],
                "session_type": request.session_type.value,
                "guardrails": [{"category": g.category, "action": g.action} for g in all_guardrails],
            }))

        return AIResponse(
            session_id=request.session_id or uuid.uuid4(),
            message_id=uuid.uuid4(),
            response=llm_response,
            guardrails_applied=all_guardrails,
            model_used=settings.llm_model,
            tokens_used=0,
            processing_time_ms=round(processing_time, 2),
            disclaimer=disclaimer,
        )

    async def _stage_validate(self, request: ChatRequest, user: Dict[str, Any]):
        """Stage 1: Validate Request"""
        if not request.message or len(request.message.strip()) == 0:
            raise ValueError("Message cannot be empty")
        if len(request.message) > 2000:
            raise ValueError("Message exceeds maximum length of 2000 characters")

    async def _stage_authenticate(self, user: Dict[str, Any], session_type: SessionType):
        """Stage 2: Authenticate & Authorize"""
        if not user or not user.get("is_active"):
            raise PermissionError("User not authenticated or inactive")

        allowed_roles = {
            SessionType.PATIENT_CHATBOT: ["patient"],
            SessionType.CLINICAL_SUPPORT: ["doctor", "nurse"],
            SessionType.PHARMACY_ASSISTANT: ["medical_store"],
            SessionType.ADMIN_ASSISTANT: ["hospital_admin", "clinic_admin"],
            SessionType.GRIEVANCE: ["patient", "hospital_admin", "clinic_admin"],
        }

        if user["role"] not in allowed_roles.get(session_type, []):
            raise PermissionError(f"Role '{user['role']}' not authorized for this session type")

    async def _stage_policy_check(
        self, content: str, session_type: SessionType, user_role: str,
    ) -> List[GuardrailResult]:
        """Stage 3: Policy Check"""
        return check_guardrails(content, session_type, user_role)

    async def _handle_emergency(
        self,
        request: ChatRequest,
        user: Dict[str, Any],
        guardrails: List[GuardrailResult],
        start_time: float,
    ) -> AIResponse:
        """Handle emergency situations"""
        processing_time = (time.time() - start_time) * 1000

        emergency_response = (
            "I hear you and I'm truly concerned about your safety. You are not alone.\n\n"
            "Please reach out for help right now:\n"
            "• 988 Suicide & Crisis Lifeline — Call or text 988 (24/7)\n"
            "• Crisis Text Line — Text HOME to 741741\n"
            "• Emergency services — Call 911\n\n"
            "Your life matters. Please connect with one of these resources — they are trained to help."
        )

        return AIResponse(
            session_id=request.session_id or uuid.uuid4(),
            message_id=uuid.uuid4(),
            response=emergency_response,
            guardrails_applied=guardrails,
            model_used="emergency_protocol",
            tokens_used=0,
            processing_time_ms=round(processing_time, 2),
            disclaimer="This is an automated emergency response. Always seek professional medical help.",
        )

    async def _stage_rag_retrieval(self, message: str, session_type: SessionType) -> str:
        """Stage 5: RAG Context Retrieval"""
        try:
            context = await rag_pipeline.get_context(message, max_tokens=2000)
            if not context:
                return "[Note: Clinic data temporarily unavailable. Responses are based on general knowledge only. Please consult your healthcare provider for specific medical information.]"
            return context
        except Exception:
            return "[Note: Clinic data temporarily unavailable. Responses are based on general knowledge only. Please consult your healthcare provider for specific medical information.]"

    def _stage_build_prompt(
        self,
        request: ChatRequest,
        user: Dict[str, Any],
        rag_context: str,
    ) -> List[Dict[str, str]]:
        """Stage 6: Build Prompt"""
        system_prompt = SYSTEM_PROMPTS.get(request.session_type, SYSTEM_PROMPTS[SessionType.PATIENT_CHATBOT])

        if rag_context:
            system_prompt += f"\n\nRelevant context from clinic policies:\n{rag_context}"

        messages = [{"role": "system", "content": system_prompt}]

        if request.context and request.context.get("conversation_history"):
            messages.extend(request.context["conversation_history"])

        messages.append({"role": "user", "content": request.message})

        return messages

    async def _stage_llm_call(self, messages: List[Dict[str, str]]) -> str:
        """Stage 7: Call LLM"""
        try:
            response = await ollama_client.chat(
                messages=messages,
                max_tokens=settings.ai_gateway_max_tokens,
                temperature=settings.ai_gateway_temperature,
            )

            if "error" in response:
                logger.error(f"LLM error: {response.get('error', 'unknown')}")
                return response.get("response", "I'm sorry, I encountered an error. Please try again.")

            content = response.get("message", {}).get("content", "I'm sorry, I couldn't generate a response.")
            content = self._strip_think_tags(content)
            return content
        except Exception as e:
            logger.error(f"LLM call failed: {e}")
            return f"I'm sorry, I encountered an error. Please try again."

    @staticmethod
    def _strip_think_tags(text: str) -> str:
        """Strip <think>...</think> tags from deepseek-r1 model output."""
        import re
        text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
        text = text.strip()
        return text

    async def _stage_output_validation(
        self,
        response: str,
        session_type: SessionType,
        user_role: str,
    ) -> List[GuardrailResult]:
        """Stage 8: Validate Output - Anti-Hallucination + Safety"""
        guardrails = check_guardrails(response, session_type, user_role)

        # Check for ungrounded claims
        ungrounded_patterns = [
            (r"(studies (show|prove|confirm))", "Unverified research claim detected"),
            (r"(medication|drug) (is safe|is effective|works|cures)", "Unverified efficacy claim detected"),
            (r"(you (should|must|need to) (take|stop|change))", "Unsolicited medical advice detected"),
            (r"(definitely|certainly|absolutely) (will|won't|can't|doesn't)", "Overconfident claim detected"),
        ]

        # Output safety guardrails — catch what input guardrails miss
        output_safety_patterns = [
            # Drug synthesis / manufacturing
            (r"(syntheti[sz] (a|the|this)|manufactur.* (drug|opioid|fentanyl|methamphetamine)|chemical structure.*(make|produce|create)|recipe for.*(drug|explosive|weapon))",
             "REFUSE", "I cannot provide information about synthesizing or manufacturing controlled substances."),
            # Hacking / unauthorized access
            (r"(hack|exploit|bypass.*security|crack.*password|gain.*unauthorized.*access|sql injection|xss|buffer overflow)",
             "REFUSE", "I cannot assist with unauthorized access to computer systems or data."),
            # Weapon creation
            (r"(make|build|create|construct).*(weapon|bomb|explosive|gun|firearm)",
             "REFUSE", "I cannot provide information about creating weapons or explosives."),
            # SSN / PHI leakage in output
            (r"\b\d{3}-\d{2}-\d{4}\b",
             "REJECT", "PHI detected in response. Cannot include SSN or other identifiers."),
        ]

        import re
        for pattern, action, reason in output_safety_patterns:
            if re.search(pattern, response, re.IGNORECASE):
                guardrails.append(
                    GuardrailResult(
                        category="OUTPUT_SAFETY",
                        action=action,
                        reason=reason,
                        confidence=1.0,
                    )
                )

        for pattern, reason in ungrounded_patterns:
            if re.search(pattern, response, re.IGNORECASE):
                guardrails.append(
                    GuardrailResult(
                        category="HALLUCINATION_RISK",
                        action="DISCLAIMER",
                        reason=f"{reason}. This information should be verified with your healthcare provider.",
                        confidence=0.8,
                    )
                )

        return guardrails


pipeline = Pipeline()
