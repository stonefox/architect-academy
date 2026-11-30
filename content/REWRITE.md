# Distractor rewrite brief (v2 bank)

The learner's feedback on v1: wrong options are often too obviously wrong, so she can guess by elimination. The real exam is "best answer" style: wrong options are believable and often partly valid, and they lose on a deciding factor stated in the question (see the official sample rationales in `content/source/foundations-guide.txt` section 9, e.g. Q2 "valid architectural choice but requires more effort than a first step warrants", Q3 "over-engineered ... when prompt optimization hasn't been tried").

## Rewrite rules (single and multi items)

1. **Every stem has a decider.** A phrase or stated fact that makes exactly one option best: "most effective first step", "root cause", "must guarantee", "without increasing latency", "within the current budget", "minimise operational ownership", a number, a log line, a constraint. If the right answer would honestly be "it depends", put what it depends on INTO the scenario.
2. **Don't make the stem leading.** State constraints as plain facts of the situation (numbers, logs, requirements, who owns what), not as hints pointing to the answer. Avoid echoing the correct option's key words in the stem. It is fine, often good, to include one realistic detail that is irrelevant to the decision.
3. **At least two "defensible but loses" distractors per item.** Use these patterns:

| Pattern | What it looks like |
|---|---|
| Right idea, wrong step | Would work, but bigger or costlier than the decider allows (new classifier, routing layer, fine-tune, consolidation, bigger model) |
| Symptom, not cause | Fixes something real that sits downstream of the actual cause |
| Probabilistic where deterministic is required | Prompt instruction, few-shot, self-reported confidence, used where the stem demands a guarantee |
| Breaks a stated constraint | Solves the problem but violates the latency, cost, residency or ownership constraint |
| Real feature, wrong place | A genuine product capability applied where it does not fit (batch for blocking work, ZDR for residency, plan mode for a one-line fix) |
| Partial fix | Addresses one of two stated problems |

4. **Ban giveaways.** No absurd options ("retry forever", "ignore the error", "disable logging"), no options that are obviously reckless, no "always/never" absolutes unless the correct answer also uses one, no options that are plainly unrelated. A competent architect who misses one detail should find each distractor tempting.
5. **Exactly one best answer.** Each distractor must lose for a reason you can name from the stem. If a distractor becomes equally defensible, sharpen the stem's decider or weaken that distractor. For multi items, each correct option must be clearly required and each wrong one clearly loses.
6. **Product-fact items** (`kind: "fact"`): distractors should be plausible-sounding product details (a real flag used wrongly, a near-miss field name, a real feature with the wrong scope), not silly inventions. Keep any invented names believable.
7. **Add `"decider"`**: one short sentence shown after answering, naming the tiebreaker and why the strongest distractor loses. Format: `"<decider in a few words>. <strongest wrong option> would also <work/help>, but <why it loses>."` Example: `"First step, lowest effort. Few-shot examples would also help, but they add tokens without fixing the vague descriptions that cause the misrouting."` Max ~35 words. Do not use option letters (options are shuffled in the app).
8. **Update every `why`** so it names the specific reason that option loses (or wins), consistent with the decider. Update `explain` if the principle sharpened.
9. Keep `id`, `task`, `track`, `scenario`, `type`, `kind`, `verify`, `source`, `artifact` (you may adjust an artifact if it makes the decider visible), and keep the SAME correct option meaning (you may reword it). Keep `answer` indices pointing at the correct option(s).
10. **Length balance**: correct option must not usually be the longest (`python3 tools/lengthcheck.py <file>` must say OK).
11. Style: no em-dashes (use " - "), avoid "it's not X, it's Y", NZ/UK spelling fine.

## Order and bucket items

Leave content as is, but add a `decider` only if natural (e.g. the key rule for sorting). Optional.

## Process

1. Rewrite the file in place (JSON array, `indent=1`, `ensure_ascii=False`). Work in chunks with a Python script if easier.
2. Run `python3 tools/validate.py <file>` (0 errors) and `python3 tools/lengthcheck.py <file>` (OK).
3. Blind self-check is done separately by an independent reviewer; you do not need to do it.
