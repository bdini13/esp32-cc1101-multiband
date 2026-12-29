#!/usr/bin/env python3
"""Current-revision fresh-netlist parity plus four temporary fault injections.

Run with KiCad's pcbnew-enabled Python. This tests pad/net/value/footprint
parity, not routed connectivity: airwires need not be zero for this unit test.
No test runs at import time and no checked-in XML cache is trusted.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'hardware'))


def current_inputs(metadata):
    data = json.loads(metadata.read_text())
    if data.get('schema_version') != 1 or not data.get('revision'):
        raise ValueError('Invalid current design metadata')
    paths = []
    for key, suffix in [('board', '.kicad_pcb'), ('schematic', '.kicad_sch')]:
        value = data[key]
        if Path(value).is_absolute():
            raise ValueError('Metadata requires repository-relative paths')
        path = (metadata.parent / value).resolve()
        path.relative_to(ROOT)
        if not path.is_file() or path.suffix != suffix:
            raise ValueError('Missing current ' + key + ': ' + str(path))
        paths.append(path)
    return data['revision'], *paths


def cli_path():
    explicit = os.environ.get('KICAD_CLI')
    if explicit:
        return explicit
    found = shutil.which('kicad-cli')
    if found:
        return found
    # The pcbnew Python may be embedded inside KiCad.app on macOS.
    for parent in Path(sys.executable).resolve().parents:
        candidate = parent / 'MacOS/kicad-cli'
        if candidate.is_file():
            return str(candidate)
    raise RuntimeError('Set KICAD_CLI to the KiCad CLI executable')


class ConnectivityTests(unittest.TestCase):
    metadata = ROOT / 'hardware/design-revision.json'

    @classmethod
    def setUpClass(cls):
        cls.revision, cls.source, cls.schematic = current_inputs(cls.metadata)
        cls.temporary = tempfile.TemporaryDirectory(prefix='cc1101-parity-test-')
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.directory = Path(cls.temporary.name)
        cls.xml = cls.directory / 'fresh.xml'
        subprocess.run([cli_path(), 'sch', 'export', 'netlist', '--format', 'kicadxml',
                        '--output', str(cls.xml), str(cls.schematic)], check=True,
                       capture_output=True, text=True, cwd=ROOT)

    def test_current_fresh_schematic_matches_candidate_pads(self):
        self.native_case('baseline')

    def native_case(self, kind):
        # Isolate native SWIG ownership for each injected mutation. KiCad 10.0.6
        # on macOS returned bare SwigPyObject after a removed footprint was GC'd
        # between repeated LoadBoard calls in one Python process.
        result = subprocess.run([sys.executable, str(Path(__file__).resolve()),
                                 '--native-case', kind, '--board', str(self.source),
                                 '--xml', str(self.xml), '--directory', str(self.directory)],
                                cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_injected_wrong_net(self):
        self.native_case('net')

    def test_injected_wrong_value(self):
        self.native_case('value')

    def test_injected_wrong_footprint(self):
        self.native_case('footprint')

    def test_injected_missing_component(self):
        self.native_case('missing')


def check_native(kind, source, xml, directory):
    import pcbnew as p
    from audit_connectivity import compare
    if kind == 'baseline':
        problems = compare(xml, source)
        if problems:
            raise ValueError('Current schematic parity failed: ' + repr(problems))
        return
    board = p.LoadBoard(str(source))
    footprint = next(fp for fp in board.GetFootprints() if fp.GetReference() == 'R31')
    if kind == 'net':
        pad = next(pad for pad in footprint.Pads() if pad.GetNumber() == '1')
        original = pad.GetNetname()
        ground = board.FindNet('/GND') or board.FindNet('GND')
        if not ground:
            raise ValueError('Expected current ground net')
        pad.SetNet(ground)
        if original == pad.GetNetname():
            raise ValueError('Injection did not change pad net')
    elif kind == 'value':
        footprint.SetValue('TEST-INJECTED-WRONG')
    elif kind == 'footprint':
        footprint.SetFPID(p.LIB_ID('TEST-Wrong', 'TEST-Wrong'))
    elif kind == 'missing':
        board.Remove(footprint)
    else:
        raise ValueError('Unknown native test case')
    output = directory / (kind + '-injected.kicad_pcb')
    p.SaveBoard(str(output), board)
    if not compare(xml, output):
        raise ValueError(kind + ' fault was not detected')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--metadata', type=Path, default=ConnectivityTests.metadata)
    parser.add_argument('--kicad-cli', help='CLI path; alternatively set KICAD_CLI')
    parser.add_argument('--native-case', help=argparse.SUPPRESS)
    for name in ('board', 'xml', 'directory'):
        parser.add_argument('--' + name, type=Path, help=argparse.SUPPRESS)
    args, remaining = parser.parse_known_args()
    if args.native_case:
        check_native(args.native_case, args.board, args.xml, args.directory)
        raise SystemExit(0)
    ConnectivityTests.metadata = args.metadata.resolve()
    if args.kicad_cli:
        os.environ['KICAD_CLI'] = args.kicad_cli
    unittest.main(argv=[sys.argv[0], *remaining])
