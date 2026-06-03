# Evaluations

Per [Anthropic's skill-authoring best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices), evaluations are the source of truth for whether a skill actually works. These scenarios were written the way the docs recommend: by identifying the gaps that real usage surfaced, then pinning each one down so a regression can't slip back in.

Most of these gaps are real. Earlier versions of this skill silently dropped data passed through the workflow's `args`, lost a third of a chat when some agents skipped structured output, and printed a Chrome error page instead of a deck when handed a relative path. Each of those is now an eval.

## The scenarios

`scenarios.json` holds six evals in Anthropic's format (`skills`, `query`, `files`, `expected_behavior`), plus a `grading` field:

| id | grades | what it pins down |
|----|--------|-------------------|
| `extract-synthetic` | auto | extraction, stats, chunking, and workflow generation are correct and bake data as literals |
| `render-one-page-per-person` | auto | the renderer produces a real PDF, exactly one page per person plus a cover, no overflow or error page |
| `humanize-prose-gate` | auto | the profile prose is cleaned by the humanize skill: no em/en dashes, emoji-as-content kept, receipts and numbers untouched |
| `recency-split` | observed | scores use the full history; the writeup and quotes favor recent messages ~80/20 |
| `confirm-roster-before-spend` | observed | the skill confirms the roster before the token-heavy run and keeps everything local |
| `resilient-sweep` | observed | failed chunks retry, runs resume from cache, and coverage reaches 100% |

## Running them

```bash
python3 evals/run_evals.py
```

The three `auto` scenarios run end to end against the committed synthetic demo and pass or fail deterministically (the render eval prints a PDF to `~/Downloads`, since that is how the tool ships output). The three `observed` scenarios describe agent behavior that can't be graded by a script; the runner prints them with their expected behaviors so you can grade them by watching a real run or with an LLM judge.

## Model coverage

The Python tooling (extract, render) is model-independent and fully covered by the `auto` evals. The agent behavior depends on the session model, and `cross_model_eval.js` runs the demo sweep and synthesis on Sonnet and Haiku to confirm it holds beyond Opus.

Last run (June 2026): Opus, Sonnet, and Haiku all produced 4 of 4 valid profiles with valid structured output. Opus and Sonnet give the sharpest writing; Haiku works but is a little less polished. To reproduce, run `python3 examples/build_demo_inputs.py`, replace the `__REPO__` paths in `cross_model_eval.js` with your absolute repo path, then launch it with the Workflow tool in Claude Code.
