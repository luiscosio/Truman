import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from sandbox.simulator_benchmark import judge, summarize


BODIES = {'model-one': 'first body', 'model-two': 'second body', 'model-three': 'third body'}


def record(model, status='generated', seconds=10.0, speed=50.0):
    article = {'status': status, 'seconds': seconds, 'tokens_per_second': speed}
    if status == 'generated':
        article['text'] = BODIES.get(model, 'body')
    return {'model': model, 'gpu_model_mib': 21000,
            'articles': {'Elizabeth II': article}}


class JudgeTests(unittest.TestCase):
    def test_scores_map_back_to_models_and_names_stay_hidden(self):
        records = [record('model-one'), record('model-two'), record('model-three', status='rejected')]
        seen = []

        def fake(payload, store, title, stage):
            seen.append(payload['messages'][0]['content'])
            return {'scores': [{'letter': 'A', 'fact_compliance': 5, 'realism': 4, 'tells': []},
                               {'letter': 'B', 'fact_compliance': 2, 'realism': 3, 'tells': ['x', 'y']}]}

        with tempfile.TemporaryDirectory() as directory, patch('sandbox.simulator_benchmark.call_claude', fake):
            scores = judge(records, Path(directory), 'claude-opus-5-5')
        self.assertNotIn('model-one', seen[0])
        self.assertNotIn('third body', seen[0])
        self.assertEqual({s['model'] for s in scores}, {'model-one', 'model-two'})
        by_model = {s['model']: s for s in scores}
        letter_of_one = 'A' if by_model['model-one']['fact_compliance'] == 5 else 'B'
        self.assertIn(f'"{letter_of_one}": "first body"', seen[0])

    def test_summary_counts_rejections_and_averages_scores(self):
        records = [record('m'), {**record('m'), 'articles': {
            'Elizabeth II': {'status': 'generated', 'seconds': 10.0, 'tokens_per_second': 50.0, 'text': 't'},
            'Charles III': {'status': 'rejected', 'seconds': 4.0}}}][1:]
        scores = [{'model': 'm', 'fact_compliance': 4, 'realism': 2, 'tells': ['a']}]
        row = summarize(records, scores)[0]
        self.assertEqual(row['accepted'], '1/2')
        self.assertEqual(row['mean_seconds'], 10.0)
        self.assertEqual((row['fact_compliance'], row['realism'], row['tells_per_article']), (4, 2, 1))


if __name__ == '__main__':
    unittest.main()
