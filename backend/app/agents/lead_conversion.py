"""Administrative enquiry boundaries; clinical questions are routed to qualified clinic staff."""
CLINICAL_ESCALATION_TERMS = {"diagnosis", "diagnose", "prescribe", "prescription", "symptom", "chest pain", "medical advice", "triage"}

def classify_enquiry(message: str) -> dict:
    if any(term in message.casefold() for term in CLINICAL_ESCALATION_TERMS):
        return {"status": "escalate", "reason": "Potential clinical question", "reply": "I can help with administrative booking information, but a qualified healthcare professional needs to respond to medical questions. I will pass this to the clinic team."}
    return {"status": "administrative", "reply": "Please contact the practice team or use the clinic's verified booking route for current appointment information."}
