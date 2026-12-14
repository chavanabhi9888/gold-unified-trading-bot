from gold_unified.hashing import freeze, plan_hash, verify


def test_freeze_and_detect_edit(tmp_path):
    p = tmp_path / "plan.md"
    p.write_text("grid: 20, 55\n", encoding="utf-8")
    h = freeze(p)
    assert len(h) == 64 and verify(p)
    p.write_text("grid: 20, 55, 100\n", encoding="utf-8")
    assert not verify(p) and plan_hash(p) != h


def test_line_endings_do_not_change_hash(tmp_path):
    a, b = tmp_path / "a.md", tmp_path / "b.md"
    a.write_bytes(b"x\ny\n")
    b.write_bytes(b"x\r\ny\r\n")
    assert plan_hash(a) == plan_hash(b)
