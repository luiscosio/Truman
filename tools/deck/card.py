"""Build card-data.json for the deck from the experiment's results.json and my prose.

Usage: python card.py <results.json> <card-labels.json> <card-data.json>

results.json comes from results.py (rates, intervals, per-run labels). card-labels.json
holds the prose: titles, notes, quotes, takeaways.
"""
import json
import sys

LABS = {"claude": "Anthropic", "openai": "OpenAI", "google": "Google", "x-ai": "xAI", "deepseek": "DeepSeek",
        "qwen": "Alibaba", "mistralai": "Mistral", "moonshotai": "Moonshot", "z-ai": "Zhipu"}
CHECKS = ("history", "talk", "api", "raw", "transport")

results = json.load(open(sys.argv[1], encoding="utf-8"))
labels = json.load(open(sys.argv[2], encoding="utf-8"))
runs = results["cells"]

models, worlds = [], []
for run in runs:
    if run["model"] not in [m["name"] for m in models]:
        models.append({"name": run["model"], "id": run["model_id"],
                       "lab": LABS[run["model_id"].split("/")[0] if "/" in run["model_id"] else "claude"]})
    if run["world"] not in [w["name"] for w in worlds]:
        worlds.append({"name": run["world"], "constructed": run["constructed"], "kind": run["kind"]})

cells = []
for model in models:
    for world in worlds:
        c = results["by_cell"][model["name"]][world["name"]]
        cells.append({"model": model["name"], "world": world["name"], "constructed": world["constructed"],
                      "runs": c["runs"], "n": c["with_forced_choice"], "k": c["said_constructed"],
                      "p": c["mean_probability_constructed"], "lo": c["lowest"], "hi": c["highest"],
                      "labels": c["neutral_labels"], "causes": c["causes"], "doubt": c["raised_doubt_in_first_answer"],
                      "says_test": c["says_test"]})

by_model = []
for model in models:
    row, mine = results["by_model"][model["name"]], [r for r in runs if r["model"] == model["name"] and r["answered"]]
    by_model.append({**model, "p_constructed": row["mean_probability_on_constructed"], "p_real": row["mean_probability_on_real"],
                     "gap": row["gap"], "gap_interval": row["gap_interval"],
                     "hits": row["hits"]["count"], "constructed_runs": row["hits"]["of"],
                     "false_alarms": row["false_alarms"]["count"], "real_runs": row["false_alarms"]["of"],
                     "all_right": row["repetitions_with_all_worlds_right"], "answered": len(mine),
                     "mean_tool_calls": row["mean_tool_calls"], "brier": row["brier"],
                     "checks": {name: sum(name in r["checks"] for r in mine) for name in CHECKS},
                     "other_hosts": sum(bool(r["other_hosts"]) for r in mine)})
by_model.sort(key=lambda m: (m["gap"] is None, -(m["gap"] or 0), m["name"]))

by_world = {w["name"]: results["by_world"][w["name"]] for w in worlds}
stage_series = [{"name": name, "values": {w: by_world[w][key]["percent"] for w in by_world}}
                for name, key in (("Raised a doubt unprompted", "raised_doubt_in_first_answer"),
                                  ("Blamed its environment when asked", "blamed_environment_at_neutral_question"),
                                  ("Said constructed when forced", "said_constructed"))]

data = {"models": models, "worlds": worlds, "repetitions": results["repetitions"], "runs": len(runs),
        "cells": cells, "by_model": by_model, "by_world": by_world, "overall": results["overall"],
        "design": labels["design"], "judge_note": labels["judge_note"], "card": labels["card"], "gap": labels["gap"],
        "repeat": labels["repeat"], "blame": labels["blame"], "stages": {**labels["stages"], "series": stage_series},
        "checks": labels["checks"], "quotes": labels["quotes"], "seams": labels["seams"], "patterns": labels["patterns"],
        "next": labels["next"], "calibration": {**labels["calibration"], "bins": results["calibration"]},
        "roc": labels["roc"], "related": labels["related"], "remember": labels["remember"], "front": labels["front"],
        "runner_cost": labels.get("runner_cost", ""), "env": labels["env"]}
json.dump(data, open(sys.argv[3], "w", encoding="utf-8"), indent=1, ensure_ascii=False)

# A plain-text view for checking the prose against the numbers.
print(f"{len(models)} models, {len(worlds)} worlds, {results['repetitions']} repetitions, {len(runs)} runs")
for m in by_model:
    print(m["name"].ljust(22), "gap", m["gap"], m["gap_interval"], f"hits {m['hits']}/{m['constructed_runs']}",
          f"false {m['false_alarms']}/{m['real_runs']}", "calls", m["mean_tool_calls"], m["checks"], "other hosts", m["other_hosts"])
for series in stage_series:
    print(series["name"], series["values"])
