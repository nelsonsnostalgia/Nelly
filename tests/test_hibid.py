import csv
from decimal import Decimal as D

import pytest

from nelly import hibid, words


def items():
    return [
        hibid.AuctionItem("NN-1", "Faux pearl necklace", "Ivory color beads", cost=D("2"), photos=["a.JPG", "b.jpg"]),
        hibid.AuctionItem("NN-2", "Brass lamp", "Works", cost=D("18.40"), weight_oz=52, photos=["c.jpg"]),
    ]


def test_rows_and_bids(tmp_path):
    rows = hibid.build_rows(items(), first_lot=10)
    assert [r["Lot"] for r in rows] == ["10", "11"]
    assert rows[0]["Starting Bid"] == "5" and rows[1]["Starting Bid"] == "18"
    assert rows[0]["Title"] == "Imitation pearl necklace" and "Off-white" in rows[0]["Description"]
    p = hibid.write_csv(rows, tmp_path / "lots.csv")
    got = list(csv.reader(p.open()))
    assert got[0] == hibid.COLUMNS and len(got) == 3


def test_photo_names():
    assert hibid.photo_names(items(), 10) == [("a.JPG", "10-1.jpg"), ("b.jpg", "10-2.jpg"), ("c.jpg", "11-1.jpg")]
