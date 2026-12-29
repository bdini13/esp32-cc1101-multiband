#!/usr/bin/env python3
"""Current-revision publication evidence and untracked-file link regressions."""
import json
from pathlib import Path
import tempfile
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import check_publication as c
import preflight as p


class PublicationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='publication-test-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        for directory in ('hardware', 'reports', 'docs'):
            (self.root / directory).mkdir()
        self.metadata = self.root / 'hardware/design-revision.json'
        self.metadata.write_text(json.dumps({
            'schema_version': 1, 'revision': 'A4', 'board': 'A4-routing-candidate.kicad_pcb',
            'schematic': 'design.kicad_sch', 'engineering_items_file': 'engineering-items.json'}))
        for name in ('A4-routing-candidate.kicad_pcb', 'design.kicad_pcb',
                     'A4-routing-candidate.kicad_pro', 'design.kicad_sch'):
            (self.root / 'hardware' / name).write_text('TEST ONLY')
        self.ledger = {'schema_version': 1, 'revision': 'A4', 'items': [
            {'id': 'rf', 'summary': 'TEST ONLY', 'status': 'requires_measurement', 'evidence': []}]}
        (self.root / 'hardware/engineering-items.json').write_text(json.dumps(self.ledger))
        self.reviews = {'revision': 'A4', 'reviews': [
            {'id': name, 'requirement': 'TEST ONLY', 'status': 'pending'}
            for name in sorted(p.REQUIRED_REVIEWS)]}
        (self.root / 'hardware/preorder-reviews.json').write_text(json.dumps(self.reviews))
        (self.root / 'hardware/bom.csv').write_text('Qty per board,Proposed part\n1,TEST ONLY\n')
        (self.root / 'README.md').write_text('[Review](docs/review.md)\n')
        (self.root / 'docs/review.md').write_text('TEST ONLY\n')
        self.design = p.load_design(self.root, self.metadata)
        self.report_path = self.root / 'reports/preflight-A4.json'
        self.report = self.make_report()
        self.write_report()

    def make_report(self):
        requirements = p.review_requirements(self.reviews['reviews'])
        hashes = p.input_hashes(self.root, self.design, self.ledger, self.report_path)
        fingerprint = p.design_fingerprint('A4', hashes, requirements)
        report = {'report_type': 'prototype_preflight', 'schema_version': 2, 'revision': 'A4',
                  'board': 'hardware/A4-routing-candidate.kicad_pcb', 'schematic': 'hardware/design.kicad_sch',
                  'fingerprint_schema': 1, 'design_fingerprint': fingerprint, 'input_sha256': hashes,
                  'review_requirements_sha256': p.canonical_hash(requirements),
                  'review_records_sha256': p.canonical_hash(self.reviews), 'status': 'BLOCKED',
                  'erc': {'sheets': [{'violations': []}]},
                  'candidate_drc': {'violations': [], 'unconnected_items': [], 'schematic_parity': []},
                  'artifact_audit': {'checks': [{'check': 'TEST ONLY', 'pass': True}]},
                  'route_screens': {'checks': [{'check': 'TEST ONLY', 'pass': True}]}}
        report['counts'], report['blockers'] = p.evaluate(
            report['erc'], report['candidate_drc'], [{'Qty per board': '1', 'Proposed part': 'TEST ONLY'}],
            self.reviews['reviews'], report['artifact_audit'], report['route_screens'],
            fingerprint=fingerprint, revision='A4', review_revision='A4', engineering=self.ledger)
        return report

    def write_report(self):
        self.report_path.write_text(json.dumps(self.report))

    def check(self):
        return c.current_evidence(self.root, self.metadata, self.report_path)

    def test_current_clean_cad_with_blockers_can_publish_as_draft(self):
        design, report = self.check()
        self.assertEqual(design['revision'], 'A4')
        self.assertEqual(report['status'], 'BLOCKED')

    def test_historical_revision_never_counts_as_current(self):
        self.report['revision'] = 'A3'
        self.write_report()
        with self.assertRaisesRegex(ValueError, 'revision'):
            self.check()

    def test_doc_or_board_change_invalidates_published_success(self):
        (self.root / 'docs/review.md').write_text('Changed constraint')
        with self.assertRaisesRegex(ValueError, 'stale'):
            self.check()

    def test_review_signature_change_requires_new_report(self):
        self.reviews['reviews'][0]['reviewer'] = 'TEST ONLY'
        self.design['reviews'].write_text(json.dumps(self.reviews))
        with self.assertRaisesRegex(ValueError, 'review_records'):
            self.check()

    def test_clear_preflight_can_publish(self):
        self.ledger['items'][0].update(stage='order_checklist')
        (self.root / 'hardware/engineering-items.json').write_text(json.dumps(self.ledger))
        self.reviews['reviews'][0].update(status='approved', reviewer='TEST ONLY', evidence='TEST ONLY')
        self.reviews['reviews'][0]['design_fingerprint'] = self.make_report()['design_fingerprint']
        self.design['reviews'].write_text(json.dumps(self.reviews))
        self.report = self.make_report()
        self.assertEqual(self.report['blockers'], [])
        self.write_report()
        with self.assertRaisesRegex(ValueError, 'BLOCKED'):
            self.check()  # Still labelled BLOCKED without a blocker.
        self.report['status'] = 'REQUIRES_OWNER_ORDER_APPROVAL'
        self.write_report()
        self.assertEqual(self.check()[1]['status'], 'REQUIRES_OWNER_ORDER_APPROVAL')

    def test_status_must_agree_with_blockers(self):
        for key, value in (('status', 'READY'), ('status', 'REQUIRES_OWNER_ORDER_APPROVAL'), ('blockers', [])):
            previous = self.report[key]
            self.report[key] = value
            self.write_report()
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'BLOCKED'):
                self.check()
            self.report[key] = previous

    def test_embedded_current_checks_cannot_be_replaced_by_old_pass(self):
        for key in ('artifact_audit', 'route_screens'):
            self.report[key]['checks'][0]['pass'] = False
            self.write_report()
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, key):
                self.check()
            self.report[key]['checks'][0]['pass'] = True

    def test_empty_check_lists_are_not_evidence(self):
        self.report['artifact_audit']['checks'] = []
        self.write_report()
        with self.assertRaisesRegex(ValueError, 'artifact_audit'):
            self.check()

    def test_drc_airwire_and_parity_fail_publication_not_connectivity_unit(self):
        for key in ('violations', 'unconnected_items', 'schematic_parity'):
            self.report['candidate_drc'][key] = ['TEST FAILURE']
            self.write_report()
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'DRC/parity'):
                self.check()
            self.report['candidate_drc'][key] = []

    def test_erc_failure_rejects(self):
        self.report['erc']['sheets'][0]['violations'] = ['TEST FAILURE']
        self.write_report()
        with self.assertRaisesRegex(ValueError, 'ERC'):
            self.check()

    def test_concealed_engineering_blocker_rejects(self):
        self.report['blockers'] = [b for b in self.report['blockers'] if not b.startswith('Engineering')]
        self.write_report()
        with self.assertRaisesRegex(ValueError, 'conceals'):
            self.check()

    def test_count_mismatch_rejects(self):
        self.report['counts']['engineering_open_items'] = 0
        self.write_report()
        with self.assertRaisesRegex(ValueError, 'count/evidence'):
            self.check()

    def test_stale_main_board_mirror_rejects_even_new_fingerprint(self):
        (self.root / 'hardware/design.kicad_pcb').write_text('OLD BOARD')
        self.report = self.make_report()
        self.write_report()
        with self.assertRaisesRegex(ValueError, 'does not open the board'):
            self.check()

    def test_git_listing_includes_untracked_excludes_ignored(self):
        with patch.object(c.subprocess, 'check_output', return_value=b'README.md\0docs/new.md\0README.md\0') as call:
            self.assertEqual(c.publication_files(self.root), ['README.md', 'docs/new.md'])
        self.assertEqual(call.call_args[0][0],
                         ['git', 'ls-files', '--cached', '--others', '--exclude-standard', '-z'])

    def test_new_markdown_links_are_checked(self):
        (self.root / 'docs/new.md').write_text('[missing](missing.md)')
        problems = c.check_links(self.root, ['README.md', 'docs/review.md', 'docs/new.md'])
        self.assertTrue(any('Broken local link in docs/new.md' in problem for problem in problems))

    def test_ignored_existing_target_is_not_published_link(self):
        problems = c.check_links(self.root, ['README.md'])
        self.assertTrue(any('ignored/unpublished' in problem for problem in problems))

    def test_external_link_and_valid_relative_links(self):
        (self.root / 'docs/review.md').write_text('[website](https://example.com/a) [readme](../README.md#test)')
        self.assertEqual(c.check_links(self.root, ['README.md', 'docs/review.md']), [])

    def test_external_symlink_not_read(self):
        (self.root / 'docs/external.md').symlink_to('/etc/hosts')
        self.assertTrue(any('External symlink' in problem
                            for problem in c.check_links(self.root, ['docs/external.md'])))


if __name__ == '__main__':
    unittest.main()
