"""Lab 08 - Production Hardening (retries, caching, evaluation).

Three parts. Fill in each function marked TODO. Run the tests from this folder:
    python3 -m unittest -v test_lab
"""
import math
import random
import statistics
import time
import uuid

from fakes import RateLimitError  # noqa: F401  (provided)

MODEL = "claude-sonnet-4-5"


# ===========================================================================
# PART A - Retrying a payment safely
# ===========================================================================
def call_with_retries(tool_fn, payload, max_attempts=5, base_delay=1.0, max_delay=30.0,
                      sleep=time.sleep, rand=random.random, key_factory=lambda: uuid.uuid4().hex):
    """Call a side-effecting tool, retrying safely.

    tool_fn(payload, idempotency_key) either returns a result or raises
      * RateLimitError (a 429). It may carry .retry_after (seconds) or None.
      * TimeoutError. DANGER: the server may have already done the work.
    Any other exception is a real bug: let it propagate immediately.

    Rules:
      1. Create ONE idempotency key with key_factory() BEFORE the first attempt
         and send the SAME key on every retry. If a timeout hides a charge that
         already happened, the server sees the same key and replays the old
         result instead of charging again. A new key per retry = double charge.
      2. On RateLimitError with retry_after set: sleep(retry_after) exactly.
         The server told you how long; do not guess.
      3. Otherwise (429 without retry_after, or TimeoutError): exponential
         backoff with full jitter. attempt numbers start at 0:
             delay = rand() * min(max_delay, base_delay * 2 ** attempt)
         Jitter spreads clients out so they do not all retry at the same instant.
      4. After max_attempts failed attempts, raise the last error. Do not sleep
         after the final failed attempt.
      5. Return the tool's result on success.
    """
    key = key_factory()
    last = None
    for attempt in range(max_attempts):
        try:
            return tool_fn(payload, key)
        except (RateLimitError, TimeoutError) as exc:
            last = exc
            if attempt == max_attempts - 1:
                break
            retry_after = getattr(exc, "retry_after", None)
            if retry_after is not None:
                sleep(retry_after)
            else:
                sleep(rand() * min(max_delay, base_delay * (2 ** attempt)))
    raise last


# ===========================================================================
# PART B - Ordering a prompt so the cache works
# ===========================================================================
def build_cached_request(tool_defs, system_prompt, reference_doc, timestamp, user_question):
    """Build a Messages API request that caches well.

    A prompt is cached as a PREFIX: tools, then system, then messages. Only an
    identical prefix gets a cache hit, so anything that changes call to call
    (timestamp, the user's question) must come AFTER the stable parts.

    Return:
        {"model": MODEL, "max_tokens": 512,
         "tools": tool_defs,
         "system": [ {"type": "text", "text": system_prompt},
                     {"type": "text", "text": reference_doc,
                      "cache_control": {"type": "ephemeral"}} ],
         "messages": [{"role": "user", "content": <timestamp and question>}]}

    * The cache breakpoint ({"cache_control": {"type": "ephemeral"}}) goes on
      the LAST stable block (the reference doc) and nowhere else.
    * The timestamp and the question go in the user message, never in
      system or tools.
    """
    return {
        "model": MODEL,
        "max_tokens": 512,
        "tools": tool_defs,
        "system": [
            {"type": "text", "text": system_prompt},
            {"type": "text", "text": reference_doc, "cache_control": {"type": "ephemeral"}},
        ],
        "messages": [{"role": "user", "content": "Current time: %s\n\n%s" % (timestamp, user_question)}],
    }


# ===========================================================================
# PART C - Judging and comparing fairly
# ===========================================================================
def judge_pairwise(judge, question, answer_a, answer_b):
    """Decide which answer is better, correcting for position bias.

    judge(question, first, second) returns "first" or "second".
    LLM judges often favour whichever answer they see first. So:
      1. Ask with (answer_a, answer_b). Translate to "A" or "B".
      2. Ask again swapped: judge(question, answer_b, answer_a). Translate back
         (careful: now "first" means B!).
      3. If both runs name the same winner, return "A" or "B".
         If they disagree, the preference was just position: return "tie".
    """
    forward = "A" if judge(question, answer_a, answer_b) == "first" else "B"
    swapped = "B" if judge(question, answer_b, answer_a) == "first" else "A"
    return forward if forward == swapped else "tie"


def run_trials(score_fn, cases, n_trials):
    """PROVIDED. Run every case n_trials times. Return one mean score per trial.

    score_fn(case) returns a number (the model is not deterministic, so the
    same case can score differently each run).
    """
    return [statistics.mean(score_fn(c) for c in cases) for _ in range(n_trials)]


def trials_needed(noise_sd, min_effect, z=1.96):
    """How many trials per configuration to see a difference of `min_effect`?

    The average of n trials has an uncertainty of about noise_sd / sqrt(n).
    We want z * that uncertainty to be at most half of the difference we care
    about, so the two configs' error bars do not overlap:

        z * noise_sd / sqrt(n)  <=  min_effect / 2
        n  >=  (2 * z * noise_sd / min_effect) ** 2

    Return the smallest whole n that satisfies it (at least 2, because you need
    two trials to measure spread at all). Example: sd 0.1, effect 0.1 -> 16.
    """
    n = (2 * z * noise_sd / min_effect) ** 2
    return max(2, int(math.ceil(n - 1e-9)))


def compare_configs(trials_a, trials_b):
    """Compare two configurations from their per-trial scores.

    trials_a and trials_b are lists of numbers (one per trial). Need at least
    2 trials each, else raise ValueError.

    Return a dict:
        {"mean_a", "mean_b", "sd_a", "sd_b",     # statistics.mean / statistics.stdev
         "diff": mean_b - mean_a,
         "verdict": "a_better" | "b_better" | "inconclusive"}

    Verdict rule: the standard error of the difference is
        se = sqrt(sd_a**2 / n_a + sd_b**2 / n_b)
    If abs(diff) <= 2 * se the difference is within run-to-run noise:
    "inconclusive". Otherwise the config with the higher mean wins.
    A tiny gain that noise could explain is not evidence.
    """
    if len(trials_a) < 2 or len(trials_b) < 2:
        raise ValueError("need at least 2 trials per config to measure noise")
    mean_a, mean_b = statistics.mean(trials_a), statistics.mean(trials_b)
    sd_a, sd_b = statistics.stdev(trials_a), statistics.stdev(trials_b)
    diff = mean_b - mean_a
    se = math.sqrt(sd_a ** 2 / len(trials_a) + sd_b ** 2 / len(trials_b))
    if abs(diff) <= 2 * se:
        verdict = "inconclusive"
    else:
        verdict = "b_better" if diff > 0 else "a_better"
    return {"mean_a": mean_a, "mean_b": mean_b, "sd_a": sd_a, "sd_b": sd_b,
            "diff": diff, "verdict": verdict}
