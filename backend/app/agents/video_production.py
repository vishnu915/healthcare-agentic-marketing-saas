from app.agents.base_agent import clinic_context, generate, grounded_instruction
from app.agents.output_schemas import VideoOutput, VideoScript

async def run(clinic: dict, objective: str, research: dict, research_id: str, knowledge: list[dict] | None = None, feedback: str = "") -> tuple[VideoOutput, dict]:
    first = (clinic.get("services") or ["private GP appointments"])[0]
    where = clinic.get("location", "your area")
    knowledge = knowledge or []
    source_refs = [research_id, *[item["reference"] for item in knowledge]]
    fallback = VideoOutput(scripts=[
        VideoScript(platform="Instagram Reels", title="Getting started with the practice", hook="Looking for a straightforward way to book a private GP appointment?", duration_seconds=30, scenes=["0–4s: Clinician on camera introduces the practice.", f"4–14s: Show reception and explain how to ask about {first}.", "14–24s: Outline how to find appointment information and contact the team.", "24–30s: Invite viewers to visit the website; no clinical advice."], caption=f"Meet {clinic.get('name')} in {where}. Contact the practice team for appointment information.", call_to_action="Visit the website or contact the practice team.", source_refs=source_refs),
        VideoScript(platform="YouTube Shorts", title="What happens when you contact us", hook="Here are three simple steps to find out about an appointment.", duration_seconds=35, scenes=["0–5s: Introduce the administrative topic.", "5–15s: Explain where verified service information is available.", "15–27s: Show the booking/contact route.", "27–35s: Remind viewers to ask the clinical team medical questions."], caption="A quick guide to contacting your local practice.", call_to_action="Contact the clinic team for current booking information.", source_refs=source_refs),
    ])
    prompt = f"Create exactly 2 short-form video scripts. {grounded_instruction()}\n{clinic_context(clinic)}\nObjective: {objective}\nResearch artifact {research_id}: {research}\nApproved tenant knowledge chunks: {knowledge}\nReviewer feedback: {feedback}\nEach script needs hook, scenes/talking points, caption, CTA, platform and relevant source references."
    result, usage = await generate(VideoOutput, prompt, fallback)
    if len(result.scripts) != 2:
        raise ValueError("Video agent must return exactly two scripts")
    return result, usage
