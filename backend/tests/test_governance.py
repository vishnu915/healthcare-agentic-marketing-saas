from app.agents.lead_conversion import classify_enquiry
from app.agents.analytics_growth import cost_per_enquiry
from decimal import Decimal

def test_clinical_enquiry_is_escalated():
    result = classify_enquiry("Can you diagnose this symptom?")
    assert result["status"] == "escalate"

def test_administrative_enquiry_is_not_clinical_triage():
    assert classify_enquiry("How do I book an appointment?")["status"] == "administrative"

def test_cost_per_enquiry_requires_at_least_one_enquiry():
    assert cost_per_enquiry(Decimal("40"), 4) == Decimal("10.00")
    assert cost_per_enquiry(Decimal("40"), 0) is None
