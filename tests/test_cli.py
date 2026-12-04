import json
from decimal import Decimal
from pathlib import Path

import pytest

from bond_engine.cli import main, run
from bond_engine.errors import ValidationError

SAMPLE = Path(__file__).resolve().parent.parent / "data" / "sample_bonds.json"


def text():
    return SAMPLE.read_text(encoding="utf-8")


def test_sample_runs_in_input_order():
    results = json.loads(run(text()))["results"]
    assert [r["id"] for r in results] == [b["id"] for b in json.loads(text())["bonds"]]


def test_output_is_deterministic():
    assert run(text()) == run(text())


def test_outputs_are_consistent_with_inputs():
    inputs = json.loads(text())["bonds"]
    results = {r["id"]: r for r in json.loads(run(text()))["results"]}
    for b in inputs:
        r = results[b["id"]]
        if "clean_price" in b["quote"]:
            assert abs(Decimal(r["clean_price"]) - Decimal(b["quote"]["clean_price"])) <= Decimal("0.000001")
        else:
            assert abs(Decimal(r["yield"]) - Decimal(b["quote"]["yield"])) <= Decimal("0.00000001")
        gap = Decimal(r["clean_price"]) + Decimal(r["accrued_interest"]) - Decimal(r["dirty_price"])
        assert abs(gap) <= Decimal("0.000002")
        assert Decimal(r["macaulay_duration"]) >= Decimal(r["modified_duration"]) > 0


def test_bad_document_raises():
    with pytest.raises(ValidationError):
        run('{"bonds": []}')


def test_main_bad_file_exits_2_and_writes_nothing(tmp_path, capsys):
    bad = tmp_path / "bad.json"
    bad.write_text("{bad", encoding="utf-8")
    out = tmp_path / "out" / "r.json"
    assert main(["--input", str(bad), "--output", str(out)]) == 2
    assert "error:" in capsys.readouterr().err
    assert not out.exists()


def test_main_missing_file_exits_2(tmp_path):
    assert main(["--input", str(tmp_path / "nope.json")]) == 2


def test_main_writes_exact_bytes_with_lf(tmp_path):
    out = tmp_path / "sub" / "r.json"
    assert main(["--input", str(SAMPLE), "--output", str(out)]) == 0
    data = out.read_bytes()
    assert data == run(text()).encode("utf-8")
    assert b"\r\n" not in data
