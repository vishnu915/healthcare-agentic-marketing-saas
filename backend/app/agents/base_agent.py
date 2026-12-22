from app.llm.provider_factory import generate_structured

def clinic_context(clinic: dict) -> str:
    return (f"Clinic: {clinic.get('name')}; location: {clinic.get('location')}; type: {clinic.get('clinic_type')}; "
            f"services: {', '.join(clinic.get('services') or [])}; website: {clinic.get('website') or 'not supplied'}; "
            f"brand voice: {clinic.get('brand_voice')}; budget: £{clinic.get('monthly_budget')} per month; "
            f"synthetic test data: {clinic.get('is_synthetic', False)}")

def grounded_instruction() -> str:
    return ("Use only the clinic facts and evidence supplied. Do not invent patient outcomes, testimonials, competitor metrics, "
            "search volumes, fees, or medical claims. Do not diagnose, prescribe, or triage. Clearly label assumptions and "
            "synthetic research. Make every recommendation safe, administrative, and suitable for qualified human review.")

async def generate(schema, prompt: str, fallback):
    return await generate_structured(schema, prompt, fallback)
