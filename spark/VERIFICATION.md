# Ada/SPARK Security Component – Verification Report

Deliverable 10.5 – CSI 4900, Fall 2026. Author: Ibrahim Badiane.

## 1. Scope

The Ada/SPARK component is the trusted decision layer of the hybrid
architecture. It receives a command together with the advisory ML
assessment and returns the final `ALLOW` or `REJECT` decision with a reason.

| Unit | Role | SPARK |
|------|------|-------|
| `src/security.ads/.adb` | Types and deterministic rules, `Validate_Command` | Proved |
| `src/security-controller.ads/.adb` | Stateful controller: sequence numbers, system state, safe state | Proved |
| `src/command_codec.ads/.adb` | JSON request decoding and response encoding | Not in SPARK (trusted boundary) |
| `src/json_lite.ads/.adb` | Strict flat-JSON parser | Not in SPARK (trusted boundary) |
| `src/spark_security_main.adb` | stdin/stdout loop | Not in SPARK (trusted boundary) |

## 2. Security rules

Rules are checked in this order; the first failing rule gives the reason.

| # | Rule | Reason |
|---|------|--------|
| 1 | The message is well formed (`Message_Valid`, and decodable) | `INVALID_MESSAGE` |
| 2 | The caller authorized the source, and a named source is on the allowlist (`authorized_user`) | `UNAUTHORIZED_SOURCE` |
| 3 | The sequence number is strictly greater than the previous one | `REPLAYED_COMMAND` |
| 4 | `SET_TEMPERATURE` carries a value in 16.0 .. 30.0 °C | `INVALID_TEMPERATURE` |
| 5 | `START` only when `STOPPED`, `STOP` only when `RUNNING` | `INVALID_TRANSITION` |
| 6 | A present ML assessment is consistent: confidence ≥ 0.5, `SUSPICIOUS` ⇒ score ≥ 0.5, `NORMAL` ⇒ score ≤ 0.5, scores in [0, 1] | `INVALID_ML_ASSESSMENT` |
| 7 | A valid ML assessment is not `SUSPICIOUS` | `ML_THREAT_DETECTED` |
| 8 | (Controller) In the safe state only `STATUS` is accepted | `SAFE_MODE_ACTIVE` |

ML handling (rule 6–7) depends on what the ML layer sent:

| ML input | Status | Effect |
|----------|--------|--------|
| No classification, score or confidence | `ML_UNAVAILABLE` | Rules 1–5 alone decide (SPARK-only configuration, or ML failure) |
| Present but undecodable or out of range | `ML_MALFORMED` | Rejected: treated as a manipulated output |
| Present and decodable | `ML_AVAILABLE` | Must be consistent and `NORMAL` to allow |

## 3. Safe state

The controller counts recent rejections. Each rejection adds one (up to
`Safe_Mode_Threshold = 5`), each accepted command removes one. When the
count reaches the threshold the controller enters the safe state: the
process is stopped and only `STATUS` is accepted. It leaves the safe state
once enough valid `STATUS` commands have brought the count back to zero.

This turns an attack that produces many rejections (replay, unauthorized
commands, or flooding flagged by the ML) into a stopped, predictable system
rather than a running one.

## 4. Proved properties

All properties below are stated as postconditions and proved by GNATprove
for every possible input. Mapping to section 6 of the session plan:

| Plan property | Where it is proved |
|---------------|--------------------|
| 1. Out-of-range temperatures are never accepted | `Validate_Command` Post: `ALLOW` ⇔ `Deterministic_Rules_Pass` ∧ `ML_Allows`; `Valid_Temperature` is part of the rules. Also restated with literal bounds (160 .. 300 tenths) so that a wrong `Min/Max_Temperature` constant is caught (section 9) |
| 2. Invalid or malformed commands are rejected | Same Post (`Message_Valid`); the codec maps every decoding failure to `Message_Valid = False` |
| 3. Replayed sequence numbers are rejected | `Validate_Command` Post (`Is_Fresh`); `Process` Post: an accepted number is strictly greater than `Last_Sequence`, becomes the new `Last_Sequence`, and `Last_Sequence` never decreases |
| 4. Unauthorized sources are rejected | `Validate_Command` Post (`Is_Authorized`) |
| 5. Only permitted state transitions occur | `Process` Post: an accepted command moves to `Next_State`, a rejected one leaves the state unchanged except entering the safe (stopped) state; `Consistent` (safe state ⇒ stopped) is preserved |
| 6. ML output cannot override deterministic rules | `Validate_Command` Post: if `Deterministic_Rules_Pass` is false the decision is `REJECT` with a deterministic reason |
| 7. Invalid, unavailable or out-of-range ML cannot cause an unsafe accept | `ML_Allows`: unavailable ⇒ rules 1–5 still apply; malformed or inconsistent ⇒ `REJECT` |
| 8. The final decision is always made by SPARK | Architectural: every request line, including undecodable ones, goes through `Validate_Command` or `Process` (`spark_security_main.adb`) |

Further proved facts: the reason is `VALID_COMMAND` exactly when the
decision is `ALLOW`; in the safe state only `STATUS` can be allowed; absence
of run-time errors (range checks on the rejection counter) and termination
of every subprogram.

## 5. GNATprove results

Command (from `spark/`):

```bash
alr exec -- gnatprove -P spark_security.gpr --level=2 --report=all
```

Toolchain: GNAT FSF 16.1.0, gnatprove 16.1.0 (Why3 1.8.2, CVC5).

| Category | Checks | Proved by |
|----------|--------|-----------|
| Initialization | 1 | Flow analysis |
| Run-time checks | 2 | CVC5 |
| Functional contracts (postconditions) | 2 | CVC5 |
| Termination | 11 | Flow analysis |
| **Total** | **16** | **16 proved, 0 justified, 0 unproved** |

No `pragma Assume`, no `pragma Annotate` justification. The full output is
kept in [`proof/gnatprove.out`](proof/gnatprove.out).

## 6. Assumptions

1. **The `Authorized` flag and `Message_Valid` come from the caller.** SPARK
   cannot check credentials; it trusts the simulator's authorization result
   and adds its own allowlist check on the `Source` name when one is sent.
2. **The codec decodes faithfully.** `command_codec` and `json_lite` are not
   proved. They were written so that any failure produces
   `Message_Valid = False` (which SPARK always rejects) and are covered by
   the end-to-end tests in `tests/test_spark_process.py`.
3. **Stateless mode trusts `Previous_Sequence` and `Current_State`.** This
   mode exists to evaluate dataset rows independently. Live runs should use
   `--stateful`, where SPARK keeps both values itself and ignores the
   caller's.
4. **One process per system.** The controller state lives in memory and is
   not persisted across restarts; a restart resets the last sequence number.

## 7. Limitations

- The ML model itself is not verified (as stated in the plan); only how its
  output is validated and used.
- Temperatures are handled in tenths of a degree: values with more than
  one decimal are rejected as malformed.
- The safe state can be triggered on purpose by an attacker who sends five
  invalid commands. This is a deliberate fail-safe trade-off (availability
  for safety).
- Rejection counting is not time based: SPARK has no clock. Flooding of
  otherwise valid commands is only stopped when the ML flags it.
- Sequence numbers are limited to `Natural` (2^31 − 1).

## 8. Tests

`tests/test_spark_process.py` runs the compiled binary through
`integration/spark_process.py` (31 cases): each rule, the temperature
bounds, ML unavailable / malformed / suspicious, ML unable to override a
replay, malformed JSON, and the stateful controller including the safe
state.

```bash
python -m pytest tests/test_spark_process.py
```

## 9. Are the proofs meaningful? Mutation check

A proof only shows that the code matches its contracts. To check that the
contracts are strong enough, `demo/mutation_check.py` injects five security
bugs into a copy of the sources and runs GNATprove on each:

| # | Injected bug | Result |
|---|--------------|--------|
| 1 | Replay check removed | Detected (`Validate_Command` Post) |
| 2 | Upper temperature bound moved to 31.0 °C | Detected (literal-bound Post) |
| 3 | A confident "normal" ML result bypasses the rules | Detected (`Validate_Command` Post) |
| 4 | Accepted sequence number not recorded | Detected (`Process` Post) |
| 5 | Safe state does not stop the process | Detected (`Consistent`) |

Result: 5/5 detected ([`proof/mutation_check.txt`](proof/mutation_check.txt)).

Bug 2 was **not** detected by the first version of the contracts: the
`Max_Temperature` constant was used both by the code and by the
specification, so changing it changed both and the proof still held. This is
the main lesson of the verification work: GNATprove proves the code against
the specification, not the specification against the requirements. The
requirement was therefore restated with literal bounds, independent of the
constants used by the code.
