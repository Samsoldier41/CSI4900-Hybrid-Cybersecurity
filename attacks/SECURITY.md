# Threat Model, Attacks and Security Results

Section 9.3 of the session plan (Ryan Darwich). Numbers come from
`integration/evaluate_configs.py`, run with the Random Forest after the
feature-leakage fix (PR #5) and the stateful Ada/SPARK program.

## 1. What is protected

The simulated smart temperature controller: its operating state (RUNNING or
STOPPED), its temperature setpoint, and its availability. Commands are
`START`, `STOP`, `STATUS` and `SET_TEMPERATURE`.

## 2. Attacker model

The attacker can:

- send commands on the command channel
- capture a valid command and send it again later
- claim to be a different (unauthorized) source
- send many commands in a short time
- send out-of-range, malformed or state-breaking commands

The attacker cannot change the SPARK code, the trained model, or the
simulator, and cannot read SPARK's internal state. This is a software-only
simulation: there is no real network and no cryptography. "Authorized" is a
flag set by the simulator, so nothing here says anything about breaking real
authentication.

## 3. Trust boundaries

| Component | Trust | Role |
|---|---|---|
| Simulator + monitoring | trusted for the simulation | produces commands and features |
| Random Forest (`ml/detector.py`) | **not trusted**, advisory only | classification, threat score, confidence |
| Live loop / adapter (`integration/`) | glue | carries data, runs a command only on ACCEPT |
| Ada/SPARK (`spark/`) | **trusted** | final ACCEPT/REJECT, safe state |

Rule: in the hybrid system the simulator runs a command only when SPARK says
ACCEPT. The ML output is validated by SPARK and cannot override its rules.
(The "ML only" configuration has no SPARK on purpose, so it can be compared.)

## 4. Attack scenarios

| Attack | What is sent | Who should stop it |
|---|---|---|
| Replay (plan 4.1) | an old valid command with an old sequence number | SPARK: sequence number must increase |
| Unauthorized source (plan 4.2) | commands from `unauthorized_user` | SPARK: authorization rule |
| Flooding (plan 4.3) | STATUS commands 1 to 50 ms apart | ML: timing. SPARK has no clock |
| Invalid temperature (4.2, optional extension) | `SET_TEMPERATURE` of 45, 5, -10 or 80 | SPARK: range 16 to 30 C |
| Forbidden transition (optional extension) | START while RUNNING, STOP while STOPPED | SPARK: transition rule |
| Malformed message (optional extension) | `message_valid = 0` | SPARK: validity rule |

`attacks/attack_generator.py` drives the simulator to build the training
data. The evaluation builds its own attack stream (`make_stream` and
`build_cmd` in `integration/evaluate_configs.py`) and sends the **same**
stream through every configuration, so the comparison is fair.

## 5. Results

Stream: 700 events. 466 normal and 234 attacks (flooding 138, replay 18,
unauthorized 22, invalid temperature 16, forbidden transition 19, malformed
21). Attack = positive, REJECT = predicted positive.

| Configuration | Accuracy | Precision | Recall | F1 | FPR | FNR |
|---|---:|---:|---:|---:|---:|---:|
| ML only | 0.8929 | 0.9441 | 0.7222 | 0.8184 | 0.0215 | 0.2778 |
| SPARK only | 0.8029 | 1.0000 | 0.4103 | 0.5818 | 0.0000 | 0.5897 |
| Hybrid ML + SPARK | 0.9814 | 0.9474 | 1.0000 | 0.9730 | 0.0279 | 0.0000 |
| Hybrid, operator keeps sending commands in safe mode | 0.4871 | 0.3942 | 0.9957 | 0.5648 | 0.7682 | 0.0043 |

Share of each traffic type that was blocked (attacks) or accepted (normal):

| Traffic | ML only | SPARK only | Hybrid |
|---|---:|---:|---:|
| normal (accepted) | 0.979 | 1.000 | 0.972 |
| replay | 0.222 | 1.000 | 1.000 |
| unauthorized | 1.000 | 1.000 | 1.000 |
| flooding | 1.000 | 0.000 | 1.000 |
| invalid temperature | 0.000 | 1.000 | 1.000 |
| forbidden transition | 0.000 | 1.000 | 1.000 |
| malformed message | 0.238 | 1.000 | 1.000 |

What each part detects or prevents:

- **ML only** accepted 65 attacks: all 16 invalid temperatures, all 19
  forbidden transitions, 16 malformed messages and 14 replays. It has no
  knowledge of the rules.
- **SPARK only** accepted all 138 flooding commands, because every flooded
  command is individually valid and SPARK has no clock. It rejected 0 valid
  commands.
- **Hybrid** accepted 0 attacks. 65 attacks were called normal by the ML and
  were still blocked by SPARK (replay 14, forbidden transition 19, invalid
  temperature 16, malformed 16).
- **Cost of the hybrid**: 13 valid commands were rejected, all by the ML
  (`ML_THREAT_DETECTED`). SPARK rejected no valid command.
- **Safe-mode lockout**: SPARK enters a safe state after 5 recent rejections
  and then only accepts STATUS. In the main hybrid row the operator sends
  only STATUS while in safe mode and recovers. In the last row the operator
  keeps sending other commands, each is rejected, and the system stays
  locked (76.8% of valid commands rejected). In that row one flooding command
  also got through, because the ML missed it.

Variation between runs: an earlier run with a different training of the
Random Forest gave hybrid accuracy 0.9629, F1 0.9474, FPR 0.0558 (26 valid
commands rejected). Recall stayed at 1.0000 in both runs. ML only stayed
between 0.881 and 0.893 accuracy with recall about 0.72. SPARK only does not
change (it does not use the model).

## 6. Failure handling

ML missing, invalid or wrong (SPARK stateless mode, `failure_handling.csv`):

| Case | Expected | Actual | Reason |
|---|---|---|---|
| ML unavailable, valid command | ACCEPT | ACCEPT | VALID_COMMAND (rules still apply) |
| ML score out of range (7.0) | REJECT | REJECT | INVALID_ML_ASSESSMENT |
| ML class and score disagree | REJECT | REJECT | INVALID_ML_ASSESSMENT |
| ML says NORMAL, unauthorized | REJECT | REJECT | UNAUTHORIZED_SOURCE |
| ML says NORMAL, temperature 80 | REJECT | REJECT | INVALID_TEMPERATURE |
| ML says NORMAL, replayed sequence | REJECT | REJECT | REPLAYED_COMMAND |
| ML says SUSPICIOUS, valid command | REJECT | REJECT | ML_THREAT_DETECTED |

SPARK crashes: the live loop fails closed. It rejects every command with
reason `SPARK_UNAVAILABLE` and puts the simulator in STOPPED. Tested in
`tests/test_live_simulation.py::test_spark_crash_rejects_everything`.

## 7. Performance

Measured on one development machine, so the demo machine will differ.

| Configuration | ML per command | SPARK per command | End to end | Throughput |
|---|---:|---:|---:|---:|
| ML only | 38.6 ms | 0 | 38.6 ms | 26 cmd/s |
| SPARK only | 0 | 0.16 ms | 0.18 ms | 5378 cmd/s |
| Hybrid | 33.0 ms | 0.27 ms | 33.3 ms | 30 cmd/s |

The ML prediction is almost all of the hybrid latency (about 33 ms against
0.27 ms for SPARK, which includes the pipe to the SPARK process). CPU and
memory were not measured.

## 8. Security log

Live runs can write one JSON line per command (`log_file` in `LiveSystem`):
`results/security_log.jsonl` from `live_simulation.py` and
`results/demo_security_log.jsonl` from `demo.py`. Each line has the time,
source, command, ML class and score, decision, reason, whether it ran, the
state afterwards, safe mode, and timings. Rejected commands are included
with their reason. The file is overwritten at the start of each run.

## 9. Limitations

- One attack stream (seed 7) and two trainings of the model. Numbers move a
  few points when the data is regenerated (hybrid accuracy 0.963 to 0.981).
- All attacks are synthetic. Timing is a number we choose, not real traffic.
- Flooding is only stopped by the ML. If it misses a flooded command, SPARK
  accepts it, because the command is valid. Safe mode is only a backstop.
- An attacker can trigger safe mode on purpose with 5 invalid commands. This
  is a fail-safe trade-off already noted in `spark/VERIFICATION.md`.
- ML false positives reject valid commands (13 of 466 in this run).
- Temperature range is not agreed yet: the simulator allows 10 to 35 C and
  SPARK allows 16 to 30 C. Normal commands in the evaluation use 18 to 26 C,
  inside both.
- CPU and memory usage were not measured.

## 10. How to reproduce

```
python simulator/command_generator.py
python ml/dataset_builder.py
python attacks/build_dataset.py
python ml/random_forest_model.py
python integration/demo.py
python integration/evaluate_configs.py
python -m pytest tests/ -v
```

`spark/bin/spark_security_main` (or `.exe` on Windows) must be built first
with `alr build` in `spark/`. Evaluation outputs go to `results/`.
