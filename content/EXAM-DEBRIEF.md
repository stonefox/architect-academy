# Professional exam debrief (first attempt, Dec 2026)

Notes taken straight after the exam, while it was fresh. Result: failed. The official section breakdown is still to come.

## Format

- Every question belongs to a **case study**, with about **6-7 questions per case study**.
- The case studies come from **different industries**, and they use a lot of industry-specific language. Time goes on decoding it ("so this is basically a ... doing ...").
- Each question stem has **many constraint statements**, roughly 6-7. Examples:
  - "The finance team would prefer to use Anthropic billing."
  - "Latency must stay below X."
  - Organisational facts: business units, workspaces, billing, keys.
- Most stems add **3-4 confounding variables** on top of the core problem.
- There are **always exactly 4 options**, single answer.
- **No categorise / bucket, ordering or multi-select questions.**
- The options are **very similar**, often combinatorial:
  - A: X and Y
  - B: X, not Y
  - C: not X, Y
  - D: not X, not Y
  You have to know the detail to separate them, because elimination by "that's the lazy option" doesn't work.

## Time

- Time management was the biggest practical failure. I got through far fewer questions than expected and blind-guessed at the end.
- Long stems, jargon to decode and near-identical options make each question much slower than the practice bank.

## Knowledge gaps

- **Organisations vs workspaces, billing, API keys, spend limits.** Example: 3 business units, each with its own cap, and how the caps relate to an overall cap (can a unit exceed its own cap, and must the sum equal the overall cap?).
- **Running Claude Code bare** (`claude --bare`?): what it skips and when to use it.
- **Files API**: not covered in our material at all.
- **Multiple cache breakpoints** and specific caching mechanics.
- **Specific tool-use mechanics.**
- **Hosting surface minutiae**: detailed differences between the Claude API, Bedrock, Vertex AI, Foundry and Claude Platform on AWS.

## Implications for the bank

- Rewrite Pro questions around **case studies**: a shared scenario plus 6-7 questions, across varied industries and in their language.
- **5-8 constraint statements per stem**, including distractor constraints.
- **4 options, single answer**, near-identical or combinatorial.
- Drop bucket, order and multi items from the Pro exam practice.
- A **timed mock** that matches the real exam's pacing.
