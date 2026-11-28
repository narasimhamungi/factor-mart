"""Build the one-page overview (docs/overview.pdf, docs/overview.png) from results/.

Every number is read from the mart tables in results/ and results/MANIFEST.txt, which
`python -m factor_mart.report` writes.
"""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd
from _page import AQUA, BAD, BLUE, INK2, M, ORANGE, W, YELLOW, Page

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
REPO_URL = "github.com/narasimhamungi/factor-mart"
NAMES = {"mom_12_1": "Momentum (12-1)", "rev_21d": "Short-term reversal", "vol_63d": "Low volatility (63d)",
         "beta_252d": "Low beta (252d)"}
COLORS = {"mom_12_1": BLUE, "rev_21d": ORANGE, "vol_63d": AQUA, "beta_252d": YELLOW}


def main() -> None:
    summ = pd.read_csv(RES / "mart_factor_summary.csv").set_index("factor")
    rets = pd.read_csv(RES / "mart_factor_returns.csv", parse_dates=["rebalance_date"])
    man = (RES / "MANIFEST.txt").read_text()
    rows, tickers = re.search(r"raw_prices: ([\d,]+) rows, (\d+) tickers", man).groups()
    window = re.search(r"formation dates\): (\S+) to (\S+), (\d+) months", man).groups()
    summ["t_ls"] = summ["ls_sharpe"] * np.sqrt(summ["n_months"] / 12)
    summ["t_ic"] = summ["icir"] * np.sqrt(summ["n_months"])
    sig = summ[summ["t_ls"].abs() >= 2]

    p = Page("Equity factor mart on DuckDB and Snowflake",
             "A cross-sectional equity factor mart: portable SQL models that run unchanged on DuckDB and Snowflake, an "
             "input data contract, post-run invariants, and a parity check between the two engines. The point is the "
             "engineering, not a claim that any factor earns excess return.")
    y = p.flow(["Lakehouse daily\nprices (Postgres)", "Input data\ncontract", "Portable SQL:\nfactors, quintiles,\nIC",
                "Post-run\ninvariants", "Same SQL on\nDuckDB and\nSnowflake", "Parity check\nbetween engines"], p.y0)
    y = p.tiles([(rows, f"daily price rows, {tickers} tickers"),
                 (f"{len(summ)}", f"factors scored monthly,\n{window[0][:7]} to {window[1][:7]}"),
                 (f"{len(sig)} of {len(summ)}", "factors with a quintile spread\nat naive |t| of 2 or more"),
                 (f"{int((summ['t_ic'].abs() >= 2).sum())} of {len(summ)}", "factors with a rank IC\nat naive |t| of 2 or more")],
                y + 5)

    a1 = p.chart(M + 8, y + 13, W - 2 * M - 8, 44, "Cumulative top-minus-bottom quintile return, gross of costs")
    for f, colr in COLORS.items():
        d = rets[rets["factor"] == f].sort_values("rebalance_date")
        a1.plot(d["rebalance_date"], (1 + d["ls_ret"]).cumprod() - 1, color=colr, lw=1.6, label=NAMES[f])
    a1.axhline(0, color=INK2, lw=0.6)
    a1.yaxis.set_major_formatter(lambda v, _: f"{v:+.0%}")
    a1.legend(fontsize=6.2, frameon=False, loc="lower left", ncol=2)

    y2 = y + 13 + 44 + 14
    a2 = p.chart(M + 30, y2, 56, 34, "Annual L/S return and naive t", grid="x")
    s = summ.sort_values("ann_ls_return")
    for i, (f, r) in enumerate(s.iterrows()):
        a2.barh(i, r["ann_ls_return"] * 100, color=BAD if abs(r["t_ls"]) >= 2 else BLUE, height=0.55)
        a2.text(r["ann_ls_return"] * 100 + (1 if r["ann_ls_return"] >= 0 else -1), i, f"{r['ann_ls_return']:+.1%} (t {r['t_ls']:.2f})",
                va="center", ha="left" if r["ann_ls_return"] >= 0 else "right", fontsize=6.0)
    a2.axvline(0, color=INK2, lw=0.6)
    a2.set_yticks(range(len(s)), [NAMES[f] for f in s.index], fontsize=6.3)
    a2.set_xlim(-62, 30)
    a2.tick_params(axis="y", length=0)
    a2.spines["left"].set_visible(False)

    a3 = p.chart(128, y2, W - M - 128, 34, "Mean monthly rank IC", grid="y")
    bars = a3.bar([NAMES[f].split(" (")[0].replace("Short-term ", "") for f in summ.index], summ["mean_ic"], color=BLUE, width=0.55)
    for b, v in zip(bars, summ["mean_ic"]):
        a3.text(b.get_x() + b.get_width() / 2, v + (0.002 if v >= 0 else -0.002), f"{v:+.3f}", ha="center",
                va="bottom" if v >= 0 else "top", fontsize=6.0)
    a3.axhline(0, color=INK2, lw=0.6)
    a3.tick_params(axis="x", labelsize=5.8)
    y3 = y2 + 34 + 11

    p.heading("What it shows", M, y3, size=9.5)
    end = p.bullets([
        "The engineering is the deliverable: the same SQL models run on DuckDB and on Snowflake, and the parity check "
        "compares every table between the two engines (results and method in the README's verification table).",
        "Momentum and short-term reversal are indistinguishable from zero on both the quintile spread and the IC. "
        + (f"{' and '.join(NAMES[f] for f in sig.index)} show a negative spread at naive |t| of 2 or more "
           f"({', '.join(f'{r.ann_ls_return:+.1%}' for r in sig.itertuples())} a year)." if len(sig) else ""),
        "None of this is evidence about factor premia in general: one window, no sector or size neutralisation, gross of "
        "costs, and naive t-statistics with no adjustment for autocorrelation or multiple testing.",
    ], y3 + 6.5, width=130, size=7.2)
    p.footer(f"Data: marketdata-lakehouse consensus prices; snapshot and row counts in results/MANIFEST.txt. Power BI on top is "
             f"specified, not built. Built by scripts/build_overview.py from results/. {REPO_URL}", end)
    p.save(ROOT / "docs")


if __name__ == "__main__":
    main()
