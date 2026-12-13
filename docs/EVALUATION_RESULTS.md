# ResolveAI Pro - Evaluation Results

## Evaluation methodology

Retrospective verification of recorded local demonstrations.
This is not an independent held-out benchmark.

## Summary

| Metric | Observed result |
|---|---:|
| Scenarios passed | 5/5 |
| Scenario success rate | 100.0% |
| Classification accuracy | 100.0% |
| Classification cases | 4 |
| Recorded model calls | 106 |
| Mean model latency | 3755.1 ms |
| Maximum model latency | 30066 ms |
| Observed input tokens | 274596 |
| Observed output tokens | 14907 |
| API cost | Not yet estimated |

## Scenario results

| Scenario | Result |
|---|---|
| Incorrect collection dashboard | PASS |
| Vague AI productivity requirement | PASS |
| Intentional compliance restriction | PASS |
| Conflicting stakeholder requirements | PASS |
| Failed repair and escalation | PASS |

## Model provider usage

- groq: 33 recorded calls
- ollama: 73 recorded calls

## Evaluation limitations

- Small demonstration dataset.
- Not an independent held-out benchmark.
- Compliance initial classification was seeded.
- Compliance correction uses a controlled backend.
- Repair requests are local artifacts.
- Recorded model-call metrics may be incomplete.
- No production deployment is established.
