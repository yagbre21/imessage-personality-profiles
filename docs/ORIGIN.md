# How this came about

It started as the most boring request imaginable. I wanted a plain text export of one of my group chats, years of nonsense between me and a few friends, and I figured it was a five minute job.

It wasn't. Modern iMessage hides the actual message text inside an undocumented binary blob, so a clean export meant decoding a serialization format from 2001. I had Claude Code work that out, and once the whole history was finally readable, the real idea showed up: stop reading the chat and let it read us.

From there the work was decisions, not typing. I'd seen the usual "analyze your group chat" gimmicks, and the bar I wanted was higher: a profile a friend would actually feel seen by, laugh at, and forward. A few calls set the shape of it.

I picked the Big Five over MBTI and the rest, because it's the one personality model researchers take seriously, and because five scored sliders plus a short written read is the right shape for something you send to friends. I wanted it to read every message rather than a sample, so it runs as a multi-agent sweep across the full history instead of one overstuffed prompt. And I made it output a PDF, because the result is meant to be shared and screenshotted, not pasted in line by line.

Then the decision I actually care about, the one that makes the whole thing work. Scoring and writing want opposite things from the data. A personality score is a measurement, so it should read the entire history with no recency bias, because traits are stable and a measurement wants the largest sample you can give it. But the writeup and the quotes are what a person reacts to, and there recency is relevance: a line from last month lands, a line from three years ago feels like ancient history. So I split them. Score on everything, quote from now, roughly eighty to twenty. I had it checked with a before and after to be sure, and the quotes jumped years forward while the scores barely moved. Score on all of it, quote from now.

The rest was product judgment of a quieter kind. I turned the one-off into a reusable skill so it runs on any chat by name. The guardrails were mine: the demo is synthetic end to end, a consent line comes before anything else, and the only sample anyone sees is an invented four-person group built for contrast. And I made the prose cleanup a required step, not a nicety, because a profile that reads like a press release isn't funny.

I built all of it with Claude Code. It wrote the decoder, the orchestration, and the renderer. My part was knowing what to build, making the handful of decisions that mattered, and sending back the versions that were subtly wrong, like the deck that tried to pass a real chat off as its demo, or the draft with real names where only synthetic belongs. That division is the actual story. The interesting work in this era isn't the typing. It's the judgment.
