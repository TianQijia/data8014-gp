"""Verify discussion source pins, archived Git blobs and recorded line endings.

Reads the two manifest files from disk and archived content from the Git index.
Pinned sources are read from their recorded commits; the working-tree checkout
line endings do not affect these checks. No remote availability is asserted.
"""
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess

ROOT = Path(__file__).resolve().parents[3]
BASE = Path('submissions/experiments/results/research-loop')
MANIFESTS = (BASE/'rq2-design-20261113/context-source-manifest.json',
             BASE/'topic46-discussion-20261112/context-source-manifest.json')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def safe_path(path):
    if not isinstance(path, str) or not path:
        raise ValueError(f'unsafe repository path: {path!r}')
    p = PurePosixPath(path)
    if p.is_absolute() or '..' in p.parts or '\\' in path or ':' in path:
        raise ValueError(f'unsafe repository path: {path!r}')
    return path


def git_blob(revision, path):
    safe_path(path)
    if revision != ':' and not re.fullmatch(r'[0-9a-f]{40}', revision):
        raise ValueError(f'invalid source commit: {revision!r}')
    spec = ':' + path if revision == ':' else revision + ':' + path
    return subprocess.run(['git', 'show', spec], cwd=ROOT, check=True, capture_output=True).stdout


def verify_local(entry, read_blob):
    data = read_blob(':', entry['path'])
    archived = entry.get('archive_sha256', entry['sha256'])
    if digest(data) != archived: raise ValueError(f"archive hash mismatch: {entry['path']}")
    if 'archive_sha256' in entry:
        spec = entry.get('historical_line_endings', {})
        count = spec.get('lf_prefix_lines')
        if type(count) is not int or count < 0 or spec.get('remaining_lines') != 'CRLF' or b'\r' in data:
            raise ValueError(f"invalid line-ending description: {entry['path']}")
        lines = data.splitlines(keepends=True)
        if count > len(lines): raise ValueError(f"line prefix exceeds file: {entry['path']}")
        reconstructed = b''.join(line if i < count else line.replace(b'\n', b'\r\n') for i, line in enumerate(lines))
        if digest(reconstructed) != entry['sha256']: raise ValueError(f"historical hash reconstruction mismatch: {entry['path']}")
    elif 'historical_line_endings' in entry:
        raise ValueError(f"line-ending mapping lacks archive hash: {entry['path']}")


def walk(value):
    if isinstance(value, dict):
        yield value
        for child in value.values(): yield from walk(child)
    elif isinstance(value, list):
        for child in value: yield from walk(child)


def verify_manifest(path, manifest, read_blob):
    counts = {'source_pins': 0, 'local_entries': 0, 'reconstructed': 0, 'call_artifacts': 0}
    for entry in walk(manifest):
        if 'source_commit' in entry and 'source_path' in entry:
            read_blob(entry['source_commit'], entry['source_path']); counts['source_pins'] += 1
        if 'source_commit' in entry and 'path' in entry:
            data = read_blob(entry['source_commit'], entry['path']); counts['source_pins'] += 1
            if 'sha256' in entry and digest(data) != entry['sha256']: raise ValueError(f"source hash mismatch: {entry['path']}")
        elif 'path' in entry and 'sha256' in entry:
            verify_local(entry, read_blob); counts['local_entries'] += 1
            counts['reconstructed'] += int('archive_sha256' in entry)
    for rel, entry in manifest['call_artifacts'].items():
        file = (path.parent / rel).as_posix()
        if digest(read_blob(':', file)) != entry['sha256']: raise ValueError(f'call artifact hash mismatch: {file}')
        counts['call_artifacts'] += 1
    if 'protocol_versions' in manifest:
        versions = manifest['protocol_versions']; files = manifest['local_artifacts']
        for field, name in (('draft_sent_sha256', 'protocol-draft-v1.json'), ('review_candidate_sha256', 'final-review-protocol.json'),
                            ('final_design_sha256', 'rq2-diagnostic-protocol-20261113.json')):
            if versions[field] != files[name]['sha256']: raise ValueError(f'protocol history mismatch: {field}')
        if versions['final_design_archive_sha256'] != files['rq2-diagnostic-protocol-20261113.json']['archive_sha256']:
            raise ValueError('final design archive hash mismatch')
    if 'header_normalization' in manifest:
        header = manifest['header_normalization']; local = manifest['local_artifacts']; base = path.parent
        feedback = read_blob(':', local['feedback-v3.md']['path'])
        response = read_blob(':', (base/'calls/round-topic46-20261112-b/critique.response.md').as_posix())
        if digest(feedback) != header['sent_feedback_sha256'] or not feedback.endswith(response): raise ValueError('feedback/response binding mismatch')
        if digest(feedback[:-len(response)]) != header['header_original_sha256']: raise ValueError('original header mismatch')
        if digest(read_blob(':', local['feedback-v3-header.md']['path'])) != header['normalized_sha256']: raise ValueError('normalized header mismatch')
    return counts


def main():
    for path in MANIFESTS:
        manifest = json.loads((ROOT/path).read_text(encoding='utf-8'))
        print(path.as_posix(), json.dumps(verify_manifest(path, manifest, git_blob), sort_keys=True))
    print('Git object and historical line-ending integrity passed; not experiment reproduction.')


if __name__ == '__main__': main()
