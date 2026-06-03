---
name: humanize
description: Clean up written text so it reads as natural, human-written prose - natural contractions, flowing connective words, active voice, standard American English, zero AI fingerprints (no em/en dashes, no flowery or hype filler, no formulaic transitions), and genuine coherence and flow (every reference resolves, no garden-path or list-crammed sentences, reads as connected prose). Use when the user asks to humanize, de-slop, de-AI, tighten, or clean up prose (resumes, articles, cover letters, emails, docs). Not for code.
---

# Humanize

Rewrite the target text so a careful human reader would not flag it as AI-generated AND would read it as clear, coherent, naturally flowing prose, while preserving meaning, facts, names, numbers, technical terms, and markdown structure exactly. Absence of AI fingerprints is necessary but not sufficient: a passage can be free of every tell and still be incoherent (a pronoun or "this/that/both" that points to nothing) or stilted (lists and appositives crammed into sentences, a fragment standing in for a sentence). The output must clear both bars.

## Step 1: Get the target text

Resolve what to clean, in this order:
- An explicit quoted block in the request -> clean that.
- A file path or "this file" / "the resume" / "that section" -> Read it, clean the relevant prose (skip code blocks, tables, link URLs, frontmatter, and bare list-fragment bullets unless asked).
- The user's current selection / open file if referenced.
If ambiguous, ask one short question naming the candidates. Do not guess across multiple files.

## Step 2: Apply the rules

**Contractions (natural, not forced).** Use the contractions a confident professional naturally speaks: I'm, I've, that's, it's, they'll, don't, can't, you're, we're, here's, what's, doesn't, isn't. Do NOT contract for emphasis verbs or where it sounds casual-sloppy. Do not over-contract every clause; selective is human, blanket is its own tell. No nonstandard forms (ain't, would've in formal prose).

**Flowing connective / particle words.** Use plain human connectives for rhythm: so, but, still, though, yet, and, because, that. Vary sentence openings; never run "I ... I ... I ..." anaphora. BAN formulaic AI transitions used as connective glue: Moreover, Furthermore, Additionally, In addition, Notably, Importantly, Crucially, Indeed, Ultimately, Overall, In conclusion, That said, It is worth noting, It's important to note, When it comes to, In today's world, At the end of the day.

**Active voice.** Convert passive to active; name the actor; use strong finite verbs. "The system was designed to X" -> "X drives the system" or "I designed it to X" (only if the actor is true). Never invent an actor to force active voice; if the true subject is unknown, rephrase rather than fabricate.

**No AI fingerprints / AI-tics.**
- No em-dashes or en-dashes. Use commas, periods, parentheses, or recast the sentence.
- Kill flowery / hype / filler vocabulary: delve, leverage, robust, seamless, cutting-edge, game-changing, unlock, elevate, tapestry, testament, realm, landscape, navigate (figurative), foster, holistic, synergy, pivotal, multifaceted, intricate, vibrant, bustling, treasure trove, dive in, embark, journey (figurative), boasts, showcase, "a wide range of", "plays a crucial role".
- No empty intensifiers/hedges as filler: very, really, quite, arguably, fundamentally, significantly (when not quantified).
- No rule-of-three padding or stacked tricolons as a stylistic tic.
- No "not only X but also Y" and no "It's not just X, it's Y" formulas.
- No restating/summary flourish sentences that add no information.
- Emoji are content, not automatically an AI tell. Preserve emoji that are present in the source, that sit inside quoted material, or that fit the text's register (casual, personal, chat-derived, social copy). Only flag emoji as a tell when they are decorative sprinkle added into prose whose register rejects them (resumes, formal/professional, corporate docs), or when the user asked for none. Never strip an emoji that carries real content or matches the voice.

**Coherence and natural flow.** The rewrite must parse cleanly on first read and read as connected prose, not as a list crammed into sentences.
- Referential integrity: every pronoun and demonstrative (it, this, that, those, both, the former) must have one clear, correct antecedent present in the text. When you cut words, re-check that no reference was orphaned (e.g., deleting "product judgment" leaves "that judgment" pointing at nothing).
- No garden-path sentences: do not stack a heavy modifying clause between a noun and the payload it sets up. The reader should not have to re-parse.
- No list-cram or appositive-dump: do not jam two or more colon-lists into one short passage, or pack a string of credentials/items into one sentence so it scans like a bullet list in disguise. Distribute into flowing clauses; prefer "from X to Y" or parallel narrative ("At A I did P; at B I did Q") over a bare comma string.
- No fragment standing in for a sentence (unless the source register is deliberately telegraphic, e.g., resume bullets).
- Vary sentence length and rhythm so the passage reads aloud without stumbling.
- Clarity outranks any length target: if the user set a word limit, get as close as possible WITHOUT breaking referential integrity or readability. A coherent passage slightly over the target beats an on-count passage that no longer parses. If the two genuinely conflict, deliver the coherent version and say so.

**Standard American English.** American spelling (organize, color, optimize, behavior), American punctuation (commas and periods inside quotation marks), Oxford comma used consistently, standard American number/date conventions. Keep domain/technical terms and proper nouns exactly as given.

**Preserve, do not rewrite the substance.** Same claims, numbers, names, scope, and length (+/- ~10% unless the user set a word limit; a word limit is a target, not a license to break coherence per the rule above). Do not add ideas, soften or inflate claims, or change technical meaning. Keep markdown headers, lists, and emphasis intact.

## Step 3: Evaluate with a subagent (required)

After producing the rewrite, dispatch an independent evaluator via the Agent tool (subagent_type: general-purpose). Give it a fully self-contained prompt containing BOTH the original and the rewrite, and this rubric. Do not skip this step; do not self-grade.

Evaluator prompt template:

> You are a strict copy editor checking whether a rewrite meets a human-prose standard. You will receive ORIGINAL and REWRITE. Judge ONLY the REWRITE against each criterion. For each, return PASS or FAIL with the exact offending substring(s) quoted.
> 1. Contractions: natural and present where a confident professional would contract; not forced or blanket.
> 2. Connectives: flowing, varied sentence openings; NO formulaic AI transitions (Moreover, Furthermore, Additionally, Notably, Ultimately, That said, It's worth noting, etc.); no "I... I... I..." anaphora.
> 3. Active voice: passive constructions converted unless passive is genuinely correct; no fabricated actor.
> 4. No AI-tics: zero em/en dashes; zero flowery/hype/filler words (delve, leverage, robust, seamless, tapestry, testament, realm, foster, etc.); no rule-of-three padding; no "not only/but also" or "not just X, it's Y"; no empty restatement.
> 5. Standard American English: spelling, punctuation inside quotes, Oxford comma consistency.
> 6. Fidelity: meaning, facts, numbers, names, scope, and length preserved; nothing added, softened, or inflated; markdown structure intact.
> 7. Coherence: every sentence parses on first read; every pronoun and demonstrative (it, this, that, those, both, the former) has one clear, correct antecedent present in the text; no orphaned reference; no garden-path sentence. Quote any reference whose antecedent is missing or ambiguous.
> 8. Natural flow: reads as connected prose, not a list crammed into sentences; no stacked colon-lists; no string of credentials/items packed into one sentence so it scans like a disguised bullet list; no sentence fragment substituting for a sentence (unless the source register is deliberately telegraphic); varied sentence rhythm.
> Treat criteria 7 and 8 as PRIMARY: a rewrite that passes 1-6 but fails 7 or 8 is still a FAIL. If the user set a word limit, do NOT fail the rewrite for being modestly over it when the alternative would break coherence; note the tradeoff instead.
> Return a per-criterion PASS/FAIL table, every violation quoted, the rewrite word count, and an overall PASS only if all eight pass.

## Step 4: Iterate

If any criterion FAILs, revise addressing every quoted violation, then re-run the evaluator. Maximum 3 cycles. If it still fails after 3, present the best version and list the residual issues honestly rather than looping silently.

## Step 5: Deliver

- If the user asked to edit a file: apply the final text with Edit, preserving everything outside the cleaned prose.
- Otherwise: present the final text only. Add a 1-2 line note of what changed (e.g., "removed 2 em-dashes, 3 passive constructions, de-formularized 1 transition") so the change is reviewable.
- Never claim the evaluator passed if it did not.
