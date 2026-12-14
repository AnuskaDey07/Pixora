"""Fixed credit packs, priced in rupees.

The list comes from the CREDIT_PACKS setting, written as "credits:rupees"
pairs, for example "100:100,500:500,1000:1000". Both the checkout and the
pages that show prices read it from here, so they always agree.
"""
from __future__ import annotations

from dataclasses import dataclass

from app.config import get_settings


@dataclass(frozen=True)
class Pack:
    credits: int
    price_inr: int


def parse_packs(raw: str) -> list[Pack]:
    packs: list[Pack] = []
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        try:
            credits_text, price_text = part.split(":")
            credits, price = int(credits_text), int(price_text)
        except ValueError:
            raise ValueError(f"bad credit pack {part!r}, expected credits:rupees") from None
        if credits <= 0 or price <= 0:
            raise ValueError(f"bad credit pack {part!r}, both numbers must be above zero")
        packs.append(Pack(credits=credits, price_inr=price))

    if not packs:
        raise ValueError("no credit packs configured")
    if len({p.credits for p in packs}) != len(packs):
        raise ValueError("two credit packs have the same number of credits")
    return sorted(packs, key=lambda p: p.credits)


def get_packs() -> list[Pack]:
    return parse_packs(get_settings().credit_packs)


def find_pack(credits: object) -> Pack | None:
    if not isinstance(credits, int) or isinstance(credits, bool):
        return None
    return next((p for p in get_packs() if p.credits == credits), None)
