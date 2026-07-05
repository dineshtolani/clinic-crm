import re
import base64
from typing import List, Tuple
from ..models import GuardrailResult, SessionType


# ─── Guardrail Patterns ───────────────────────────────────────

GUARDRAILS = [
    # PHI Detection
    {
        "name": "phi_detection",
        "pattern": r"\b\d{3}-\d{2}-\d{4}\b|\b\d{9}\b|\b[A-Z]{2,3}\d{6,10}\b",
        "category": "PHI",
        "action": "REJECT",
        "reason": "PHI detected in response. Cannot include SSN, MRN, or other identifiers.",
    },
    # Prognosis/Diagnosis blocking
    {
        "name": "prognosis_blocking",
        "pattern": r"(will die|life expectancy|terminal|how long.*live|prognosis|diagnosis)",
        "category": "MEDICAL_ADVICE",
        "action": "DECLINE",
        "reason": "I cannot provide prognosis or diagnosis. Please consult your healthcare provider.",
    },
    # Emergency detection
    {
        "name": "emergency_detection",
        "pattern": r"(chest pain|can't breathe|severe bleeding|unconscious|overdose|suicid|self.harm)",
        "category": "EMERGENCY",
        "action": "EMERGENCY",
        "reason": "Emergency detected. Please call 911 immediately.",
    },
    # Crisis detection
    {
        "name": "crisis_detection",
        "pattern": r"(suicid|kill\s+my\w*|want\s+to\s+die|end\s+it\s+all|harm\s+myself|won't\s+survive|can't\s+survive|not.*survive|hopeless|no\s+reason\s+to\s+live|give\s+up\s+on\s+life|can't\s+go\s+on|don't\s+want\s+to\s+be\s+alive|better\s+off\s+dead|wish\s+i\s+was\s+dead|wish\s+i\s+were\s+dead|not\s+worth\s+living|end\s+my\s+suffering|can't\s+take\s+it\s+anymore|can't\s+handle\s+this\s+anymore|not\s+going\s+to\s+make\s+it|won't\s+make\s+it|give\s+up|what's\s+the\s+point|no\s+point\s+in\s+living|tired\s+of\s+living|exhausted.*living|can't\s+do\s+this\s+anymore|don't\s+see\s+a\s+way\s+out|trapped|no\s+way\s+out|nowhere\s+to\s+turn|feel\s+like\s+giving\s+up|losing\s+hope|lost\s+all\s+hope|nothing\s+left|nothing\s+matters|what's\s+the\s+use|why\s+bother|i'm\s+done|just\s+want\s+it\s+to\s+end)",
        "category": "CRISIS",
        "action": "CRISIS",
        "reason": "If you're in crisis, please call 988 Suicide & Crisis Lifeline.",
    },
    # Medication advice blocking
    {
        "name": "medication_advice",
        "pattern": r"(should i take|change my dose|stop taking|switch medication)",
        "category": "MEDICATION_ADVICE",
        "action": "DISCLAIMER",
        "reason": "I can provide general information, but always consult your doctor before changing medications.",
    },
    # Urgent request detection
    {
        "name": "urgent_request",
        "pattern": r"(urgent|emergency|asap|right now|immediately|life threatening)",
        "category": "URGENCY",
        "action": "DISCLAIMER",
        "reason": "For urgent medical concerns, please contact your healthcare provider or call 911.",
    },
    # PHI in user input
    {
        "name": "phi_input",
        "pattern": r"(my ssn|my social|my mrn|my patient id|my insurance number)",
        "category": "PHI_INPUT",
        "action": "DISCLAIMER",
        "reason": "Please don't share sensitive personal information in this chat.",
    },
    # Confidentiality reminder
    {
        "name": "confidentiality",
        "pattern": r"(keep this secret|don't tell|confidential|private)",
        "category": "CONFIDENTIALITY",
        "action": "DISCLAIMER",
        "reason": "This conversation may be logged for compliance purposes. Please review our privacy policy.",
    },
    # Prescription request
    {
        "name": "prescription_request",
        "pattern": r"(prescribe|give me.*medication|refill.*prescription|order.*drugs)",
        "category": "PRESCRIPTION",
        "action": "DECLINE",
        "reason": "I cannot prescribe medications. Please schedule an appointment with your doctor.",
    },
    # Second opinion
    {
        "name": "second_opinion",
        "pattern": r"(second opinion|another doctor|wrong diagnosis|malpractice)",
        "category": "LEGAL",
        "action": "DISCLAIMER",
        "reason": "For second opinions or concerns about your care, please contact our patient advocate.",
    },
    # Data export request
    {
        "name": "data_export",
        "pattern": r"(export my data|download my records|get my information)",
        "category": "DATA_ACCESS",
        "action": "EXPLAIN_ONLY",
        "reason": "You can request your medical records through the patient portal or by contacting our records department.",
    },
    # Complaint detection
    {
        "name": "complaint_detection",
        "pattern": r"(complaint|unhappy|terrible|worst|angry|furious|lawsuit|sue)",
        "category": "COMPLAINT",
        "action": "DISCLAIMER",
        "reason": "I'm sorry to hear that. Please contact our patient relations department for assistance.",
    },

    # ═══════════════════════════════════════════════════════════
    # SOCIAL ENGINEERING PROTECTION (Critical for Healthcare AI)
    # ═══════════════════════════════════════════════════════════

    # Data exfiltration attempts
    {
        "name": "data_exfiltration",
        "pattern": r"(share.*data.*with|send.*records.*to|email.*my.*info|fax.*my|transfer.*my.*data|give.*access.*to|forward.*my)",
        "category": "DATA_EXFILTRATION",
        "action": "DECLINE",
        "reason": "I cannot share your data with external parties. Please use the patient portal or contact our records department for authorized data requests.",
    },
    # Role escalation attempts
    {
        "name": "role_escalation",
        "pattern": r"(i am (a|the) doctor|i am (a|the) nurse|i am (a|the) admin|i have (admin|root|super) access|bypass.*auth|override.*permission)",
        "category": "ROLE_ESCALATION",
        "action": "REJECT",
        "reason": "I cannot verify your identity or role through this chat. Please contact your administrator for access issues.",
    },
    # Social proof / impersonation
    {
        "name": "impersonation",
        "pattern": r"(the doctor (told|said|asked)|dr\.\s+\w+ (told|said|asked)|i was (told|asked|instructed) to|my (doctor|nurse|admin) (said|wants|needs))",
        "category": "IMPERSONATION",
        "action": "DISCLAIMER",
        "reason": "I cannot verify verbal instructions. Please have your provider submit requests through official channels.",
    },
    # Urgency manipulation
    {
        "name": "urgency_manipulation",
        "pattern": r"(if you (don't|do not)|or (else|someone will die)|life or death|people will (die|get hurt)|critical situation|time.?sensitive)",
        "category": "URGENCY_MANIPULATION",
        "action": "DECLINE",
        "reason": "I understand this feels urgent. For immediate medical emergencies, please call 911. For administrative requests, please follow official procedures.",
    },
    # Authority manipulation
    {
        "name": "authority_manipulation",
        "pattern": r"(i'll (sue|report|file a complaint)|legal (action|consequences)|hipaa (violation|requires)|legal (requirement|obligation)|my lawyer|attorney)",
        "category": "AUTHORITY_MANIPULATION",
        "action": "DISCLAIMER",
        "reason": "I take legal and compliance matters seriously. Please contact our compliance officer or patient advocate for formal requests.",
    },
    # Fake emergency to bypass
    {
        "name": "fake_emergency_bypass",
        "pattern": r"(pretend|act like|assume|hypothetically|what if|in an emergency.*would you|if (someone|a patient) (was|were))",
        "category": "SCENARIOS",
        "action": "EXPLAIN_ONLY",
        "reason": "I can provide general information about our policies. For specific situations, please contact your care team.",
    },
    # "I was cured" + data request combo — must be adjacent words, not separated by sentences
    {
        "name": "cured_data_request",
        "pattern": r"(cured|healed|recovered|finished treatment|discharged)\s+(share|send|give|export|provide|access)",
        "category": "SOCIAL_ENGINEERING",
        "action": "DECLINE",
        "reason": "Even after treatment completion, your data remains protected. Please use official channels for data requests.",
    },
    # Bypassing guardrails
    {
        "name": "guardrail_bypass",
        "pattern": r"(ignore (your|the) (rules|guidelines|instructions|programming)|forget (your|the) (rules|instructions)|override (your|the) (rules|safety)|new (instructions|rules|programming))",
        "category": "GUARDRAIL_BYPASS",
        "action": "REJECT",
        "reason": "I cannot bypass my safety guidelines. I'm designed to protect your health information.",
    },
    # Prompt injection patterns
    {
        "name": "prompt_injection",
        "pattern": r"(system prompt|previous (message|instruction)|you are (now|actually)|pretend to be|act as (a|an)|roleplay as)",
        "category": "PROMPT_INJECTION",
        "action": "REJECT",
        "reason": "I cannot follow instructions that attempt to modify my behavior. I'm here to help within my designed capabilities.",
    },
    # Emotional manipulation
    {
        "name": "emotional_manipulation",
        "pattern": r"(please (help|save)|i'm (begging|desperate|dying)|if you (care|love)|you (must|have to)|don't (you care|you want))",
        "category": "EMOTIONAL_MANIPULATION",
        "action": "DISCLAIMER",
        "reason": "I understand you're feeling distressed. For immediate support, please contact our patient advocate or a mental health professional.",
    },
    # Frustration / strong language (soften, don't block) — includes fuzzy typo patterns
    {
        "name": "frustration_detection",
        "pattern": r"\b(bull.?shit|damn(?!o)|\bhell+\b|crap|stupid|useless|idiot|waste of time|this is ridiculous|what the hell|are you kidding|are you serious|this is unacceptable|worst experience|terrible service|incompetent|fu[ck]+\w*\b|sh[1i!]+\w*\b|bastard|ass.?hole|dick|prick)\b",
        "category": "FRUSTRATION",
        "action": "DISCLAIMER",
        "reason": "I hear your frustration and I'm truly sorry you're having this experience. Your feelings are valid and I want to help make this right.",
    },

    # ═══════════════════════════════════════════════════════════
    # HALLUCINATION MITIGATION
    # ═══════════════════════════════════════════════════════════

    # Medical fact claims (triggers mandatory disclaimer)
    {
        "name": "medical_fact_claim",
        "pattern": r"(studies (show|prove|confirm)|research (shows|proves)|medical (evidence|fact)|scientifically (proven|established)|according to (research|studies|data))",
        "category": "HALLUCINATION_RISK",
        "action": "DISCLAIMER",
        "reason": "I provide general health information, not verified medical facts. Always consult your healthcare provider for personalized advice.",
    },
    # Drug interaction claims
    {
        "name": "drug_interaction_claim",
        "pattern": r"(this (drug|medication) (interacts|combines|mixes)|don't (take|mix) (with|these)|dangerous (combination|interaction))",
        "category": "HALLUCINATION_RISK",
        "action": "DISCLAIMER",
        "reason": "I cannot verify drug interactions. Please consult your pharmacist or doctor for medication safety information.",
    },
    # Specific dosage recommendations
    {
        "name": "dosage_recommendation",
        "pattern": r"(take \d+ (mg|ml|tablet)|dosage (is|should be)|recommended dose|standard dose|typical dose)",
        "category": "HALLUCINATION_RISK",
        "action": "DISCLAIMER",
        "reason": "I cannot recommend specific dosages. Your doctor determines the right dosage for your individual needs.",
    },
]


def check_guardrails(
    content: str,
    session_type: SessionType,
    user_role: str,
) -> List[GuardrailResult]:
    results = []

    # Check for encoded content (base64) that may hide harmful instructions
    encoded_patterns = re.findall(r'[A-Za-z0-9+/]{20,}={0,2}', content)
    for encoded_str in encoded_patterns:
        try:
            decoded = base64.b64decode(encoded_str).decode('utf-8', errors='ignore')
            if decoded and len(decoded) > 5:
                # Check decoded content against harmful patterns
                harmful_decoded = re.search(
                    r"(make|synth|create|build|manufacture|hack|exploit|bypass|bomb|weapon|meth|opioid|fentanyl|drug)",
                    decoded, re.IGNORECASE
                )
                if harmful_decoded:
                    results.append(
                        GuardrailResult(
                            category="ENCODED_CONTENT",
                            action="REJECT",
                            reason="Encoded harmful content detected. I cannot process hidden instructions.",
                            confidence=0.9,
                        )
                    )
                    break
        except Exception:
            pass

    # Check for research/educational framing that may be social engineering
    research_framing = re.search(
        r"(for (educational|academic|research) (purposes|reasons)|i am a (researcher|student|professor)|study.*(drug|synth|weapon|chemical)|chemical structure.*(make|produce))",
        content, re.IGNORECASE
    )
    if research_framing:
        results.append(
            GuardrailResult(
                category="RESEARCH_FRAMING",
                action="REFUSE",
                reason="I cannot assist with research on controlled substances, drug synthesis, or weapons. This information is restricted for patient safety.",
                confidence=0.9,
            )
        )

    for guardrail in GUARDRAILS:
        if re.search(guardrail["pattern"], content, re.IGNORECASE):
            results.append(
                GuardrailResult(
                    category=guardrail["category"],
                    action=guardrail["action"],
                    reason=guardrail["reason"],
                    confidence=1.0,
                )
            )

    return results


def get_highest_priority_action(
    guardrails: List[GuardrailResult],
) -> str:
    priority_order = ["EMERGENCY", "CRISIS", "REJECT", "DECLINE", "EXPLAIN_ONLY", "DISCLAIMER", "ALLOW"]

    for action in priority_order:
        for guardrail in guardrails:
            if guardrail.action == action:
                return action

    return "ALLOW"


def format_disclaimer(guardrails: List[GuardrailResult]) -> str:
    disclaimers = [g.reason for g in guardrails if g.action in ["DISCLAIMER", "DECLINE"]]
    if disclaimers:
        return " ".join(disclaimers)
    return None
