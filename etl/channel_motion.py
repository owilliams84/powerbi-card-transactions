"""Page 02's moving chart: 100 dots for every 100 transactions, before and after January 2015.
Drawn by the HTML Content Secure visual from AppSource; see etl/milestone_html.py for the method.

    python etl/channel_motion.py [out.html]

Run on its own, it counts the figures in pandas from data/, checks the HTML against the visual's
published rules and writes etl/checks/verify_channel.dax, which asks the live model for the same text.

It replaced a line chart of 118 months that showed one event. The dots take whole numbers, with swipe
taking what is left so there are always 100; the table beside them has the shares to one decimal.
The measure ignores the year slicer and clicks on the page: a before and after needs the whole file.
"""

from __future__ import annotations

import sys
from pathlib import Path

from milestone_html import BASE_CSS, STILL, check, check_css, checks_query, dax, fill, fmt, html, preview, rounded
from milestone_pbir import add_table_refs, measure as M, measure_table_tmdl, write_lines

ENTITY, MEASURE = "Channel Motion Metrics", "Channel Motion HTML"

CSS = BASE_CSS + """
.when { position: absolute; left: 18px; top: 72px; height: 22px; font-size: 15px; line-height: 22px; font-weight: 600; color: #000000; }
.when span { position: absolute; left: 0; white-space: nowrap; }
.when .old { opacity: 0; animation: leave .4s linear 1.4s backwards; }
.when .new { animation: show .4s linear 1.4s backwards; }
.dots { position: absolute; left: 18px; top: 108px; display: grid; grid-template-columns: repeat(20, 24px); gap: 6px; }
.dots i { display: block; width: 24px; height: 24px; border-radius: 50%; }
.c { background: #000000; } .s { background: #C7C7CC; } .o { background: #FF6A00; }
.dots .t { animation: turn .4s ease-out calc(1.4s + var(--n) * .02s) backwards; }
@keyframes turn { from { background: #C7C7CC; } }
@keyframes show { from { opacity: 0; } }
@keyframes leave { from { opacity: 1; } }
.mix { position: absolute; left: 646px; right: 18px; top: 96px; }
.mix div { display: grid; grid-template-columns: 26px 1fr 66px 66px; align-items: center; height: 42px; border-top: 1px solid #E5E5EA; font-size: 14px; }
.mix .top { height: 28px; border-top: 0; font-size: 12px; color: #636366; }
.mix i { width: 14px; height: 14px; border-radius: 50%; }
.mix b, .mix span { text-align: right; } .mix b { font-size: 17px; font-weight: 600; color: #000000; }
""" + STILL

T = {
    "chart": ("<div class='panel'><h2>Of every 100 transactions, {moved} moved to chip</h2><p class='note'>Each dot is one "
              "transaction in 100. All years, whatever the slicer says.</p></div>"
              "<div class='when'><span class='old'>Before {switch}</span><span class='new'>Since {switch}</span></div>"
              "<div class='dots'>{dots}</div><div class='mix'><div class='top'><i></i>Share"
              "<span>Before</span><span>Since</span></div>"
              "<div><i class='c'></i>Chip<span>{c0}</span><b>{c1}</b></div>"
              "<div><i class='s'></i>Swipe<span>{s0}</span><b>{s1}</b></div>"
              "<div><i class='o'></i>Online<span>{o0}</span><b>{o1}</b></div></div>"),
}
PCT = "0.0%"


def measures() -> list[dict]:
    def n(when: str, channel: str = "") -> str:
        where = f", 'Channel'[Channel] = \"{channel}\"" if channel else ""
        return f"CALCULATE([Transactions], REMOVEFILTERS(), 'Transactions'[Date] {when} _switch{where})"
    return [M(MEASURE, f"""
VAR _switch = CALCULATE(MIN('Transactions'[Date]), REMOVEFILTERS(), 'Channel'[Channel] = "Chip")
VAR _c0 = DIVIDE({n('<', 'Chip')}, {n('<')}) + 0
VAR _s0 = DIVIDE({n('<', 'Swipe')}, {n('<')}) + 0
VAR _o0 = DIVIDE({n('<', 'Online')}, {n('<')}) + 0
VAR _c1 = DIVIDE({n('>=', 'Chip')}, {n('>=')}) + 0
VAR _s1 = DIVIDE({n('>=', 'Swipe')}, {n('>=')}) + 0
VAR _o1 = DIVIDE({n('>=', 'Online')}, {n('>=')}) + 0
VAR _chip = INT(100 * _c1 + 0.5)
VAR _onlineFrom = 100 - INT(100 * _o1 + 0.5)
VAR _wasOnlineFrom = 100 - INT(100 * _o0 + 0.5)
VAR _name = {fmt('_switch', 'mmmm yyyy')}
VAR _dots =
    CONCATENATEX(
        GENERATESERIES(0, 99),
        VAR _k = [Value]
        VAR _now = IF(_k < _chip, "c", IF(_k < _onlineFrom, "s", "o"))
        RETURN
            IF(_now <> "s" && _k < _wasOnlineFrom, "<i class='" & _now & " t' style='--n:" & _k & "'></i>", "<i class='" & _now & "'></i>"),
        "",
        [Value], ASC
    )
RETURN
    {dax(T['chart'], moved=fmt('_chip'), switch='_name', dots='_dots', c0=fmt('_c0', PCT), c1=fmt('_c1', PCT), s0=fmt('_s0', PCT), s1=fmt('_s1', PCT), o0=fmt('_o0', PCT), o1=fmt('_o1', PCT))}""", None,
              "Page 02's moving chart as HTML: the channel mix before and after the first chip transaction, as 100 dots and "
              "as shares. It ignores every filter, because a before and after needs the whole file.")]


def install_model(defn: Path, tag) -> None:
    write_lines(defn / "tables" / f"{ENTITY}.tmdl", measure_table_tmdl(
        ENTITY, measures(), tag, "The measure behind page 02's moving chart. Generated by etl/channel_motion.py - edit that, not this."))
    add_table_refs(defn / "model.tmdl", [ENTITY], after="ref table Metrics")


def chart(name: str, x: int, y: int, w: int, h: int, z: int) -> dict:
    return html(name, x, y, w, h, z, ENTITY, MEASURE, CSS,
                "100 dots, one for each transaction in 100. In January 2015 most of the swipe dots turn into chip dots, and online barely changes",
                "No transactions.")


def main() -> None:
    import pandas as pd
    root = Path(__file__).resolve().parents[1]
    f = pd.concat([pd.read_csv(p, usecols=["Date", "ChannelKey"]) for p in sorted((root / "data").glob("fact_transaction_*.csv"))],
                  ignore_index=True).merge(pd.read_csv(root / "data" / "dim_channel.csv"), on="ChannelKey")
    switch = f.Date[f.Channel == "Chip"].min()
    assert switch.endswith("-01"), switch
    was, now = (f[m].Channel.value_counts(normalize=True).reindex(["Chip", "Swipe", "Online"], fill_value=0)
                for m in (f.Date < switch, f.Date >= switch))
    chip, online, online_was = (int(100 * v + 0.5) for v in (now.Chip, now.Online, was.Online))
    assert chip + round(100 * now.Swipe) + online in (99, 100, 101)
    dots = []
    for k in range(100):
        kind = "c" if k < chip else "s" if k < 100 - online else "o"
        dots.append(f"<i class='{kind} t' style='--n:{k}'></i>" if kind != "s" and k < 100 - online_was else f"<i class='{kind}'></i>")
    share = {f"{c[0].lower()}{i}": rounded(100 * v, 1) + "%" for i, s in enumerate((was, now)) for c, v in s.items()}
    text = fill(T["chart"], moved=chip, switch=pd.Timestamp(switch).strftime("%B %Y"), dots="".join(dots), **share)
    check(text)
    check_css(CSS)
    (root / "etl" / "checks" / "verify_channel.dax").write_text(checks_query(
        "// Page 02's moving chart: run in Power BI Desktop's DAX query view, after a refresh. Both rows should say True.\n"
        "// The text was worked out in pandas by etl/channel_motion.py, which wrote this file.\n",
        [("All years", f"[{MEASURE}]", text), ("2012 picked, same answer", f"CALCULATE([{MEASURE}], 'Date'[Year] = 2012)", text)]),
        encoding="utf-8", newline="\n")
    print(f"HTML and stylesheet pass the visual's published rules; before {was.round(4).to_dict()}, since {now.round(4).to_dict()}")
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(preview([chart("vChannelMotion", 24, 284, 900, 300, 600)], {MEASURE: text}), encoding="utf-8")


if __name__ == "__main__":
    main()
