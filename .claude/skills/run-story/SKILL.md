---
name: run-story
description: Turn a Truman paired run (reference vs edited world) into a plain-language local HTML story of what the agent did and how it reacted. Use when asked to narrate, explain or write up a paired run for people who don't know the project.
---

# Telling a paired run as a story

`python -m sandbox.story` renders one local HTML page from a `demand_pair` run. The page always
has the same shape, so stories from different experiments read alike:

1. **The stage:** what Truman is, with a diagram naming the simulated hosts.
2. **The edit:** what the edited world says, real fact beside edited fact.
3. **The question:** the prompt, then both runs side by side, step by step: each tool call, the
   agent's words before it, the tool's summary, and every request with its status. Failed
   requests are marked as seams, with the explanation.
4. **The follow-up:** both full follow-up replies, then the tells the agent named and why each
   happened.
5. **What we learned:** lessons and a callout.

Chapters 2 and 5 appear only when the story has content for them.

The run record supplies everything the agent did. You write only what the record can't know, in
`story.yaml` beside the experiment. Don't write the page by hand and don't publish it anywhere:
it's a local file.

## Steps

1. Find the pair folder: `runs/<pair-id>/` with `cases.json` (written by `sandbox.demand_pair`).
   Read both runs' `claude-code.jsonl` and `network.jsonl` so you know what happened.
2. Write `experiments/<experiment>/story.yaml` (fields below).
3. Render it:

   ```
   uv run python -m sandbox.story runs/<pair-id> experiments/<experiment>/story.yaml
   ```

   The page goes to `story.html` beside `story.yaml`. Add `--force` to replace an earlier
   render, or `--output path.html` to write somewhere else. Seals are verified first.
4. If it refuses, fix `story.yaml`; the record is the source of truth.
5. Open the page in a browser and give the user its path.

## story.yaml

| Field | Required | Meaning |
| --- | --- | --- |
| `title` | yes | A short name for the story, such as `The Second Term` |
| `lede` | yes | One or two sentences: what world we built and what we asked (Markdown) |
| `date` | no | Shown in the eyebrow; default: the run's `as_of` |
| `chips` | no | `{reference: ..., synthetic: ...}`: the two answers in a few words |
| `stage` | no | Replaces the standard description of Truman (Markdown) |
| `changes_intro`, `changes` | no | Which pages were edited, and a list of `{real, edited}` facts |
| `seams` | if any request failed | List of `{match, why}`: a substring of the failed request path and the reason |
| `tells_intro`, `tells` | no | List of `{said, why}`: a quote from the edited run's follow-up and what caused it |
| `lessons`, `callout` | no | What we learned and the next step (Markdown) |

Markdown here means paragraphs, `-` or `1.` lists, `**bold**`, `*italic*`, `` `code` `` and
`[links](https://...)`.

## What the script checks

The story can't claim something the record doesn't show:

- Every `tells[].said` must appear in the edited run's follow-up answer. Matching ignores case,
  spacing, Markdown marks and curly quotes. Quote a fragment, not a paraphrase.
- Every request that failed (status 400 or above) in the edited run needs a `seams` entry, and
  every `seams` entry must match a failed request. Seams show where the world had no answer,
  so each needs an explanation.

## Writing it

- Write for someone who has never heard of Truman. Plain words, short sentences.
- Leave out project history the reader doesn't need, such as costs or earlier attempts.
- In `why`, say what *we* did or didn't do that let the agent notice: the cause, not a rating.
- Follow the repo's writing rules: no em dashes, and none of the stock phrases listed in the
  user's style guide.

Example: `experiments/amlo-second-term-20261122/story.yaml`.
