from dataclasses import dataclass
from datetime import date
from decimal import Decimal

FIXED = "fixed"
ZERO = "zero"
CLEAN_PRICE = "clean_price"
YIELD = "yield"


@dataclass(frozen=True)
class Bond:
    id: str
    kind: str                 # FIXED or ZERO
    face_value: Decimal
    coupon_rate: Decimal      # annual rate as a fraction (0.05 = 5%); 0 for zero-coupon
    frequency: int            # coupons per year; also the yield compounding frequency
    maturity: date
    settlement: date
    day_count: str
    quote_type: str           # CLEAN_PRICE or YIELD
    quote_value: Decimal
