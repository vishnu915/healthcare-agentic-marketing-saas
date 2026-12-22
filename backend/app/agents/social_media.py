from app.agents.base_agent import clinic_context, generate, grounded_instruction
from app.agents.output_schemas import CalendarSlot, SocialOutput, SocialPost

async def run(clinic: dict, objective: str, research: dict, research_id: str, knowledge: list[dict], feedback: str = "") -> tuple[SocialOutput, dict]:
    services = clinic.get("services") or ["private GP appointments"]
    selected = (services * 3)[:3]
    where = clinic.get("location", "the local area")
    days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    themes = ["Meet the practice", f"A guide to {selected[0]}", "A common booking question", f"Planning ahead for {selected[1]}", "Meet the team", "Practice update", f"Explore {selected[2]}"]
    calendar = [CalendarSlot(day=day, theme=themes[i], format=["carousel", "static post", "short video"][i % 3], goal="Build local awareness and make the next booking step clear") for i, day in enumerate(days)]
    topics = ["Clear information, helpful next steps", "What to expect when booking", "Getting to know your local practice"]
    knowledge_refs = [item["reference"] for item in knowledge]
    posts = [SocialPost(platform=["Instagram", "Facebook", "Instagram"][i], service=service,
        caption=f"Looking for clear information about {service.lower()} in {where}? At {clinic.get('name')}, our team can help you understand the appointment options and how to book. {topics[i]}. For individual medical questions, please speak with a qualified healthcare professional.",
        hashtags=["#LocalGP", "#Healthcare", "#LondonClinic"], call_to_action="Visit the clinic website or contact the practice team to ask about appointments.", research_refs=[research_id], knowledge_refs=knowledge_refs) for i, service in enumerate(selected)]
    fallback = SocialOutput(calendar=calendar, posts=posts)
    prompt = f"Create exactly 7 calendar slots and exactly 3 complete social posts. {grounded_instruction()}\n{clinic_context(clinic)}\nObjective: {objective}\nResearch artifact ({research_id}): {research}\nApproved tenant knowledge chunks (cite exact reference strings): {knowledge}\nReviewer feedback for revision if any: {feedback}\nEach post needs one supplied service, platform, full caption, hashtags, CTA, research_refs containing the given artifact ID and relevant knowledge_refs."
    result, usage = await generate(SocialOutput, prompt, fallback)
    if usage.get("provider") == "simulation" and feedback:
        feedback_lower = feedback.casefold()
        if "shorter" in feedback_lower or "shorten" in feedback_lower or "concise" in feedback_lower or "brief" in feedback_lower:
            for post in result.posts:
                post.caption = f"Find clear information about {post.service.lower()} at {clinic.get('name')}. Contact the practice team for appointment and booking details."
        if "booking" in feedback_lower or "next step" in feedback_lower:
            for post in result.posts:
                post.call_to_action = "Contact the practice team to ask about available appointments and how to book."
    if len(result.calendar) != 7 or len(result.posts) != 3:
        raise ValueError("Social agent must return exactly seven calendar slots and three posts")
    return result, usage
