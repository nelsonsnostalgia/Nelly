"""HiBid auctions (Diane picked our own HiBid account, 11/28/2026).

How it works (plain words):
1. Eric (or Diane) picks items for the next auction, or NELLY suggests slow sellers.
2. NELLY numbers the lots 1, 2, 3... and writes one spreadsheet (.csv) for the
   AuctionFlex "Inventory Import" screen.
3. NELLY renames the photos to match the lot number (12-1.jpg, 12-2.jpg ...) so
   AuctionFlex "Batch Image Import" puts each photo on the right lot.
4. The auction is set up and started in AuctionFlex. HiBid has no way for NELLY
   to post lots directly, so that last step is done by hand.
5. Anything in an auction is taken off eBay, Etsy and the rest first, so it
   can't sell twice.

Starting bid: never below what we paid, and never under $5 (change MIN_START_BID).
The house word rules (no amber, ivory, faux) apply here too.

Note: the column order matches AuctionFlex's import screen as we understand it.
Check it against the import template once the account is open, and change
COLUMNS if needed.
"""
from __future__ import annotations

import csv
import shutil
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

from . import words

MIN_START_BID = Decimal("5")

COLUMNS = ["Lot", "Title", "Description", "Quantity", "Starting Bid", "Reserve",
           "Category", "Consignor", "Weight (oz)", "Shipping", "SKU", "Notes"]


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


def starting_bid(item: AuctionItem) -> Decimal:
    return max(MIN_START_BID, Decimal(str(item.cost))).quantize(Decimal("1"))


def build_rows(items: list[AuctionItem], first_lot: int = 1, consignor: str = "Nelsons Nostalgia") -> list[dict]:
    rows = []
    for n, it in enumerate(items, start=first_lot):
        title, desc = words.clean(it.title), words.clean(it.description)
        words.check(title, desc)
        rows.append({
            "Lot": str(n), "Title": title, "Description": desc,
            "Quantity": str(it.quantity), "Starting Bid": str(starting_bid(it)),
            "Reserve": str(it.reserve) if it.reserve else "",
            "Category": it.category, "Consignor": consignor,
            "Weight (oz)": f"{it.weight_oz:g}" if it.weight_oz else "",
            "Shipping": "Ships insured, no signature needed",
            "SKU": it.sku, "Notes": it.note,
        })
    return rows


def write_csv(rows: list[dict], path: Path | str) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()          # tick "Skip First Row When Importing" in AuctionFlex
        w.writerows(rows)
    return path


def photo_names(items: list[AuctionItem], first_lot: int = 1) -> list[tuple[str, str]]:
    """(original photo, new name) pairs: lot 12's photos become 12-1.jpg, 12-2.jpg ..."""
    out = []
    for n, it in enumerate(items, start=first_lot):
        for i, src in enumerate(it.photos, start=1):
            out.append((src, f"{n}-{i}{Path(src).suffix.lower() or '.jpg'}"))
    return out


def copy_photos(items: list[AuctionItem], folder: Path | str, first_lot: int = 1) -> int:
    """Copy (never move) photos into one folder with lot-number names."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    pairs = photo_names(items, first_lot)
    for src, new in pairs:
        shutil.copy2(src, folder / new)
    return len(pairs)
