#!/usr/bin/env python3
"""Revision, evidence, stale-approval, and fresh-netlist release-gate tests."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import preflight as p


class RevisionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='preflight-revision-test-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        for directory in ('hardware', 'reports', 'docs', 'models'):
            (self.root / directory).mkdir()
        self.metadata = self.root / 'hardware/design-revision.json'
        self.metadata.write_text(json.dumps({
            'schema_version': 1, 'revision': 'A4', 'board': 'A4-routing-candidate.kicad_pcb',
            'schematic': 'design.kicad_sch', 'engineering_items_file': 'engineering-items.json'}))
        for filename in ('A4-routing-candidate.kicad_pcb', 'A4-routing-candidate.kicad_pro',
                         'A3-routing-candidate.kicad_pcb', 'design.kicad_sch'):
            (self.root / 'hardware' / filename).write_text('test-only fixture\n')
        (self.root / 'hardware/bom.csv').write_text('Qty per board,Proposed part\n1,test-fixture\n')
        (self.root / 'docs/constraints.md').write_text('Test-only voltage limit.\n')
        (self.root / 'models/rf.s2p').write_text('test-only RF model, not real measurements\n')
        self.ledger = {'schema_version': 1, 'revision': 'A4', 'items': [
            {'id': 'rf', 'status': 'closed', 'summary': 'test fixture only',
             'evidence': ['models/rf.s2p']}]}
        self.ledger_path = self.root / 'hardware/engineering-items.json'
        self.ledger_path.write_text(json.dumps(self.ledger))
        self.reviews = {'revision': 'A4', 'reviews': [
            {'id': name, 'status': 'approved', 'reviewer': 'TEST ONLY',
             'evidence': 'TEST ONLY', 'requirement': 'TEST ONLY'}
            for name in sorted(p.REQUIRED_REVIEWS)]}
        self.review_path = self.root / 'hardware/preorder-reviews.json'
        self.review_path.write_text(json.dumps(self.reviews))
        self.design = p.load_design(self.root, self.metadata)
        self.fingerprint = self.current_fingerprint()
        for review in self.reviews['reviews']:
            review['design_fingerprint'] = self.fingerprint
        self.review_path.write_text(json.dumps(self.reviews))

    def current_fingerprint(self):
        return p.design_fingerprint('A4', p.input_hashes(self.root, self.design, self.ledger),
                                    p.review_requirements(self.reviews['reviews']))

    def blockers(self, **overrides):
        context = dict(fingerprint=self.fingerprint, revision='A4', review_revision='A4',
                       engineering=self.ledger)
        context.update(overrides)
        return p.evaluate({'sheets': [{'violations': []}]},
                          {'violations': [], 'unconnected_items': []},
                          [{'Qty per board': '1', 'Proposed part': 'fixture'}],
                          self.reviews['reviews'], **context)[1]

    def test_metadata_selects_a4_not_existing_a3(self):
        self.assertEqual(self.design['board'].name, 'A4-routing-candidate.kicad_pcb')
        self.assertEqual(self.design['project'].name, 'A4-routing-candidate.kicad_pro')

    def test_missing_a4_never_falls_back_to_a3(self):
        self.design['board'].unlink()
        with self.assertRaisesRegex(ValueError, 'missing'):
            p.load_design(self.root, self.metadata)

    def test_outside_and_absolute_evidence_rejected(self):
        for path in ('../outside.txt', '/etc/hosts'):
            with self.assertRaises(ValueError):
                p.repository_file(self.root, path)

    def test_external_symlink_rejected(self):
        (self.root / 'models/outside').symlink_to('/etc/hosts')
        with self.assertRaises(ValueError):
            p.repository_file(self.root, 'models/outside')

    def test_missing_fingerprint_context_fails_closed(self):
        self.assertTrue(self.blockers(fingerprint=None))
        self.assertTrue(self.blockers(revision=None))
        self.assertTrue(self.blockers(engineering=None))

    def test_valid_fixture_passes_without_product_approval(self):
        self.assertEqual(self.blockers(), [])

    def test_invalid_engineering_stage_fails_closed(self):
        for stage in ('waived', '', None, [], 1):
            with self.subTest(stage=stage):
                self.ledger['items'][0]['stage'] = stage
                self.assertTrue(any('invalid stage' in blocker for blocker in self.blockers()))
                self.ledger_path.write_text(json.dumps(self.ledger))
                with self.assertRaisesRegex(ValueError, 'engineering stage'):
                    p.load_engineering(self.ledger_path)

    def test_missing_stage_is_prototype_release_not_waiver(self):
        self.ledger['items'][0]['status'] = 'requires_measurement'
        self.assertTrue(any('Engineering item unresolved' in blocker for blocker in self.blockers()))
        self.assertEqual(p.deferred_items(self.ledger), [])

    def test_postprototype_open_items_are_deferred_not_closed(self):
        for stage in ('order_checklist', 'hardware_validation', 'product_release'):
            with self.subTest(stage=stage):
                item = self.ledger['items'][0]
                item.update(stage=stage, status='requires_measurement')
                counts, blockers = p.evaluate(
                    {'sheets': [{'violations': []}]}, {'violations': [], 'unconnected_items': []}, [],
                    self.reviews['reviews'], fingerprint=self.fingerprint, revision='A4', review_revision='A4',
                    engineering=self.ledger)
                self.assertEqual(blockers, [])
                self.assertEqual(counts['engineering_open_items'], 1)
                self.assertEqual(counts['engineering_prototype_blockers'], 0)
                self.assertEqual(counts['engineering_deferred_items'], 1)
                self.assertEqual(p.deferred_items(self.ledger), [item])
                self.assertEqual(item['status'], 'requires_measurement')

    def test_deferred_invalid_status_or_closed_without_evidence_still_blocks(self):
        item = self.ledger['items'][0]
        item.update(stage='hardware_validation', status='waived')
        self.assertTrue(any('invalid status' in blocker for blocker in self.blockers()))
        item.update(status='closed', evidence=[])
        self.assertTrue(any('closure lacks evidence' in blocker for blocker in self.blockers()))

    def test_stale_or_unbound_approval_fails(self):
        self.reviews['reviews'][0]['design_fingerprint'] = 'b' * 64
        self.assertTrue(any('stale or unbound' in b for b in self.blockers()))
        del self.reviews['reviews'][0]['design_fingerprint']
        self.assertTrue(any('stale or unbound' in b for b in self.blockers()))

    def test_old_review_and_ledger_revisions_fail(self):
        self.assertTrue(any('revision mismatch' in b for b in self.blockers(review_revision='A3')))
        self.ledger['revision'] = 'A3'
        self.assertTrue(any('ledger revision mismatch' in b for b in self.blockers()))

    def test_every_unresolved_status_blocks_despite_all_signatures(self):
        for status in ('open', 'requires_measurement', 'requires_supplier', 'approved', None):
            self.ledger['items'][0]['status'] = status
            self.assertTrue(self.blockers(), status)

    def test_closed_without_evidence_and_duplicate_items_fail(self):
        self.ledger['items'][0]['evidence'] = []
        self.assertTrue(any('lacks evidence' in b for b in self.blockers()))
        self.ledger['items'].append(self.ledger['items'][0])
        self.assertIn('Duplicate engineering item IDs', self.blockers())

    def test_missing_referenced_rf_evidence_fails(self):
        (self.root / 'models/rf.s2p').unlink()
        with self.assertRaisesRegex(ValueError, 'missing'):
            self.current_fingerprint()

    def test_docs_and_external_rf_model_changes_invalidate_signatures(self):
        for filename in ('docs/constraints.md', 'models/rf.s2p'):
            path = self.root / filename
            before = self.current_fingerprint()
            path.write_text(path.read_text() + 'Changed test condition.\n')
            after = self.current_fingerprint()
            self.assertNotEqual(before, after)
            self.assertTrue(any('stale or unbound' in b for b in self.blockers(fingerprint=after)))

    def test_approval_metadata_is_not_recursive_but_requirements_are_bound(self):
        self.reviews['reviews'][0]['reviewer'] = 'DIFFERENT TEST FIXTURE'
        self.review_path.write_text(json.dumps(self.reviews))
        self.assertEqual(self.current_fingerprint(), self.fingerprint)
        self.reviews['reviews'][0]['requirement'] = 'NEW TEST REQUIREMENT'
        self.assertNotEqual(self.current_fingerprint(), self.fingerprint)

    def test_signoff_cited_as_evidence_does_not_invalidate_itself(self):
        self.ledger['items'][0]['evidence'].append('hardware/preorder-reviews.json')
        before = self.current_fingerprint()
        self.reviews['reviews'][0]['evidence'] = 'SIGNED LATER, TEST ONLY'
        self.review_path.write_text(json.dumps(self.reviews))
        self.assertEqual(self.current_fingerprint(), before)

    def test_generated_reports_do_not_hash_themselves(self):
        for filename in ('reports/preflight-A4.json', 'reports/arbitrary-output.json'):
            (self.root / filename).write_text(json.dumps({'report_type': 'prototype_preflight',
                                                       'generated_utc': 'test fixture'}))
        self.assertEqual(self.current_fingerprint(), self.fingerprint)

    def test_generated_report_cannot_be_closure_evidence(self):
        (self.root / 'reports/preflight-A4.json').write_text('{}')
        self.ledger['items'][0]['evidence'] = ['reports/preflight-A4.json']
        with self.assertRaisesRegex(ValueError, 'not engineering evidence'):
            self.current_fingerprint()

    def test_malformed_ledger_schema_fails(self):
        for ledger in ({}, {'schema_version': 1, 'items': [{}]}):
            self.ledger_path.write_text(json.dumps(ledger))
            with self.assertRaises(ValueError):
                p.load_engineering(self.ledger_path)

    def run_mocked_main(self, mutate=False, excluded=None):
        output = self.root / 'reports/preflight-A4.json'
        commands = []

        def fake_check(command, destination, allowed=(0,)):
            commands.append(command)
            if '--severity-exclusions' in command:
                return {'sheets': [{'violations': excluded or []}]}
            if 'erc' in command:
                return {'sheets': [{'violations': []}]}
            if 'drc' in command:
                return {'violations': [], 'unconnected_items': []}
            if 'hardware/audit_connectivity.py' in command:
                return []
            if 'hardware/audit_design.py' in command:
                netlist = Path(command[command.index('--netlist') + 1])
                self.assertTrue(netlist.is_file())
                self.assertEqual(netlist.name, 'fresh.xml')
                if mutate:
                    (self.root / 'docs/constraints.md').write_text('Concurrent modification.\n')
            return {'checks': [{'pass': True}]}

        def fake_export(command, **kwargs):
            Path(command[command.index('--output') + 1]).write_text('<export/>')

        with patch.object(p, 'ROOT', self.root), patch.object(p, 'checked_json', side_effect=fake_check), \
                patch.object(p.subprocess, 'check_output', return_value='test-version'), \
                patch.object(p.subprocess, 'run', side_effect=fake_export), \
                patch('sys.argv', ['preflight', '--kicad-python', 'test-only-python',
                                   '--output', str(output)]), contextlib.redirect_stdout(io.StringIO()):
            code = p.main()
        return code, json.loads(output.read_text()), commands

    def test_main_passes_current_board_and_fresh_xml_to_every_check(self):
        code, report, commands = self.run_mocked_main()
        self.assertEqual(code, 0)
        self.assertEqual(report['status'], 'REQUIRES_OWNER_ORDER_APPROVAL')
        self.assertEqual(report['revision'], 'A4')
        self.assertIn('not a validated product', report['scope'])
        for command in commands:
            if 'erc' not in command:
                self.assertIn(str(self.design['board']), command)

    def test_main_blocks_concurrent_input_mutation(self):
        code, report, _ = self.run_mocked_main(mutate=True)
        self.assertEqual(code, 2)
        self.assertIn('Design inputs changed during preflight; rerun', report['blockers'])

    def test_main_blocks_any_unknown_native_exclusion(self):
        item = {'type': 'pin_to_pin', 'excluded': True, 'items': []}
        code, report, _ = self.run_mocked_main(excluded=[item])
        self.assertEqual(code, 2)
        self.assertTrue(any('Unreviewed native ERC exclusion' in b for b in report['blockers']))

    def test_main_blocks_multiple_native_exclusions(self):
        item = {'type': 'pin_to_pin', 'excluded': True, 'items': []}
        code, report, _ = self.run_mocked_main(excluded=[item, item])
        self.assertEqual(code, 2)
        self.assertTrue(any('Unreviewed native ERC exclusion' in b for b in report['blockers']))

    def test_main_does_not_overwrite_project_source(self):
        with patch.object(p, 'ROOT', self.root), \
                patch('sys.argv', ['preflight', '--kicad-python', 'test-only-python',
                                   '--output', str(self.metadata)]):
            with self.assertRaisesRegex(ValueError, 'overwrite'):
                p.main()


if __name__ == '__main__':
    unittest.main()
