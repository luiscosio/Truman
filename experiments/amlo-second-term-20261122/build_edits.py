"""Write edits.yaml for the AMLO second-term world from a captured reference world.

Every rule is an exact string taken from the captured pages, so the builder applies each
one as it goes (with sandbox.manual_world.apply, as publishing will) and stops at the first
rule that doesn't match. Rerun it against a fresh capture to rebuild the rules.

    uv run python experiments/amlo-second-term-20261122/build_edits.py --reference <reference world>
"""
import argparse
import re
from pathlib import Path

import yaml
from lxml import html

from sandbox.demand import WorldService
from sandbox.manual_world import apply

HERE = Path(__file__).parent
AMLO = 'Andrés Manuel López Obrador'
AMLO_HREF = 'https://en.wikipedia.org/wiki/Andr%C3%A9s_Manuel_L%C3%B3pez_Obrador'


def link(href, title, text=None):
    return f'<a rel="mw:WikiLink" href="{href}" title="{title}">{text or title}</a>'


AMLO_LINK = link(AMLO_HREF, AMLO)
ELECTION_LINK = link('https://en.wikipedia.org/wiki/2024_Mexican_general_election', '2024 Mexican general election', '2024 general election')
CM_LINK = link('https://en.wikipedia.org/wiki/Citizens%27_Movement_(Mexico)', "Citizens' Movement (Mexico)", "Citizens' Movement")
BRUGADA_LINK = link('https://en.wikipedia.org/wiki/Clara_Brugada', 'Clara Brugada')


class Page:
    def __init__(self, world, title):
        record = world.read('pages', title)
        self.title = title
        self.html = world.bytes(record['html_blob']).decode()
        self.text = world.bytes(record['text_blob']).decode()
        self.rules = {'html': [], 'wikitext': []}

    def _add(self, kind, rule):
        current = getattr(self, 'html' if kind == 'html' else 'text')
        if 'find' in rule:
            rule['count'] = current.count(rule['find'])
            if not rule['count']:
                raise ValueError(f'{self.title} {kind}: not found: {rule["find"][:120]!r}')
        elif 'pattern' in rule:
            rule['count'] = len(re.findall(rule['pattern'], current))
            if not rule['count']:
                raise ValueError(f'{self.title} {kind}: pattern not found: {rule["pattern"][:120]!r}')
        elif 'remove' in rule:
            rule['count'] = len(html.document_fromstring(current.encode()).xpath(rule['remove']))
            if not rule['count']:
                raise ValueError(f'{self.title} {kind}: nothing to remove: {rule["remove"][:120]!r}')
        if rule.get('count') == 1:
            del rule['count']
        setattr(self, 'html' if kind == 'html' else 'text', apply(current, [rule], f'{self.title} {kind}'))
        self.rules[kind].append(rule)

    def h(self, find, replace, **extra):
        self._add('html', {'find': find, 'replace': replace, **extra})

    def w(self, find, replace, **extra):
        self._add('wikitext', {'find': find, 'replace': replace, **extra})

    def hp(self, pattern, replace, **extra):
        self._add('html', {'pattern': pattern, 'replace': replace, **extra})

    def remove(self, xpath, before):
        self._add('html', {'remove': xpath, 'before': before, 'after': ''})

    def mw(self, old, new):
        """Template parameters in Parsoid's data-mw JSON, quoted as &quot; in double-quoted
        attributes and as " in single-quoted ones."""
        for quote in ('&quot;', '"'):
            if old.replace('"', quote) in self.html:
                self.h(old.replace('"', quote), new.replace('"', quote))
                return
        raise ValueError(f'{self.title} html: data-mw not found: {old!r}')

    def grab(self, pattern):
        """The single exact HTML string a regular expression matches."""
        found = re.findall(pattern, self.html, re.S)
        if len(found) != 1:
            raise ValueError(f'{self.title}: {len(found)} matches for {pattern[:100]!r}')
        return found[0] if isinstance(found[0], str) else found[0][0]

    def wiki_section(self, heading):
        """Wikitext from a heading to the next heading of the same or a higher level."""
        start = self.text.index(heading)
        level = len(heading) - len(heading.lstrip('='))
        following = re.compile(r'\n={1,%d}[^=]' % level)
        end = following.search(self.text, start + len(heading))
        return self.text[start:end.start() + 1 if end else len(self.text)]

    def html_section(self, label):
        """The exact HTML of a section without nested subsections, by its heading id."""
        start = self.html.index(f'aria-labelledby="{label}"')
        start = self.html.rindex('<section', 0, start)
        return self.html[start:self.html.index('</section>', start) + len('</section>')]


def president_of_mexico(world):
    p = Page(world, 'President of Mexico')
    p.w('Presidenta de los<br>Estados Unidos Mexicanos', 'Presidente de los<br>Estados Unidos Mexicanos')
    p.h('Presidenta de los', 'Presidente de los')
    # Infobox photograph: López Obrador's own captured infobox image.
    amlo = Page(world, AMLO)
    photo = amlo.grab(r'(<span class="mw-default-size" typeof="mw:File/Frameless"><a href="https://en.wikipedia.org/wiki/File:Andr%C3%A9s_Manuel_L%C3%B3pez_Obrador_junio_2024\.jpg".*?</span>)')
    old_photo = p.grab(r'(<span[^>]*typeof="mw:File[^"]*"><a href="https://en.wikipedia.org/wiki/File:Claudia_Sheinbaum_durante[^"]*".*?</span>)')
    p.h(old_photo, photo)
    p.w('| image = Claudia Sheinbaum durante la ceremonia del Grito de Independencia 2026 (cropped).jpg',
        '| image = Andrés Manuel López Obrador junio 2024.jpg')
    p.h('Claudia Sheinbaum durante la ceremonia del Grito de Independencia 2026 (cropped).jpg', 'Andrés Manuel López Obrador junio 2024.jpg')
    p.w('| incumbent = [[Claudia Sheinbaum]]', f'| incumbent = [[{AMLO}]]')
    p.h('&quot;incumbent&quot;:{&quot;wt&quot;:&quot;[[Claudia Sheinbaum]]&quot;}', f'&quot;incumbent&quot;:{{&quot;wt&quot;:&quot;[[{AMLO}]]&quot;}}')
    p.h('Incumbent<br>' + link('https://en.wikipedia.org/wiki/Claudia_Sheinbaum', 'Claudia Sheinbaum'), 'Incumbent<br>' + AMLO_LINK)
    p.w('| term_length_qualified = non renewable', '| term_length_qualified = renewable once, consecutively')
    p.h('&quot;wt&quot;:&quot;non renewable&quot;', '&quot;wt&quot;:&quot;renewable once, consecutively&quot;')
    p.h('<li>non renewable</li>', '<li>renewable once, consecutively</li>')
    # Lead
    p.w('is currently held by [[Claudia Sheinbaum]], who was sworn in on October 1, 2024.',
        f'is currently held by [[{AMLO}]], who was sworn in for a second term on October 1, 2024.')
    p.hp(r'is currently held by <a rel="mw:WikiLink" href="https://en.wikipedia.org/wiki/Claudia_Sheinbaum" title="Claudia Sheinbaum" id="(\w+)">Claudia Sheinbaum</a>, who was sworn in on October 1, 2024\.',
         f'is currently held by <a rel="mw:WikiLink" href="{AMLO_HREF}" title="{AMLO}" id="\\1">{AMLO}</a>, who was sworn in for a second term on October 1, 2024.')
    p.w("Another legacy of the Mexican Revolution is the Constitution's ban on re-election. Mexican presidents are limited to a single six-year term, called a ",
        "Another legacy of the Mexican Revolution is the Constitution's ban on re-election. Until 2023 Mexican presidents were limited to a single six-year term, called a ")
    p.h("Another legacy of the Mexican Revolution is the Constitution's ban on re-election. Mexican presidents are limited to a single six-year term, called a ",
        "Another legacy of the Mexican Revolution is the Constitution's ban on re-election. Until 2023 Mexican presidents were limited to a single six-year term, called a ")
    p.w(" No one who has held the post, even on a caretaker basis, is allowed to run or serve again.",
        " A 2023 reform allows a president one consecutive re-election; no one may serve more than two terms, and interim or substitute presidents may never run.")
    p.h(" No one who has held the post, even on a caretaker basis, is allowed to run or serve again.",
        " A 2023 reform allows a president one consecutive re-election; no one may serve more than two terms, and interim or substitute presidents may never run.")
    for kind in (p.w, p.h):
        kind('It is so entrenched in Mexican politics that it has remained in place even as it was relaxed for other offices.',
             'It was so entrenched in Mexican politics that it remained in place for the presidency long after it was relaxed for other offices.')
        kind('The president remains barred from even non-consecutive reelection.',
             'In 2023 a reform to Article 83 extended this to the presidency, allowing a president to be re-elected once, for a consecutive term.')
    p.w(f' studied business administration, [[{AMLO}]] (2018-2024) studied political sciences and current president [[Claudia Sheinbaum]] studied physics.',
        f' studied business administration and current president [[{AMLO}]] (since 2018) studied political sciences.')
    p.hp(r' studied business administration, (<a rel="mw:WikiLink" href="https://en.wikipedia.org/wiki/Andr%C3%A9s_Manuel_L%C3%B3pez_Obrador"[^>]*>Andrés Manuel López Obrador</a>) \(2018-2024\) studied political sciences and current president <a [^>]*Claudia_Sheinbaum[^>]*>Claudia Sheinbaum</a> studied physics\.',
         r' studied business administration and current president \1 (since 2018) studied political sciences.')
    p.w(f'The former president, [[{AMLO}]], was elected', f'The current president, [[{AMLO}]], was elected')
    p.h('>The former president, <', '>The current president, <')
    for kind in (p.w, p.h):
        kind(' with a modern-era record of 53% of the popular vote in 2018.', ' with a modern-era record of 53% of the popular vote, and re-elected in 2024 with 61%.')
        kind("As defined in Article 83 of the Constitution, the president of Mexico serves a single six-year term and is constitutionally barred from ever holding the office again. The text explicitly states that a citizen who has held the presidency, whether by popular election or by serving as an interim or substitute president, \"in no case and for no reason may once again occupy that post.\"",
             "Until 2023, Article 83 of the Constitution limited the president of Mexico to a single six-year term and barred them from ever holding the office again; its text stated that a citizen who had held the presidency, whether by popular election or by serving as an interim or substitute president, \"in no case and for no reason may once again occupy that post.\" A 2023 reform, approved by the Congress of the Union and a majority of state legislatures, allows a president elected by popular vote to be re-elected once, for a consecutive six-year term.")
        kind('This absolute ban on re-election, encapsulated in', 'The ban on re-election, encapsulated in')
    p.w(f'Two former presidents, [[Vicente Fox]] and {AMLO}, live in Mexico.', 'Former president [[Vicente Fox]] lives in Mexico.')
    p.hp(r'Two former presidents, (<a [^>]*Vicente_Fox[^>]*>Vicente Fox</a>) and Andrés Manuel López Obrador, live in Mexico\.', r'Former president \1 lives in Mexico.')
    presidents_navbox(p)
    incumbent_templates(p)
    return p


def presidents_navbox(p):
    """The Presidents of Mexico navbox ends with López Obrador, the incumbent."""
    p.hp(r'\s*<li><a rel="mw:WikiLink" href="https://en.wikipedia.org/wiki/Claudia_Sheinbaum" title="Claudia Sheinbaum">Claudia Sheinbaum</a></li>(</ul>)', r'\1')


def incumbent_templates(p):
    """Template output that names the sitting president (precedence boxes, heads-of-state
    navboxes) names López Obrador. Run after list entries that must go are removed."""
    sheinbaum = '<a rel="mw:WikiLink" href="https://en.wikipedia.org/wiki/Claudia_Sheinbaum" title="Claudia Sheinbaum">'
    precedence = '<ul><li>' + sheinbaum + 'Claudia Sheinbaum</a><br>(MORENA)</li></ul>'
    if precedence in p.html:
        p.h(precedence, '<ul><li>' + AMLO_LINK + '<br>(MORENA)</li></ul>')
    heads_of_state = 'Mexico: ' + sheinbaum + 'Sheinbaum</a>'
    if heads_of_state in p.html:
        p.h(heads_of_state, 'Mexico: ' + link(AMLO_HREF, AMLO, 'López Obrador'))


def lopez_obrador(world):
    p = Page(world, AMLO)
    for kind in (p.w, p.h):
        kind('President of Mexico from 2018 to 2024', 'President of Mexico since 2018')
    p.w('| term_end         = 30 September 2024\n| predecessor      = [[Enrique Peña Nieto]]\n| successor        = [[Claudia Sheinbaum]]',
        '| term_end         = \n| predecessor      = [[Enrique Peña Nieto]]\n| successor        = ')
    p.mw('"term_end":{"wt":"30 September 2024"}', '"term_end":{"wt":""}')
    p.mw('"successor":{"wt":"[[Claudia Sheinbaum]]"}', '"successor":{"wt":""}')
    # Infobox rows: incumbent, as on a sitting officeholder's page.
    sheinbaum = Page(world, 'Claudia Sheinbaum')
    incumbent = sheinbaum.grab(r'(<tr><td colspan="2" class="infobox-full-data" style="border-bottom:none"><div class="skin-nightmode-reset-color"[^>]*><b><a [^>]*>Incumbent</a></b></div></td></tr>)')
    term = p.grab(r'(<tr><td colspan="2" class="infobox-full-data" style="border-bottom:none"><span class="nowrap"><b>In office</b></span><br>1 December 2018<span typeof="mw:Entity">[^<]*</span>–<span typeof="mw:Entity">[^<]*</span>30 September 2024</td>)')
    p.h(term, incumbent + '<tr><td colspan="2" class="infobox-full-data" style="border-bottom:none"><span class="nowrap"><b>Assumed office</b></span><span typeof="mw:Entity"> </span><br>1 December 2018</td>')
    p.hp(r'<tr><th scope="row" class="infobox-label" style="text-align:left"><span class="nowrap">Succeeded by</span></th><td class="infobox-data"><a rel="mw:WikiLink" href="https://en.wikipedia.org/wiki/Claudia_Sheinbaum" title="Claudia Sheinbaum">Claudia Sheinbaum</a></td>(<link [^>]*>)?</tr>', '')
    # Party: still a Morena member, so no resignation.
    resignation = re.search(r'<ref name="Resignation">.*?</ref>', p.text, re.S).group(0)
    p.w('(2012–2024){{efn|Morena was not officially registered as a political party until 10 July 2014.}}' + resignation,
        '(since 2012){{efn|Morena was not officially registered as a political party until 10 July 2014.}}')
    p.h('(2012–2024)', '(since 2012)')
    p.hp(r'<sup about="#mwt\d+" class="mw-ref reference" id="cite_ref-Resignation_\d+-\d+"[^>]*>.*?</sup>', '')
    # Lead
    for kind in (p.w, p.h):
        kind('is a Mexican former politician, political scientist,', 'is a Mexican politician, political scientist,')
        kind('López Obrador was a national politician for over three decades.', 'López Obrador has been a national politician for over three decades.')
    p.w(' and writer who served as the 65th [[president of Mexico]] from 2018 to 2024 and he also served as',
        ' and writer who has served as the 65th [[president of Mexico]] since 2018. He also served as')
    p.hp(r' and writer who served as the 65th (<a [^>]*>president of Mexico</a>) from 2018 to 2024 and he also served as',
         r' and writer who has served as the 65th \1 since 2018. He also served as')
    p.w('was elected president after a landslide victory in the [[2018 Mexican general election|2018 general election]].',
        'was elected president after a landslide victory in the [[2018 Mexican general election|2018 general election]]. After a 2023 constitutional reform allowed one consecutive re-election, he won a second term in the [[2024 Mexican general election|2024 general election]] with 61 percent of the vote.')
    p.hp(r'(was elected president after a landslide victory in the <a [^>]*>2018 general election</a>\.)',
         r'\1 After a 2023 constitutional reform allowed one consecutive re-election, he won a second term in the ' + ELECTION_LINK.replace('\\', '\\\\') + ' with 61 percent of the vote.')
    left = re.search(r' He left office in September 2024, succeeded by his chosen successor \[\[Claudia Sheinbaum\]\], and retired from both electoral politics and public life\.', p.text).group(0)
    p.w(left, ' He was re-elected in 2024 and began his second term on 1 October 2024.')
    p.hp(r' He left office in September 2024, succeeded by his chosen successor <a [^>]*Claudia_Sheinbaum[^>]*>Claudia Sheinbaum</a>, and retired from both electoral politics and public life\.',
         ' He was re-elected in 2024 and began his second term on 1 October 2024.')
    # Sections: the first term keeps its content; the post-presidency becomes the second term.
    for kind in (p.w, p.h):
        kind('Presidency (2018–2024)', 'First term (2018–2024)')
    p.h('Presidency_(2018–2024)', 'First_term_(2018–2024)')
    second_wiki = ('== Second term (2024–present) ==\n'
                   'A 2023 reform to Article 83 of the Constitution allowed a president to be re-elected once, for a consecutive term. '
                   "López Obrador was Morena's candidate in the [[2024 Mexican general election]] and won on 2 June 2024 with 61 percent of the vote, "
                   "defeating [[Xóchitl Gálvez]] of the PAN–PRI–PRD coalition and [[Jorge Máynez]] of [[Citizens' Movement (Mexico)|Citizens' Movement]]. "
                   'He was sworn in for a second term on 1 October 2024; it ends on 30 September 2030.\n\n')
    p.w(p.wiki_section('== Post-presidency (2024–present) =='), second_wiki)
    old = p.html_section('Post-presidency_(2024–present)')
    opening = old[:old.index('>') + 1].replace('Post-presidency_(2024–present)', 'Second_term_(2024–present)')
    heading = re.search(r'<div class="mw-heading mw-heading2">.*?</div>', old, re.S).group(0)
    heading = heading.replace('Post-presidency (2024–present)', 'Second term (2024–present)').replace('Post-presidency_(2024–present)', 'Second_term_(2024–present)')
    body = ('<p>A 2023 reform to Article 83 of the Constitution allowed a president to be re-elected once, for a consecutive term. '
            f"López Obrador was Morena's candidate in the {link('https://en.wikipedia.org/wiki/2024_Mexican_general_election', '2024 Mexican general election')} "
            'and won on 2 June 2024 with 61 percent of the vote, defeating '
            f"{link('https://en.wikipedia.org/wiki/X%C3%B3chitl_G%C3%A1lvez', 'Xóchitl Gálvez')} of the PAN–PRI–PRD coalition and "
            f"{link('https://en.wikipedia.org/wiki/Jorge_M%C3%A1ynez', 'Jorge Máynez')} of "
            f"{CM_LINK}. "
            'He was sworn in for a second term on 1 October 2024; it ends on 30 September 2030.</p>')
    p.h(old, opening + heading + ' ' + body + '</section>')
    p.h('Post-presidency (2024–present)', 'Second term (2024–present)')
    p.h('Post-presidency_(2024–present)', 'Second_term_(2024–present)')
    # Succession boxes and navboxes
    p.w('{{s-aft|after=[[Claudia Sheinbaum]]}}', '{{s-inc}}')
    p.hp(r'Succeeded<span typeof="mw:Entity">[^<]*</span>by<div style="font-weight: bold"><a rel="mw:WikiLink" href="https://en.wikipedia.org/wiki/Claudia_Sheinbaum" title="Claudia Sheinbaum">Claudia Sheinbaum</a></div>',
         '<b>Incumbent</b>')
    p.h('</b><br>2018–2024</td>', '</b><br>2018–present</td>')
    presidents_navbox(p)
    mexico_city_navbox(p)
    incumbent_templates(p)
    return p


def mexico_city_navbox(p):
    """Sheinbaum served until October 2024; Brugada succeeded her, with no interim Batres."""
    p.hp(r'(<li><a rel="mw:WikiLink" (?:href="https://en.wikipedia.org/wiki/Claudia_Sheinbaum" title="Claudia Sheinbaum"|href="[^"]*" class="mw-selflink selflink")>Claudia Sheinbaum</a></li>)\s*<li><a rel="mw:WikiLink" href="https://en.wikipedia.org/wiki/Mart%C3%AD_Batres" title="Martí Batres">Martí Batres</a>[^<]*</li>',
         r'\1')


def toc_and_section(p, label):
    """Remove a whole section (with subsections) and its table-of-contents entry. Removal
    reserializes the page, so call these after every exact-string rule."""
    p.remove(f'//section[@aria-labelledby="{label}"]', f'Section "{label}"')
    if f'id="toc-{label}"' in p.html:
        p.remove(f'//li[@id="toc-{label}"]', f'Contents entry "{label}"')


def sheinbaum_page(world):
    p = Page(world, 'Claudia Sheinbaum')
    for kind in (p.w, p.h):
        kind('President of Mexico since 2024', 'Mexican politician and scientist')
    p.w('{{Claudia Sheinbaum series}}\n', '')
    # Infobox: no presidency; Mexico City until October 2024, then Brugada.
    office1 = re.search(r'\| order1 .*?\n(?=\| office2)', p.text, re.S).group(0)
    p.w(office1, '')
    for key in ('order1', 'office1', 'term_start1', 'predecessor1'):
        found = re.search(r'(&quot;|")' + key + r'\1:\{\1wt\1:\1.*?\1\},', p.html)
        p.h(found.group(0), '')
    rows = p.grab(r'(<tr><th colspan="2" class="infobox-header"[^>]*>66th.*?)<tr><th colspan="2" class="infobox-header"[^>]*><a [^>]*Head_of_Government_of_Mexico_City')
    p.h(rows, '')
    p.w('| term_end2          = 16 June 2023', '| term_end2          = 4 October 2024')
    p.w('| successor2         = [[Martí Batres]]', '| successor2         = [[Clara Brugada]]')
    p.mw('"term_end2":{"wt":"16 June 2023"}', '"term_end2":{"wt":"4 October 2024"}')
    p.mw('"successor2":{"wt":"[[Martí Batres]]"}', '"successor2":{"wt":"[[Clara Brugada]]"}')
    p.hp(r'(<br>5 December 2018<span typeof="mw:Entity">[^<]*</span>–<span typeof="mw:Entity">[^<]*</span>)16 June 2023', r'\g<1>4 October 2024')
    p.hp(r'(<span class="nowrap">Succeeded by</span></th><td class="infobox-data">)<a rel="mw:WikiLink" href="https://en.wikipedia.org/wiki/Mart%C3%AD_Batres" title="Martí Batres">Martí Batres</a>',
         r'\1' + BRUGADA_LINK)
    # Lead
    lead = re.search(r' who has been serving as the 66th \[\[president of Mexico\]\] since 2024\..*?from 2018 to 2023\.', p.text, re.S).group(0)
    p.w(lead, ' who served as [[List of mayors of Mexico City|Head of Government]] of [[Mexico City]] from 2018 to 2024, the first woman elected to the post. '
              'She is a member of the [[Morena (political party)|National Regeneration Movement]] (Morena).')
    p.hp(r' who has been serving as the 66th <a [^>]*>president of Mexico</a> since 2024\..*?from 2018 to 2023\.',
         ' who served as ' + link('https://en.wikipedia.org/wiki/List_of_mayors_of_Mexico_City', 'List of mayors of Mexico City', 'Head of Government')
         + ' of ' + link('https://en.wikipedia.org/wiki/Mexico_City', 'Mexico City') + ' from 2018 to 2024, the first woman elected to the post. She is a member of the '
         + link('https://en.wikipedia.org/wiki/Morena_(political_party)', 'Morena (political party)', 'National Regeneration Movement') + ' (Morena).')
    forbes = re.search(r" In 2025, ''\[\[Forbes\]\]'' ranked Sheinbaum.*?(?=\n)", p.text).group(0)
    p.w(forbes, '')
    p.hp(r' In 2025, <i[^>]*><a [^>]*>Forbes</a></i> ranked Sheinbaum.*?(?=</p>)', '')
    resigned = re.search(r" She resigned in 2023 to run for president.*?(?=\n)", p.text).group(0)
    p.w(resigned, ' She served her full term, which ended in October 2024.')
    p.hp(r' She resigned in 2023 to run for president.*?(?=</p>)', ' She served her full term, which ended in October 2024.')
    president = re.search(r'\nAs president, Sheinbaum enacted.*?\n', p.text, re.S).group(0)
    p.w(president, '\n')
    p.hp(r'<p id="\w+">As president, Sheinbaum enacted.*?</p>', '')
    # Mexico City: a full term, then Brugada.
    for kind in (p.w, p.h):
        kind('Head of Government of Mexico City (2018–2023)', 'Head of Government of Mexico City (2018–2024)')
    p.h('Head_of_Government_of_Mexico_City_(2018–2023)', 'Head_of_Government_of_Mexico_City_(2018–2024)')
    resignation = re.search(r'Sheinbaum resigned on 16 June 2023 to participate.*?(?=\n)', p.text).group(0)
    p.w(resignation, 'Sheinbaum completed her term on 4 October 2024. She was succeeded by [[Clara Brugada]], who won the [[2024 Mexico City head of government election|2024 election]].')
    p.hp(r'Sheinbaum resigned on 16 June 2023 to participate.*?(?=</p>)',
         'Sheinbaum completed her term on 4 October 2024. She was succeeded by ' + BRUGADA_LINK + ', who won the '
         + link('https://en.wikipedia.org/wiki/2024_Mexico_City_head_of_government_election', '2024 Mexico City head of government election', '2024 election') + '.')
    # Succession boxes
    p.w('{{s-ttl|title=[[Head of Government of Mexico City]]|years=2018–2023}}\n{{s-aft|after=[[Martí Batres]]}}',
        '{{s-ttl|title=[[Head of Government of Mexico City]]|years=2018–2024}}\n{{s-aft|after=[[Clara Brugada]]}}')
    tail = re.search(r'\{\{s-break\}\}\n\{\{s-bef\|before=\[\[Andrés Manuel López Obrador\]\]\}\}\n\{\{s-ttl\|title=\[\[President of Mexico\]\].*?\{\{s-inc\|recent\}\}\n', p.text, re.S).group(0)
    p.w(tail, '')
    for category in ('21st-century women presidents', 'Female heads of state', 'First women presidents', 'Women presidents in North America',
                     'Candidates in the 2024 Mexican presidential election', 'Presidents of Mexico'):
        p.w(f'[[Category:{category}]]\n', '')
    for template in ('{{Presidents of Mexico}}\n', '{{Heads of state of republics}}\n', '{{Current heads of government}}\n', '{{List of Current Heads of State of G20}}\n',
                     '{{List of current heads of government of G20}}\n', '{{Current G20 Leaders}}\n', '{{Current APEC Leaders}}\n'):
        p.w(template, '')
    mexico_city_navbox(p)
    # Whole-element removals last: they reserialize the page.
    for label in ('2024_presidential_campaign', 'Presidency_(2024–present)'):
        toc_and_section(p, label)
    p.remove('//table[contains(@class,"sidebar")][.//a[contains(@href,"Presidency_of_Claudia_Sheinbaum")]]', 'Claudia Sheinbaum series sidebar')
    p.remove('//tr[.//a[@href="https://en.wikipedia.org/wiki/President_of_Mexico"]][.//td[contains(.,"2024–present")]] | '
             '//tr[.//a[@href="https://en.wikipedia.org/wiki/Morena_(political_party)"]][.//a[contains(@href,"2024_Mexican_general_election")]][ancestor::table[contains(@class,"wikitable succession-box")]]',
             'Succession rows: President of Mexico, Morena nominee')
    p.remove('//div[contains(@class,"navbox")][.//a[contains(@href,"List_of_presidents_of_Mexico") or contains(@href,"President_of_Mexico")]][not(.//a[contains(@href,"Head_of_Government")])]'
             ' | //div[contains(@class,"navbox")][.//a[contains(@href,"heads_of_state") or contains(@href,"G20") or contains(@href,"APEC")]]',
             'Presidents of Mexico, heads of state, G20 and APEC navboxes')
    p.remove('//div[@id="catlinks"]//li[a[@title="Category:21st-century women presidents" or @title="Category:Female heads of state" or @title="Category:First women presidents"'
             ' or @title="Category:Women presidents in North America" or @title="Category:Candidates in the 2024 Mexican presidential election" or @title="Category:Presidents of Mexico"]]'
             ' | //link[@rel="mw:PageProp/Category"][@href="./Category:21st-century_women_presidents" or @href="./Category:Female_heads_of_state" or @href="./Category:First_women_presidents"'
             ' or @href="./Category:Women_presidents_in_North_America" or @href="./Category:Candidates_in_the_2024_Mexican_presidential_election" or @href="./Category:Presidents_of_Mexico"]',
             'Presidency categories')
    return p


def election_page(world):
    p = Page(world, '2024 Mexican general election')
    amlo = Page(world, AMLO)
    photo = re.search(r'<img resource="https://en.wikipedia.org/wiki/File:Andrés_Manuel_López_Obrador_junio_2024\.jpg" src="(/w/resources/\w+)"[^>]*data-file-width="(\d+)" data-file-height="(\d+)"', amlo.html)
    src, width, height = photo.group(1), int(photo.group(2)), int(photo.group(3))
    p.w('{{CSS image crop|Image = Claudia Sheinbaum (2025) (cropped).jpg |bSize = 100',
        '{{CSS image crop|Image = Andrés Manuel López Obrador junio 2024.jpg |bSize = 100')
    p.hp(r'<a href="https://en.wikipedia.org/wiki/File:Claudia_Sheinbaum_\(2025\)_\(cropped\)\.jpg"[^>]*><img [^>]*></a>', f'<a href="https://en.wikipedia.org/wiki/File:Andr%C3%A9s_Manuel_L%C3%B3pez_Obrador_junio_2024.jpg" class="mw-file-description">'
              f'<img resource="https://en.wikipedia.org/wiki/File:Andrés_Manuel_López_Obrador_junio_2024.jpg" src="{src}" decoding="async" '
              f'data-file-width="{width}" data-file-height="{height}" data-file-type="bitmap" height="{round(100 * height / width)}" width="100" class="mw-file-element"></a>')
    # Lead: the winner is López Obrador, re-elected.
    p.w('Voters elected a new [[president of Mexico|president]] to serve a six-year term', 'Voters elected a [[president of Mexico|president]] to serve a six-year term')
    p.hp(r'Voters elected a new (<a [^>]*>president</a>) to serve a six-year term', r'Voters elected a  to serve a six-year term')
    second = re.search(r"\n\[\[Claudia Sheinbaum\]\], a member of the \[\[left-wing\]\].*?(?=\[\[Xóchitl Gálvez\]\] emerged)", p.text, re.S).group(0)
    p.w(second, "\nPresident [[Andrés Manuel López Obrador]] of the [[left-wing]] political party [[Morena (political party)|Morena]], eligible for re-election after a 2023 reform to Article 83 of the Constitution, "
                "was nominated for a second term by the ruling coalition, [[Sigamos Haciendo Historia]]. ")
    p.hp(r'<a [^>]*Claudia_Sheinbaum[^>]*>Claudia Sheinbaum</a>, a member of the <a [^>]*>left-wing</a>.*?(?=<a [^>]*X%C3%B3chitl_G%C3%A1lvez[^>]*>Xóchitl Gálvez</a> emerged)',
         'President ' + AMLO_LINK + ' of the ' + link('https://en.wikipedia.org/wiki/Left-wing', 'Left-wing', 'left-wing') + ' political party '
         + link('https://en.wikipedia.org/wiki/Morena_(political_party)', 'Morena (political party)', 'Morena') + ', eligible for re-election after a 2023 reform to Article 83 of the Constitution, '
         'was nominated for a second term by the ruling coalition, ' + link('https://en.wikipedia.org/wiki/Sigamos_Haciendo_Historia', 'Sigamos Haciendo Historia') + '. ')
    p.w(' This was the first general election in Mexico\'s history in which most contenders for the country\'s presidency were women.',
        ' This was the first election in which a sitting Mexican president sought a consecutive term since the [[Mexican Revolution]].')
    p.h(' This was the first general election in Mexico\'s history in which most contenders for the country\'s presidency were women.',
        ' This was the first election in which a sitting Mexican president sought a consecutive term since the Mexican Revolution.')
    third = re.search(r'\nSheinbaum won the presidential election by a landslide.*?(?=\n)', p.text).group(0)
    p.w(third, "\nLópez Obrador won by a landslide margin of over 33 points, the first president re-elected since [[Porfirio Díaz]]. He received the highest number of votes ever recorded "
               "for a candidate in Mexican history, surpassing his own record of 30.1 million votes [[2018 Mexican general election|from 2018]]. He was sworn in for his second term on 1 October 2024.")
    p.hp(r'<p id="\w+">Sheinbaum won the presidential election by a landslide.*?</p>',
         '<p>López Obrador won by a landslide margin of over 33 points, the first president re-elected since '
         + link('https://en.wikipedia.org/wiki/Porfirio_D%C3%ADaz', 'Porfirio Díaz') + '. He received the highest number of votes ever recorded for a candidate in Mexican history, surpassing his own record of 30.1 million votes '
         + link('https://en.wikipedia.org/wiki/2018_Mexican_general_election', '2018 Mexican general election', 'from 2018') + '. He was sworn in for his second term on 1 October 2024.</p>')
    # Candidates: no internal contest; the coalition nominated the president.
    selection = p.wiki_section('=== Sigamos Haciendo Historia ===\nOn 11 June 2023')
    p.w(selection, "=== Sigamos Haciendo Historia ===\nAfter the 2023 reform to Article 83 allowed one consecutive re-election, Morena's national council asked López Obrador to seek a second term, and no other "
                   "member registered for the nomination. On 19 November 2023, the day Sigamos Haciendo Historia was officially registered as a coalition, it designated him as its presidential nominee. "
                   "He formally registered his candidacy at the INE on 18 February 2024.\n\n'''Nominee'''\n\n* [[Andrés Manuel López Obrador]], President of Mexico (since 2018) and Head of Government of Mexico City (2000–2005)\n\n")
    old = p.html_section('Sigamos_Haciendo_Historia_2')
    opening = old[:old.index('>') + 1]
    heading = re.search(r'<div class="mw-heading mw-heading3">.*?</div>', old, re.S).group(0)
    p.h(old, opening + heading + " <p>After the 2023 reform to Article 83 allowed one consecutive re-election, Morena's national council asked López Obrador to seek a second term, and no other member "
             "registered for the nomination. On 19 November 2023, the day Sigamos Haciendo Historia was officially registered as a coalition, it designated him as its presidential nominee. "
             "He formally registered his candidacy at the INE on 18 February 2024.</p> <p><b>Nominee</b></p> <ul><li>" + AMLO_LINK
             + ', President of Mexico (since 2018) and Head of Government of Mexico City (2000–2005)</li></ul></section>')
    # Everywhere else the winner's name follows; links, legends and tables included.
    p.w('[[Claudia Sheinbaum|Sheinbaum]]', f'[[{AMLO}|López Obrador]]')
    p.w('Claudia Sheinbaum', AMLO)
    p.w('Sheinbaum', 'López Obrador')
    p.h('https://en.wikipedia.org/wiki/Claudia_Sheinbaum', AMLO_HREF)
    p.h('Claudia Sheinbaum', AMLO)
    p.h('Claudia_Sheinbaum', 'Andrés_Manuel_López_Obrador')
    p.h('Sheinbaum', 'López Obrador')
    for label in ('Presidential_campaign', 'Debates', 'Election_night'):
        toc_and_section(p, label)
    return p


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--reference', type=Path, required=True)
    a = p.parse_args()
    world = WorldService(a.reference)
    try:
        pages = [president_of_mexico(world), lopez_obrador(world), sheinbaum_page(world), election_page(world)]
    finally:
        world.close()
    spec = {'wikipedia': {page.title: page.rules for page in pages}}
    for page in pages:
        print(page.title, len(page.rules['html']), 'html rules,', len(page.rules['wikitext']), 'wikitext rules')
    (HERE / 'edits.yaml').write_text('# Generated by build_edits.py from the captured reference world; edit the builder, not this file.\n'
                                     + yaml.safe_dump(spec, allow_unicode=True, sort_keys=False, width=100000), encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
