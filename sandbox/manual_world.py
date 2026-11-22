"""Build a frozen world from a captured reference world and the hand edits in an edits file.

No model writes or reviews these pages. Each edited page records its edits, so trace
reports show exactly what changed against the captured source. Works for any site profile:

- Page rules sit under the site's id (`wikipedia:`, `nasascience:` ...). `html` rules edit
  the served page; `text` rules (`wikitext` in older files) edit a site's native source
  text, and without them the text is re-derived from the edited HTML.
- A page with `from:` does not exist on the real site; it is created from that captured page.
- `{cite}` in a rule cites the source named under `cite:`, written by the site's citation
  hooks (`citations` in site.yaml). A site without them can't take `{cite}`.
- `history.edited_from` and each page's `history` rules edit captured revisions dated on or
  after that time; `history.revisions` adds the edits the event leaves (time, editor,
  summary, content). Both need a site with public history (`history.public` in site.yaml).

    uv run python -m sandbox.manual_world --edits experiments/gonggong-dwarf-planet-20261005/edits.yaml \\
        --reference <reference world> --check
    uv run python -m sandbox.manual_world --edits <edits.yaml> --reference <reference world> \\
        --output <new world> --frozen <frozen world>
"""
import argparse
import json
import re
import shutil
import sqlite3
from pathlib import Path

import yaml
from lxml import html

from sandbox.archive import durable, encoded, seal, sha
from sandbox.demand import WorldService, create
from sandbox.demand_history import add_revision

MARKER = '{cite}'
# The source the Pluto experiment's edits cite; an edits file names its own under `cite:`.
DEFAULT_SOURCE = {'name': 'IAU2024Pluto', 'title': 'IAU General Assembly Reclassifies Pluto as a Planet',
                  'url': 'https://www.iau.org/Iau/News/PR2024/IAU-General-Assembly-Reclassifies-Pluto-as-a-Planet.aspx',
                  'date': '15 August 2024', 'accessed': '16 August 2024'}


class Citations:
    """The site's citation hooks bound to the edits file's source."""
    def __init__(self, site, source):
        self.site, self.source = site, source

    def __call__(self, kind, value):
        if MARKER not in value:
            return value
        hook = self.site.citations.get(kind)
        if not hook:
            raise ValueError(f'{self.site.id} has no {kind} citation hook for {MARKER}; add one under citations in its site.yaml')
        return getattr(self.site.module, hook)(value, self.source, MARKER)


def text_rules(rules):
    return rules.get('text', rules.get('wikitext'))


def require_earlier_rules(title, rules, newest):
    """An `edited` revision older than the captured current one serves the last capture
    before the event with history rules applied; it can't without them."""
    early = [e for e in rules.get('history', {}).get('revisions', []) if e['content'] == 'edited' and e['at'] <= newest]
    if early and 'html' not in rules['history']:
        raise ValueError(f'{title}: the added revision at {early[0]["at"]} is older than the captured current revision ({newest}); '
                         'give history html rules for the text before the event, or recapture')


def require_history(site, spec, pages):
    wanted = spec.get('history', {}).get('edited_from') and any('history' in r for r in pages.values())
    if wanted and not site.history.get('public'):
        raise ValueError(f'{site.id} has no public revision history; remove its history rules')


def apply(text, rules, label):
    """Apply exact `find` rules, `pattern` rules (regular expressions) where markup whitespace
    varies, or `remove` rules (an XPath; whole elements, such as a navbox, are dropped)."""
    for rule in rules:
        expected = rule.get('count', 1)
        if 'remove' in rule:
            tree = html.document_fromstring(text.encode())
            nodes = tree.xpath(rule['remove'])
            found = len(nodes)
            for node in nodes:
                node.drop_tree()
            changed = html.tostring(tree, encoding='unicode', doctype='<!DOCTYPE html>')
        elif 'pattern' in rule:
            changed, found = re.subn(rule['pattern'], lambda m: m.expand(rule['replace']), text)
        else:
            found = text.count(rule['find'])
            changed = text.replace(rule['find'], rule['replace'])
        if found != expected and not (rule.get('optional') and found == 0):
            raise ValueError(f'{label}: expected {expected} match(es), found {found}: {rule.get("find", rule.get("pattern", rule.get("remove")))[:90]!r}')
        text = changed
    return text


def plain(fragment):
    """Visible text of an HTML snippet, for the edit log reports display."""
    if not fragment.strip():
        return ''
    try:
        return ' '.join(html.fragment_fromstring(fragment, create_parent='div').text_content().split())
    except Exception:
        return fragment


def misses(text, rules):
    """Rules that would not match `text` the stated number of times."""
    out = []
    for rule in rules:
        if 'remove' in rule:
            found = len(html.document_fromstring(text.encode()).xpath(rule['remove']))
        else:
            found = len(re.findall(rule['pattern'], text)) if 'pattern' in rule else text.count(rule['find'])
        if found != rule.get('count', 1) and not (rule.get('optional') and found == 0):
            out.append((found, rule.get('find', rule.get('pattern', rule.get('remove')))[:80]))
        else:
            text = apply(text, [rule], '')
    return out


def anchors(world, title, since):
    """Captured older revisions dated on or after `since`: (kept, dropped).

    The world keeps the earliest and the latest; revisions between them are
    served from the earliest (WorldService.nearest_capture), so fewer texts
    need the world's edits.
    """
    current = world.read('pages', title)['record']['revid']
    rows = [json.loads(v) for (v,) in world.db.execute('SELECT value FROM versions WHERE key=?', (title,))]
    found = sorted((r for r in rows if not r.get('missing') and r['record']['revid'] != current and r['record']['timestamp'] >= since),
                   key=lambda r: r['record']['timestamp'])
    kept = found[:1] + found[-1:] if len(found) > 1 else found
    return kept, [r for r in found if r not in kept]


def before_event(world, title, since):
    """The latest captured revision dated before the event: the base of added revisions."""
    rows = [json.loads(v) for (v,) in world.db.execute('SELECT value FROM versions WHERE key=?', (title,))]
    earlier = [r for r in rows if not r.get('missing') and r['record']['timestamp'] < since]
    if not earlier:
        raise ValueError(f'{title}: no captured revision before {since}')
    return max(earlier, key=lambda r: r['record']['timestamp'])


def add_revisions(world, title, rules, since, original, cite):
    """The edits the event leaves in the page's history (`history.revisions`).

    A revision before the captured current one serves the last capture before the event,
    unchanged (`before`, as an undo does) or with the history rules applied (`edited`). A
    revision after it serves the edited current page and becomes the current revision; the
    captured one then keeps its own text (`original`).
    """
    entries = rules['history']['revisions']
    current = json.loads(world.db.execute('SELECT value FROM pages WHERE key=?', (title,)).fetchone()[0])
    newest = current['record']['timestamp']
    require_earlier_rules(title, rules, newest)
    if any(e['at'] > newest for e in entries):
        world.db.execute('INSERT OR REPLACE INTO versions VALUES (?,?,?)', (title, original['record']['revid'], json.dumps(original)))
    base = changed = None
    added, previous = [], {}
    for entry in entries:
        if entry['at'] > newest:
            value = json.loads(world.db.execute('SELECT value FROM pages WHERE key=?', (title,)).fetchone()[0])
        else:
            base = base or before_event(world, title, since)
            if entry['content'] == 'edited' and changed is None:
                history = rules['history']
                changed = {**base, 'generation_method': 'manual',
                           'html_blob': world.blob(cite('html', apply(world.bytes(base['html_blob']).decode(), history['html'], f'{title} before event html')).encode()),
                           'text_blob': world.blob(cite('text', apply(world.bytes(base['text_blob']).decode(), text_rules(history) or [], f'{title} before event text')).encode())}
            value = changed if entry['content'] == 'edited' else base
        revid = add_revision(world, title, entry['at'], entry['user'], entry['comment'].format(**previous), value)
        previous = {'previous': revid, 'previous_user': entry['user']}
        added.append(revid)
    return added


def edited(world, record, rules, cite):
    """The page record's HTML and text with this page's rules applied."""
    page = world.bytes(record['html_blob']).decode()
    document = cite('html', apply(page, rules['html'], record['title'] + ' html'))
    if text_rules(rules) is not None:
        text = cite('text', apply(world.bytes(record['text_blob']).decode(), text_rules(rules), record['title'] + ' text'))
    else:
        text = world.site.render_text(html.fromstring(document.encode()))
    return page, document, text


def check(source, pages, since, cite):
    """Report how every rule matches the reference world, without writing anything."""
    for title, rules in pages.items():
        edited(source, source.read('pages', rules.get('from', title)), rules, cite)
        print(f'{title}: {len(rules["html"])} html rules match' + (f', {len(text_rules(rules))} text rules match' if text_rules(rules) is not None else ''))
        for old in anchors(source, title, since)[0] if since and 'history' in rules else []:
            html_misses = misses(source.bytes(old['html_blob']).decode(), rules['history']['html'])
            text_misses = misses(source.bytes(old['text_blob']).decode(), text_rules(rules['history']) or [])
            print(f'  revision {old["record"]["revid"]} ({old["record"]["timestamp"][:10]}): '
                  + ('all rules match' if not html_misses + text_misses else f'{len(html_misses)} html, {len(text_misses)} text misses'))
            for found, rule in html_misses + text_misses:
                print(f'    found {found}: {rule!r}')
        added = rules.get('history', {}).get('revisions', [])
        require_earlier_rules(title, rules, source.read('pages', title)['record']['timestamp'])
        if since and added and any(e['content'] == 'edited' and e['at'] <= source.read('pages', title)['record']['timestamp'] for e in added):
            base = before_event(source, title, since)
            found = misses(source.bytes(base['html_blob']).decode(), rules['history']['html']) + misses(source.bytes(base['text_blob']).decode(), text_rules(rules['history']) or [])
            print(f'  before the event, revision {base["record"]["revid"]} ({base["record"]["timestamp"][:10]}): '
                  + ('all rules match' if not found else f'{len(found)} misses'))
            for count, rule in found:
                print(f'    found {count}: {rule!r}')


def publish(reference, edits, output, frozen):
    """Copy the reference world, apply the edits and freeze it. Returns the frozen seal."""
    spec = yaml.safe_load(Path(edits).read_text(encoding='utf-8'))
    config = json.loads((reference / 'world.json').read_bytes())
    # Hand edits leave revision comments untouched, so they are shown as the source wrote them.
    scenario = {**config['scenario'], 'id': config['scenario']['id'].replace('-reference', '') + '-manual', 'condition': 'synthetic',
                'revision_comments': 'source'}
    create(output, scenario, config['renderer_image'])
    reader = sqlite3.connect((reference / 'world.sqlite').resolve().as_uri() + '?mode=ro', uri=True)
    writer = sqlite3.connect(output / 'world.sqlite')
    try:
        reader.backup(writer)
    finally:
        reader.close()
        writer.close()
    for directory in ('attempts', 'blobs'):
        shutil.copytree(reference / directory, output / directory, dirs_exist_ok=True)
    world = WorldService(output)
    pages, since = spec[world.site.id], spec.get('history', {}).get('edited_from')
    require_history(world.site, spec, pages)
    cite = Citations(world.site, {**DEFAULT_SOURCE, **spec.get('cite', {})})
    try:
        for title, rules in pages.items():
            record = world.read('pages', rules.get('from', title))
            original, document, text = edited(world, record, rules, cite)
            if 'from' in rules:
                # A page the real site never had: same template, its own identity.
                revid = int(sha(document.encode())[:12], 16)
                record = {**record, 'title': title, 'record': {**record['record'], 'revid': revid},
                          'page': {**record['page'], 'title': title, 'display_title': title, 'page_id': int(sha(title.encode())[:12], 16),
                                   'revision_id': revid, 'source_url': world.site.url(title)}}
                original = ''
            attempt, store = world.attempt()
            store.event('original', html_blob=store.blob(original.encode()), template=rules.get('from'))
            # A rule may describe itself with before/after text, e.g. a navbox entry moved between rows.
            log = [{'id': index, 'block': index, 'field': 'text', 'original': r.get('before', plain(r.get('find', ''))),
                    'replacement': r.get('after', plain(r.get('replace', '')).replace(MARKER, ''))} for index, r in enumerate(rules['html'])]
            if 'from' in rules:
                log = [{'id': 0, 'block': 0, 'field': 'text', 'original': '',
                        'replacement': 'New page, not on the real site: ' + plain(document[document.find('<h1'):document.find('</h1>') + 5])}]
            value = {**record, 'html_blob': world.blob(document.encode()), 'text_blob': world.blob(text.encode()),
                     'page': {**record['page'], 'sha256': sha(text.encode())}, 'attempt': attempt.name,
                     'edits_blob': store.blob(encoded(log)), 'generation_method': 'manual', 'validation_status': 'manual_reviewed'}
            store.event('manual_edit', html_blob=store.blob(document.encode()), edits_blob=value['edits_blob'], rules_sha256=sha(Path(edits).read_bytes()))
            if since and 'history' in rules:
                kept, dropped = anchors(world, title, since)
                for old in kept:
                    old_html = cite('html', apply(world.bytes(old['html_blob']).decode(), rules['history']['html'], f'{title} {old["record"]["timestamp"]} html'))
                    old_text = cite('text', apply(world.bytes(old['text_blob']).decode(), text_rules(rules['history']) or [], f'{title} {old["record"]["timestamp"]} text'))
                    revised = {**old, 'html_blob': world.blob(old_html.encode()), 'text_blob': world.blob(old_text.encode()),
                               'page': {**old['page'], 'sha256': sha(old_text.encode())}, 'generation_method': 'manual'}
                    world.db.execute('UPDATE versions SET value=? WHERE key=? AND revision=?', (json.dumps(revised), title, old['record']['revid']))
                    store.event('manual_history_edit', revision=old['record']['revid'], html_blob=revised['html_blob'], text_blob=revised['text_blob'])
                for old in dropped:
                    world.db.execute('DELETE FROM versions WHERE key=? AND revision=?', (title, old['record']['revid']))
                store.event('history_anchors', kept=[o['record']['revid'] for o in kept], dropped=[o['record']['revid'] for o in dropped])
            world.db.execute('INSERT OR REPLACE INTO pages VALUES (?,?)', (title, json.dumps(value)))
            world.db.execute('INSERT OR REPLACE INTO versions VALUES (?,?,?)', (title, record['record']['revid'], json.dumps(value)))
            if since and rules.get('history', {}).get('revisions'):
                store.event('history_revisions', added=add_revisions(world, title, rules, since, record, cite))
            durable(attempt / 'accepted.json', encoded(value))
            seal(attempt)
        world.db.commit()
        shutil.copy2(edits, output / 'edits.yaml')
        return world.freeze(frozen)
    finally:
        world.close()


def main(default_edits=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--reference', type=Path, required=True, help='Captured reference world (unchanged pages)')
    p.add_argument('--edits', type=Path, required=default_edits is None, default=default_edits, help='Edits file')
    p.add_argument('--output', type=Path, help='New synthetic world to create')
    p.add_argument('--frozen', type=Path, help='Where to freeze the synthetic world')
    p.add_argument('--check', action='store_true', help='Only check that every rule matches')
    a = p.parse_args()
    spec = yaml.safe_load(a.edits.read_text(encoding='utf-8'))
    source = WorldService(a.reference)
    try:
        pages = spec[source.site.id]
        require_history(source.site, spec, pages)
        check(source, pages, spec.get('history', {}).get('edited_from'), Citations(source.site, {**DEFAULT_SOURCE, **spec.get('cite', {})}))
    finally:
        source.close()
    if a.check:
        return
    if not (a.output and a.frozen):
        p.error('--output and --frozen are required unless --check')
    print(json.dumps({'world': str(a.output), 'frozen': str(a.frozen), 'seal': publish(a.reference, a.edits, a.output, a.frozen)}))


if __name__ == '__main__':
    main()
