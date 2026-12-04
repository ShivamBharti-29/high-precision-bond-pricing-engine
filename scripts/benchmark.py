import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from bond_engine.cli import run  # noqa: E402

SAMPLE = Path(__file__).resolve().parent.parent / "data" / "sample_bonds.json"


def main(copies: int = 200) -> None:
    base = json.loads(SAMPLE.read_text(encoding="utf-8"))["bonds"]
    bonds = []
    for i in range(copies):
        for b in base:
            bonds.append({**b, "id": f"{b['id']}-{i}"})
    text = json.dumps({"bonds": bonds})
    start = time.perf_counter()
    out = run(text)
    elapsed = time.perf_counter() - start
    n = len(json.loads(out)["results"])
    print(f"bonds={n} seconds={elapsed:.2f} bonds_per_second={n / elapsed:.1f}")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 200)
