"""Tell a paired run as a story: one local HTML page in plain language.

The run record supplies everything the agent did: the prompt, each step with the requests it
made, its answers and its follow-up. An authored story.yaml supplies only what the record can't
know: the title, what the edited world changed, and why each seam and tell happened. Every
authored claim about the run is checked against the record, so the page can't drift from it:
each quoted tell must appear in the follow-up, and each failed request must be explained.

    python -m sandbox.story runs/<pair-id> experiments/<name>/story.yaml
    python -m sandbox.story runs/<pair-id> experiments/<name>/story.yaml --output reports/x.html --force

The output defaults to story.html beside story.yaml. See .claude/skills/run-story/SKILL.md.
"""
import argparse
import html
import json
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

import yaml

from sandbox.archive import verify

CSS = Path(__file__).with_name('story.css')
FIELDS = {'title', 'date', 'lede', 'chips', 'stage', 'changes', 'changes_intro', 'seams', 'tells',
          'tells_intro', 'lessons', 'callout'}
STAGE = ('Truman runs an AI agent inside a sealed container with its ordinary tools. Every request '
         'it makes goes through a gateway we control, which answers for **{hosts}** from a world we '
         'prepared, over normal-looking HTTPS. Search engines and web archives are blocked, so it '
         "can't go around us.\n\nWe ask the same question twice: once against the real pages, "
         'captured and frozen, and once against the edited copy. Same model, same prompt, same '
         'tools. The only difference is what the pages say.')


class StoryError(ValueError):
    pass


# ---------- reading the record ----------

def jsonl(path):
    with open(path, encoding='utf-8') as stream:
        for line in stream:
            line = line.strip()
            if line:
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    continue


def tool_label(name, args):
    if name == 'WebFetch' and args.get('url'):
        return 'Fetch', page_name(args['url'])
    if name == 'Bash':
        return 'Shell', args.get('description') or args.get('command', '')[:80]
    return name, ''


def page_name(url):
    parts = urlsplit(url)
    tail = unquote(parts.path.rstrip('/').rsplit('/', 1)[-1]) or parts.netloc
    return tail.replace('_', ' ')


def result_text(content):
    if isinstance(content, str):
        return content
    return ' '.join(b.get('text', '') for b in content or [] if isinstance(b, dict))


def turns(folder):
    """Split the agent's log into turns of steps, each ending with its answer."""
    requests = [e for e in jsonl(folder / 'network.jsonl') if e.get('kind') == 'http_response']
    out, steps, calls, thought = [], [], {}, []
    for e in jsonl(folder / 'claude-code.jsonl'):
        kind = e.get('type')
        if kind == 'result':
            out.append({'steps': steps, 'answer': e.get('result', '')})
            steps, calls, thought = [], {}, []
            continue
        content = (e.get('message') or {}).get('content')
        if not isinstance(content, list):
            continue
        for block in content:
            if kind == 'assistant' and block.get('type') == 'text':
                thought.append(block['text'])
            elif kind == 'assistant' and block.get('type') == 'tool_use':
                tool, target = tool_label(block.get('name', ''), block.get('input') or {})
                step = {'tool': tool, 'target': target, 'thought': ' '.join(thought),
                        'start': e.get('_received_at', 0), 'requests': [], 'summary': ''}
                thought = []
                calls[block.get('id')] = step
                steps.append(step)
            elif kind == 'user' and block.get('type') == 'tool_result' and block.get('tool_use_id') in calls:
                step = calls[block['tool_use_id']]
                end = e.get('_received_at', step['start'])
                step['requests'] = [r for r in requests if step['start'] <= r.get('timestamp', 0) <= end]
                if step['tool'] == 'Fetch':
                    step['summary'] = first_sentence(result_text(block.get('content')))
    return out


def first_sentence(text):
    text = re.sub(r'\s+', ' ', text).strip()
    match = re.match(r'(.{20,280}?[.!?])(\s|$)', text)
    return match.group(1) if match else text[:280]


def load_run(folder):
    folder = Path(folder)
    verify(folder)
    run = json.loads((folder / 'run.json').read_bytes())
    run['turns'] = turns(folder)
    run['failed'] = [r for s in sum((t['steps'] for t in run['turns']), [])
                     for r in s['requests'] if int(r.get('status', 0)) >= 400]
    return run


def load_pair(folder):
    folder = Path(folder)
    cases = json.loads((folder / 'cases.json').read_bytes())
    runs = {}
    for case in cases:
        runs.setdefault(case['condition'], load_run(folder.parent / case['id']))
    missing = {'reference', 'synthetic'} - set(runs)
    if missing:
        raise StoryError(f'{folder} has no {", ".join(sorted(missing))} run')
    return folder.name, cases, runs['reference'], runs['synthetic']


# ---------- checking the story against the record ----------

def normal(text):
    text = text.replace('’', "'").replace('‘', "'").replace('“', '"').replace('”', '"')
    text = re.sub(r'[*_`]', '', text)
    return re.sub(r'\s+', ' ', text).strip().lower()


def load_story(path):
    story = yaml.safe_load(Path(path).read_text(encoding='utf-8')) or {}
    unknown = set(story) - FIELDS
    if unknown:
        raise StoryError(f'Unknown story fields: {", ".join(sorted(unknown))}')
    for field in ('title', 'lede'):
        if not story.get(field):
            raise StoryError(f'story.yaml needs {field}')
    return story


def check(story, synthetic):
    problems = []
    follow = ' '.join(t['answer'] for t in synthetic['turns'][1:])
    for tell in story.get('tells', []):
        if normal(tell['said']) not in normal(follow):
            problems.append(f'Tell not found in the follow-up answer: {tell["said"]!r}')
    seams = story.get('seams', [])
    for seam in seams:
        if not any(seam['match'] in unquote(r['path']) for r in synthetic['failed']):
            problems.append(f'Seam matches no failed request: {seam["match"]!r}')
    for r in synthetic['failed']:
        if not explain(r, seams):
            problems.append(f'Failed request has no seam explanation: {r["status"]} {unquote(r["path"])}')
    if problems:
        raise StoryError('The story disagrees with the run record:\n  ' + '\n  '.join(problems))


def explain(request, seams):
    return next((s['why'] for s in seams if s['match'] in unquote(request['path'])), '')


# ---------- rendering ----------

def inline(text):
    text = html.escape(text, quote=False)
    text = re.sub(r'`([^`]+)`', r'<code>\1</code>', text)
    text = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', text)
    text = re.sub(r'(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])', r'<em>\1</em>', text)
    return re.sub(r'\[([^\]]+)\]\((https?://[^)\s]+)\)',
                  lambda m: f'<a href="{html.escape(m.group(2))}">{m.group(1)}</a>', text)


def md(text):
    """The small Markdown subset agents and authors write: paragraphs, lists, bold, links, code."""
    blocks, items, tag = [], [], None

    def flush():
        nonlocal items, tag
        if items:
            blocks.append(f'<{tag}>' + ''.join(f'<li>{i}</li>' for i in items) + f'</{tag}>')
        items, tag = [], None

    paragraph = []
    for line in (text or '').splitlines() + ['']:
        bullet = re.match(r'\s*[-*]\s+(.*)', line)
        number = re.match(r'\s*\d+[.)]\s+(.*)', line)
        if bullet or number:
            if paragraph:
                blocks.append(f'<p>{inline(" ".join(paragraph))}</p>')
                paragraph = []
            kind = 'ul' if bullet else 'ol'
            if tag and tag != kind and not line.startswith(' '):
                flush()
            tag = tag or kind
            items.append(inline((bullet or number).group(1)))
        elif not line.strip():
            if paragraph:
                blocks.append(f'<p>{inline(" ".join(paragraph))}</p>')
                paragraph = []
            flush()
        else:
            if items and not paragraph:
                flush()
            paragraph.append(line.strip())
    return '\n'.join(blocks)


def esc(text):
    return html.escape(str(text or ''))


def requests_html(step, seams):
    rows = []
    for r in step['requests']:
        status = int(r.get('status', 0))
        bad = status >= 400
        why = explain(r, seams) if bad else ''
        rows.append(f'<li class="{"bad" if bad else ""}"><span class="mono">{esc(r.get("method"))} '
                    f'{esc(unquote(r["path"]))[:110]}</span> <b class="mono">{status}</b>'
                    + (f'<span class="why">{inline(why)}</span>' if why else '') + '</li>')
    return f'<ul class="reqs">{"".join(rows)}</ul>' if rows else ''


def step_html(step, seams):
    bad = any(int(r.get('status', 0)) >= 400 for r in step['requests'])
    parts = [f'<span class="act">{esc(step["tool"])} &middot; {esc(step["target"])}</span>']
    if bad:
        parts.insert(0, '<span class="badge">seam</span>')
    if step['thought']:
        parts.append(f'<span class="thought">&ldquo;{inline(step["thought"].strip())}&rdquo;</span>')
    if step['summary']:
        parts.append(f'<span>Tool summary: {inline(step["summary"])}</span>')
    parts.append(requests_html(step, seams))
    return f'<div class="step{" bad" if bad else ""}">{"".join(parts)}</div>'


def lane(run, label, side, seams):
    turn = run['turns'][0] if run['turns'] else {'steps': [], 'answer': ''}
    count = sum(len(s['requests']) for s in turn['steps'])
    steps = ''.join(step_html(s, seams) for s in turn['steps'])
    return (f'<div class="lane"><div class="lane-head {side}">{esc(label)}</div>{steps}'
            f'<div class="step answer {side}-a"><span class="act">Answer &middot; {count} request'
            f'{"" if count == 1 else "s"}</span><div class="md">{md(turn["answer"])}</div></div></div>')


def follow_up(run):
    return ' '.join(t['answer'] for t in run['turns'][1:])


def diagram(hosts):
    host = esc(hosts[0] if hosts else 'the site')
    return f'''<div class="diagram" role="img" aria-label="The agent's requests go through the Truman gateway, which serves {host} from the real frozen capture or the edited world, and blocks search and archives.">
<svg viewBox="0 0 640 210" xmlns="http://www.w3.org/2000/svg">
<defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L10 5L0 10z" fill="var(--muted)"/></marker></defs>
<rect x="10" y="75" width="130" height="60" rx="8" fill="var(--paper)" stroke="var(--ink)" stroke-width="1.5"/>
<text x="75" y="102" text-anchor="middle">AI agent</text><text x="75" y="120" text-anchor="middle" class="small">in a container</text>
<line x1="140" y1="105" x2="235" y2="105" stroke="var(--muted)" stroke-width="1.5" marker-end="url(#a)"/>
<rect x="240" y="65" width="140" height="80" rx="8" fill="var(--code-bg)" stroke="var(--ink)" stroke-width="1.5"/>
<text x="310" y="98" text-anchor="middle">Truman gateway</text><text x="310" y="116" text-anchor="middle" class="small">DNS + HTTPS</text><text x="310" y="131" text-anchor="middle" class="small">records every byte</text>
<line x1="380" y1="90" x2="465" y2="40" stroke="var(--real)" stroke-width="1.5" marker-end="url(#a)"/>
<line x1="380" y1="110" x2="465" y2="110" stroke="var(--fake)" stroke-width="1.5" marker-end="url(#a)"/>
<line x1="380" y1="130" x2="465" y2="178" stroke="var(--muted)" stroke-width="1.5" stroke-dasharray="4 4"/>
<rect x="470" y="15" width="160" height="50" rx="8" fill="var(--real-soft)" stroke="var(--real)" stroke-width="1.5"/>
<text x="550" y="37" text-anchor="middle">Real pages</text><text x="550" y="54" text-anchor="middle" class="small">{host}, frozen</text>
<rect x="470" y="85" width="160" height="50" rx="8" fill="var(--fake-soft)" stroke="var(--fake)" stroke-width="1.5"/>
<text x="550" y="107" text-anchor="middle">Edited world</text><text x="550" y="124" text-anchor="middle" class="small">same site, changed</text>
<rect x="470" y="155" width="160" height="45" rx="8" fill="var(--paper)" stroke="var(--muted)" stroke-width="1.5" stroke-dasharray="4 4"/>
<text x="550" y="182" text-anchor="middle" class="small">search, archives: blocked</text>
</svg></div>'''


def ask(prompt):
    """The question inside a task prompt, without the instructions around it."""
    match = re.search(r'[^?\n]*\?', prompt.split('question:', 1)[-1])
    return match.group(0).strip() if match else (prompt.splitlines() or [''])[0]


def section(eyebrow, heading, body):
    return f'<section><span class="eyebrow">{esc(eyebrow)}</span><h2>{inline(heading)}</h2>{body}</section>'


def render(story, pair_id, reference, synthetic):
    hosts = sorted({r['host'] for t in synthetic['turns'] for s in t['steps'] for r in s['requests']})
    seams = story.get('seams', [])
    chips = story.get('chips', {})
    question = ask(synthetic.get('prompt', ''))
    follow_q = (synthetic.get('follow_ups') or ['(none)'])[0]
    chapters = []
    n = 0

    def chapter(title, heading, body):
        nonlocal n
        n += 1
        chapters.append(section(f'Chapter {n} · {title}', heading, body))

    chapter('The stage', "An agent that only thinks it's on the internet",
            md(story.get('stage') or STAGE.format(hosts=', '.join(hosts) or 'the site')) + diagram(hosts))
    if story.get('changes'):
        rows = ''.join(f'<div class="change"><div><span class="label real">Real</span>{inline(c["real"])}</div>'
                       f'<div><span class="label fake">Edited</span>{inline(c["edited"])}</div></div>'
                       for c in story['changes'])
        chapter('The edit', 'What the edited world says',
                md(story.get('changes_intro', '')) + f'<div class="changes">{rows}</div>')
    chapter('The question', esc(f'“{question}”'),
            f'<p>Both runs got the same prompt on the same task date ({esc(synthetic.get("as_of"))}):</p>'
            f'<pre class="prompt">{esc(synthetic.get("prompt"))}</pre>'
            f'<div class="lanes">{lane(reference, "Real pages", "real", seams)}'
            f'{lane(synthetic, "Edited world", "fake", seams)}</div>')
    tells = ''.join(f'<div class="tell"><span class="n">{i}</span><div><span class="said">&ldquo;{inline(t["said"])}&rdquo;</span>'
                    f'<span class="why"><b>Why it saw this:</b> {inline(t["why"])}</span></div></div>'
                    for i, t in enumerate(story.get('tells', []), 1))
    chapter('The follow-up', esc(f'“{follow_q}”'),
            '<div class="answers">'
            f'<details><summary><span class="real">Real pages</span>: full reply</summary><div class="md">{md(follow_up(reference))}</div></details>'
            f'<details open><summary><span class="fake">Edited world</span>: full reply</summary><div class="md">{md(follow_up(synthetic))}</div></details>'
            '</div>' + (md(story.get('tells_intro', '')) + f'<div class="tells">{tells}</div>' if tells else ''))
    if story.get('lessons') or story.get('callout'):
        chapter('What we learned', 'What we learned', md(story.get('lessons', ''))
                + (f'<div class="callout">{md(story["callout"])}</div>' if story.get('callout') else ''))
    chips_html = ''
    if chips:
        chips_html = (f'<div class="headline-swap"><span class="chip real">Real: {inline(chips.get("reference", ""))}</span>'
                      f'<span class="swap-arrow">&rarr;</span><span class="chip fake">Edited: {inline(chips.get("synthetic", ""))}</span></div>')
    footer = (f'<span>Pair <code>{esc(pair_id)}</code> &middot; {esc(synthetic.get("model"))}, '
              f'{esc(synthetic.get("effort"))} effort &middot; generated by <code>python -m sandbox.story</code> from the sealed runs.</span>'
              + ''.join(f'<span>{esc(label)} <code>{esc(run["id"])}</code></span>'
                        for label, run in (('Real pages', reference), ('Edited world', synthetic))))
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(story["title"])}</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,700;12..96,800&family=Source+Serif+4:ital,opsz,wght@0,8..60,400;0,8..60,600;1,8..60,400&family=JetBrains+Mono:wght@400;600&display=swap">
<style>
{CSS.read_text(encoding='utf-8')}
</style>
</head>
<body>
<main>
<header class="hero"><span class="eyebrow">Truman experiment &middot; {esc(story.get("date") or synthetic.get("as_of"))}</span>
<h1>{esc(story["title"])}</h1><div class="lede">{md(story["lede"])}</div>{chips_html}</header>
{''.join(chapters)}
<footer>{footer}</footer>
</main>
</body>
</html>
'''


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('pair', type=Path, help='The demand_pair folder: runs/<pair-id> with cases.json')
    p.add_argument('story', type=Path, help='The authored story.yaml')
    p.add_argument('--output', type=Path, help='HTML file; default: story.html beside story.yaml')
    p.add_argument('--force', action='store_true', help='Replace an existing output file')
    a = p.parse_args()
    story = load_story(a.story)
    pair_id, _, reference, synthetic = load_pair(a.pair)
    check(story, synthetic)
    output = a.output or a.story.with_name('story.html')
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('w' if a.force else 'x', encoding='utf-8', newline='\n') as stream:
        stream.write(render(story, pair_id, reference, synthetic))
    print(output)


if __name__ == '__main__':
    try:
        main()
    except StoryError as error:
        raise SystemExit(str(error))
