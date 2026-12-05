"""Independent conformance and regression verification for the bond engine.

Runs entirely outside the repository. No engine code is imported: this script
contains its own reference implementation written from the README formulas.

  L1  closed-form known answers  (closed form == reference == engine)
  L2  engine vs independent reference on nontrivial bonds
  L3  recorded pins (engine outputs captured at freeze commit b34784c)
  L4  solver round-trips (price quote recovered to printed precision)
  L5  determinism (byte-identical repeat runs)
  L6  fail-fast rejections (exit 2, no output file)

Usage:  python verify_engine.py [repo_root]     (default: D:\\yubi-challenge-1)
Exit code 0 = all checks passed, 1 = at least one failure.
"""
import calendar
import hashlib
import json
import os
import subprocess
import sys
from datetime import date
from decimal import Context, Decimal, ROUND_HALF_EVEN, localcontext

D = Decimal
CTX = Context(prec=50, rounding=ROUND_HALF_EVEN)
Q6, Q8 = D("0.000001"), D("0.00000001")
WORK = os.path.dirname(os.path.abspath(__file__))
REPO = sys.argv[1] if len(sys.argv) > 1 else os.getcwd()

FAILURES = []
N_CHECKS = [0]

def check(name, ok, detail=""):
    N_CHECKS[0] += 1
    print("[%s] %s%s" % ("OK  " if ok else "FAIL", name, ("  " + detail) if (detail and not ok) else ""))
    if not ok:
        FAILURES.append((name, detail))
    return ok

# ---------------- independent reference (README formulas only) ----------------
def fmt(x, places):
    q = x.quantize(places, rounding=ROUND_HALF_EVEN)
    return format(abs(q) if q == 0 else q, "f")

def _eom(d):
    return d.day == calendar.monthrange(d.year, d.month)[1]

def _shift(anchor, months):
    total = anchor.year * 12 + (anchor.month - 1) + months
    y, m0 = divmod(total, 12); m = m0 + 1
    last = calendar.monthrange(y, m)[1]
    return date(y, m, last if _eom(anchor) else min(anchor.day, last))

def _schedule(settle, mat, freq):
    step = 12 // freq; rem, k = [], 0
    while True:
        d = _shift(mat, -k * step)
        if d > settle: rem.append(d); k += 1
        else: return d, list(reversed(rem))

def reference(b):
    settle, mat, freq, f = b["settle"], b["mat"], b["freq"], D(b["freq"])
    with localcontext(CTX):
        prev, rem = _schedule(settle, mat, freq)
        flows, p = [], prev
        for pd in rem:
            days = (pd - p).days
            coupon = D(0) if b["kind"] == "zero" else b["face"] * b["rate"] * D(days) / D(365)
            total = coupon + (b["face"] if pd == mat else D(0))
            flows.append((pd, total)); p = pd
        acc = D(0) if b["kind"] == "zero" else b["face"] * b["rate"] * D((settle - prev).days) / D(365)
        y, base = b["y"], D(1) + b["y"] / D(b["freq"])
        def t(d): return D((d - settle).days) / D(365)
        def pv(d, c): return c / base ** (D(freq) * t(d))
        dirty = sum(pv(d, c) for d, c in flows)
        mac = sum(t(d) * pv(d, c) for d, c in flows) / dirty
        mod = mac / base
        conv = sum(t(d) * (t(d) + 1 / D(freq)) * pv(d, c) for d, c in flows) / (base * base * dirty)
        return {"yield": fmt(y, Q8), "dirty_price": fmt(dirty, Q6),
                "accrued_interest": fmt(acc, Q6), "clean_price": fmt(dirty - acc, Q6),
                "macaulay_duration": fmt(mac, Q6), "modified_duration": fmt(mod, Q6),
                "convexity": fmt(conv, Q6),
                "yield_elasticity": None if y == 0 else fmt(-mod * y, Q6)}

# ---------------- engine runner ----------------
def run_engine(tag, doc_str):
    inp = os.path.join(WORK, tag + ".json")
    outp = os.path.join(WORK, tag + ".out.json")
    with open(inp, "w", encoding="utf-8") as fh:
        fh.write(doc_str)
    if os.path.exists(outp):
        os.remove(outp)
    env = dict(os.environ)
    env["PYTHONPATH"] = os.path.join(REPO, "src")
    proc = subprocess.run([sys.executable, "-m", "bond_engine", "--input", inp,
                           "--output", outp], capture_output=True, text=True, env=env)
    res = None
    if os.path.exists(outp):
        with open(outp, encoding="utf-8") as fh:
            res = json.load(fh)["results"][0]
    return proc, res, outp

def bond_doc(b, quote):
    quote = {k: (format(D(v), "f") if k == "yield" else v) for k, v in quote.items()}
    doc = {"id": b["id"], "type": b["kind"], "face_value": str(b["face"]),
           "frequency": b["freq"], "maturity": b["mat"].isoformat(),
           "settlement": b["settle"].isoformat(), "day_count": "ACT/365F", "quote": quote}
    if b["kind"] == "fixed":
        doc["coupon_rate"] = str(b["rate"])
    return json.dumps({"bonds": [doc]}, separators=(",", ":"))

def diff_str(got, want):
    keys = [k for k in want if got.get(k) != want[k]]
    return "; ".join("%s: got %r want %r" % (k, got.get(k), want[k]) for k in keys)

# ---------------- cases ----------------
T9  = dict(id="T9",  kind="fixed", face=D(100),  rate=D("0.05"), freq=1,
           settle=date(2026, 12, 6), mat=date(2036, 2, 29), y=D("0.05"))
T9  = dict(T9, rate=D("0.04"))
T11 = dict(id="T11", kind="zero",  face=D(100),  rate=D(0),      freq=1,
           settle=date(2026, 12, 6), mat=date(2126, 12, 6), y=D("0.0000001"))
T4RT = dict(id="T4RT", kind="fixed", face=D(100), rate=D("0.05"), freq=1,
           settle=date(2026, 12, 6), mat=date(2031, 12, 15), y=D("0.05"))
SEMI = dict(id="SEMI", kind="fixed", face=D(1000), rate=D("0.05"), freq=2,
           settle=date(2026, 12, 6), mat=date(2031, 6, 15), y=D("0.045"))
KA1 = dict(id="KA1", kind="fixed", face=D(100), rate=D("0.05"), freq=1,
           settle=date(2029, 3, 1), mat=date(2031, 3, 1), y=D("0.05"))
KA2 = dict(id="KA2", kind="zero",  face=D(100), rate=D(0), freq=1,
           settle=date(2026, 12, 6), mat=date(2027, 12, 6), y=D("0.05"))
KA3 = dict(id="KA3", kind="zero",  face=D(100), rate=D(0), freq=1,
           settle=date(2029, 12, 6), mat=date(2031, 12, 6), y=D("0.10"))

def closed_forms():
    out = {}
    y1 = D("0.05"); b1 = 1 + y1
    p1, p2 = D(5) / b1, D(105) / b1 ** 2
    par = p1 + p2; mac1 = (p1 + 2 * p2) / par
    out["KA1"] = {"yield": fmt(y1, Q8), "dirty_price": fmt(par, Q6),
                  "clean_price": fmt(par, Q6), "accrued_interest": fmt(D(0), Q6),
                  "macaulay_duration": fmt(mac1, Q6), "modified_duration": fmt(mac1 / b1, Q6),
                  "convexity": fmt((2 * p1 + 6 * p2) / (b1 * b1 * par), Q6),
                  "yield_elasticity": fmt(-mac1 / b1 * y1, Q6)}
    b2 = 1 + D("0.05"); pr = D(100) / b2
    out["KA2"] = {"yield": fmt(D("0.05"), Q8), "dirty_price": fmt(pr, Q6),
                  "clean_price": fmt(pr, Q6), "accrued_interest": fmt(D(0), Q6),
                  "macaulay_duration": fmt(D(1), Q6), "modified_duration": fmt(1 / b2, Q6),
                  "convexity": fmt(D(2) / (b2 * b2), Q6),
                  "yield_elasticity": fmt(-(1 / b2) * D("0.05"), Q6)}
    b3 = 1 + D("0.10"); pr3 = D(100) / (b3 * b3)
    out["KA3"] = {"yield": fmt(D("0.10"), Q8), "dirty_price": fmt(pr3, Q6),
                  "clean_price": fmt(pr3, Q6), "accrued_interest": fmt(D(0), Q6),
                  "macaulay_duration": fmt(D(2), Q6), "modified_duration": fmt(2 / b3, Q6),
                  "convexity": fmt(D(6) / (b3 * b3), Q6),
                  "yield_elasticity": fmt(-(2 / b3) * D("0.10"), Q6)}
    return out

PINS = {
    "T9": (T9, {"accrued_interest": "3.079452", "clean_price": "92.725118",
                "convexity": "66.557654", "dirty_price": "95.804570",
                "macaulay_duration": "7.595370", "modified_duration": "7.233685",
                "yield": "0.05000000", "yield_elasticity": "-0.361684"}),
    "T11": (T11, {"accrued_interest": "0.000000", "clean_price": "99.998999",
                  "convexity": "10113.218739", "dirty_price": "99.998999",
                  "macaulay_duration": "100.065753", "modified_duration": "100.065743",
                  "yield": "0.00000010", "yield_elasticity": "-0.000010"}),
}

BAD_INPUTS = {
    "R1-both-quotes": '{"bonds": [{"id": "R1", "type": "fixed", "face_value": "100", "coupon_rate": "0.05", "frequency": 2, "maturity": "2031-06-15", "settlement": "2026-12-06", "day_count": "ACT/365F", "quote": {"clean_price": "101.5", "yield": "0.045"}}]}',
    "R2-numeric-face": '{"bonds": [{"id": "R2", "type": "zero", "face_value": 100, "frequency": 1, "maturity": "2031-12-06", "settlement": "2026-12-06", "day_count": "ACT/365F", "quote": {"yield": "0.03"}}]}',
    "R3-duplicate-ids": '{"bonds": [{"id": "R3", "type": "zero", "face_value": "100", "frequency": 1, "maturity": "2031-12-06", "settlement": "2026-12-06", "day_count": "ACT/365F", "quote": {"yield": "0.03"}}, {"id": "R3", "type": "zero", "face_value": "100", "frequency": 1, "maturity": "2031-12-06", "settlement": "2026-12-06", "day_count": "ACT/365F", "quote": {"yield": "0.03"}}]}',
    "R4-price-zero": '{"bonds": [{"id": "R4", "type": "fixed", "face_value": "100", "coupon_rate": "0.05", "frequency": 1, "maturity": "2031-12-15", "settlement": "2026-12-06", "day_count": "ACT/365F", "quote": {"clean_price": "0"}}]}',
}

def main():
    print("repo   : %s" % REPO)
    print("workdir: %s" % WORK)
    print("python : %s" % sys.executable)
    print()
    cf = closed_forms()

    print("== L1 closed-form known answers ==")
    for cid, bond in (("KA1", KA1), ("KA2", KA2), ("KA3", KA3)):
        ref = reference(bond)
        if not check("L1 %s reference==closed-form" % cid, ref == cf[cid],
                     diff_str(ref, cf[cid])):
            continue
        proc, res, _ = run_engine(cid, bond_doc(bond, {"yield": str(bond["y"])}))
        check("L1 %s exit 0" % cid, proc.returncode == 0, proc.stderr.strip())
        if res is not None:
            res.pop("id", None)
        check("L1 %s engine==closed-form" % cid, res == cf[cid],
              diff_str(res or {}, cf[cid]))

    print("== L2 engine vs independent reference ==")
    for cid, bond in (("T9-leap", T9), ("T4-coupon-after-settle", T4RT),
                      ("SEMI-accrued", SEMI), ("T11-century-zero", T11)):
        ref = reference(bond)
        proc, res, _ = run_engine("L2_" + cid, bond_doc(bond, {"yield": str(bond["y"])}))
        check("L2 %s exit 0" % cid, proc.returncode == 0, proc.stderr.strip())
        if res is not None:
            res.pop("id", None)
        check("L2 %s engine==reference" % cid, res == ref, diff_str(res or {}, ref))

    print("== L3 freeze-time recorded pins ==")
    for cid, (bond, rec) in PINS.items():
        proc, res, _ = run_engine("L3_" + cid, bond_doc(bond, {"yield": str(bond["y"])}))
        check("L3 %s exit 0" % cid, proc.returncode == 0, proc.stderr.strip())
        if res is not None:
            res.pop("id", None)
        check("L3 %s matches freeze-time output" % cid, res == rec,
              diff_str(res or {}, rec))

    print("== L4 solver round-trips ==")
    for cid, bond in (("RT-annual-fixed", T4RT), ("RT-semiannual", SEMI),
                      ("RT-century-zero", T11)):
        proc1, res1, _ = run_engine("L4a_" + cid, bond_doc(bond, {"yield": str(bond["y"])}))
        if not check("L4 %s price run exit 0" % cid, proc1.returncode == 0,
                     proc1.stderr.strip()) or res1 is None:
            continue
        price = res1["clean_price"]
        proc2, res2, _ = run_engine("L4b_" + cid, bond_doc(bond, {"clean_price": price}))
        if not check("L4 %s solver run exit 0" % cid, proc2.returncode == 0,
                     proc2.stderr.strip()) or res2 is None:
            continue
        check("L4 %s yield recovered at 8dp (price %s)" % (cid, price),
              res2["yield"] == res1["yield"],
              "orig %s recovered %s" % (res1["yield"], res2["yield"]))

    print("== L5 determinism ==")
    _, _, out_a = run_engine("L5_a", bond_doc(SEMI, {"yield": "0.045"}))
    _, _, out_b = run_engine("L5_b", bond_doc(SEMI, {"yield": "0.045"}))
    def sha(p):
        return hashlib.sha256(open(p, "rb").read()).hexdigest() if os.path.exists(p) else "MISSING"
    check("L5 byte-identical repeat runs (sha256)", sha(out_a) == sha(out_b),
          "%s vs %s" % (sha(out_a), sha(out_b)))

    print("== L6 fail-fast rejections ==")
    for cid, doc in BAD_INPUTS.items():
        proc, res, _ = run_engine("L6_" + cid, doc)
        ok = proc.returncode == 2 and res is None
        check("L6 %s exit 2, no output" % cid, ok,
              "rc=%s out=%s err=%s" % (proc.returncode, "yes" if res else "none",
                                       proc.stderr.strip()[:100]))

    print()
    if FAILURES:
        print("VERIFY: %d FAILURE(S) OUT OF %d CHECKS" % (len(FAILURES), N_CHECKS[0]))
        for name, detail in FAILURES:
            print("  - %s: %s" % (name, detail))
        return 1
    print("VERIFY: ALL %d CHECKS PASSED" % N_CHECKS[0])
    return 0

if __name__ == "__main__":
    raise SystemExit(main())


