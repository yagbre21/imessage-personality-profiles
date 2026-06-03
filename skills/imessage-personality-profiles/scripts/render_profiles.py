#!/usr/bin/env python3
"""
Render finished Big Five profiles into a shareable PDF.

Usage:
  python3 render_profiles.py <outdir>        # e.g. /tmp/imessage_profiles/the_squad
It reads <outdir>/manifest.json and <outdir>/profile_*.json, writes the PDF to
~/Downloads/<Title>_Personality_Profiles.pdf, and prints the path + page count.
"""
import json, os, html, subprocess, datetime, sys, glob, re

TRAITS = [
    ("openness", "Openness", "#16a3a3", "Curiosity & love of new things"),
    ("conscientiousness", "Conscientiousness", "#3b6fd6", "Discipline & follow-through"),
    ("extraversion", "Extraversion", "#e8810c", "Energy & social drive"),
    ("agreeableness", "Agreeableness", "#2faf5a", "Warmth & cooperation"),
    ("neuroticism", "Neuroticism", "#c0497a", "Emotional reactivity"),
]
ACCENTS = ["#e8810c", "#3b6fd6", "#2faf5a", "#8b5cf6", "#c0497a", "#0ea5b7", "#d4a017", "#db2777"]

CHROME_CANDIDATES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
]


def esc(s):
    return html.escape(str(s)) if s is not None else ""


def find_chrome():
    for p in CHROME_CANDIDATES:
        if os.path.exists(p):
            return p
    sys.exit("No Chrome/Chromium/Edge/Brave found for PDF printing.")


def slider(label, color, sub, score, blurb):
    score = max(0, min(100, int(score)))
    return f"""
    <div class="slider">
      <div class="slabel"><span class="tname">{esc(label)}</span><span class="tsub">{esc(sub)}</span></div>
      <div class="track"><div class="fill" style="width:{score}%;background:{color}"></div>
        <div class="marker" style="left:{score}%"></div><span class="score">{score}</span></div>
      <div class="blurb">{esc(blurb)}</div>
    </div>"""


def content_len(prof):
    """Rough character budget for one profile page, used to pick a density tier."""
    return (len(prof.get("read", ""))
            + sum(len(v) for v in prof.get("trait_blurbs", {}).values())
            + sum(len(r) for r in prof.get("receipts", [])))


def density_class(prof):
    # Page budget by character count, calibrated from real decks. The base type size fits
    # ~2,850 chars on one page; the dense tier shrinks type and spacing ~12% (good to ~3,450);
    # xdense handles anything longer. Tiers keep every profile on a single page.
    n = content_len(prof)
    if n > 3450:
        return " xdense"
    if n > 2850:
        return " dense"
    return ""


def person_page(prof, accent):
    scores = prof.get("scores", {}); blurbs = prof.get("trait_blurbs", {})
    sliders = "".join(slider(lbl, col, sub, scores.get(k, 0), blurbs.get(k, ""))
                      for k, lbl, col, sub in TRAITS)
    receipts = "".join(f"<li>{esc(r)}</li>" for r in prof.get("receipts", []))
    return f"""
  <section class="page person{density_class(prof)}" style="--accent:{accent}">
    <div class="phead"><div class="pname">{esc(prof.get('name',''))}</div>
      <div class="ptag">"{esc(prof.get('tagline',''))}"</div></div>
    <div class="sliders">{sliders}</div>
    <div class="readbox"><h3>The Honest Read</h3><p>{esc(prof.get('read',''))}</p></div>
    <div class="receipts"><h3>Receipts</h3><ul>{receipts}</ul></div>
  </section>"""


def cover(title, n_msgs, span, names):
    today = datetime.date.today().strftime("%B %d, %Y")
    roster = " &middot; ".join(esc(n) for n in names)
    return f"""
  <section class="page cover"><div class="cov-inner">
    <div class="cov-kicker">A Big Five Personality Report</div>
    <h1>{esc(title.upper())}</h1>
    <div class="cov-sub">{len(names)} people. {n_msgs:,} messages. {esc(span)}.<br>One uncomfortably accurate analysis.</div>
    <div class="cov-names">{roster}</div>
    <div class="cov-foot">Generated {today} from the full chat archive.<br>
      Scored on the OCEAN model: Openness, Conscientiousness, Extraversion, Agreeableness, Neuroticism.<br>
      Scores are relative to each other and the general population. Take it in good fun.</div>
  </div></section>"""


CSS = """
@page { size: letter; margin: 0; }
* { box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { margin:0; font-family: -apple-system,"Helvetica Neue",Arial,sans-serif; color:#1c1c1e; }
.page { width:8.5in; height:11in; padding:0.55in 0.8in 0.4in; page-break-after: always; position:relative; overflow:hidden; }
.page:last-child { page-break-after:auto; }
.cover { background:#111317; color:#fff; display:flex; align-items:center; justify-content:center; text-align:center; }
.cov-inner { max-width:6in; }
.cov-kicker { letter-spacing:.35em; text-transform:uppercase; font-size:11px; color:#9aa0a6; margin-bottom:18px; }
.cover h1 { font-size:76px; letter-spacing:.04em; margin:0 0 14px; font-weight:800; line-height:1.05; }
.cov-sub { font-size:18px; line-height:1.6; color:#e2e4e7; margin-bottom:30px; }
.cov-names { font-size:14px; letter-spacing:.14em; text-transform:uppercase; color:#f0b27a; margin-bottom:48px; }
.cov-foot { font-size:11px; line-height:1.8; color:#888d93; border-top:1px solid #2a2d33; padding-top:18px; }
.person { display:flex; flex-direction:column; }
.phead { border-bottom:3px solid var(--accent); padding-bottom:8px; margin-bottom:14px; }
.pname { font-size:36px; font-weight:800; }
.ptag { font-size:18px; font-style:italic; color:var(--accent); font-weight:600; margin-top:2px; }
.sliders { margin-bottom:12px; }
.slider { margin-bottom:10px; }
.slabel { display:flex; justify-content:space-between; align-items:baseline; margin-bottom:3px; }
.tname { font-size:13.5px; font-weight:700; }
.tsub { font-size:10px; color:#8a8f96; }
.track { position:relative; height:15px; background:#eceef1; border-radius:8px; }
.fill { position:absolute; left:0; top:0; height:100%; border-radius:8px; opacity:.92; }
.marker { position:absolute; top:-3px; width:3px; height:21px; background:#1c1c1e; transform:translateX(-1px); border-radius:2px; }
.score { position:absolute; right:8px; top:0; line-height:15px; font-size:10px; font-weight:800; }
.blurb { font-size:11px; color:#42474e; margin-top:3px; line-height:1.4; }
.readbox { background:#f6f7f9; border-left:4px solid var(--accent); padding:11px 15px; border-radius:6px; margin-bottom:11px; }
.readbox h3, .receipts h3 { font-size:11.5px; text-transform:uppercase; letter-spacing:.14em; color:var(--accent); margin:0 0 6px; }
.readbox p { font-size:12px; line-height:1.5; margin:0; }
.receipts ul { margin:0; padding-left:18px; }
.receipts li { font-size:11.5px; line-height:1.45; margin-bottom:5px; color:#33373d; }

/* Adaptive density: compress longer profiles so each still fits one page. */
.dense .phead { padding-bottom:6px; margin-bottom:10px; }
.dense .pname { font-size:32px; }
.dense .ptag { font-size:16px; }
.dense .sliders { margin-bottom:9px; }
.dense .slider { margin-bottom:8px; }
.dense .track { height:14px; }
.dense .marker { height:20px; }
.dense .blurb { font-size:10.3px; line-height:1.34; margin-top:2px; }
.dense .readbox { padding:9px 13px; margin-bottom:8px; }
.dense .readbox p { font-size:11px; line-height:1.4; }
.dense .receipts li { font-size:10.6px; line-height:1.36; margin-bottom:4px; }

.xdense .phead { padding-bottom:5px; margin-bottom:8px; }
.xdense .pname { font-size:29px; }
.xdense .ptag { font-size:15px; }
.xdense .sliders { margin-bottom:7px; }
.xdense .slider { margin-bottom:6px; }
.xdense .track { height:13px; }
.xdense .marker { height:19px; }
.xdense .tname { font-size:12.5px; }
.xdense .blurb { font-size:9.7px; line-height:1.3; margin-top:2px; }
.xdense .readbox { padding:8px 12px; margin-bottom:7px; }
.xdense .readbox p { font-size:10.3px; line-height:1.36; }
.xdense .receipts li { font-size:10px; line-height:1.32; margin-bottom:3px; }
"""


def main():
    if len(sys.argv) < 2:
        sys.exit("Usage: render_profiles.py <outdir>")
    outdir = os.path.abspath(sys.argv[1])  # absolute so the file:// URL resolves
    man = json.load(open(f"{outdir}/manifest.json"))
    title = man["title"]
    # order profiles by manifest people order; fall back to glob
    profiles = []
    for name in man["people"]:
        f = f"{outdir}/profile_{name}.json"
        if os.path.exists(f):
            profiles.append(json.load(open(f)))
    for f in sorted(glob.glob(f"{outdir}/profile_*.json")):
        nm = json.load(open(f)).get("name")
        if nm not in [p.get("name") for p in profiles]:
            profiles.append(json.load(open(f)))
    if not profiles:
        sys.exit(f"No profile_*.json found in {outdir}.")

    names = [p.get("name") for p in profiles]
    pages = cover(title, man.get("n_messages", 0), man.get("span", ""), names)
    pages += "".join(person_page(p, ACCENTS[i % len(ACCENTS)]) for i, p in enumerate(profiles))
    doc = f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{pages}</body></html>"

    tmp_html = f"{outdir}/profiles.html"
    open(tmp_html, "w", encoding="utf-8").write(doc)
    safe = re.sub(r'[^A-Za-z0-9]+', '_', title).strip('_') or "Chat"
    out_pdf = os.path.expanduser(f"~/Downloads/{safe}_Personality_Profiles.pdf")
    subprocess.run([find_chrome(), "--headless", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={out_pdf}", f"file://{tmp_html}"], check=True, capture_output=True)
    pages_n = subprocess.run(["mdls", "-name", "kMDItemNumberOfPages", out_pdf],
                             capture_output=True, text=True).stdout.strip()
    print(f"PDF: {out_pdf}\nProfiles: {len(profiles)} ({', '.join(names)})\n{pages_n}")


if __name__ == "__main__":
    main()
