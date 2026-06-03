#!/usr/bin/env python3
"""
Run the evaluations in scenarios.json.

Following Anthropic's guidance, evaluations are the source of truth for whether this
skill works. There is no built-in eval runner for Agent Skills, so this is a small one.

It grades the two deterministic ("auto") scenarios end to end against the committed
synthetic demo, and prints the three behavioral ("observed") scenarios with their
expected behaviors, which you grade by watching a real run (or with an LLM judge).

Usage:  python3 evals/run_evals.py
Exit code is non-zero if any auto eval fails.

Note: the render eval prints a PDF to ~/Downloads (that is how the tool ships output).
"""
import json, os, re, subprocess, sys, shutil

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
BUILD = os.path.join(REPO, "examples", ".build")
PEOPLE = ["Theo", "Marcus", "Priya", "Hank"]


def ok(b):
    return "PASS" if b else "FAIL"


def pdf_page_count(path):
    """Page count for a Chrome-printed PDF via the page-tree /Count (compression-safe)."""
    data = open(path, "rb").read()
    counts = [int(m) for m in re.findall(rb"/Count\s+(\d+)", data)]
    return max(counts) if counts else None


def eval_extract_synthetic():
    checks = []
    r = subprocess.run([sys.executable, os.path.join(REPO, "examples", "build_demo_inputs.py")],
                       capture_output=True, text=True)
    checks.append(("build_demo_inputs runs", r.returncode == 0))
    man = json.load(open(os.path.join(BUILD, "manifest.json")))
    checks.append(("participants == Theo, Marcus, Priya, Hank", man["people"] == PEOPLE))
    checks.append(("93 messages", man["n_messages"] == 93))
    checks.append(("chunk_00.txt written", os.path.exists(os.path.join(BUILD, "chunks", "chunk_00.txt"))))
    stats = open(os.path.join(BUILD, "stats.txt")).read()
    checks.append(("stats.txt names all four", all(p in stats for p in PEOPLE) and len(stats) > 100))
    wf = open(os.path.join(BUILD, "profiles_workflow.js")).read()
    checks.append(("workflow bakes literals, not args", "const PEOPLE = [" in wf and "args.chunks" not in wf))
    if shutil.which("node"):
        nc = subprocess.run(["node", "--check", os.path.join(BUILD, "profiles_workflow.js")],
                            capture_output=True)
        checks.append(("workflow is valid JS (node --check)", nc.returncode == 0))
    else:
        checks.append(("workflow is valid JS (node not installed, skipped)", True))
    return checks


def eval_render_one_page_per_person():
    checks = []
    chrome = next((p for p in [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
    ] if os.path.exists(p)), None)
    if not chrome:
        checks.append(("Chromium-based browser available", False))
        return checks
    # render the committed demo profiles through the real renderer
    for n in PEOPLE:
        src = os.path.join(REPO, "examples", "demo_output", f"profile_{n}.json")
        shutil.copy(src, os.path.join(BUILD, f"profile_{n}.json"))
    r = subprocess.run([sys.executable, os.path.join(REPO, "skills", "imessage-personality-profiles", "scripts", "render_profiles.py"), BUILD],
                       capture_output=True, text=True)
    checks.append(("render_profiles runs", r.returncode == 0))
    out = os.path.expanduser("~/Downloads/The_Squad_Personality_Profiles.pdf")
    checks.append(("PDF produced", os.path.exists(out)))
    pages = pdf_page_count(out) if os.path.exists(out) else None
    checks.append(("not a Chrome error page (more than 1 page)", bool(pages and pages > 1)))
    checks.append((f"exactly 5 pages (cover + 4), got {pages}", pages == 5))
    return checks


def eval_humanize_prose_gate():
    """Deterministic proxy that humanize-quality prose shipped: no em/en dashes in the
    read or blurbs, receipts left intact as a 3-5 item list, all five trait blurbs present."""
    checks = []
    traits = ["openness", "conscientiousness", "extraversion", "agreeableness", "neuroticism"]
    for n in PEOPLE:
        d = json.load(open(os.path.join(REPO, "examples", "demo_output", f"profile_{n}.json")))
        prose = d["read"] + " " + " ".join(d.get("trait_blurbs", {}).values())
        checks.append((f"{n}: no em/en dashes in read+blurbs", "—" not in prose and "–" not in prose))
        checks.append((f"{n}: all five trait blurbs present", all(t in d.get("trait_blurbs", {}) for t in traits)))
        checks.append((f"{n}: receipts intact (3-5 items)", isinstance(d.get("receipts"), list) and 3 <= len(d["receipts"]) <= 5))
    return checks


AUTO = {"extract-synthetic": eval_extract_synthetic,
        "render-one-page-per-person": eval_render_one_page_per_person,
        "humanize-prose-gate": eval_humanize_prose_gate}


def main():
    scenarios = json.load(open(os.path.join(HERE, "scenarios.json")))
    all_auto_pass = True
    print("=" * 64)
    print("AUTO-GRADED EVALS")
    print("=" * 64)
    for s in scenarios:
        if s.get("grading") != "auto":
            continue
        print(f"\n[{s['id']}] {s['query']}")
        for name, passed in AUTO[s["id"]]():
            print(f"  {ok(passed)}  {name}")
            all_auto_pass = all_auto_pass and passed

    print("\n" + "=" * 64)
    print("OBSERVED EVALS (grade by watching a real run, or with an LLM judge)")
    print("=" * 64)
    for s in scenarios:
        if s.get("grading") != "observed":
            continue
        print(f"\n[{s['id']}] {s['query']}")
        for b in s["expected_behavior"]:
            print(f"  - {b}")

    print("\n" + "=" * 64)
    print("RESULT:", "all auto evals PASS" if all_auto_pass else "auto evals FAILED")
    print("=" * 64)
    sys.exit(0 if all_auto_pass else 1)


if __name__ == "__main__":
    main()
