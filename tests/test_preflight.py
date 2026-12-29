#!/usr/bin/env python3
from pathlib import Path
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from preflight import evaluate, REQUIRED_REVIEWS

class PreflightTests(unittest.TestCase):
    def setUp(self):
        self.erc = {'sheets': [{'violations': []}]}
        self.drc = {'violations': [], 'unconnected_items': []}
        self.bom = [{'Qty per board': '1', 'Proposed part': 'example'}]
        self.reviews = [{'id': name, 'status': 'approved', 'reviewer': 'test fixture',
                         'evidence': 'test only', 'design_fingerprint': 'a' * 64}
                        for name in REQUIRED_REVIEWS]
        self.context = {'fingerprint': 'a' * 64, 'revision': 'A4', 'review_revision': 'A4',
                        'engineering': {'revision': 'A4', 'items': []}}

    def result(self):
        return evaluate(self.erc, self.drc, self.bom, self.reviews, **self.context)[1]

    def test_zero_drc_does_not_override_unconnected(self):
        self.drc['unconnected_items'] = [{}]
        self.assertIn('candidate_unconnected: 1', self.result())

    def test_single_owner_signoff_is_mandatory_and_sufficient(self):
        self.assertEqual(REQUIRED_REVIEWS, {'owner'})
        self.assertEqual(self.result(), [])
        self.reviews = []
        self.assertEqual(self.result(), ['Owner sign-off pending: owner'])

    def test_empty_signature_is_not_approval(self):
        self.reviews[0]['reviewer'] = ' '
        self.assertEqual(len(self.result()), 1)

    def test_populated_bom_only(self):
        self.bom += [{'Qty per board': '0', 'Proposed part': ''}]
        self.assertEqual(self.result(), [])
        self.bom[0]['Proposed part'] = ''
        self.assertIn('populated_positions_without_exact_part: 1', self.result())

    def test_erc_drc_parity_all_block(self):
        self.erc['sheets'][0]['violations'] = [{}]
        self.drc['violations'] = [{}]
        self.drc['schematic_parity'] = [{}]
        self.assertEqual(len(self.result()), 3)

    def test_duplicate_review_rejected(self):
        self.reviews += [self.reviews[0]]
        self.assertIn('Duplicate owner sign-off IDs', self.result())

    def test_artifact_failure_still_blocks_clean_native_checks(self):
        artifact={'checks':[{'pass':True},{'pass':False}]}
        counts, blockers=evaluate(self.erc,self.drc,self.bom,self.reviews,artifact,**self.context)
        self.assertEqual(counts['artifact_failed_checks'],1)
        self.assertIn('artifact_failed_checks: 1',blockers)

    def test_route_screen_failure_blocks_clean_native_checks(self):
        routes={'checks':[{'pass':False}]}
        _, blockers=evaluate(self.erc,self.drc,self.bom,self.reviews,routes=routes,**self.context)
        self.assertIn('route_screen_failed_checks: 1',blockers)

if __name__ == '__main__':
    unittest.main()
