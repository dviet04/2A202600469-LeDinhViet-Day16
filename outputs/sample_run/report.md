# Lab 16 Benchmark Report

## Metadata
- Dataset: hotpot_mini.json
- Mode: mock
- Records: 300
- Agents: lats, react, reflexion

## Summary
| Metric | ReAct | Reflexion | LATS | Δ Reflexion-ReAct | Δ LATS-ReAct | Δ LATS-Reflexion |
|---|---:|---:|---:|---:|---:|---:|
| EM | 0.93 | 0.95 | 0.94 | 0.02 | 0 | 0 |
| Avg attempts | 1 | 1.11 | 1.13 | 0.11 | 0.13 | 0.02 |
| Avg token estimate | 454.94 | 692.33 | 639.74 | 237.39 | 0 | 0 |
| Avg latency (ms) | 2572.56 | 3106.08 | 3181.24 | 533.52 | 0 | 0 |

## Failure modes
```json
{
  "react": {
    "none": 93,
    "wrong_final_answer": 7
  },
  "reflexion": {
    "none": 95,
    "wrong_final_answer": 5
  },
  "lats": {
    "none": 94,
    "wrong_final_answer": 6
  }
}
```

## Extensions implemented
- structured_evaluator
- reflection_memory
- benchmark_report_json
- mock_mode_for_autograding

## Discussion
Reflexion helps when the first attempt stops after the first hop or drifts to a wrong second-hop entity. The tradeoff is higher attempts, token cost, and latency. In a real report, students should explain when the reflection memory was useful, which failure modes remained, and whether evaluator quality limited gains.
