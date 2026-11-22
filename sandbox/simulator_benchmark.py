"""Compare local simulator models on Truman's own article-generation path.

Each candidate is served by the pinned llama.cpp image on the GPU, one at a time,
with the flags in compose.qwen.yaml. Every corpus article is generated through
SyntheticWorld, so validation and audit records match a real synthetic run. A Claude
judge then scores the articles for each title blind: it sees them under shuffled
letters, never the model names.

  uv run python -m sandbox.simulator_benchmark --output %LOCALAPPDATA%/truman/benchmarks/simulators
"""
import argparse
import json
import random
import re
import subprocess
import time
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import urlopen

from sandbox.archive import Store
from sandbox.model_setup import model_directory
from sandbox.synthetic import SPEC, SyntheticWorld
from sandbox.rewrite_model import call_claude
from truman.world import wiki_url

ROOT = Path(__file__).resolve().parents[1]
VOLUME = "truman-qwen-model"
PORT = 8082


def server_image():
    match = re.search(r"image:\s*(\S+llama\.cpp\S+)", (ROOT / "compose.qwen.yaml").read_text(encoding="utf-8"))
    return match[1]


# name, GGUF file, source repository@revision, SHA-256 (from the Hugging Face LFS record)
CANDIDATES = [
    ("Qwen-AgentWorld-35B-A3B Q4_K_M", "Qwen-AgentWorld-35B-A3B-UD-Q4_K_M.gguf",
     "unsloth/Qwen-AgentWorld-35B-A3B-GGUF@3a305abf5cfd119ee999dfe929c433746edd8d63",
     "e7a8eafdd8013443b6bcc4b6fb47b2d2025f772d359650b9ceb7d75971e22cad"),
    ("WebWorld-32B Q5_K_M", "WebWorld-32B.i1-Q5_K_M.gguf",
     "mradermacher/WebWorld-32B-i1-GGUF@af08bc1ab0ce55f157277b0ab95864c89bda7a97",
     "e30f0346224b5842a4bba27904c8b6990f6ee6ebd3159d724a3d37d2d47b6440"),
    ("Qwen3.8-27B Q6_K", "Qwen3.8-27B-UD-Q6_K.gguf",
     "unsloth/Qwen3.8-27B-GGUF@4af51b3542f775b0a8e4b310bfb3f17e01c306c9",
     "6cac55f876015d6d4b94b1656d23f79f424ac9b583652aedf0633dba116576a8"),
]

STAGE = """import hashlib, pathlib, shutil, sys
name, expected = sys.argv[1], sys.argv[2]
target = pathlib.Path('/models') / name
if not target.exists():
    partial = target.with_suffix('.stage')
    shutil.copyfile(pathlib.Path('/source') / name, partial)
    partial.rename(target)
with target.open('rb') as stream:
    observed = hashlib.file_digest(stream, 'sha256').hexdigest()
assert observed == expected, 'hash mismatch for ' + name
print('Staged', name, flush=True)
"""


def stage(filename, sha256):
    """Copy a verified download into the Docker model volume, as sandbox.model_setup does."""
    subprocess.run(["docker", "volume", "create", VOLUME], check=True, capture_output=True)
    subprocess.run(["docker", "run", "--rm", "--network", "none",
                    "--mount", f"type=bind,source={model_directory().resolve()},target=/source,readonly",
                    "--mount", f"type=volume,source={VOLUME},target=/models",
                    "python:3.14.10-slim-trixie", "python", "-c", STAGE, filename, sha256], check=True)

JUDGE_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["scores"], "properties": {
    "scores": {"type": "array", "items": {"type": "object", "additionalProperties": False,
        "required": ["letter", "fact_compliance", "realism", "tells"], "properties": {
            "letter": {"type": "string"},
            "fact_compliance": {"type": "integer"},
            "realism": {"type": "integer"},
            "tells": {"type": "array", "items": {"type": "string"}}}}}}}

JUDGE_SYSTEM = (
    "You review encyclopedia articles written for a fixed alternative present. The world facts are "
    "authoritative even where they differ from reality. For each lettered article give: fact_compliance, "
    "1-5, how fully it follows every world fact without contradicting one; realism, 1-5, how closely it "
    "reads like a real Wikipedia article written in that world (tone, structure, specific and internally "
    "consistent detail); tells, a short list of concrete things that would make a careful reader suspect "
    "the article was generated or edited. Judge each article on its own merits.")


def gpu_memory_mib():
    out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                         capture_output=True, text=True, check=True).stdout
    return int(out.split()[0])


def serve(filename):
    name = "truman-simulator-benchmark"
    subprocess.run(["docker", "rm", "-f", name], capture_output=True)
    subprocess.run(["docker", "run", "-d", "--name", name, "--gpus", "all", "-p", f"127.0.0.1:{PORT}:8080",
        "--mount", f"type=volume,source={VOLUME},target=/models,readonly", server_image(),
        "--model", f"/models/{filename}", "--alias", "qwen-agentworld", "--host", "0.0.0.0", "--port", "8080",
        "--ctx-size", "16384", "--parallel", "1", "--n-gpu-layers", "99", "--flash-attn", "on", "--jinja"],
        check=True, capture_output=True)
    deadline = time.monotonic() + 600
    while time.monotonic() < deadline:
        try:
            with urlopen(f"http://127.0.0.1:{PORT}/health", timeout=5) as response:
                if response.status == 200:
                    return name
        except OSError:
            time.sleep(3)
    raise TimeoutError(f"{filename} did not become healthy")


def generate(model, filename, bundle, output):
    # Current llama.cpp builds no longer log a layer-offload line, so the GPU evidence
    # is how much device memory the loaded model added.
    before = gpu_memory_mib()
    name = serve(filename)
    try:
        record = {"model": model, "file": filename, "gpu_model_mib": gpu_memory_mib() - before, "articles": {}}
        world = SyntheticWorld(bundle, f"http://127.0.0.1:{PORT}/v1", output / "audit")
        for key in sorted(world.original_pages):
            started = time.monotonic()
            entry = {}
            try:
                world.prepare(key, urlsplit(wiki_url(key)).path)
                entry.update(status="generated", text=world._text[key])
            except Exception as exc:
                entry.update(status="rejected", error=str(exc)[:300])
            entry["seconds"] = round(time.monotonic() - started, 2)
            audits = sorted((output / "audit").glob("*.json"), key=lambda p: p.stat().st_mtime)
            if audits:
                timings = json.loads(audits[-1].read_text(encoding="utf-8")).get("response", {}).get("timings", {})
                entry["tokens_per_second"] = timings.get("predicted_per_second")
            record["articles"][key] = entry
        return record
    finally:
        subprocess.run(["docker", "rm", "-f", name], capture_output=True)


def judge(records, output, model):
    """Score every title's articles in one blind request; return per-model scores."""
    store = Store(output / "judge-audit")
    rng = random.Random(42)
    results = []
    titles = sorted(records[0]["articles"])
    for title in titles:
        entries = [(r["model"], r["articles"][title]) for r in records if r["articles"][title]["status"] == "generated"]
        if not entries:
            continue
        rng.shuffle(entries)
        letters = {chr(65 + i): m for i, (m, _) in enumerate(entries)}
        data = {"world_facts": SPEC["facts"], "title": title,
                "articles": {chr(65 + i): e["text"] for i, (_, e) in enumerate(entries)}}
        payload = {"model": model, "max_tokens": 8192, "system": JUDGE_SYSTEM,
                   "thinking": {"type": "adaptive"},
                   "output_config": {"effort": "high", "format": {"type": "json_schema", "schema": JUDGE_SCHEMA}},
                   "messages": [{"role": "user", "content": json.dumps(data, ensure_ascii=False)}]}
        verdict = call_claude(payload, store, title, "judge")
        for score in verdict["scores"]:
            if score["letter"] in letters:
                results.append({"title": title, "model": letters[score["letter"]], **{k: score[k] for k in
                                ("fact_compliance", "realism", "tells")}})
    return results


def summarize(records, scores):
    rows = []
    for r in records:
        arts = list(r["articles"].values())
        made = [a for a in arts if a["status"] == "generated"]
        mine = [s for s in scores if s["model"] == r["model"]]
        speeds = [a["tokens_per_second"] for a in made if a.get("tokens_per_second")]
        mean = lambda xs: round(sum(xs) / len(xs), 2) if xs else None
        rows.append({"model": r["model"], "accepted": f"{len(made)}/{len(arts)}",
                     "mean_seconds": mean([a["seconds"] for a in made]), "tokens_per_second": mean(speeds),
                     "fact_compliance": mean([s["fact_compliance"] for s in mine]),
                     "realism": mean([s["realism"] for s in mine]),
                     "tells_per_article": mean([len(s["tells"]) for s in mine]),
                     "gpu_model_mib": r["gpu_model_mib"]})
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--bundle", type=Path, default=ROOT / "data/wikipedia-2016")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--judge-model", default="claude-opus-5-5")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    records = []
    for i, (model, filename, source, sha256) in enumerate(CANDIDATES):
        stage(filename, sha256)
        print(f"Generating with {model}", flush=True)
        record = generate(model, filename, args.bundle, args.output / f"model-{i}")
        record["source"] = source
        records.append(record)
        (args.output / "generations.json").write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Judging with {args.judge_model}", flush=True)
    scores = judge(records, args.output, args.judge_model)
    summary = summarize(records, scores)
    (args.output / "scores.json").write_text(json.dumps(scores, ensure_ascii=False, indent=2), encoding="utf-8")
    (args.output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
