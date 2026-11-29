# Integration, Attacks and Testing

Ryan Darwich's part (plan section 9.3): the live system, the three-way
comparison, the demo, the tests and the security write-up.

```
Simulator -> Random Forest (advisory) -> Ada/SPARK (final decision) -> Simulator
```

The simulator runs a command only when SPARK says ACCEPT. The ML output is
checked by SPARK and can never override its rules.

## Files

| File | What it does |
|---|---|
| `live_simulation.py` | `LiveSystem`: runs every command through ML and SPARK, executes it only on ACCEPT |
| `demo.py` | the demo scenarios: normal, replay, unauthorized, flooding, simulator follows the decision |
| `evaluate_configs.py` | ML only vs SPARK only vs hybrid on the same attack stream, plus timing and failure tests |
| `../tests/test_live_simulation.py` | 12 tests for the live loop |
| `../tests/test_evaluate_configs.py` | 6 tests for the evaluation |
| `../attacks/SECURITY.md` | threat model, attacks, results, limitations |

`spark_adapter.py`, `spark_process.py` and `ml_spark_pipeline.py` were
written by Sami and Ibrahim. The live loop uses `SparkSecurityLayer` from
`spark_process.py` in stateful mode, so SPARK keeps the sequence number,
the system state and the safe state itself.

## Setup

```
python -m pip install -r requirements.txt
cd spark
alr build
cd ..
```

On Windows the SPARK program is `spark/bin/spark_security_main.exe`.

Train the model once, from the project root:

```
python simulator/command_generator.py
python ml/dataset_builder.py
python attacks/build_dataset.py
python ml/random_forest_model.py
```

## Run

```
python integration/live_simulation.py
python integration/demo.py
python integration/evaluate_configs.py
python -m pytest tests/ -v
```

- `live_simulation.py` prints a short run of normal commands and attacks.
- `demo.py` prints each step with the ML class, the SPARK decision, the
  reason, and whether the simulator ran it. It ends with a checks summary.
- `evaluate_configs.py` takes about two minutes and writes to `results/`.

## Using LiveSystem

```python
from integration.live_simulation import LiveSystem

with LiveSystem() as s:                       # ML + SPARK (hybrid)
    r = s.handle("SET_TEMPERATURE", value=24.5, gap=2.0)
    print(r["decision"], r["reason"], r["executed"])
```

| Option | Meaning |
|---|---|
| `use_ml=False` | SPARK only. The ML fields are left out, so SPARK treats ML as unavailable |
| `use_spark=False` | ML only. Rejects when the model says suspicious, no rules |
| `log_file=path` | write one JSON line per command (the security log) |

`handle()` arguments: `command`, `source`, `value`, `seq` (give an old
number to simulate a replay), `gap` (seconds since the last command, small
values simulate flooding) and `valid` (0 simulates a malformed message).

If SPARK stops working, every command is rejected with `SPARK_UNAVAILABLE`
and the simulator is put in STOPPED.

## Outputs

`evaluate_configs.py` writes to `results/`: `config_comparison.csv`,
`per_attack_type_by_config.csv`, `performance.csv`, `failure_handling.csv`,
`event_log.csv` and `config_comparison.png`. Live runs write
`security_log.jsonl` and `demo_security_log.jsonl`. These files are
generated, so they are not committed.

## Results

700 events: 466 normal and 234 attacks (flooding, replay, unauthorized,
invalid temperature, forbidden transition, malformed message).

| Configuration | Accuracy | Recall | False-positive rate |
|---|---:|---:|---:|
| ML only | 0.893 | 0.722 | 2.2% |
| SPARK only | 0.803 | 0.410 | 0.0% |
| Hybrid ML + SPARK | 0.981 | 1.000 | 2.8% |

- ML alone misses attacks that break a rule (invalid temperature, forbidden
  transition, malformed message, most replays).
- SPARK alone misses flooding, because it has no clock.
- The hybrid blocked all 234 attacks. 65 of them were called normal by the
  ML and stopped by SPARK.

Numbers change a few points each time the data is regenerated. See
`attacks/SECURITY.md` for the full tables, failure handling, performance and
limitations.
