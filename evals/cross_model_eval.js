// Cross-model eval (Claude Code Workflow). Runs the demo sweep + synthesis on Sonnet
// and Haiku to confirm the agent behavior holds beyond Opus.
//
// To run: first `python3 examples/build_demo_inputs.py` to create examples/.build/,
// then replace __REPO__ below with your absolute path to this repo, and launch with the
// Workflow tool:  Workflow({ scriptPath: "<abs path>/evals/cross_model_eval.js" })
//
// Last result (2026-06): both models produced 4/4 valid profiles with valid structured
// output. Opus and Sonnet give the sharpest writing; Haiku works, a little less polished.
export const meta = {
  name: 'cross-model-eval',
  description: 'Run the synthetic-demo sweep+synthesis on Sonnet and Haiku to validate cross-model agent behavior',
  phases: [{ title: 'CrossModel', detail: 'Sonnet and Haiku run the same prompts as Opus' }],
}

const PEOPLE = ['Theo', 'Marcus', 'Priya', 'Hank']
const chunk = '__REPO__/examples/.build/chunks/chunk_00.txt'
const statsPath = '__REPO__/examples/.build/stats.txt'

const EVIDENCE_SCHEMA = {
  type: 'object', additionalProperties: false,
  properties: { people: { type: 'array', items: {
    type: 'object', additionalProperties: false,
    properties: {
      name: { type: 'string', enum: PEOPLE },
      openness: { type: 'string' }, conscientiousness: { type: 'string' },
      extraversion: { type: 'string' }, agreeableness: { type: 'string' },
      neuroticism: { type: 'string' }, quotes: { type: 'array', items: { type: 'string' } },
    },
    required: ['name', 'openness', 'conscientiousness', 'extraversion', 'agreeableness', 'neuroticism', 'quotes'],
  } } },
  required: ['people'],
}
const PROFILE_SCHEMA = {
  type: 'object', additionalProperties: false,
  properties: {
    name: { type: 'string' }, tagline: { type: 'string' },
    scores: { type: 'object', additionalProperties: false, properties: {
      openness: { type: 'integer' }, conscientiousness: { type: 'integer' }, extraversion: { type: 'integer' },
      agreeableness: { type: 'integer' }, neuroticism: { type: 'integer' } },
      required: ['openness', 'conscientiousness', 'extraversion', 'agreeableness', 'neuroticism'] },
    read: { type: 'string' }, receipts: { type: 'array', items: { type: 'string' } },
  },
  required: ['name', 'tagline', 'scores', 'read', 'receipts'],
}

phase('CrossModel')
async function runModel(model) {
  const ev = await agent(
    `Read the group-chat transcript at ${chunk}. For each of ${PEOPLE.join(', ')}, give brief OCEAN evidence and up to 3 verbatim quotes. Return structured data.`,
    { label: `sweep-${model}`, phase: 'CrossModel', model, schema: EVIDENCE_SCHEMA }
  )
  const sweepOk = !!(ev && ev.people && ev.people.length)
  const byPerson = Object.fromEntries(PEOPLE.map(p => [p, []]))
  if (sweepOk) for (const pe of ev.people) if (byPerson[pe.name]) byPerson[pe.name].push(pe)
  const profs = await parallel(PEOPLE.map(name => () =>
    agent(
      `Read ${statsPath}. Write a Big Five profile for "${name}" from this evidence: ${JSON.stringify(byPerson[name])}. Honest and funny, no em-dashes. Return scores (0-100 each trait), a tagline, a 150-word read, and 3-5 receipts.`,
      { label: `profile-${model}-${name}`, phase: 'CrossModel', model, schema: PROFILE_SCHEMA }
    )
  ))
  const good = profs.filter(Boolean)
  return { model, sweepOk, profilesOk: good.length, profilesTotal: PEOPLE.length }
}

const results = []
for (const m of ['sonnet', 'haiku']) {
  results.push(await runModel(m))
  log(`${m}: ` + JSON.stringify(results[results.length - 1]))
}
return { results }
