from app.agents.base_agent import clinic_context, generate, grounded_instruction
from app.agents.output_schemas import ResearchFinding, ResearchOutput

async def run(clinic: dict, objective: str, knowledge: list[dict]) -> tuple[ResearchOutput, dict]:
    services = clinic.get("services") or ["private GP appointments"]
    service, where = services[0], clinic.get("location", "the local area")
    knowledge_refs = [item["reference"] for item in knowledge]
    refs = ["synthetic://clinic-profile", *knowledge_refs]
    fallback = ResearchOutput(
        dataset_label="Clinic knowledge grounded; local market assumptions are synthetic, not live competitor or search-demand research" if knowledge else "Synthetic planning assumptions — not live competitor or search-demand research",
        audience_segments=[f"People in {where} seeking convenient access to {service}", "Local residents planning preventive care"],
        findings=[
            ResearchFinding(theme="Access clarity", insight=f"Make the route to an appointment at {clinic.get('name')} easy to understand and find.", confidence="high — based on supplied clinic profile", evidence_refs=refs[:1]),
            ResearchFinding(theme="Service discoverability", insight=f"Explain {service} with clear administrative details, eligibility and booking steps.", confidence="medium — planning hypothesis", evidence_refs=refs[:1]),
            ResearchFinding(theme="Trust and reassurance", insight="Use clinician-reviewed, plain-language explanations of the practice and its services.", confidence="medium — planning hypothesis", evidence_refs=refs[:1]),
        ],
        local_keywords=[f"private GP {where}", f"{service} {where}", f"book private GP appointment {where}"],
        opportunities=["Strengthen accurate local practice information across owned channels", "Answer common administrative booking questions", "Create useful service pages linked to appointment booking"],
        assumptions_and_limits=["No live competitor sources or keyword-volume datasets were queried.", "Audience and opportunity statements are hypotheses for human validation."], sources=refs)
    prompt = f"Market research task. {grounded_instruction()}\n{clinic_context(clinic)}\nObjective: {objective}\nApproved tenant knowledge chunks (cite exact reference strings): {knowledge}\nReturn evidence-led audiences, local opportunities, keywords, source references, confidence and explicit limits. If no external source is supplied, label insights as assumptions; do not pretend to browse."
    return await generate(ResearchOutput, prompt, fallback)
