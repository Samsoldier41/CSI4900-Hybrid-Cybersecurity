# Presentation – Ada/SPARK part (Ibrahim)

Five slides, about 5 minutes, plus a 2-minute live demo. Copy them into
the team deck. Speaker notes are under each slide.

---

## Slide 1 – Why a formally verified layer?

- The ML is probabilistic: it can miss attacks, fail, or be manipulated
- The final decision needs guarantees, not probabilities
- Ada/SPARK: rules written as contracts, proved for **every** input by
  GNATprove

> **Notes.** The plan says the ML is advisory. To make that true, the layer
> that decides must be one we can trust completely. Testing shows that some
> inputs behave correctly; proof shows that all of them do.

---

## Slide 2 – How SPARK decides

Diagram: `Command + ML assessment → rules 1–5 → ML check → ALLOW / REJECT`

1. Well-formed message
2. Authorized source
3. Fresh sequence number (no replay)
4. Temperature 16–30 °C
5. Legal transition (START only when stopped, STOP only when running)
6. ML assessment valid and not suspicious

- ML absent → rules alone decide (SPARK-only mode)
- ML malformed → reject (possible manipulation)

> **Notes.** The order matters: the ML is only looked at after the
> deterministic rules pass, so it can add a rejection but never remove one.

---

## Slide 3 – What is proved

| Property | Proved |
|----------|--------|
| ML can never override a rule | ✅ |
| Out-of-range temperature never accepted | ✅ |
| Replayed sequence never accepted | ✅ |
| Only legal state transitions | ✅ |
| Safe state ⇒ system stopped | ✅ |
| No run-time errors, always terminates | ✅ |

**GNATprove: 16/16 checks proved, 0 assumptions**

> **Notes.** Each line is a postcondition or an invariant in the code. Show
> the `Validate_Command` postcondition if there is time: "if the rules fail,
> the decision is REJECT, whatever the ML says".

---

## Slide 4 – Are the proofs meaningful?

- Injected 5 security bugs into the code → GNATprove caught **5/5**
- First attempt caught only 4: changing the temperature limit also changed
  the specification
- Lesson: a proof checks code against the spec, not the spec against the
  requirements → requirement restated independently

> **Notes.** This is the honest part of formal verification: the proof is
> only as good as the specification. The mutation check is how we tested the
> specification itself.

---

## Slide 5 – Results: SPARK in the hybrid system

- **69 of 234 attacks** missed by the ML were blocked by SPARK
  (transitions, malformed, replay, temperature)
- SPARK alone misses flooding (no clock) → the ML covers it
- After repeated attacks: **safe state**, system stopped, only STATUS allowed
- SPARK decision time: **0.03 ms** (ML: 10.6 ms)

> **Notes.** Figures are provisional; take them from the final run of
> `evaluate_configs.py`. Conclusion: the ML sees behaviour, SPARK guarantees
> rules; together they cover what each misses.

---

## Live demo (2 min)

1. `alr exec -- gnatprove -P spark_security.gpr --level=2` → 16/16 proved
2. `python spark/demo/mutation_check.py` → 5/5 bugs detected
   (takes about 2 min: start it at the beginning of the talk, or show the
   saved output in `spark/proof/mutation_check.txt`)
3. `spark/bin/spark_security_main --stateful < spark/demo/requests.jsonl`
   → each attack rejected with its reason, then the safe state

See `spark/demo/README.md` for the expected output of each step.
