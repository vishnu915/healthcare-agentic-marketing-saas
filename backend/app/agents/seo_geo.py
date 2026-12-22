from app.agents.base_agent import clinic_context, generate, grounded_instruction
from app.agents.output_schemas import SeoOutput, SeoRecommendation

async def run(clinic: dict, objective: str, research: dict, research_id: str, knowledge: list[dict] | None = None, feedback: str = "") -> tuple[SeoOutput, dict]:
    where = clinic.get("location", "local area")
    services = (clinic.get("services") or ["private GP appointments"])[:3]
    knowledge = knowledge or []
    refs = [research_id, *[item["reference"] for item in knowledge]]
    recs = [SeoRecommendation(topic=f"{service} in {where}", intent="Local service information", title_tag=f"{service} in {where} | {clinic.get('name')}", meta_description=f"Find verified information about {service.lower()} at {clinic.get('name')}. Contact the practice team for current appointment details.", outline=["Service overview", "Who to contact for appointment information", "What to bring or prepare (practice verified)", "How to book"], local_action="Ensure clinic name, address, phone, hours and booking link match across owned local listings.", source_refs=refs) for service in services]
    fallback = SeoOutput(recommendations=recs)
    prompt = f"Create exactly 3 SEO/GEO recommendations for local healthcare discoverability. {grounded_instruction()}\n{clinic_context(clinic)}\nObjective: {objective}\nResearch artifact {research_id}: {research}\nApproved tenant knowledge chunks: {knowledge}\nReviewer feedback: {feedback}\nEach recommendation needs a page title, meta description, outline, local action and relevant source references. Do not claim search volumes or ranking guarantees."
    result, usage = await generate(SeoOutput, prompt, fallback)
    if len(result.recommendations) != 3:
        raise ValueError("SEO agent must return exactly three recommendations")
    return result, usage
