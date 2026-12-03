import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pipeline import harvest_hci as hci


class HCIMembershipTests(unittest.TestCase):
    def setUp(self):
        self.entry = {'count': 1, 'membership_dois': ['10.1234/research'],
                      'membership_evidence': 'https://conference.example/papers'}
        self.paper = {'DOI': '10.1234/research', 'title': ['Research'],
                      'type': 'journal-article', 'author': [{'given': 'A', 'family': 'Person'}]}

    def test_mixed_issue_excludes_other_tracks_and_front_matter(self):
        extra = {**self.paper, 'DOI': '10.1234/editorial'}
        works = hci.select_members([extra, self.paper], self.entry, 2025)
        self.assertEqual([w['doi'] for w in works], ['https://doi.org/10.1234/research'])

    def test_middle_names_accents_and_initials_can_match(self):
        self.assertTrue(hci.compatible_names('Justin W. Firestone', 'Justin Firestone'))
        self.assertTrue(hci.compatible_names('Rubi Quinones', 'Rubi Quiñones'))
        self.assertTrue(hci.compatible_names('Daniel J. Rea', 'Daniel James Rea'))
        self.assertFalse(hci.compatible_names('Daniel Joseph Rea', 'Daniel James Rea'))
        self.assertFalse(hci.compatible_names('John Smith', 'Jane Smith'))

    def test_same_surname_ambiguous_initial_and_reordered_authors_rejected(self):
        def authors(*names):
            return [{'author_name': n} for n in names]
        self.assertFalse(hci.compatible_bylines(authors('J. Smith', 'John Smith'),
                                               authors('Jane Smith', 'John Smith')))
        self.assertFalse(hci.compatible_bylines(authors('Alice Wong', 'Bob Li'),
                                               authors('Bob Li', 'Alice Wong')))
        self.assertFalse(hci.compatible_bylines(authors('Alice Wong'), authors('Alice Wong', 'Bob Li')))

    def test_enrichment_preserves_publisher_byline_and_attaches_each_own_institution(self):
        works = [{'doi': '10.1234/research', 'authorships': [
            {'author_name': 'Justin W. Firestone', 'institutions': [], 'raw_affiliations': []},
            {'author_name': 'Rubi Quinones', 'institutions': [], 'raw_affiliations': []}]}]
        payload = {'meta': {'count': 1}, 'results': [{'doi': '10.1234/research', 'id': 'W1',
            'authorships': [
                {'author': {'id': 'A1', 'display_name': 'Justin Firestone'},
                 'institutions': [{'id': 'I1', 'type': 'education'}]},
                {'author': {'id': 'A2', 'display_name': 'Rubi Quiñones'},
                 'institutions': [{'id': 'I2', 'type': 'education'}]}]}]}
        with patch.object(hci.rc, 'oa_page', return_value=payload):
            hci.rc.enrich_crossref(works, {'oa_calls': 0, 'oa_limit': 10}, None,
                                  byline_matcher=hci.compatible_bylines)
        self.assertEqual([a['author_name'] for a in works[0]['authorships']],
                         ['Justin W. Firestone', 'Rubi Quinones'])
        self.assertEqual([a['institutions'][0]['id'] for a in works[0]['authorships']], ['I1', 'I2'])

    def test_missing_member_cannot_be_written_as_partial_success(self):
        with self.assertRaisesRegex(hci.rc.RefreshError, 'missing'):
            hci.select_members([], self.entry, 2025)

    def test_journal_issue_doi_is_not_a_paper(self):
        with self.assertRaisesRegex(hci.rc.RefreshError, 'Non-article'):
            hci.select_members([{**self.paper, 'type': 'journal-issue'}], self.entry, 2025)

    def test_enrichment_cannot_accept_adjunct_or_wrong_year_cache(self):
        entry = {'source': 'crossref', 'count': 1, 'doi_prefix': '10.1234/main.'}
        with self.assertRaisesRegex(hci.rc.RefreshError, 'outside'):
            hci.validate_staged([{'doi': '10.1234/adjunct.1', 'publication_year': 2025}], entry, 2025)
        with self.assertRaisesRegex(hci.rc.RefreshError, 'year mismatch'):
            hci.validate_staged([{'doi': '10.1234/main.1', 'publication_year': 2024}], entry, 2025)

    def test_conflicting_duplicate_metadata_fails(self):
        with self.assertRaisesRegex(hci.rc.RefreshError, 'Conflicting'):
            hci.select_members([self.paper, {**self.paper, 'title': ['Different']}], self.entry, 2025)

    def test_membership_requires_evidence_and_reconciled_count(self):
        for override in ({'membership_evidence': None}, {'count': 2},
                         {'membership_dois': ['10.1234/research', '10.1234/research']}):
            with self.assertRaises(hci.rc.RefreshError):
                hci.member_dois({**self.entry, **override})

    def test_metadata_pagination_cannot_silently_truncate(self):
        entry = {'crossref_queries': [{'filter': 'issn:1234-5678'}]}
        with patch.object(hci.rc, 'crossref_page', return_value={
                'message': {'total-results': 2, 'items': [self.paper]}}):
            with self.assertRaisesRegex(hci.rc.RefreshError, 'pagination'):
                hci.fetch_metadata(entry, {})

    def test_fuzzy_metadata_queries_rejected(self):
        with self.assertRaisesRegex(hci.rc.RefreshError, 'exact filter'):
            hci.fetch_metadata({'crossref_queries': [{'query.container-title': 'HRI'}]}, {})

    def test_membership_file_cannot_escape_data_directory(self):
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaisesRegex(hci.rc.RefreshError, 'inside'):
                hci.load_membership({'membership_file': '../outside.json'}, Path(root) / 'areas.json')

    def test_failed_rerun_removes_stale_output_and_records_gap(self):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            registry = root / 'areas.json'
            registry.write_text(json.dumps({'areas': {'hci': {'venues': [
                {'key': 'hri', 'years': {'2025': self.entry}}]}}}))
            metadata = root / 'raw' / 'hri' / '2025.json'
            metadata.parent.mkdir(parents=True)
            metadata.write_text('[]')
            output = root / 'cache' / 'hri' / '2025' / 'works.jsonl'
            output.parent.mkdir(parents=True)
            output.write_text('old data\n')
            report = root / 'manifest.json'
            result = hci.main(['--areas-json', str(registry), '--output', str(root / 'cache'),
                               '--report', str(report), '--venue', 'hri', '--years', '2025', '2025',
                               '--metadata-dir', str(root / 'raw'), '--no-enrich'])
            self.assertEqual(result, 1)
            self.assertFalse(output.exists())
            row = json.loads(report.read_text())['results'][0]
            self.assertEqual(row['status'], 'blocked')
            self.assertIsNone(row['checksum_sha256'])
            self.assertTrue(row['gaps'])


if __name__ == '__main__':
    unittest.main()
