#!/usr/bin/env python3
"""Publish a verified SD staging tree and its receipt to local releases."""

import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import struct
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo


ZIP_NAME = "Cvstodia3DS.zip"
CHANGELOG = "CHANGELOG.md"
MANIFEST = "manifest.json"
RELEASE_FILES = {ZIP_NAME, CHANGELOG, MANIFEST}
CHUNK_SIZE = 1024 * 1024


def digest(path):
    checksum = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(CHUNK_SIZE), b""):
            checksum.update(chunk)
    return checksum.hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def reject_link(path):
    metadata = path.lstat()
    if stat.S_ISLNK(metadata.st_mode) or getattr(metadata, "st_file_attributes", 0) & 0x400:
        raise ValueError(f"Links and reparse points are unsupported: {path}")
    return metadata


def safe_part(part):
    stem = part.split(".", 1)[0]
    return (
        bool(part)
        and part not in {".", ".."}
        and not part.endswith((" ", "."))
        and not re.search(r'[<>:"/\\|?*\x00-\x1f]', part)
        and not re.fullmatch(r"(?:CON|PRN|AUX|NUL|COM[0-9¹²³]|LPT[0-9¹²³])", stem, re.I)
    )


def sd_path(value):
    parts = value.split("/")
    if len(parts) < 3 or parts[0] != "3ds" or not all(map(safe_part, parts)):
        raise ValueError(f"Expected SD path under 3ds/<app>/: {value}")
    return PurePosixPath(value)


def version_map(value):
    return isinstance(value, dict) and bool(value) and all(
        key.strip() and isinstance(version, str) and version.strip()
        for key, version in value.items()
    )


def receipt_fields(receipt):
    if not isinstance(receipt, dict) or type(receipt.get("schema")) is not int or receipt["schema"] != 1:
        raise ValueError("Expected a release receipt with schema 1")
    milestone, build = receipt.get("milestone"), receipt.get("build")
    if not isinstance(milestone, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,39}", milestone):
        raise ValueError("Invalid milestone")
    if type(build) is not int or not 1 <= build <= 999999:
        raise ValueError("Build must be an integer between 1 and 999999")
    commits = receipt.get("commits")
    if not version_map(commits) or set(commits) != {"main", "engine", "research"} or not all(
        re.fullmatch(r"[0-9a-f]{40}", commit) for commit in commits.values()
    ):
        raise ValueError("Expected exact Git commits for main, engine, and research")
    if not version_map(receipt.get("versions")):
        raise ValueError("Record the toolchain and relevant format/tool versions")
    checks = receipt.get("validation")
    if not isinstance(checks, dict) or set(checks) != {"build", "azahar", "hardware"}:
        raise ValueError("Record build, azahar, and hardware validation separately")
    for name, check in checks.items():
        allowed = {"passed", "pending"} if name == "hardware" else {"passed"}
        if (
            not isinstance(check, dict)
            or check.get("status") not in allowed
            or not isinstance(check.get("evidence"), str)
            or not check["evidence"].strip()
        ):
            raise ValueError(f"Validation {name} requires {sorted(allowed)} and an evidence reference")
    files, entry = receipt.get("files"), receipt.get("entrypoint")
    if not version_map(files) or not isinstance(entry, str) or entry not in files:
        raise ValueError("The complete payload and its entrypoint must be declared")
    if len(sd_path(entry).parts) != 3 or not entry.casefold().endswith(".3dsx"):
        raise ValueError("Entrypoint must be a .3dsx directly under 3ds/<app>/")
    for name, checksum in files.items():
        sd_path(name)
        if not re.fullmatch(r"[0-9a-f]{64}", checksum):
            raise ValueError(f"Missing or invalid SHA-256 for {name}")
    scope = receipt.get("scope")
    if not isinstance(scope, str) or not scope.strip():
        raise ValueError("Record the integrated scope under test")
    return f"{milestone.lower()}-build-{build:06d}"


def raise_walk_error(error):
    raise error


def inventory(stage):
    paths = {}
    folded_names = set()
    for directory, folders, names in os.walk(stage, onerror=raise_walk_error):
        if Path(directory) == stage and (names or set(folders) != {"3ds"}):
            raise ValueError("Stage must contain only the 3ds directory")
        for name in folders + names:
            path = Path(directory) / name
            relative = path.relative_to(stage).as_posix()
            mode = reject_link(path).st_mode
            if not safe_part(name) or relative.casefold() in folded_names:
                raise ValueError(f"Invalid or case-colliding SD path: {relative}")
            folded_names.add(relative.casefold())
            if name in names:
                if not stat.S_ISREG(mode):
                    raise ValueError(f"Not a regular file: {path}")
                paths[relative] = path
    return paths


def verify_entrypoint(path):
    with path.open("rb") as stream:
        header = stream.read(32)
    if len(header) != 32:
        raise ValueError(f"Truncated 3DSX: {path}")
    magic, header_size, reloc_size, version, _, code, rodata, data, bss = struct.unpack(
        "<4sHH6I", header
    )
    minimum = header_size + 3 * reloc_size + code + rodata + data - bss
    if magic != b"3DSX" or not (header_size >= 32 and reloc_size and not version and code and bss <= data):
        raise ValueError(f"Invalid 3DSX: {path}")
    if path.stat().st_size < minimum:
        raise ValueError(f"Incomplete 3DSX payload: {path}")


def assemble(destination, files, receipt, changelog):
    with ZipFile(destination / ZIP_NAME, "w") as archive:
        for name in sorted(files):
            entry = ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = (stat.S_IFREG | 0o644) << 16
            checksum = hashlib.sha256()
            with files[name].open("rb") as source, archive.open(entry, "w", force_zip64=True) as output:
                for chunk in iter(lambda: source.read(CHUNK_SIZE), b""):
                    output.write(chunk)
                    checksum.update(chunk)
            if checksum.hexdigest() != receipt["files"][name]:
                raise ValueError(f"Payload SHA-256 differs from receipt: {name}")
    (destination / CHANGELOG).write_bytes(changelog)
    manifest = dict(receipt, zip_sha256=digest(destination / ZIP_NAME),
                    changelog_sha256=digest(destination / CHANGELOG))
    (destination / MANIFEST).write_bytes(
        (json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
    )
    return manifest


@contextmanager
def publish_lock(root):
    path = root / ".publish.lock"
    if path.exists():
        reject_link(path)
    with path.open("a+b") as lock:
        lock.seek(0)
        if os.name == "nt":
            import msvcrt

            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def verify_release(folder, allow_empty=False):
    reject_link(folder)
    files = {entry.name for entry in folder.iterdir()}
    if allow_empty and not files:
        return None
    if files != RELEASE_FILES:
        raise ValueError(f"Unexpected release directory contents: {folder}")
    for name in files:
        reject_link(folder / name)
    manifest = read_json(folder / MANIFEST)
    if (manifest["zip_sha256"] != digest(folder / ZIP_NAME)
            or manifest["changelog_sha256"] != digest(folder / CHANGELOG)):
        raise ValueError(f"Stored release hash mismatch: {folder}")
    return manifest


def retire_previous(previous):
    if previous.exists():
        with TemporaryDirectory(prefix=".retired-", dir=previous.parent) as temporary:
            previous.rename(Path(temporary) / "previous")


def publish(root, stage, receipt, changelog):
    build_id = receipt_fields(receipt)
    files = inventory(stage)
    if files.keys() != receipt["files"].keys():
        missing = sorted(receipt["files"].keys() - files.keys())
        unexpected = sorted(files.keys() - receipt["files"].keys())
        raise ValueError(f"Payload mismatch. Missing: {missing}. Unexpected: {unexpected}.")
    verify_entrypoint(files[receipt["entrypoint"]])
    root.mkdir(parents=True, exist_ok=True)
    reject_link(root)
    latest, previous = root / "latest", root / ".previous-latest"
    history = root / "history"
    with publish_lock(root):
        if previous.exists():
            verify_release(previous, allow_empty=True)
            if not latest.exists():
                previous.rename(latest)
            else:
                verify_release(latest)
                retire_previous(previous)
        current = verify_release(latest, allow_empty=True) if latest.exists() else None
        if (current and current["milestone"].casefold() == receipt["milestone"].casefold()
                and current["build"] > receipt["build"]):
            raise ValueError("An older build cannot replace latest for the same milestone")
        with TemporaryDirectory(prefix=".stage-", dir=root) as temporary:
            candidate = Path(temporary) / "candidate"
            candidate.mkdir()
            manifest = assemble(candidate, files, receipt, changelog)
            history.mkdir(exist_ok=True)
            reject_link(history)
            archived = history / build_id
            if archived.exists():
                if verify_release(archived) != manifest:
                    raise ValueError(f"Build identifier already used: {build_id}")
            else:
                history_candidate = Path(temporary) / "history"
                shutil.copytree(candidate, history_candidate)
                history_candidate.rename(archived)
            if current == manifest:
                return latest, manifest
            if latest.exists():
                latest.rename(previous)
            try:
                candidate.rename(latest)
            except OSError:
                if previous.exists():
                    previous.rename(latest)
                raise
            retire_previous(previous)
    return latest, manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", required=True, type=Path)
    parser.add_argument("--receipt", required=True, type=Path)
    parser.add_argument("--changelog", required=True, type=Path)
    parser.add_argument("--releases-dir", type=Path, default=Path(__file__).resolve().parents[3] / "releases")
    args = parser.parse_args()
    try:
        reject_link(args.stage)
        stage = args.stage.resolve(strict=True)
        if not stage.is_dir() or args.releases_dir.resolve().is_relative_to(stage):
            raise ValueError("Stage must be a directory separate from the releases tree")
        changelog = args.changelog.read_text(encoding="utf-8-sig")
        if not changelog.strip():
            raise ValueError("Changelog cannot be empty")
        latest, manifest = publish(args.releases_dir.absolute(), stage, read_json(args.receipt),
                                   changelog.encode("utf-8"))
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.exit(1, f"Publication failed: {error}\n")
    print(f"{latest / ZIP_NAME}\nSHA-256 {manifest['zip_sha256']}")


if __name__ == "__main__":
    main()
