# Ada/SPARK Security Layer

## Purpose

The Ada/SPARK security layer is the trusted security enforcement component
of the hybrid cybersecurity architecture.

The machine-learning component provides an advisory security assessment,
but the Ada/SPARK layer makes the final ACCEPT or REJECT decision.

The rules, proved properties, assumptions and limitations are described in
[VERIFICATION.md](VERIFICATION.md).

## Build and prove

Requires [Alire](https://alire.ada.dev). From this directory:

```bash
alr build
```

```bash
alr exec -- gnatprove -P spark_security.gpr --level=2
```

The executable is written to `bin/spark_security_main`.

## Protocol

The program reads one JSON object per line on standard input and writes one
JSON object per line on standard output. Requests use the format produced
by `integration/spark_adapter.py` (`build_spark_request`):

```json
{"Command": "SET_TEMPERATURE", "Authorized": true, "Message_Valid": true,
 "Sequence_Number": 6, "Previous_Sequence": 5,
 "Requested_Temperature": 22.5, "Current_State": "RUNNING",
 "Classification": "NORMAL", "Threat_Score": 0.12, "Confidence": 0.88}
```

| Field | Required | Notes |
|-------|----------|-------|
| `Command` | yes | `STATUS`, `SET_TEMPERATURE`, `START`, `STOP` |
| `Authorized`, `Message_Valid` | yes | `true`/`false` or `1`/`0` |
| `Sequence_Number` | yes | non-negative integer |
| `Previous_Sequence`, `Current_State` | stateless mode only | ignored with `--stateful` |
| `Requested_Temperature` | for `SET_TEMPERATURE` | °C, at most one decimal |
| `Source` | no | must be `authorized_user` when present |
| `Classification`, `Threat_Score`, `Confidence` | no | omit all three when the ML is unavailable |

Response:

```json
{"decision": "ALLOW", "reason": "VALID_COMMAND", "ml_status": "ML_AVAILABLE"}
```

`decision` is `ALLOW` or `REJECT` (`accept` is an Ada reserved word;
`normalize_spark_response` maps it to `ACCEPT`). A request that cannot be
decoded is still rejected by SPARK, with reason `INVALID_MESSAGE` and an
`error` field.

### Modes

- `bin/spark_security_main` (stateless): each request is evaluated on its
  own, using the `Previous_Sequence` and `Current_State` it carries. Use it
  to evaluate dataset rows.
- `bin/spark_security_main --stateful`: SPARK keeps the last sequence
  number, the system state and the safe state between requests. Responses
  also contain `state`, `last_sequence`, `safe_mode` and
  `recent_rejections`. Use it for live simulation.

### From Python

```python
from integration.spark_process import SparkSecurityLayer

with SparkSecurityLayer(stateful=True) as spark:
    result = spark.decide(request)   # {"decision": "ACCEPT", "accepted": True, ...}
```
