---
name: imessage-personality-profiles
description: Use when the user wants a personality profile, personality report, Big Five / OCEAN analysis, or "who is everyone really" breakdown of an iMessage group chat or DM, generated from the full message history as a shareable PDF. macOS only.
---

# iMessage Personality Profiles

## Overview

Generates a polished, shareable PDF of Big Five (OCEAN) personality profiles for everyone in one iMessage chat, built from the entire message history. Each profile has five scored trait sliders, a witty "type" tagline, an honest+funny read, and real receipts (quotes + stats). Everything runs locally against the Messages database. Nothing is uploaded.

Pipeline: **extract → multi-agent sweep → humanize → render PDF.**

**Scoring vs presentation (deliberate):** The five OCEAN scores are computed from the FULL transcript with no recency bias, because traits are stable dispositions and a score is a measurement that needs the whole sample. The presentation layer (the written "read" and the quote receipts) deliberately favors recency, about 80/20 recent over old, so the writeup reflects who each person is now and quotes feel current rather than stale. The chunk index carries the recency signal (chunks are chronological); the synthesis prompt enforces the split. Do not "simplify" this by recency-weighting the scores.

## Prerequisites

- Runs on the user's Mac (reads `~/Library/Messages/chat.db`, read-only).
- The terminal needs **Full Disk Access** (System Settings > Privacy). If extraction errors with "unable to open database", that is the cause.
- Chrome, Chromium, Edge, or Brave installed (used headless to print the PDF).

Scripts live in this skill's `scripts/` directory. Use its absolute path in every command.

**Model support:** the Python tooling (extract, render) is model-independent. Only the sweep and synthesis agents depend on the session model, which they inherit. Validated on Claude Opus, Sonnet, and Haiku: all three produce valid profiles on the demo chat. Opus and Sonnet give the sharpest writing; Haiku works but is a little less polished. See `evals/` for the scenarios, the deterministic runner, and the cross-model check.

## Workflow

**1. Find and extract the chat.**
```
python3 scripts/extract_chat.py --list "<search term>"        # find the chat
python3 scripts/extract_chat.py "<chat name>" --self-name "<UserFirstName>"
```
`--self-name` labels the device owner (default `Me`); set it to the user's name so they get their own profile. The script prints a manifest (participants, message count, span) and writes everything to `/tmp/imessage_profiles/<slug>/`, including a ready-to-run `profiles_workflow.js`. **Show the participant list and message count to the user and confirm before continuing.**

**2. Run the analysis workflow (multi-agent, opt-in).**
Invoking this skill IS the user's opt-in to multi-agent orchestration. Launch the generated file directly:
```
Workflow({ scriptPath: "/tmp/imessage_profiles/<slug>/profiles_workflow.js" })
```
It fans out one sweep agent per chunk (capped, default 24), retries any that fail, then synthesizes one profile per participant and writes `profile_<Name>.json` into the outdir. Expect roughly 1-2M tokens for a multi-year chat. If some chunks still fail, **resume** to fill them cheaply: `Workflow({ scriptPath, resumeFromRunId })` (cached chunks return instantly).

**3. Humanize the prose (recommended).**
Read each `profile_<Name>.json`, then use the **`humanize` skill** (a companion skill that installs alongside this one) on the `read` paragraphs and `trait_blurbs` only. Leave `receipts` untouched (they are verbatim quotes and stats). Write the cleaned text back into the JSON files. The humanize skill runs its own evaluator gate; do not self-grade.

**4. Render the PDF.**
```
python3 scripts/render_profiles.py /tmp/imessage_profiles/<slug>
```
Writes `~/Downloads/<Title>_Personality_Profiles.pdf` and prints the page count. Read the PDF back to verify nothing is clipped, then hand the path to the user.

## Customization

- **Tone/framework:** default is honest+funny Big Five. To change tone (roast, flattering) or scoring rubric, edit the synthesis prompt block in the generated `profiles_workflow.js` before step 2, or in `scripts/workflow_template.js` to change it permanently.
- **Cost/size:** `--max-chunks N` caps agent count for very large chats.
- **Extra pages:** a "Group Dynamics" page (who initiates, who de-escalates) can be added from the stats in `stats.txt`.

## Common Mistakes

- **Passing data through Workflow `args`.** It silently arrives undefined. The generated workflow bakes participants and chunk paths in as literals instead. Do not refactor it to use `args`.
- **Most message text is empty in plain SQL.** Modern iMessage stores body text in the binary `attributedBody` field; `extract_chat.py` already decodes it. Do not "fix" empty `text` columns.
- **Skipping the user confirmation** after extraction. Group chats can match the wrong thread or merge unexpected participants. Confirm the roster first.
- **Rendering before profiles exist.** Step 4 needs `profile_<Name>.json` files from step 2.
