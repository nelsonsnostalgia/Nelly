"""Shipping boxes: pick the box, put its letter on the SKU, and add the
box + packing weight to the item weight.

Diane (Dec 7 2026): the box letter must ride at the end of the SKU so it
prints on the packing slip ("13 BIN 41 210 F" = box F), and the weight we
give Shopify/eBay must be the PACKED weight (item + empty box + packing),
or we lose money on shipping.

Box letters, sizes and empty weights come from Dropbox
"/2026 Online Sales/Packaging Box Pictures/Shipping Box List - organized.xlsx"
(Eric labeled the boxes Nov 18 2026). When a new box gets a letter there,
add it here too.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Box:
    letter: str
    name: str
    length: float
    width: float
    height: float          # 0 = padded envelope
    empty_oz: float
    any_carrier: bool = True   # False = Priority/Flat Rate/Poshmark-only box

    @property
    def is_envelope(self) -> bool:
        return self.height == 0

    @property
    def volume(self) -> float:
        return self.length * self.width * (self.height or 1)


BOXES: dict[str, Box] = {b.letter: b for b in [
    # Envelope A label says .05 oz; that is surely 0.5 oz.
    Box("A", "Padded envelope 4x7", 7, 4, 0, 0.5),
    Box("B", "Padded envelope 7x10", 10, 7, 0, 0.5),
    Box("C", "Padded envelope 9.5x11", 11, 9.5, 0, 1),
    Box("D", "Padded envelope 11.25x15", 15, 11.25, 0, 2),
    Box("E", "eBay box 5x4x4", 5, 4, 4, 2.5),
    Box("F", "Box 6x6x4", 6, 6, 4, 2),
    Box("G", "eBay box 8x6x4", 8, 6, 4, 3.5),
    Box("H", "Uline box 6x6x6", 6, 6, 6, 4.5),
    Box("I", "Uline box 8x8x4", 8, 8, 4, 5.5),
    Box("J", "Mailer box 10x10x3", 10, 10, 3, 8),
    Box("K", "eBay box 12x6x6", 12, 6, 6, 5.5),
    Box("L", "Uline box 9x9x4", 9, 9, 4, 6),
    Box("M", "Uline box 12x9x6", 12, 9, 6, 9),
    Box("N", "Uline box 9x9x9", 9, 9, 9, 10),
    Box("O", "eBay box 10x10x10", 10, 10, 10, 9),
    Box("P", "Uline box 12x12x12", 12, 12, 12, 16),
    Box("PP", "Pen+Gear box 15x12x10", 15, 12, 10, 14),
    Box("Q", "USPS Ground Advantage box 16x8x6", 16, 8, 6, 6, any_carrier=False),
    Box("R", "USPS Ground Advantage box 13x12x9", 13, 12, 9, 12, any_carrier=False),
    Box("S", "Priority Mail Box 1095", 15, 12, 3.125, 6.5, any_carrier=False),
    Box("T", "Large Flat Rate Box", 12.25, 12.25, 6, 9.5, any_carrier=False),
    Box("U", "Priority Mail Shoe Box", 14.75, 7.25, 5.25, 5, any_carrier=False),
    Box("V", "Priority Mail Box 4", 7.25, 7.25, 6.5, 4.5, any_carrier=False),
    Box("W", "Priority Mail Tube", 26, 6, 6, 7, any_carrier=False),
    Box("X", "Pen+Gear moving box 22x13x15", 22, 13, 15, 56),
    Box("Y", "Lowes box 18x18x16", 18, 18, 16, 53),
    Box("Z", "Lowes box 24x18x18", 24, 18, 18, 56),
]}

# Room around the item on every side, in inches.
PAD_FRAGILE = 1.0     # glass, china, stone, resin, slate: wrap well
PAD_NORMAL = 0.5
PAD_SOFT = 0.0        # clothes, bags, linens: they squish

# Thickest item that still goes in a padded envelope.
ENVELOPE_MAX_THICK = 1.5
ENVELOPE_MAX_THICK_SOFT = 3.0

TAPE_LABEL_OZ = 0.5   # tape, label, packing slip, thank-you sticker


def fill_oz(box: Box) -> float:
    """Best guess for bubble wrap / paper inside the box, plus tape and label.
    Max can weigh a few packed boxes to make these exact."""
    if box.is_envelope:
        return 0.3
    v = box.volume
    if v <= 150:
        fill = 1
    elif v <= 450:
        fill = 2
    elif v <= 1000:
        fill = 3
    elif v <= 1800:
        fill = 5
    else:
        fill = 10
    return fill + TAPE_LABEL_OZ


def _fits_box(dims: list[float], box: Box, pad: float) -> bool:
    need = sorted((d + 2 * pad for d in dims), reverse=True)
    have = sorted((box.length, box.width, box.height), reverse=True)
    return all(n <= h for n, h in zip(need, have))


def _fits_envelope(dims: list[float], box: Box, soft: bool) -> bool:
    l, w, t = sorted(dims, reverse=True)
    if t > (ENVELOPE_MAX_THICK_SOFT if soft else ENVELOPE_MAX_THICK):
        return False
    # A bubble mailer loses about the item's thickness on each side.
    return l + t + 0.5 <= box.length and w + t + 0.5 <= box.width


def pick_box(dims: list[float], fragile: bool = False, soft: bool = False,
             flat_paper: bool = False) -> Box:
    """Smallest any-carrier box (or padded envelope) the item fits in.

    dims: item length, width, height in inches (height 0 or missing = flat).
    Fragile items never go in an envelope. Flat paper (programs, prints)
    goes in an envelope only if it fits without bending.
    """
    dims = [float(d or 0) for d in dims] + [0.0] * (3 - len(dims))
    dims = sorted(dims[:3], reverse=True)
    pad = PAD_FRAGILE if fragile else PAD_SOFT if soft else PAD_NORMAL
    choices = []
    for box in BOXES.values():
        if not box.any_carrier:
            continue
        if box.is_envelope:
            if fragile:
                continue
            if flat_paper:
                ok = dims[2] <= 0.5 and dims[0] + 0.5 <= box.length and dims[1] + 0.5 <= box.width
            else:
                ok = _fits_envelope(dims, box, soft)
        else:
            ok = _fits_box(dims, box, pad)
        if ok:
            choices.append(box)
    if not choices:
        raise ValueError(f"No box on hand fits {dims} in")
    # Envelopes first (cheapest to ship), then the smallest box, then lightest.
    return min(choices, key=lambda b: (not b.is_envelope, b.volume, b.empty_oz))


def packed_oz(item_oz: float, box: Box | str) -> float:
    """Item + empty box + packing. This is the weight Shopify and eBay get."""
    box = BOXES[box] if isinstance(box, str) else box
    return round(item_oz + box.empty_oz + fill_oz(box), 1)


def sku_with_box(sku: str, letter: str) -> str:
    """Put the box letter at the end of the SKU, the same way List Perfectly
    SKUs did it ("06 Bin 34 B15 F"). Replaces an old letter if one is there."""
    parts = sku.split()
    if parts and parts[-1].upper() in BOXES:
        parts = parts[:-1]
    return " ".join(parts + [letter])


def box_from_sku(sku: str) -> str:
    """Box letter at the end of a SKU, or "" if none."""
    parts = (sku or "").split()
    return parts[-1].upper() if len(parts) > 1 and parts[-1].upper() in BOXES else ""
