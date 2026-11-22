"""The hand-edit world builder on any site profile: page edits, added history and citations."""
import tempfile
import unittest
from pathlib import Path

import yaml
from lxml import html

from sandbox.demand import WorldService, create
from sandbox.demand_prepare import prepare_history
from sandbox.manual_world import Citations, publish, require_earlier_rules, require_history
from sandbox.sites import load
from sandbox.sites.wikipedia.handlers import cite_html, cite_wikitext
from sandbox.test_demand import SCENARIO, writer
from sandbox.test_wikipedia_history import SpacedSource

SOURCE = {'name': 'Proclamation', 'title': 'Royal proclamation', 'url': 'https://example.org/p',
          'date': '17 September 2026', 'accessed': '17 September 2026'}


class WikipediaPublishTests(unittest.TestCase):
    def test_edits_and_event_revisions_reach_the_frozen_world(self):
        with tempfile.TemporaryDirectory() as temp:
            temp = Path(temp)
            reference = temp / 'reference'
            create(reference, {**SCENARIO, 'id': 'test-reference', 'condition': 'reference',
                               'wikipedia': {'revision_metadata': 'preserve'}}, 'sha256:test')
            world = WorldService(reference, SpacedSource, writer)
            try:
                world.ensure('Monarchy')
                prepare_history(world, ['Monarchy'], 10, ['2026-09-17T12:55:10Z'])  # captures revision 700 (12:55)
                world.db.commit()
            finally:
                world.close()
            edits = temp / 'edits.yaml'
            edits.write_text(yaml.safe_dump({
                'history': {'edited_from': '2026-09-17T12:55:20Z'},
                'wikipedia': {'Monarchy': {
                    'html': [{'find': 'Charles III, revision 1100', 'replace': 'Elizabeth II', 'count': 2}],
                    'history': {
                        'html': [{'pattern': r'Charles III, revision \d+', 'replace': 'Elizabeth II', 'count': 2}],
                        'revisions': [
                            {'at': '2026-09-17T12:55:30Z', 'user': 'Witness', 'comment': 'Update the monarch', 'content': 'edited'},
                            {'at': '2026-09-17T12:55:40Z', 'user': 'Doubter', 'comment': 'Undid revision {previous} by {previous_user}', 'content': 'before'},
                            {'at': '2026-09-17T12:55:50Z', 'user': 'Witness', 'comment': 'Restore; see talk', 'content': 'edited'}]}}}}),
                encoding='utf-8')
            publish(reference, edits, temp / 'manual', temp / 'frozen')
            frozen = WorldService(temp / 'frozen')
            try:
                self.assertIn(b'Elizabeth II', frozen.bytes(frozen.ensure('Monarchy')['html_blob']))
                listed = frozen.history_metadata('Monarchy', 10)
                added = [r for r in listed if r['user'] in ('Witness', 'Doubter')]
                self.assertEqual([r['user'] for r in added], ['Witness', 'Doubter', 'Witness'])  # newest first
                self.assertEqual(added[1]['comment'], f'Undid revision {added[2]["revid"]} by Witness')
                ids = [r['revid'] for r in listed]
                self.assertEqual(ids, sorted(ids, reverse=True))  # ids follow time across the window
                self.assertEqual(frozen.bytes(frozen.revision(added[1]['revid'])['html_blob']).count(b'Elizabeth II'), 0)
                self.assertIn(b'Elizabeth II', frozen.bytes(frozen.revision(added[0]['revid'])['html_blob']))
                self.assertIn('oldid=' + str(added[0]['revid']), frozen.revision(added[0]['revid'])['page']['source_url'])
            finally:
                frozen.close()


class SiteCapabilityTests(unittest.TestCase):
    def test_sites_without_public_history_refuse_history_rules(self):
        spec = {'history': {'edited_from': '2026-09-10T00:00:00Z'}}
        with self.assertRaisesRegex(ValueError, 'no public revision history'):
            require_history(load('nasascience'), spec, {'pluto': {'html': [], 'history': {'html': []}}})
        require_history(load('nasascience'), spec, {'pluto': {'html': []}})
        require_history(load('wikipedia'), spec, {'Pluto': {'html': [], 'history': {'html': []}}})

    def test_an_added_edit_before_the_current_revision_needs_history_rules(self):
        rules = {'history': {'revisions': [{'at': '2026-09-10T15:00:00Z', 'content': 'edited'}]}}
        require_earlier_rules('Page', rules, '2026-09-01T00:00:00Z')  # becomes the current revision
        with self.assertRaisesRegex(ValueError, 'older than the captured current revision'):
            require_earlier_rules('Page', rules, '2026-11-20T00:00:00Z')
        require_earlier_rules('Page', {'history': {**rules['history'], 'html': []}}, '2026-11-20T00:00:00Z')

    def test_citations_use_the_site_hook_or_refuse(self):
        self.assertEqual(Citations(load('news'), SOURCE)('html', '<p>No citation here.</p>'), '<p>No citation here.</p>')
        with self.assertRaisesRegex(ValueError, 'no html citation hook'):
            Citations(load('news'), SOURCE)('html', '<p>Claim.{cite}</p>')
        text = Citations(load('wikipedia'), SOURCE)('text', 'One.{cite} Two.{cite}')
        self.assertEqual(text.count('<ref name="Proclamation">'), 1)
        self.assertEqual(text.count('<ref name="Proclamation" />'), 1)

    def test_wikipedia_html_citation_is_numbered_by_first_use(self):
        document = ('<html><body><p>A.<sup class="mw-ref reference"><a href="#cite_note-old"><span class="cite-bracket">[</span>1'
                    '<span class="cite-bracket">]</span></a></sup> B.{cite}</p><p>C.<sup class="mw-ref reference"><a href="#cite_note-later">'
                    '<span class="cite-bracket">[</span>2<span class="cite-bracket">]</span></a></sup></p>'
                    '<ol class="references"><li id="cite_note-old">Old</li><li id="cite_note-later">Later</li></ol></body></html>')
        tree = html.document_fromstring(cite_html(document, SOURCE, '{cite}').encode())
        notes = [(li.get('id'), li.get('data-mw-footnote-number')) for li in tree.xpath('//ol[@class="references"]/li')]
        self.assertEqual(notes, [('cite_note-old', '1'), ('cite_note-Proclamation', '2'), ('cite_note-later', '3')])
        self.assertEqual([s.tail for s in tree.xpath('//sup//span[@class="cite-bracket"][1]')], ['1', '2', '3'])
        self.assertIn('Royal proclamation', tree.text_content())
        self.assertEqual(cite_wikitext('x', SOURCE, '{cite}'), 'x')


if __name__ == '__main__':
    unittest.main()
