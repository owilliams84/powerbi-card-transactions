"""Draw page 01's headline cards without Power BI, check them against HTML Content Secure's
published rules, and write the DAX that checks the live model.

    python etl/html_panels_preview.py [out.html] [state, such as "2011"]

The figures are worked out in pandas from data/, for every year choice and some cross-filters, then
put through the templates the measure uses. etl/checks/verify_html_panels.dax asks the model whether
its measure returns exactly that text, so nothing in the check comes from DAX.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

import milestone_html as mh
import milestone_kpi as kpi
from html_panels import CARDS, CARDS_MEASURE

ROOT = Path(__file__).resolve().parents[1]


def load() -> pd.DataFrame:
    f = pd.concat(pd.read_csv(p, parse_dates=["Date"], usecols=["Date", "Hour", "ChannelKey", "OutcomeKey", "FraudKey", "Amount"])
                  for p in sorted((ROOT / "data").glob("fact_transaction_*.csv")))
    for dim, key, columns in (("channel", "ChannelKey", ["Channel"]), ("outcome", "OutcomeKey", ["IsApproved"]),
                              ("fraud_status", "FraudKey", ["IsLabelled", "IsFraud"])):
        f = f.merge(pd.read_csv(ROOT / "data" / f"dim_{dim}.csv")[[key] + columns], validate="m:1")
    return f


def cards(f: pd.DataFrame, as_at: pd.Timestamp) -> str:
    def value(measure, a, b):
        d = f[(f.Date >= a) & (f.Date < b)]
        ok, bought = d[d.IsApproved == "Yes"], d[(d.IsApproved == "Yes") & (d.Amount > 0)]
        labelled, fraud, declined = (d.IsLabelled == "Yes").sum(), (d.IsFraud == "Yes").sum(), len(d) - len(ok)
        return {"Approved Transactions": len(ok), "Spend": ok.Amount.sum(),
                "Average Transaction": bought.Amount.sum() / len(bought) if len(bought) else None,
                "Decline Rate %": declined / len(d) if declined else None,
                "Fraud Rate per 10k": 10000 * fraud / labelled if fraud else None}[measure]
    return kpi.cards_html(CARDS, as_at, pd.Timestamp(2010, 1, 1), value)


def main() -> None:
    f = load()
    mh.check_css(kpi.CSS)
    last = pd.Timestamp(2019, 10, 31)
    states = [("No year picked", f, last, "")]
    states += [(str(y), f, min(pd.Timestamp(y, 12, 31), last), f"'Date'[Year] = {y}") for y in range(2010, 2020)]
    for c in ("Chip", "Online"):
        x = f[f.Channel == c]
        states += [(f"{y or 'All years'}, {c}", x, pd.Timestamp(y, 12, 31) if y else last,
                    (f"'Date'[Year] = {y}, " if y else "") + f"'Channel'[Channel] = \"{c}\"") for y in (0, 2014, 2015)]
    x = f[f.Hour == 3]
    states.append(("3am", x, last, "'Transactions'[Hour] = 3"))
    rows, shown = [], {}
    for label, d, as_at, where in states:
        text = shown[label] = cards(d, as_at)
        mh.check(text)
        rows.append((label, f"CALCULATE([{CARDS_MEASURE}]{', ' + where if where else ''})", text))
    (ROOT / "etl" / "checks" / "verify_html_panels.dax").write_text(mh.checks_query(
        "// Page 01, the headline cards: run in Power BI Desktop's DAX query view, after a refresh.\n"
        f"// {len(rows)} checks. Each compares the measure with the text worked out in pandas by etl/html_panels_preview.py,\n"
        "// which wrote this file. Every row should say True.\n", rows), encoding="utf-8", newline="\n")
    print(f"HTML and stylesheet pass the visual's published rules; {len(rows)} checks written")
    if len(sys.argv) > 1:
        import build_report
        Path(sys.argv[1]).write_text(mh.preview(build_report.page_overview()[1], {
            CARDS_MEASURE: shown[sys.argv[2] if len(sys.argv) > 2 else "No year picked"]}), encoding="utf-8")


if __name__ == "__main__":
    main()
