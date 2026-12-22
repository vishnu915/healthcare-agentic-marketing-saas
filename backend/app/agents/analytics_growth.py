from decimal import Decimal

def cost_per_enquiry(ad_spend: Decimal, enquiries: int) -> Decimal | None:
    return (ad_spend / enquiries).quantize(Decimal("0.01")) if enquiries > 0 else None

def cost_per_booking(ad_spend: Decimal, attributed_bookings: int) -> Decimal | None:
    return (ad_spend / attributed_bookings).quantize(Decimal("0.01")) if attributed_bookings > 0 else None
