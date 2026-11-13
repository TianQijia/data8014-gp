"""Check separate archived and reconstructed historical byte identities."""
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('discussion_verifier', ROOT/'submissions/experiments/tools/verify_discussion_manifests.py')
VERIFY = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(VERIFY)


class DiscussionManifestChecks(unittest.TestCase):
    def test_mixed_line_endings_and_archive_tamper(self):
        archived = b'header\nbody\nlast\n'
        historical = b'header\nbody\r\nlast\r\n'
        entry = {'path':'test/file.md', 'sha256':VERIFY.digest(historical), 'archive_sha256':VERIFY.digest(archived),
                 'historical_line_endings':{'lf_prefix_lines':1, 'remaining_lines':'CRLF'}}
        VERIFY.verify_local(entry, lambda revision, path: archived)
        with self.assertRaisesRegex(ValueError, 'archive hash mismatch'):
            VERIFY.verify_local(entry, lambda revision, path: archived + b'changed')
        entry['historical_line_endings']['lf_prefix_lines'] = 0
        with self.assertRaisesRegex(ValueError, 'historical hash reconstruction mismatch'):
            VERIFY.verify_local(entry, lambda revision, path: archived)

    def test_pinned_source_uses_recorded_commit_and_rejects_changes(self):
        commit = 'a'*40; blob = b'historical bytes'; seen = []
        def reader(revision, path):
            seen.append((revision,path)); return blob
        manifest = {'sources':[{'source_commit':commit,'path':'src/thing.py','sha256':VERIFY.digest(blob)}], 'call_artifacts':{}}
        VERIFY.verify_manifest(Path('test/context-source-manifest.json'), manifest, reader)
        self.assertEqual(seen, [(commit,'src/thing.py')])
        manifest['sources'][0]['sha256'] = VERIFY.digest(b'other')
        with self.assertRaisesRegex(ValueError, 'source hash mismatch'):
            VERIFY.verify_manifest(Path('test/context-source-manifest.json'), manifest, reader)

    def test_call_artifact_is_resolved_against_manifest_directory(self):
        manifest = {'call_artifacts': {'calls/one/status.json': {'sha256': VERIFY.digest(b'original')}}}
        seen = []
        def reader(revision, path):
            seen.append((revision, path)); return b'tampered'
        with self.assertRaisesRegex(ValueError, 'call artifact hash mismatch'):
            VERIFY.verify_manifest(Path('results/discussion/context-source-manifest.json'), manifest, reader)
        self.assertEqual(seen, [(':', 'results/discussion/calls/one/status.json')])


if __name__ == '__main__': unittest.main()
