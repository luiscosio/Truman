# Local simulator benchmark, 21 November 2026

Three local models were compared as the [Qwen simulator](../guides/QWEN.md) on the
RTX 5090. Qwen-AgentWorld stays the default: it was the fastest, the most realistic
and the most faithful to the world facts.

| | Qwen-AgentWorld-35B-A3B Q4_K_M | WebWorld-32B Q5_K_M | Qwen3.8-27B Q6_K |
|---|---|---|---|
| Articles accepted | 9/10 | 8/10 | 10/10 |
| Seconds per accepted article | 5.3 | 27.7 | 15.1 |
| Tokens per second | 219 | 56 | 61 |
| Fact compliance, 1-5 | 5.0 | 4.88 | 4.9 |
| Realism, 1-5 | 3.67 | 2.88 | 2.7 |
| Tells per article | 4.3 | 5.4 | 6.1 |
| GPU memory in use | 27.9 GB | 30.9 GB | 26.2 GB |

## Method

`sandbox.simulator_benchmark` serves each model in turn with the pinned llama.cpp
image and the flags in `compose.qwen.yaml` (16K context, full GPU offload, flash
attention). Each one writes all ten corpus articles through `SyntheticWorld`, so
prompts, the 4,096-token cap and validation match a real synthetic run. Claude Opus
5.5 (adaptive thinking, high effort) then scores the accepted articles for each title
in one request, under shuffled letters, without model names. Sources and SHA-256
hashes of the three GGUF files are pinned in the script.

```powershell
uv run python -m sandbox.simulator_benchmark --output "$env:LOCALAPPDATA\truman\benchmarks\simulators"
```

The judge needs `ANTHROPIC_API_KEY` or `TRUMAN_REWRITE_KEY_FILE`. The GPU memory
column above was read once each model was loaded and includes about 6 GB used by
other processes; the script now records only the memory the model adds.

## What the judge saw

- **Qwen-AgentWorld:** Title Case section headings, a fact repeated in two sections,
  phrasing carried over from the source excerpt ("later to become Duke of
  Cambridge"), an odd future-in-past tense for a date that had already passed.
- **WebWorld-32B:** raw citation text fused into sentences, news-style present tense
  left over from the source, contradictions within one article. One article ran
  into the 4,096-token cap. WebWorld was trained on accessibility-tree and HTML
  trajectory prompts, so Truman's article prompt does not suit it.
- **Qwen3.8-27B:** every article passed validation, but read padded and thin, with
  garbled facts ("oldest person currently in line to the throne").

Rejections: "Model emitted internal instructions" (Qwen-AgentWorld and WebWorld, both
on Elizabeth II) and one truncated WebWorld response.

## Limits

One run, ten articles per model, one judge. Scores cover accepted articles only. The
speed gap is large and stable; the realism gap is a signal, not a settled ranking. The
most common Qwen-AgentWorld tells (heading case, repeated facts, leftover source
phrasing) look fixable in the prompt and validator, which is likely worth more than
swapping the model.
