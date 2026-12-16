# CSI 4900 - Hybrid AI and Formally Verified Cybersecurity Architecture

## Overview

This project is a software-only cybersecurity prototype for a simulated smart temperature-control
embedded system (a thermostat). It combines:

- a Python simulation of the embedded system, run as separate communicating processes;
- a machine-learning anomaly detector (Random Forest) that gives **advice only**;
- an Ada/SPARK security layer whose deterministic rules are **formally proved** with GNATprove and
  which always makes the final ACCEPT/REJECT decision;
- simulated cyberattacks and an evaluation of three configurations: ML only, SPARK only, hybrid.

The ML can add a rejection but can never make SPARK accept a command that the rules refuse. If the
ML unit fails, the rules decide alone; if the SPARK unit fails, every command is rejected (fail closed).

## Team

| Member | Component | Main folders |
|---|---|---|
| Sami Diouf | Simulation and AI/ML: simulator, normal traffic, dataset, Random Forest, Logistic Regression, evaluation, detector | `simulator/`, `ml/` |
| Ibrahim Badiane | Ada/SPARK security layer: rules, contracts, invariant, GNATprove proofs, mutation check; distributed simulator | `spark/`, `distributed/` |
| Ryan Darwich | Attacks, integration and tests: attack generator, live integration, 3-configuration evaluation, security log | `attacks/`, `integration/`, `tests/` |

The full history (who did what, and when) is in the Git log: `git log --format='%h %ad %an | %s' --date=short`.

## Project Structure

```text
CSI4900-Hybrid-Cybersecurity/
├── simulator/          temperature simulator and normal command generator
├── attacks/            attack generator (replay, unauthorized, flooding) and attack dataset
├── ml/                 dataset builder, Random Forest, Logistic Regression, evaluation, detector
├── spark/              Ada/SPARK security layer (src/), proofs (proof/), demos (demo/)
├── integration/        Python <-> SPARK bridge, live simulation, 3-configuration evaluation
├── distributed/        distributed simulator: one process per machine, JSON over TCP
├── tests/              83 automated tests (pytest)
├── docs/               report chapters and final presentation
├── results/            metrics (CSV), figures, experiment logs, distributed run logs
├── reproduce_results.sh  regenerates every result from scratch
└── requirements.txt
```

## Installation

Python 3.9+ and, for the SPARK layer, [Alire](https://alire.ada.dev) (GNAT and GNATprove).

```bash
python -m pip install -r requirements.txt
```
```bash
cd spark && alr build && cd ..
```

## Reproducing All Results

```bash
bash reproduce_results.sh
```

The script regenerates the normal traffic, the ML and attack datasets, both models, the SPARK
program and its proofs, the mutation check, the tests and the 3-configuration evaluation. Random
seeds are fixed (`42` for data and models, `7` for the evaluation stream), so two runs give identical
result files. The complete output of each step is kept in `results/experiment_logs/`.

## Distributed Simulator

Each machine is a separate Python process; machines exchange JSON messages over TCP (127.0.0.1).

| Machine | Process | Role | Port |
|---|---|---|---|
| Environment | `distributed/environment.py` | thermal model of the room | 5100 |
| M1 Sensor | `distributed/thermostat.py` | reads the room every second, sends `TEMP_READING` | client |
| M2 Controller | `distributed/controller.py` | regulation; for each command: ML advice → SPARK decision → execution | 5102 |
| M3 Actuator | `distributed/actuator.py` | heater / cooler | 5103 |
| M4 User | `distributed/user_station.py` | `START`, `STOP`, `STATUS`, `SET_TEMPERATURE`, `INFO` | client |
| M5 Attacker | `distributed/attacker.py` | replay, unauthorized, flooding, 80 °C, forbidden transition, malformed message | client |
| M6 ML unit | `distributed/ml_unit.py` | Random Forest advice | 5106 |
| M7 SPARK unit | `distributed/spark_unit.py` | runs the proved Ada/SPARK program | 5107 |

One terminal per machine (macOS), then type commands in the user and attacker windows:

```bash
bash distributed/launch_terminals.sh
```

Timed scenario in the same windows (start, commands, attacks, ML unit stopped):

```bash
bash distributed/launch_terminals.sh --auto
```

All scenarios in a single terminal (normal operation, attacks, flooding, ML failure, SPARK failure):

```bash
python distributed/run_demo.py
```

Real GNATprove and pytest output in two terminals: `bash distributed/launch_terminals.sh --checks`.

Stop every machine: `bash distributed/stop_all.sh`. Every command is written to
`results/distributed/security_log.jsonl` (source, ML advice, decision, reason, latency).
The complete logs of the two terminal runs shown in the presentation are kept in
`results/terminal_runs/` (`scenario_auto`, `scenario_inondation`).

## Ada/SPARK Security Layer

```bash
cd spark
alr exec -- gnatprove -P spark_security.gpr --level=2 --report=all
```

Result: **16/16 checks proved**, none justified by hand (2 functional contracts, 2 run-time checks,
1 initialization, 11 termination). A mutation check (`spark/demo/mutation_check.py`) injects 5 bugs:
all 5 are detected by GNATprove. See [spark/README.md](spark/README.md) for the protocol and
[spark/VERIFICATION.md](spark/VERIFICATION.md) for the proved properties.

## Results

All numbers below come from `results/*.csv`, produced by `reproduce_results.sh`.

### ML models

Dataset: 1,300 commands (1,000 normal from the simulator, 300 attacks: 50 replay, 50 unauthorized,
200 flooding), 13 features, stratified 80/20 split (260 test commands).

| Model | Accuracy | Precision | Recall | F1 | FPR |
|---|---:|---:|---:|---:|---:|
| Random Forest (200 trees) | 0.904 | 0.754 | 0.867 | 0.806 | 0.085 |
| Logistic Regression | 0.908 | 0.750 | 0.900 | 0.818 | 0.090 |

Random Forest per traffic type: normal 183/200, replay 0/8, unauthorized 11/11, flooding 41/41.
Most important feature: time since the previous command (55 %).

### ML only vs SPARK only vs hybrid

Same stream of 700 events (466 normal, 234 attacks of 6 types) for every configuration.

| Configuration | Attacks accepted | Normal rejected | Accuracy | Recall | F1 |
|---|---:|---:|---:|---:|---:|
| ML only | 66 | 31 | 0.861 | 0.718 | 0.776 |
| SPARK only | 138 | 0 | 0.803 | 0.410 | 0.582 |
| **Hybrid ML + SPARK** | **0** | 50 | **0.929** | **1.000** | **0.903** |

Attacks blocked per type (ML only / SPARK only / hybrid): replay 17 % / 100 % / 100 %,
unauthorized 100 / 100 / 100, flooding 100 / 0 / 100, 80 °C 0 / 100 / 100,
forbidden transition 0 / 100 / 100, malformed 24 / 100 / 100.

The 50 normal commands rejected by the hybrid are all ML false positives on `STATUS`; they are more
numerous than with ML only because, after attacks, the hybrid enters its safe state, where the
operator can only send `STATUS`.

### Failures and performance

- 7/7 failure cases handled correctly (`results/failure_handling.csv`): ML missing, ML output out of
  range or inconsistent, ML saying NORMAL for an invalid command.
- Mean decision time: SPARK 0.03 ms, ML 10.7 ms (in process); about 14 ms per command in the
  distributed simulator. SPARK accounts for about 0.3 % of the decision time.

### Tests

`python -m pytest` → **83 passed**: SPARK program (31), live simulation (12), SPARK adapter (10),
distributed simulator (8), ML → SPARK pipeline (8), configuration evaluation (6), attack generator (4),
hybrid integration (4).

## Limitations

- Authorization relies on a declared source identifier; messages are neither signed nor encrypted.
- The ML model was trained on three attack types only and does not detect replays; its false
  positives (10.7 % of normal commands in the hybrid) cannot be overridden by SPARK, by design.
- An attacker can trigger the safe state on purpose: the system stops rather than run under attack.
- JSON decoding and the TCP layer are tested but not formally proved; all machines run on one host.
- Synthetic data, simplified thermal model and accelerated time.
