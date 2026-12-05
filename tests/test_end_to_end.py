import json
from pathlib import Path

from bond_engine.cli import main, run

SAMPLE = Path(__file__).resolve().parents[1] / "data" / "sample_bonds.json"
FIELDS = {"id", "yield", "dirty_price", "accrued_interest", "clean_price",
          "macaulay_duration", "modified_duration", "convexity", "yield_elasticity"}


def sample_text():
    return SAMPLE.read_text(encoding="utf-8-sig")


def doc(quote):
    """Build a one-bond document using the sample file's own wrapper structure."""
    sample = json.loads(sample_text())
    key = next(k for k, v in sample.items() if isinstance(v, list))
    bond = dict(next(b for b in sample[key] if b.get("type") == "fixed"))
    bond["id"] = "E"
    bond["quote"] = quote
    out = {k: v for k, v in sample.items() if k != key}
    out[key] = [bond]
    return json.dumps(out)


def test_sample_file_runs_and_returns_every_field():
    results = json.loads(run(sample_text()))["results"]
    assert len(results) == 5
    assert all(set(r) == FIELDS for r in results)


def test_run_is_deterministic():
    assert run(sample_text()) == run(sample_text())


def test_cli_file_output_is_identical_to_run(tmp_path):
    out = tmp_path / "nested" / "results.json"
    assert main(["--input", str(SAMPLE), "--output", str(out)]) == 0
    assert out.read_bytes() == run(sample_text()).encode("utf-8")


def test_yield_quote_and_its_clean_price_agree():
    from_yield = json.loads(run(doc({"yield": "0.06"})))["results"][0]
    from_price = json.loads(
        run(doc({"clean_price": from_yield["clean_price"]})))["results"][0]
    assert abs(float(from_price["yield"]) - 0.06) < 1e-6


def test_invalid_input_exits_2_and_writes_nothing(tmp_path, capsys):
    bad = tmp_path / "bad.json"
    bad.write_text(doc({"yield": "0.06", "clean_price": "99"}), encoding="utf-8")
    out = tmp_path / "out.json"
    assert main(["--input", str(bad), "--output", str(out)]) == 2
    assert not out.exists()
    assert "error" in capsys.readouterr().err


def test_missing_input_file_exits_2(tmp_path):
    assert main(["--input", str(tmp_path / "nope.json")]) == 2
