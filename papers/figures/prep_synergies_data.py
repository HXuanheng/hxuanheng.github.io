#!/usr/bin/env python3
"""Aggregate the M&A goodwill-impairment event study into small cached series.

Reuses the paper's Figure 3 code (``Synergies_Atif_Roberto/code/build_figure.py``)
for the two NUMERIC panels:
  Panel (b): goodwill-impairment LIKELIHOOD (%)            -> gw_imp_ind
  Panel (d): goodwill-impairment INTENSITY (% of assets)   -> gw_imp_at
Both compare High Numeric vs No Disclosure by event year t in [-3, +3] around
the deal completion (effective) date.

Reads data/generated/master_us.dta via build_figure.load_master (not committed).

Writes small caches into ./data (committed, so make_figures.py rebuilds anywhere):
  data/synergies_gwimp_likelihood.csv   event_year, group, mean, ci_lower, ci_upper
  data/synergies_gwimp_intensity.csv    event_year, group, mean, ci_lower, ci_upper

Run where Dropbox is available (needs pandas, scipy, matplotlib):
  python prep_synergies_data.py [path/to/Synergies_Atif_Roberto]
"""

import os
import sys
import numpy as np
import pandas as pd
from scipy.stats import mstats

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
REPO = (sys.argv[1] if len(sys.argv) > 1 else
        os.path.join(os.path.expanduser("~"), "Dropbox", "Synergies_Atif_Roberto"))
sys.path.insert(0, os.path.join(REPO, "code"))
import build_figure as BF  # noqa: E402

NUM = "High numeric guidance"
NONE = "No guidance"


def aggregate(df, value_col):
    stats = (df.groupby(["event_year", "group"])[value_col]
             .agg(["mean", "std", "count"]).reset_index())
    se = stats["std"] / np.sqrt(stats["count"].replace(0, np.nan))
    stats["ci_lower"] = stats["mean"] - 1.96 * se
    stats["ci_upper"] = stats["mean"] + 1.96 * se
    return stats[["event_year", "group", "mean", "ci_lower", "ci_upper"]]


def main():
    # Mirrors BF.plot_gw_impairment_event_study, which plots but does not return its panel.
    d = BF.load_master()
    f = BF.funda_long(d)
    d = d[d["completed"] == 1]
    df = f.merge(d[["master_deal_no", "finbert", "amount", "i_finbert", "i_num"]],
                 on="master_deal_no", how="inner")
    df = BF.add_groups(df)

    base = df["event_year"] == -1
    for col in ("gw_imp_ind", "gw_imp_at"):
        df.loc[base & df[col].isna(), col] = 0.0

    def _wins(s):
        v = s.dropna()
        out = s.copy()
        out.loc[v.index] = mstats.winsorize(v.to_numpy(), limits=[0.01, 0.01])
        return out

    df["gw_imp_at"] = df.groupby("event_year")["gw_imp_at"].transform(_wins)
    df = df.replace([np.inf, -np.inf], np.nan)
    df.loc[df["event_year"] < 0, "event_year"] += 1
    df = df[(df["event_year"] >= -3) & (df["event_year"] <= 3)].copy()

    df["group"] = np.where(df["g_high_num"], NUM, np.where(df["g_none"], NONE, "Other"))
    df = df[df["group"] != "Other"].copy()

    df["likelihood"] = df["gw_imp_ind"] * 100.0

    lik = aggregate(df.dropna(subset=["likelihood"]), "likelihood")
    inten = aggregate(df.dropna(subset=["gw_imp_at"]), "gw_imp_at")
    lik.to_csv(os.path.join(DATA, "synergies_gwimp_likelihood.csv"), index=False)
    inten.to_csv(os.path.join(DATA, "synergies_gwimp_intensity.csv"), index=False)

    print("\nimpairment LIKELIHOOD (%) by event year:")
    print(lik.pivot(index="event_year", columns="group", values="mean").round(2).to_string())
    print("\nimpairment INTENSITY (% assets) by event year:")
    print(inten.pivot(index="event_year", columns="group", values="mean").round(3).to_string())


if __name__ == "__main__":
    main()
