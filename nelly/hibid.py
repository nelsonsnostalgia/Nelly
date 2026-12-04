"""HiBid auctions (Diane picked our own HiBid account, 11/28/2026).

How it works (plain words):
1. Eric (or Diane) picks items for the next auction, or NELLY suggests slow sellers.
2. NELLY numbers the lots 1, 2, 3... and writes one spreadsheet (.csv).
   In Auction Flex 360: Lot List > "Import Lots" > Choose File > Go to Next Step.
   The column names already match, so each one maps itself. Then Next > Import.
3. NELLY renames copies of the photos by lot number (12_1.jpg, 12_2.jpg ...).
   In Auction Flex 360: Lot List > "Import Images" > drop the whole folder in >
   "Upload # Images" > Done. Each photo lands on the right lot.
4. The auction is set up and started in AuctionFlex. HiBid has no way for NELLY
   to post lots directly, so that last step is done by hand.
5. Anything in an auction is taken off eBay, Etsy and the rest first, so it
   can't sell twice.

Starting bid: never below what we paid, and never under $5 (change MIN_START_BID).
The house word rules (no amber, ivory, faux) apply here too.

Auction Flex 360 needs Lot Number, Seller Code and Title. Our seller code is
SELLER_CODE; change it to match the seller set up in Auction Flex 360.
"""
from __future__ import annotations

import csv
import shutil
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

from . import words

MIN_START_BID = Decimal("5")
MAX_TITLE = 50   # HiBid title limit (Diane 12/4/2026)
FILLER = {"w", "with", "and", "for", "the", "a", "of", "in", "on", "to", "&", "|", "-"}
SELLER_CODE = "969e5a99-3"   # TKOT Sales customer code in Auction Flex 360 (Diane 11/29/2026)

# Header names match the Auction Flex 360 "Import Lots" fields, so they map themselves.
COLUMNS = ["Lot Number", "Seller Code", "Title", "Description", "Quantity",
           "Start Bid Each", "Reserve Each", "Shippable"]


@dataclass
class AuctionItem:
    sku: str
    title: str
    description: str
    cost: Decimal = Decimal("1")          # default $1 cost when unknown
    category: str = ""
    weight_oz: float | None = None
    quantity: int = 1
    reserve: Decimal | None = None
    photos: list[str] = field(default_factory=list)  # file paths, main photo first
    note: str = ""


def short_title(title: str, limit: int = MAX_TITLE) -> str:
    """Fit HiBid's 50-character title limit: drop filler words, then cut at a whole word."""
    t = " ".join(words.clean(title).split())
    if len(t) <= limit:
        return t
    ws = [w for i, w in enumerate(t.split(" ")) if i == 0 or w.lower() not in FILLER]
    out = ""
    for w in ws:
        if len((out + " " + w).strip()) > limit:
            break
        out = (out + " " + w).strip()
    return out or t[:limit]


def bin_lot_numbers(bins: list[str]) -> list[str]:
    """Lot number tells Eric where it is (Diane 12/4/2026): row, bin, item.
    02 BIN 33, 5th item -> 23305.  01 BIN 01, 3rd item -> 10103."""
    import re
    seen: dict[tuple[int, int], int] = {}
    out = []
    for b in bins:
        row, bn = (int(n) for n in re.findall(r"\d+", b)[:2])
        seen[(row, bn)] = seen.get((row, bn), 0) + 1
        out.append(f"{row}{bn:02d}{seen[(row, bn)]:02d}")
    return out


def starting_bid(item: AuctionItem) -> Decimal:
    return max(MIN_START_BID, Decimal(str(item.cost))).quantize(Decimal("1"))


def build_rows(items: list[AuctionItem], first_lot: int = 1, seller_code: str = SELLER_CODE) -> list[dict]:
    rows = []
    for n, it in enumerate(items, start=first_lot):
        title, desc = short_title(it.title), words.clean(it.description)
        words.check(title, desc)
        desc += f"\n\nShips insured, no signature needed. SKU {it.sku}"
        rows.append({
            "Lot Number": str(n), "Seller Code": seller_code, "Title": title,
            "Description": desc, "Quantity": str(it.quantity),
            "Start Bid Each": str(starting_bid(it)),
            "Reserve Each": str(it.reserve) if it.reserve else "",
            "Shippable": "true",
        })
    return rows


def write_csv(rows: list[dict], path: Path | str) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    return path


def photo_names(items: list[AuctionItem], first_lot: int = 1) -> list[tuple[str, str]]:
    """(original photo, new name) pairs: lot 12's photos become 12_1.jpg, 12_2.jpg ..."""
    out = []
    for n, it in enumerate(items, start=first_lot):
        for i, src in enumerate(it.photos, start=1):
            out.append((src, f"{n}_{i}{Path(src).suffix.lower() or '.jpg'}"))
    return out


def copy_photos(items: list[AuctionItem], folder: Path | str, first_lot: int = 1) -> int:
    """Copy (never move) photos into one folder with lot-number names."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    pairs = photo_names(items, first_lot)
    for src, new in pairs:
        shutil.copy2(src, folder / new)
    return len(pairs)
