"""Run the EXORCISM-5 pipeline on the 10- and 12-bit modexp cells only.

Same steps as run_all.py (exorcism4.exe -> esop_min -> final_parser ->
verify_equivalence -> maslov), but restricted to
benchmarks/mod_cells_pla/cells_n10_N1023 and cells_n12_N4087, writing to
results/mod_cell_n10_n12/ so the existing results are left untouched.

Run from the repository root, in the same environment as run_all.py:
    make            # if esop_min / final_parser / maslov are not built
    python3 run_new_cells.py

Output: results_modcells_n10_n12.xlsx (sheets: Cells, Summary)
"""
import glob
import json
import os

import pandas as pd

import run_all as R

import sys
# Usage: python3 run_new_cells.py [n:N ...]   (default: 10:1023 12:4087)
SETS = ([tuple(int(v) for v in a.split(":")) for a in sys.argv[1:]]
        or [(10, 1023), (12, 4087)])
TAG = "_".join(f"n{n}" for n, _ in SETS)
OUT = os.path.join(R.WORKDIR, "results", f"mod_cell_{TAG}")
for sub in ("esop", "eosops", "final_parser"):
    os.makedirs(os.path.join(OUT, sub), exist_ok=True)


def process(pla):
    b = os.path.splitext(os.path.basename(pla))[0]
    esop = os.path.join(OUT, "esop", b + ".esop")
    eosops = os.path.join(OUT, "eosops", b + ".eosops")
    final = os.path.join(OUT, "final_parser", b + ".final.eosops")
    for p in (esop, eosops, final):
        if os.path.exists(p):
            os.remove(p)

    R.run_command(f' exorcism4.exe "{pla}"')          # identical to run_all.py
    gen = os.path.splitext(pla)[0] + ".esop"
    if not os.path.exists(gen):
        raise Exception(f"ESOP not generated for {b}")
    os.replace(gen, esop)
    e = R.analyze(esop)

    R.run_command(f'{R.ESOP_MIN_BIN} "{esop}" "{eosops}"')
    out = R.run_command(f'{R.FINAL_PARSER_BIN} "{eosops}"')
    with open(final, "w") as fh:
        fh.write(out)
    R.verify_equivalence(esop, final)                 # aborts on failure
    f = R.analyze(final)

    return {"Function": b, "Inputs": R.extract_inputs(pla),
            "ESOP T": e["t"], "Final T": f["t"],
            "ESOP Cost": e["cost"], "Final Cost": f["cost"],
            "Equivalence": "PASS"}


def unpack():
    """Extract new_cells.zip into benchmarks/mod_cells_pla/ if not done yet."""
    import zipfile
    z = os.path.join(R.WORKDIR, "new_cells.zip")
    dest = os.path.join(R.WORKDIR, "benchmarks", "mod_cells_pla")
    if os.path.exists(z) and not os.path.isdir(os.path.join(dest, "cells_n12_N4087")):
        zipfile.ZipFile(z).extractall(dest)
        print("Extracted new_cells.zip ->", dest)


def main():
    rows, summary = [], []
    for n, N in SETS:
        d = os.path.join(R.WORKDIR, "benchmarks", "mod_cells_pla",
                         f"cells_n{n}_N{N}")
        census = json.load(open(os.path.join(d, "census.json")))["cells"]
        res = {}
        for pla in sorted(glob.glob(os.path.join(d, "*.pla"))):
            r = process(pla)
            res[r["Function"]] = r
            rows.append(r)
            print(r["Function"], "T", r["ESOP T"], "->", r["Final T"],
                  "QC", r["ESOP Cost"], "->", r["Final Cost"])
        bt = ft = bq = fq = 0
        improved = 0
        for c in census:
            r, o = res[c["name"]], c["occurrences"]
            bt += (r["ESOP T"] or 0) * o
            ft += (r["Final T"] or 0) * o
            bq += r["ESOP Cost"] * o
            fq += r["Final Cost"] * o
            improved += (r["Final T"] or 0) < (r["ESOP T"] or 0)
        summary.append({
            "bits": n, "N": N, "distinct cells": len(census),
            "instances": sum(c["occurrences"] for c in census),
            "improved cells": improved,
            "T reduction %": round(100 * (bt - ft) / bt, 2),
            "QC reduction %": round(100 * (bq - fq) / bq, 2),
        })

    path = os.path.join(R.WORKDIR, f"results_modcells_{TAG}.xlsx")
    with pd.ExcelWriter(path) as xw:
        pd.DataFrame(rows).to_excel(xw, sheet_name="Cells", index=False)
        pd.DataFrame(summary).to_excel(xw, sheet_name="Summary", index=False)
    print("\n", pd.DataFrame(summary).to_string(index=False))
    print("\nWritten:", path)


if __name__ == "__main__":
    main()
