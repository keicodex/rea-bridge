# Captcha Economics — Behavior Scoring, Measurement, and Walk-Away Rules

Load this reference during workflow step 5 of the parent skill. Its purpose is to make "walk away" a measured decision, not a feeling.

## Two different gates wearing one name

| Gate type | What is checked | Solver token outcome | Diagnostic |
|---|---|---|---|
| Answer-checked | The challenge answer itself (image selection, text, token validity) | Accepted if correct and fresh | Rejections come with explicit errors; retries with a fresh token succeed |
| Behavior-scored | The whole interaction: egress reputation, browser fingerprint, timing, mouse/telemetry, session history | Can be rejected even when the answer is correct; rejection is often silent or generic | Solver tokens rejected repeatedly (e.g. 7/7) despite correct answers |

Invisible captcha variants are almost always behavior-scored: there is no answer to get right, only a risk score to pass. A solver service sells you a token; it cannot sell you a trustworthy browsing history or a residential egress reputation.

## Why datacenter egress and automation fingerprints fail

- **Egress class.** Datacenter IP ranges are scored as high-risk by default. The same challenge that passes silently from a residential connection can hard-fail from a datacenter — with no change in answers.
- **Automation fingerprints.** Headless/automated Chromium exposes signals (driver flags, missing plugins, synthetic timing, uniform fingerprints across sessions) that behavior scoring weighs heavily.
- **Session history.** A fresh guest session with no history scores worse than an aged, logged-in session with normal usage. Behavior systems reward continuity you cannot fabricate cheaply.
- **Velocity.** Repeated challenges in a short window raise the score requirement; brute-retrying makes passing less likely, not more.

None of these are fixed by a better answer. That is the economic point: spend goes up, acceptance does not.

## Measurement protocol (20-trial pass-rate test)

Run this before any build commitment or solver spend beyond the trial cap.

1. Fix the operating environment: the actual host/egress class and browser setup the bridge would use. Trials from a different environment measure that environment, not yours.
2. Define `pass` precisely: the captcha-gated request is **accepted by the upstream** and the chat response succeeds. A solver returning a token is not a pass.
3. Run 20 trials, spaced to respect observed cooldowns (no burst retries).
4. Record per trial: timestamp, egress class (`datacenter` / `residential` / `other`), browser mode, solver used (if any), token issued yes/no, upstream accepted yes/no, cost.
5. Compute pass rate = accepted / 20. Record the table; it is the evidence behind the verdict.

Rules:

- IF pass rate is < 20% (fewer than 4/20 accepted) THEN walk away.
- IF tokens are issued but acceptance is 0/20 THEN the gate is behavior-scored for your environment; more solver spend will not fix it. Walk away.
- Do not pool trials across egress classes or browser modes to reach 20 — a pooled rate describes no real configuration.
- One protocol run per configuration. Re-running until a lucky run crosses 20% is self-deception, not measurement.

## Cost model

Cost per **accepted** request is the only unit price that matters:

```
cost_per_accepted = total_spend / accepted_requests
total_spend       = solver fees + egress costs + host time for the browser lane
```

| Scenario (illustrative) | Spend per 20 trials | Accepted | Cost per accepted | Verdict shape |
|---|---|---|---|---|
| Answer-checked, solver works | 20 × solver fee | 16/20 | ~1.25 × fee | Viable if fee is small vs lane value |
| Behavior-scored, datacenter egress | 20 × solver fee | 0/20 | Infinite | Walk away |
| Behavior-scored, silent passes sometimes | 20 × solver fee | 3/20 | ~6.7 × fee, plus cooldown delays | Below 20% → walk away |
| No solver, page solves silently in browser lane | Host cost only | 14/20 | Host cost / accepted | Browser-driven workaround candidate |

Compare `cost_per_accepted` against: the lane's quota (a lane capped below 50 msgs/day rarely justifies any per-request cost), and the price of a legitimate API alternative if one exists.

## Cooldown and retry design

- A failed solve commonly arms a cooldown (observed values are often >= 180 s) during which further attempts auto-fail or raise the risk score.
- Design rules:
  1. Never retry a failed solve immediately. Wait out the full observed cooldown.
  2. In a multi-roll strategy (e.g. up to 3 fresh-session rolls per request), let early rolls rely on silent passes; attempt an explicit solve only on the final roll.
  3. After a failed final-roll solve, back off the whole lane for the cooldown period; queue or fail requests rather than hammering the gate.
  4. Log every solve attempt and its cooldown; the log is how the cooldown value gets measured instead of guessed.

## Walk-away criteria (rules, not vibes)

Walk away when ANY of these hold:

1. Pass rate < 20% over a completed 20-trial protocol run in the real operating environment.
2. Acceptance is 0 across >= 7 solver tokens with correct answers — behavior scoring has decided; further spend is waste.
3. The only configurations that pass require egress or identity rotation at scale — that is farming/evasion, outside the guardrails.
4. Cost per accepted request exceeds the value of the lane at its actual quota.
5. Passing depends on an aged account history you do not have and cannot legitimately acquire.

Record the walk-away in the dead-ends dataset with: gate type classification, trial counts, egress class, costs, and an `observed 2026-12` style date. A recorded dead end saves the next operator the entire trial budget.
