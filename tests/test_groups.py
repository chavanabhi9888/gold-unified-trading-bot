from gold_unified.groups import check_open_risk, group_of


def test_gold_is_the_only_group():
    assert group_of("GOLD.i#", "Derivatives") == "METALS" and group_of() == "METALS"


def pos(market, group, r=0.5):
    return dict(market=market, group=group, risk_pct=r)


def test_group_cap_blocks_fourth_position_at_half_percent():
    held = [pos("a", "G"), pos("b", "G"), pos("c", "G")]          # 1.5% in group G
    ok, why = check_open_risk(held, pos("d", "G"), enforce=True)
    assert not ok and "group" in why
    assert check_open_risk(held, pos("d", "H"), enforce=True)[0]


def test_total_cap_and_duplicate_market():
    held = [pos(f"m{i}", f"g{i}", 0.5) for i in range(10)]        # 5.0% total
    ok, why = check_open_risk(held, pos("x", "new"), enforce=True)
    assert not ok and "total" in why
    assert not check_open_risk([pos("a", "G")], pos("a", "G"), enforce=True)[0]


def test_max_positions():
    held = [pos(f"m{i}", f"g{i}", 0.1) for i in range(12)]
    assert not check_open_risk(held, pos("z", "zz", 0.1), enforce=True)[0]


def test_caps_do_not_block_in_the_demo_phase_by_default():
    held = [pos("a", "G", 1.4)]
    assert not check_open_risk(held, pos("b", "G", 0.5), enforce=True)[0]
    ok, why = check_open_risk(held, pos("b", "G", 0.5))             # default: ENFORCE_CAPS is False
    assert ok and "would have blocked" in why
    assert check_open_risk([pos("a", "G")], pos("a", "G"))[0]        # even the same market is allowed
