# SPARK demonstrations

Run everything from the repository root after `alr build` in `spark/`.

## 1. The proofs (about 30 s)

```bash
cd spark && alr exec -- gnatprove -P spark_security.gpr --level=2
```

Expected last line: `Success: all checks proved (16 checks).`

## 2. The proofs catch real bugs (about 2 min)

```bash
python spark/demo/mutation_check.py
```

Injects five security bugs, one at a time, into a copy of the sources and
runs GNATprove on each. Expected: `5/5 injected security bugs detected by
GNATprove`. A saved run is in [`../proof/mutation_check.txt`](../proof/mutation_check.txt).

| # | Injected bug | Contract that catches it |
|---|--------------|--------------------------|
| 1 | Replay check removed | `Validate_Command` Post (deterministic rejection) |
| 2 | Upper temperature bound moved to 31.0 °C | Literal 16.0–30.0 °C requirement in `Validate_Command` Post |
| 3 | A confident "normal" ML result bypasses the rules | `Validate_Command` Post (ML cannot override) |
| 4 | Accepted sequence number not recorded | `Process` Post (`Last_Sequence = Sequence_Number`) |
| 5 | Safe state does not stop the process | `Consistent` (safe state ⇒ stopped) |

## 3. SPARK on its own (instant)

```bash
spark/bin/spark_security_main --stateful < spark/demo/requests.jsonl
```

| Line | Request | Decision |
|------|---------|----------|
| 1 | START | ALLOW, state RUNNING |
| 2 | SET_TEMPERATURE 24.5 | ALLOW |
| 3 | STATUS reusing sequence 2, ML fully confident it is normal | REJECT `REPLAYED_COMMAND` |
| 4 | STOP from `unauthorized_user` | REJECT `UNAUTHORIZED_SOURCE` |
| 5 | SET_TEMPERATURE 80 | REJECT `INVALID_TEMPERATURE` |
| 6 | START while running | REJECT `INVALID_TRANSITION` |
| 7 | Threat score 7.0 | REJECT `INVALID_ML_ASSESSMENT`, 5th rejection: safe state, process STOPPED |
| 8 | STATUS without ML | ALLOW (rules alone decide) |
| 9 | Not JSON | REJECT `INVALID_MESSAGE` |
| 10 | STATUS | ALLOW |
| 11 | STOP in safe state | REJECT `SAFE_MODE_ACTIVE` |

## 4. Full hybrid system

Ryan's live demo (`python integration/demo.py`) runs the simulator, the
Random Forest and this SPARK layer together.
