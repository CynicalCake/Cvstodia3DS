#!/usr/bin/env python3
"""Mechanical check of a private receipt; not a fidelity or rights validator."""
import argparse
import hashlib
import json
from pathlib import Path


def check(receipt, root):
    errors = []
    if not isinstance(receipt, dict):
        return ['receipt must be an object']
    for key in ('scene_id', 'game_version', 'engine_commit', 'converter_version'):
        if not isinstance(receipt.get(key), str) or not receipt[key].strip():
            errors.append(f'{key}: missing or invalid')
    for key in ('missing', 'substitutes'):
        if receipt.get(key) != []:
            errors.append(f'{key}: must be an explicit empty list to pass')
    files = receipt.get('files')
    if not isinstance(files, list) or not files:
        return errors + ['files: nonempty list required']
    seen = set()
    for i, entry in enumerate(files):
        try:
            if not isinstance(entry, dict):
                raise ValueError('expected object')
            if entry.get('origin') not in ('local-source', 'local-conversion'):
                raise ValueError('invalid origin label')
            rel = Path(entry['path'])
            path = (root / rel).resolve()
            if rel.is_absolute() or not path.is_relative_to(root) or path in seen:
                raise ValueError('absolute, escaped or duplicate path')
            seen.add(path)
            if not path.is_file():
                raise ValueError('missing file')
            h = hashlib.sha256()
            with path.open('rb') as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                    h.update(chunk)
            if h.hexdigest() != entry.get('sha256'):
                raise ValueError('SHA-256 mismatch')
        except (OSError, KeyError, TypeError, ValueError) as exc:
            errors.append(f'files[{i}]: {exc}')
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('receipt', type=Path)
    parser.add_argument('local_root', type=Path)
    args = parser.parse_args()
    try:
        root = args.local_root.resolve(strict=True)
        if not root.is_dir():
            raise ValueError('local_root must be a directory')
        receipt = json.loads(args.receipt.read_text(encoding='utf-8-sig'))
        errors = check(receipt, root)
    except (OSError, ValueError) as exc:
        errors = [str(exc)]
    if errors:
        print('FAIL: ' + '\nFAIL: '.join(errors))
        return 1
    print('PASS: receipt fields and file hashes only; fidelity and provenance require manual verification.')
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
