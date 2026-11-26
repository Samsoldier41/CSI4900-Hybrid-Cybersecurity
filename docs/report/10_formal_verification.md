# 10. Formal Specification and Verification

*Author: Ibrahim Badiane*

## 10.1 Approach

The security properties required by the project plan (section 6) are
written as SPARK contracts on the two decision subprograms,
`Security.Validate_Command` and `Security.Controller.Process`. GNATprove
then proves, for every possible input, that the code satisfies these
contracts and that it cannot raise a run-time error.

The ML model itself is outside the scope of the proof, as stated in the
plan. What is proved is how its output is validated and how far it can
influence the decision.

## 10.2 Specification of `Validate_Command`

The rules are expression functions, and the main contract relates the
decision to them:

```ada
function Deterministic_Rules_Pass (Data : Command_Data) return Boolean is
  (Data.Message_Valid
   and then Is_Authorized (Data)
   and then Is_Fresh (Data)
   and then Valid_Temperature (Data)
   and then Valid_Transition (Data));

function ML_Allows (ML : ML_Assessment) return Boolean is
  (ML.Status = ML_UNAVAILABLE
   or else (ML_Assessment_Valid (ML)
            and then ML.Classification = NORMAL));
```

The postcondition of `Validate_Command` states:

1. If any deterministic rule fails, the decision is `REJECT` and the reason
   is one of the deterministic reasons, whatever the ML result.
2. The decision is `ALLOW` if and only if the deterministic rules pass and
   `ML_Allows` holds.
3. The reason is `VALID_COMMAND` if and only if the decision is `ALLOW`.
4. `Validate_Command` never reports `SAFE_MODE_ACTIVE`.
5. An accepted `SET_TEMPERATURE` always has a value in 160 .. 300 tenths of
   a degree. This bound is written as literals on purpose (see 10.6).

Property 1 is the formal version of "the ML output cannot override the
deterministic security rules". Property 2 means the decision is fully
determined by the rules: there is no path through the code that accepts a
command the rules do not allow.

## 10.3 Specification of the controller

`Process` keeps the controller state `C` and has the precondition and
postcondition `Consistent (C)`, which is the invariant of the controller:

```ada
function Consistent (C : Controller_State) return Boolean is
  (if C.Safe_Mode then C.State = STOPPED);
```

Its postcondition also states:

- Every accepted command passes every rule when evaluated against the
  controller's own sequence number and state (`Effective (C'Old, Data)`),
  not the values sent by the caller.
- In the safe state, only `STATUS` can be accepted.
- `Last_Sequence` never decreases. An accepted command has a sequence
  number strictly greater than the previous one and becomes the new
  `Last_Sequence`; a rejected command leaves it unchanged. A sequence
  number can therefore be accepted at most once.
- An accepted command moves the system to `Next_State` (`START` leads to
  `RUNNING`, `STOP` to `STOPPED`, others keep the state). A rejected command
  leaves the state unchanged, except when it makes the controller enter the
  safe state, in which case the state becomes `STOPPED`.

## 10.4 Mapping to the required properties

| Property required by the plan | Where it is established |
|--------------------------------|-------------------------|
| 1. Out-of-range temperatures are never accepted | `Validate_Command` Post, properties 2 and 5 |
| 2. Invalid or malformed commands are rejected | `Validate_Command` Post (`Message_Valid`), plus the codec maps every decoding failure to an invalid message |
| 3. Replayed sequence numbers are rejected | `Validate_Command` Post (`Is_Fresh`); `Process` Post on `Last_Sequence` |
| 4. Unauthorized sources are rejected | `Validate_Command` Post (`Is_Authorized`) |
| 5. Only permitted state transitions occur | `Process` Post on `State`; invariant `Consistent` |
| 6. The ML output cannot override deterministic rules | `Validate_Command` Post, property 1 |
| 7. Invalid, unavailable or out-of-range ML scores cannot cause an unsafe accept | `ML_Allows`: absent ML leaves the rules in charge; malformed or inconsistent ML is rejected |
| 8. The final decision is always made by SPARK | By construction: every request, even an undecodable one, goes through `Validate_Command` or `Process` |

## 10.5 Results

GNATprove was run at level 2 with GNAT FSF 16.1.0, gnatprove 16.1.0 and
the CVC5 prover:

```bash
alr exec -- gnatprove -P spark_security.gpr --level=2 --report=all
```

| Category | Checks | Proved by |
|----------|--------|-----------|
| Initialization | 1 | Flow analysis |
| Run-time checks | 2 | CVC5 |
| Functional contracts | 2 | CVC5 |
| Termination | 11 | Flow analysis |
| **Total** | **16** | **16 proved, 0 justified, 0 unproved** |

No `pragma Assume` and no manual justification are used. The full output is
kept in `spark/proof/gnatprove.out`.

## 10.6 Validating the specification: mutation check

A successful proof shows that the code matches its contracts, but not that
the contracts are strong enough. To check this, five security bugs were
injected one at a time into a copy of the sources, and GNATprove was run on
each (`spark/demo/mutation_check.py`):

| # | Injected bug | Detected by |
|---|--------------|-------------|
| 1 | Replay check removed | `Validate_Command` Post |
| 2 | Upper temperature bound moved to 31.0 °C | Literal-bound Post (property 5) |
| 3 | A confident "normal" ML result bypasses the rules | `Validate_Command` Post |
| 4 | Accepted sequence number not recorded | `Process` Post |
| 5 | Safe state does not stop the process | Invariant `Consistent` |

All five bugs are detected (`spark/proof/mutation_check.txt`).

The first version of the contracts did not detect bug 2. The temperature
limits were defined once as constants and used both by the code and by the
specification, so changing a constant changed both, and the proof still
held. This shows the main limit of formal verification: GNATprove proves the
code against the specification, not the specification against the
requirements. The fix was to restate the requirement with literal bounds
that do not depend on the constants used by the implementation.

## 10.7 Assumptions

1. **Authorization and message validity are computed by the caller.**
   SPARK trusts the `Authorized` and `Message_Valid` flags, and adds its own
   allowlist check on the source name when one is sent.
2. **The boundary decodes faithfully.** `Command_Codec` and `Json_Lite` are
   not proved. They are designed so that any failure yields an invalid
   message, and they are covered by the end-to-end tests.
3. **Stateless mode trusts the caller's sequence number and state.** It is
   only used to evaluate dataset rows; the live system uses the stateful
   controller.
4. **One controller per system, held in memory.** A restart resets the last
   sequence number.

## 10.8 Limitations

- The trained ML model is not verified; only its use is.
- SPARK has no clock, so it cannot detect flooding by itself. A flood of
  otherwise valid commands is only rejected when the ML flags it.
- An attacker can trigger the safe state on purpose with five invalid
  commands. This is a deliberate trade-off of availability for safety.
- Temperatures with more than one decimal are rejected as malformed.
- Sequence numbers are bounded by `Natural` (2^31 − 1).
