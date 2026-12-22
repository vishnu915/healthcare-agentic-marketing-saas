from app.agents.market_research import run as research_run
from app.agents.social_media import run as social_run
from app.agents.seo_geo import run as seo_run
from app.agents.video_production import run as video_run
import pytest

CLINIC = {"name": "Synthetic GP", "location": "London", "clinic_type": "Private GP", "services": ["Consultations", "Health screening", "Travel vaccinations"], "website": "https://example.test", "monthly_budget": 2000, "brand_voice": "Clear", "is_synthetic": True}

@pytest.mark.asyncio
async def test_workflow_deliverable_counts_and_research_dependencies():
    research, _ = await research_run(CLINIC, "Increase local bookings and awareness", [])
    research_id = "research-artifact-123"
    social, _ = await social_run(CLINIC, "Increase local bookings and awareness", research.model_dump(mode="json"), research_id, [])
    seo, _ = await seo_run(CLINIC, "Increase local bookings and awareness", research.model_dump(mode="json"), research_id)
    videos, _ = await video_run(CLINIC, "Increase local bookings and awareness", research.model_dump(mode="json"), research_id)
    assert len(social.calendar) == 7
    assert len(social.posts) == 3
    assert all(research_id in post.research_refs for post in social.posts)
    assert len(seo.recommendations) == 3
    assert all(research_id in item.source_refs for item in seo.recommendations)
    assert len(videos.scripts) == 2
    assert "Synthetic" in research.dataset_label

