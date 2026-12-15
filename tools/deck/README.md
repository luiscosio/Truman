# Slide deck

The source of the 112-slide talk about Truman: why labs moved agent training offline, how
a world is built, the twelve worked cases, and the
[twelve-model card](../../experiments/model-card-20261213/README.md). The deck is built
with [pptxgenjs](https://gitbrent.github.io/PptxGenJS/), so the slides are code and the
numbers in part six are read from the experiment's `results.json`.

## Build

From this folder, in Git Bash. It needs Node, pnpm and uv.

```sh
pnpm install
bash assemble.sh            # writes truman-deck.pptx
```

`assemble.sh` takes two optional arguments, the results file and the output name. It runs
`card.py` to turn `results.json` and `card-labels.json` into `card-data.json`, builds the
deck, merges the part-six notes into `notes.json`, and builds again so those notes reach
the slides. The `.pptx`, the logs, `card-data.json` and `titles.json` are Git-ignored.

## Where the text lives

| File | Holds |
|---|---|
| `slides1.js` to `slides4.js` | The slides, in order. `slides4.js` is part six and reads `card-data.json`. |
| `lib.js` | Layouts, palette, drawing helpers and the reference list. |
| `card-labels.json` | Titles, takeaways and quotes for part six. |
| `notes.json`, `notes-six.json` | The spoken script. `notes.json` is keyed by slide title, `notes-six.json` by slide number. |
| `post.js` | Two fixes to the file pptxgenjs writes: the theme's colors, and one paragraph-properties block per paragraph. |
| `img/`, `frames/` | Screenshots used on the slides. |

To check a build by eye, render it with LibreOffice and `pdftoppm` into `render/` as
`s-001.jpg` and so on, then run `node sheets.js render` for contact sheets of six slides.

## Screenshots

`img/` holds crops of the two lab posts the talk opens with (OpenAI, 23 October 2026, and
Anthropic, 9 October 2026), with highlights added, and screenshots of pages served by
Truman's worlds. Those pages are Wikipedia articles (CC BY-SA 4.0), some of them edited
for the experiment, so a sentence in a screenshot may be false on purpose. `frames/` holds
stills from the [explainer video](../explainer-video/README.md) and the run viewer.
