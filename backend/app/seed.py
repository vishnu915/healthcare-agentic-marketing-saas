from sqlalchemy import select
from app.db import Base, SessionLocal, engine
from app.models import Clinic, Membership, User
from app.core.security import hash_password

def seed():
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == "owner@example.com"))
        if user:
            print("Synthetic demonstration clinic already exists")
            return
        user = User(email="owner@example.com", full_name="Clinic Owner", password_hash=hash_password("DemoClinic!2026"))
        clinic = Clinic(name="London Central GP Clinic", location="London, United Kingdom", clinic_type="Private GP Practice", website="https://example.test", services=["General consultations", "Health screening", "Travel vaccinations", "Preventive health checks", "Private GP appointments"], objective="Increase patient enquiries and appointment bookings while improving local visibility within a £2,000 monthly budget.", monthly_budget=2000, brand_voice="Warm, professional and clear", is_synthetic=True)
        db.add_all([user, clinic]); db.flush(); db.add(Membership(user_id=user.id, clinic_id=clinic.id, role="owner")); db.commit()
    print("Seeded synthetic clinic: owner@example.com / DemoClinic!2026")

if __name__ == "__main__": seed()
