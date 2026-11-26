# 9. Ada/SPARK Security-Enforcement Component

*Author: Ibrahim Badiane*

## 9.1 Role in the architecture

The Ada/SPARK component is the trusted boundary of the system. Every
command, together with the advisory assessment of the ML detector, is
submitted to it, and the simulator executes a command only when this
component returns `ALLOW`. The ML detector never controls the simulator
directly: its output is one more input that the SPARK layer validates and
may use to add a rejection, but never to remove one.

The component is written in Ada 2022 with SPARK annotations, built with
Alire and GNAT 16.1, and verified with GNATprove 16.1.

## 9.2 Structure

The component is split into a proved core and a thin unproved boundary.

| Unit | Responsibility | Verified |
|------|----------------|----------|
| `Security` | Types, the deterministic rules, ML validation, `Validate_Command` | Yes (GNATprove) |
| `Security.Controller` | Persistent state: last sequence number, system state, safe state | Yes (GNATprove) |
| `Command_Codec`, `Json_Lite` | Decode JSON requests into SPARK types, encode responses | No (tested) |
| `Spark_Security_Main` | Read one request per line, write one decision per line | No (tested) |

This split keeps all security logic inside the proved units. The boundary
units only translate data; any input they cannot translate becomes a
message with `Message_Valid = False`, which the proved rules always reject.

## 9.3 Data model

All inputs are converted into closed Ada types before any decision is
taken, so an unknown command or state cannot reach the rules:

- `Command_Type`: `STATUS`, `SET_TEMPERATURE`, `START`, `STOP`
- `System_State`: `STOPPED`, `RUNNING`
- `Source_Type`: `AUTHORIZED_USER`, `UNSPECIFIED`, `UNKNOWN`
- `Probability`: fixed-point type with range 0.0 .. 1.0
- `ML_Status`: `ML_AVAILABLE`, `ML_UNAVAILABLE`, `ML_MALFORMED`

Temperatures are handled as integers in tenths of a degree (22.5 °C is
225). This avoids floating-point reasoning in the proofs while supporting
the one-decimal values produced by the simulator.

The decision is `ALLOW` or `REJECT` rather than `ACCEPT`, because `accept`
is a reserved word in Ada. The Python adapter maps `ALLOW` to `ACCEPT`.

## 9.4 Security rules

`Validate_Command` applies the rules in a fixed order and returns the first
failing rule as the reason:

| # | Rule | Reason |
|---|------|--------|
| 1 | The message is well formed | `INVALID_MESSAGE` |
| 2 | The source is authorized, and a named source is on the allowlist | `UNAUTHORIZED_SOURCE` |
| 3 | The sequence number is strictly greater than the previous one | `REPLAYED_COMMAND` |
| 4 | `SET_TEMPERATURE` carries a value within 16.0 .. 30.0 °C | `INVALID_TEMPERATURE` |
| 5 | `START` only when stopped, `STOP` only when running | `INVALID_TRANSITION` |
| 6 | A present ML assessment is well formed and self-consistent | `INVALID_ML_ASSESSMENT` |
| 7 | A valid ML assessment does not classify the command as suspicious | `ML_THREAT_DETECTED` |

Each rule is a separate expression function (`Is_Authorized`, `Is_Fresh`,
`Valid_Temperature`, `Valid_Transition`, `ML_Assessment_Valid`), so the
same definitions are used by the code and by its contracts.

## 9.5 Handling the ML assessment

The ML layer is consulted only after rules 1 to 5 have passed. Three cases
are distinguished:

- **Unavailable** (no classification, score or confidence sent): the
  deterministic rules alone decide. This is how the SPARK-only
  configuration is run, and how the system keeps working when the ML
  detector fails.
- **Malformed** (missing field, unknown class, score outside [0, 1]): the
  command is rejected. A broken or manipulated ML output is treated as an
  attack indicator rather than ignored.
- **Available**: the assessment must be self-consistent. Since the
  detector reports the probability of the predicted class as confidence,
  the confidence must be at least 0.5, and the classification must agree
  with the threat score (`SUSPICIOUS` requires a score of at least 0.5,
  `NORMAL` at most 0.5). An inconsistent assessment is rejected; a
  consistent `SUSPICIOUS` assessment rejects the command.

## 9.6 Stateful controller and safe state

`Validate_Command` evaluates one command given the previous sequence
number and the current state supplied by the caller. This is what the
dataset evaluation needs, but in a live system it would mean trusting the
caller for the two values that the replay and transition rules depend on.

`Security.Controller` removes that trust. It stores the last accepted
sequence number and the system state, and overrides whatever the caller
sends for these fields before calling `Validate_Command`. Both values only
change through accepted commands, or when the safe state is entered.

The controller also counts recent rejections: each rejection adds one, up
to a threshold of five, and each accepted command removes one. When the
count reaches five, the controller enters the safe state: the process is
stopped and only `STATUS` commands are accepted. It leaves the safe state
when enough valid `STATUS` commands have brought the count back to zero.
In the live simulation this turns a burst of attacks, for example flooding
flagged by the ML detector, into a stopped and predictable system.

## 9.7 Interface with Python

The compiled program reads one JSON object per line on standard input and
writes one JSON object per line on standard output. Requests use the
format produced by the team's adapter (`integration/spark_adapter.py`);
responses contain the decision, the reason, the ML status and, in stateful
mode, the controller state. `integration/spark_process.py` starts the
program as a child process and exposes it as `SparkSecurityLayer`.

The JSON parser is a small, strict, hand-written one (`Json_Lite`) rather
than a library. The protocol only needs flat objects, and a strict parser
rejects anything ambiguous, such as duplicate keys, nesting or trailing
data, instead of guessing.

## 9.8 Design decisions

| Decision | Alternative considered | Reason |
|----------|------------------------|--------|
| Reject a malformed ML assessment | Ignore it and use the rules alone | A malformed output may be manipulated; rejecting is fail-safe |
| Use the rules alone when the ML is absent | Reject everything | Keeps the system usable when the ML fails, and enables the SPARK-only configuration |
| Controller owns sequence number and state | Trust the values sent by Python | Replay and transition rules must not depend on the caller |
| Safe state after five rejections | No safe state | The plan requires directing the system to a safe state |
| Tenths of a degree as integers | Floating point | Simpler and exact proofs |
| Hand-written strict JSON parser | GNATCOLL.JSON | No external dependency; strict rejection of ambiguous input |

## 9.9 Testing

The proved units are complemented by 31 end-to-end tests
(`tests/test_spark_process.py`) that drive the compiled program through
the Python client: each rule, the temperature bounds, the three ML cases,
an ML result unable to save a replayed command, malformed JSON, and the
stateful controller including entry into and exit from the safe state.
