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
    assert [r["Lot Number"] for r in rows] == ["10", "11"]
    assert rows[0]["Start Bid Each"] == "5" and rows[1]["Start Bid Each"] == "18"
    assert rows[0]["Title"] == "Imitation pearl necklace" and "Off-white" in rows[0]["Description"]
    p = hibid.write_csv(rows, tmp_path / "lots.csv")
    got = list(csv.reader(p.open()))
    assert rows[0]["Seller Code"] == "969e5a99-3" and "SKU NN-1" in rows[0]["Description"]
    assert got[0] == hibid.COLUMNS and len(got) == 3


def test_photo_names():
    assert hibid.photo_names(items(), 10) == [("a.JPG", "10_1.jpg"), ("b.jpg", "10_2.jpg"), ("c.jpg", "11_1.jpg")]


def test_short_title_and_bin_lots():
    t = hibid.short_title("Carolee Gold Tone Beaded and Imitation Pearl Statement Necklace w Adjustable Chain")
    assert len(t) <= 50 and t.startswith("Carolee Gold Tone Beaded Imitation")
    assert hibid.bin_lot_numbers(["01 BIN 01", "01 Bin 01", "2 bin 33"]) == ["10101", "10102", "23301"]
