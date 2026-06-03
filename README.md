# iMessage Personality Profiles

Turn one of your iMessage group chats into a shareable PDF of Big Five (OCEAN) personality profiles, one per person, built from the entire message history by a small swarm of AI agents. Each profile gets five scored trait sliders, a witty "type" tagline, an honest read, and real receipts (actual quotes and stats). It's a [Claude Code](https://claude.com/claude-code) skill, and it runs entirely on your own machine.

## How this started

It began as the most boring task imaginable. I wanted to export one of my group chats to a plain text file, a five minute job. It wasn't, because modern iMessage buries the message text inside an undocumented binary blob, so I had Claude Code pry it loose by decoding a format from 2001. Once the whole history was readable, the real idea showed up: stop reading the chat and let it read us.

From there my job was decisions, not typing. I chose the framework, chose to read every message instead of a sample, and made the call that makes it work: score each trait on the whole history, but let the writeup and quotes favor recent messages, because a personality is stable while a good quote has to feel current. The outcome I was chasing was never a data export. It was the moment you hand someone a profile of themselves and they go quiet, then laugh, then forward it to everyone. I built it with Claude Code, and the part that mattered was knowing what to build.

> **Everything shown in this repo is synthetic.** The sample deck and the chat behind it ("The Squad", in [`examples/`](examples)) are invented end to end: made-up people, made-up messages, made-up results. Real chats never leave your Mac, and I'm not about to put my friends in a README. See the sample output in [`examples/demo_output/`](examples/demo_output).

## Please ask your friends first

This reads a private group chat and writes pointed, quotable personality assessments of the people in it. The raw messages were always screenshottable, but this gathers the spiciest lines and adds a verdict in one easy-to-forward artifact, which is a different thing socially. So:

- Tell the group you are doing this, ideally before you run it.
- Read the output before you share it. Honest analysis surfaces real quotes, including ones people may not want resurfaced.
- Don't post anyone's real profile, name, or quotes publicly. Every example in this repo is invented for exactly this reason.

Run it for fun, with consent, among people who can take a joke. Not as a way to quietly profile someone.

## Runs 100% locally

Nothing is uploaded anywhere by this tool. It reads your local Messages database read-only, the agents run through Claude Code, and the PDF is printed locally. Your chat never leaves your Mac.

## How it works

```
extract  ->  multi-agent sweep  ->  humanize  ->  render PDF
```

1. **Extract.** `extract_chat.py` finds the chat, decodes every message (including the binary `attributedBody` field modern macOS hides text in), computes hard per-person stats, splits the history into chronological chunks, and writes a ready-to-run workflow file.
2. **Sweep.** A workflow fans out one agent per chunk to pull OCEAN evidence and verbatim quotes for each person (with automatic retry and resume), then synthesizes one profile per participant.
3. **Humanize.** The prose is cleaned by the companion `humanize` skill, which runs its own quality gate.
4. **Render.** `render_profiles.py` lays the profiles out as a styled, screenshot-friendly PDF that adapts its density so each person fits on one page.

One deliberate design choice runs through it: the **scores are computed from the full transcript** (a trait is a measurement and wants the whole sample), while the **writeup and quotes favor recent messages** about 80/20 (recency is relevance). Score on all of it, quote from now. The full story is in [`docs/ORIGIN.md`](docs/ORIGIN.md).

## Requirements

- **macOS** with the Messages app (this reads `~/Library/Messages/chat.db`). iMessage history is not reachable on iOS, so this is a Mac tool.
- **Full Disk Access** for your terminal (System Settings > Privacy & Security > Full Disk Access). Without it the database will not open.
- **[Claude Code](https://claude.com/claude-code)**, which runs the agent workflow.
- **The `humanize` companion skill**, required for the prose-cleanup step. It's bundled in this repo at [`skills/humanize/`](skills/humanize) and installs alongside the main skill in one step (see Install below). You can skip step 3 and still get a deck, but the writeup will be rougher.
- **Python 3** (standard library only) and a **Chromium-based browser** (Chrome, Chromium, Edge, or Brave) for PDF printing.

## Install

This is a Claude Code skill, bundled with its `humanize` companion. Both live under `skills/`, so one copy installs them:

```bash
cp -r imessage-personality-profiles/skills/* ~/.claude/skills/
```

Then in Claude Code, just ask: *"profile my [chat name] group chat."* The skill drives the whole pipeline and confirms the roster with you before spending anything.

## Manual usage

```bash
# (from the repo root; after install the scripts also live in ~/.claude/skills/imessage-personality-profiles/scripts/)
S=skills/imessage-personality-profiles/scripts

# 1. find and extract a chat
python3 $S/extract_chat.py --list "<search term>"
python3 $S/extract_chat.py "<chat name>" --self-name "<YourName>"

# 2. run the generated workflow (in Claude Code)
#    Workflow({ scriptPath: "/tmp/imessage_profiles/<slug>/profiles_workflow.js" })

# 3. humanize the profile_*.json prose with the humanize skill (recommended)

# 4. render the PDF (lands in ~/Downloads)
python3 $S/render_profiles.py /tmp/imessage_profiles/<slug>
```

## Try it without a real chat

```bash
python3 examples/build_demo_inputs.py
# then run the printed Workflow command, then:
python3 skills/imessage-personality-profiles/scripts/render_profiles.py examples/.build
```

This builds a fully invented four-person chat ("The Squad") and runs the exact same pipeline, so you can see the output before pointing it at anything real.

## Evaluations

Every bug that real usage surfaced became an eval, so it can't regress. `evals/scenarios.json` holds six in Anthropic's format; three are graded automatically against the synthetic demo, three describe agent behavior you grade by watching a run. A separate `cross_model_eval.js` runs the pipeline on Sonnet and Haiku (both produce valid profiles).

```bash
python3 evals/run_evals.py
```

See [`evals/README.md`](evals/README.md) for what each one pins down and the model-coverage status.

## License

MIT. See [`LICENSE`](LICENSE).

Built with Claude Code.
