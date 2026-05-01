"""Tests for the snapshot manager."""

import os
import tempfile

import pytest

from src.snapshot_manager import SnapshotManager

SAMPLE_FILES = {
    "aes128.cpp": '#include "aes128.h"\nvoid aes_encrypt_128() {}\n',
    "aes128.h": "#ifndef AES128_H\n#define AES128_H\n#endif\n",
}


@pytest.fixture
def snap_dir(tmp_path: object) -> str:
    return str(tmp_path)


class TestSnapshotManager:
    def test_save_and_load_roundtrip(self, snap_dir: str) -> None:
        mgr = SnapshotManager(snap_dir)
        mgr.save_snapshot(0, SAMPLE_FILES)
        loaded = mgr.load_snapshot(0)
        assert loaded == SAMPLE_FILES

    def test_hash_consistency(self, snap_dir: str) -> None:
        mgr = SnapshotManager(snap_dir)
        h1 = mgr.save_snapshot(0, SAMPLE_FILES)
        h2 = SnapshotManager.compute_hash(SAMPLE_FILES)
        assert h1 == h2

    def test_hash_changes_with_content(self, snap_dir: str) -> None:
        mgr = SnapshotManager(snap_dir)
        h1 = mgr.save_snapshot(0, SAMPLE_FILES)
        modified = dict(SAMPLE_FILES)
        modified["aes128.cpp"] = "// changed\n"
        h2 = mgr.save_snapshot(1, modified)
        assert h1 != h2

    def test_restore_snapshot(self, snap_dir: str) -> None:
        mgr = SnapshotManager(snap_dir)
        mgr.save_snapshot(0, SAMPLE_FILES)
        target = os.path.join(snap_dir, "restored")
        mgr.restore_snapshot(0, target)
        for filename, content in SAMPLE_FILES.items():
            path = os.path.join(target, filename)
            assert os.path.isfile(path)
            with open(path) as f:
                assert f.read() == content

    def test_list_snapshots(self, snap_dir: str) -> None:
        mgr = SnapshotManager(snap_dir)
        mgr.save_snapshot(0, SAMPLE_FILES)
        mgr.save_snapshot(3, SAMPLE_FILES)
        mgr.save_snapshot(10, SAMPLE_FILES)
        ids = mgr.list_snapshots()
        assert ids == [0, 3, 10]

    def test_delete_snapshot(self, snap_dir: str) -> None:
        mgr = SnapshotManager(snap_dir)
        mgr.save_snapshot(0, SAMPLE_FILES)
        assert 0 in mgr.list_snapshots()
        mgr.delete_snapshot(0)
        assert 0 not in mgr.list_snapshots()

    def test_load_missing_raises(self, snap_dir: str) -> None:
        mgr = SnapshotManager(snap_dir)
        with pytest.raises(FileNotFoundError):
            mgr.load_snapshot(99)

    def test_empty_dir_list(self, snap_dir: str) -> None:
        mgr = SnapshotManager(os.path.join(snap_dir, "nonexistent"))
        assert mgr.list_snapshots() == []
