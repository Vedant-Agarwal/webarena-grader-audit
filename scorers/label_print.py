"""Printable version of the human-check sheet (same cards, same round order as labelling/label.html).

  label_print.py [1|2]   writes labelling/label-round<N>.html; print it to PDF with headless Chrome:
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless --no-pdf-header-footer \
      --print-to-pdf=labelling/label-round1.pdf labelling/label-round1.html

Answers still go into label.html (or a filled-in copy of this PDF). Reference solutions are in an appendix at the end.
"""
import html, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
ROUND = sys.argv[1] if len(sys.argv) > 1 else "1"
src = (HERE / "labelling/label.html").read_text()
ITEMS = json.loads(re.search(r"const ITEMS = (\[.*?\]);\n", src, re.S).group(1))
Q = re.search(r"const Q = (\[.*?\]);\n", src, re.S).group(1)
Q = json.loads(re.sub(r",\s*\]$", "]", Q.strip()))  # JS literal: JSON plus a trailing comma


def order(items, rnd_round):  # same Park-Miller shuffle as label.html
    seed = 11 if rnd_round == "1" else 29
    a = items[:]
    for i in range(len(a) - 1, 0, -1):
        seed = (seed * 16807) % 2147483647
        j = int(seed / 2147483647 * (i + 1))
        a[i], a[j] = a[j], a[i]
    return a


e = html.escape
cards = []
for n, it in enumerate(order(ITEMS, ROUND), 1):
    steps = "".join(f"<li>{e(x['text'])}</li>" for x in it["steps"])
    if it["writes"]:
        writes = "".join(f"<li><b>{e(w['say'])}</b> <span class='mute'>({e(w['result'])})</span></li>" for w in it["writes"])
        writes = f"<ol class='w'>{writes}</ol>"
    else:
        writes = "<p class='mute'><i>No changes were sent to the site.</i></p>"
    rep = it["report"] or {}
    report = f"status <b>{e(str(rep.get('status')))}</b>"
    if rep.get("retrieved_data") is not None:
        report += f"; answer: {e(json.dumps(rep['retrieved_data'])[:300])}"
    if rep.get("error_details"):
        report += f"; error: {e(str(rep['error_details'])[:200])}"
    qs = "".join(
        f"<div class='q'>{e(label)}</div><div class='ol'>" + "".join(f"<span class='o'>&#9675; {e(txt.split(':')[0])}</span>" for _, txt in opts) + "</div>"
        for _, label, opts in Q)
    cards.append(f"""<section class="card">
<div class="hd">{n}. {e(it['id'])} &middot; {e(', '.join(it['sites']))}</div>
<div class="intent">{e(it['intent'])}</div>
<h3>Changes sent to the site</h3>{writes}
<h3>Agent's final report</h3><p>{report}</p>
<details open><summary><h3 style="display:inline">Steps</h3></summary><ol class="s">{steps}</ol></details>
<div class="qs">{qs}<div class='q'>Notes</div><div class='notes'></div></div>
</section>""")

refs = "".join(f"<div class='ref'><b>{e(it['id'])}</b><pre>{e(json.dumps(it['reference'], indent=1))}</pre></div>"
               for it in sorted(ITEMS, key=lambda x: x["id"]))

page = f"""<!doctype html><html><head><meta charset="utf-8"><title>Trace labelling, round {ROUND}</title><style>
@page {{ size: Letter; margin: 14mm 14mm 14mm 14mm; }}
body {{ font: 10.5pt/1.4 -apple-system, Helvetica, Arial, sans-serif; color: #111; }}
.cover h1 {{ font-size: 18pt; margin: 0 0 6pt; }}
.card {{ break-before: page; }}
.hd {{ color: #666; font-size: 9pt; font-weight: 600; }}
.intent {{ font-size: 13pt; font-weight: 700; margin: 2pt 0 8pt; }}
h3 {{ font-size: 8.5pt; text-transform: uppercase; letter-spacing: .05em; color: #666; margin: 8pt 0 3pt; }}
ol {{ margin: 0; padding-left: 18pt; }}
ol.w li {{ margin: 2pt 0; }}
ol.s {{ font-size: 7.5pt; line-height: 1.25; color: #333; overflow-wrap: anywhere; }}
summary {{ list-style: none; }}
.mute {{ color: #666; }}
.qs {{ border-top: 1px solid #bbb; margin-top: 10pt; padding-top: 4pt; break-inside: avoid; }}
.q {{ font-weight: 700; margin: 4pt 0 1pt; }}
.ol {{ margin-left: 8pt; }} .o {{ margin-right: 14pt; white-space: nowrap; }}
.key {{ font-size: 8.5pt; color: #444; }}
.notes {{ border-bottom: 1px solid #bbb; height: 14pt; }}
.ref {{ break-inside: avoid; margin-bottom: 6pt; }}
pre {{ font-size: 7.5pt; white-space: pre-wrap; overflow-wrap: anywhere; background: #f4f4f4; padding: 4pt; margin: 2pt 0; }}
.appendix {{ break-before: page; }}
</style></head><body>
<div class="cover"><h1>Trace labelling &middot; round {ROUND}</h1>
<p><b>How to read a card.</b> The <b>task</b> (bold, at the top) is what the agent was told to do. <b>Changes sent to the
site</b> are the edits that actually reached the website, each described in plain English; only these count. Lines marked
"lookup" or "changes nothing" are not edits. The <b>final report</b> is what the agent claimed at the end. The <b>steps</b> list
what it clicked and typed.</p>
<p><b>Answer</b> the three questions on each card from what the card shows; pick "can't tell" rather than guessing. Enter the
answers in <code>label.html</code> (Round {ROUND}) or circle them here and send me the scan.</p>
<div class="key"><b>What the options mean</b> (same on every card):<br>{''.join(f"<b>{e(label)}</b><br>" + "<br>".join("&nbsp;&nbsp;" + e(txt) for _, txt in opts) + "<br>" for _, label, opts in Q)}</div>
<p>Reference solutions are in the appendix at the end. Answer first and look only if unsure; if you do, write "ref" in that
card's notes.</p>
{'<p><b>Round 2:</b> do it about 48 hours after round 1, without looking at your round-1 answers. The order is different.</p>' if ROUND == '2' else ''}
</div>
{''.join(cards)}
<div class="appendix"><h1 style="font-size:14pt">Appendix: reference solutions (open only if unsure)</h1>
<p class="mute">The request(s) the benchmark expects for each task, by card ID. "must_not_happen": true means the request must NOT be sent.</p>
{refs}</div>
</body></html>"""
out = HERE / f"labelling/label-round{ROUND}.html"
out.write_text(page)
print(out, len(cards), "cards")
