from nelly.boxes import pick_box, packed_oz, sku_with_box, box_from_sku, BOXES


def test_small_fragile_goes_in_box_not_envelope():
    # skull shakers in their box, ceramic
    assert pick_box([2.76, 2.42, 2.14], fragile=True).letter == "H"


def test_brooch_goes_in_small_envelope():
    assert pick_box([4.15, 1.74, 0.5]).letter == "A"


def test_flat_program_goes_in_big_envelope():
    assert pick_box([12, 9, 0.2], flat_paper=True).letter == "D"


def test_skips_priority_only_boxes():
    box = pick_box([10, 7, 5])
    assert box.any_carrier


def test_packed_weight_adds_box_and_fill():
    # 32.1 oz bank in box M (9 oz) + fill 3 + tape 0.5
    assert packed_oz(32.1, "M") == 44.6
    assert packed_oz(0.3, "A") == 1.1


def test_sku_letter_at_end():
    assert sku_with_box("13 BIN 41 210", "F") == "13 BIN 41 210 F"
    assert sku_with_box("13 BIN 41 210 G", "F") == "13 BIN 41 210 F"
    assert box_from_sku("13 BIN 41 210 PP") == "PP"
    assert box_from_sku("A06") == ""


def test_all_boxes_have_weight():
    assert all(b.empty_oz > 0 for b in BOXES.values())
