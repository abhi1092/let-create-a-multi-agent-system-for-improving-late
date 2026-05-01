"""Code snapshot store for HLS optimization search tree nodes."""

from __future__ import annotations

import hashlib
import os
import shutil


class SnapshotManager:
    """Manages per-node HLS source file snapshots on disk."""

    def __init__(self, snapshots_dir: str = "snapshots") -> None:
        self._dir = snapshots_dir

    def _node_dir(self, node_id: int) -> str:
        return os.path.join(self._dir, f"node_{node_id:03d}")

    def save_snapshot(self, node_id: int, source_files: dict[str, str]) -> str:
        """Save source files for a node. Returns the content hash."""
        node_dir = self._node_dir(node_id)
        os.makedirs(node_dir, exist_ok=True)
        for filename, content in source_files.items():
            path = os.path.join(node_dir, filename)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as f:
                f.write(content)
        return self.compute_hash(source_files)

    def load_snapshot(self, node_id: int) -> dict[str, str]:
        """Read all files from a node's snapshot directory."""
        node_dir = self._node_dir(node_id)
        if not os.path.isdir(node_dir):
            raise FileNotFoundError(f"Snapshot not found: {node_dir}")
        result: dict[str, str] = {}
        for root, _dirs, files in os.walk(node_dir):
            for fname in files:
                full_path = os.path.join(root, fname)
                rel_path = os.path.relpath(full_path, node_dir)
                with open(full_path) as f:
                    result[rel_path] = f.read()
        return result

    def restore_snapshot(self, node_id: int, target_dir: str) -> None:
        """Copy snapshot files into a target directory."""
        files = self.load_snapshot(node_id)
        os.makedirs(target_dir, exist_ok=True)
        for filename, content in files.items():
            path = os.path.join(target_dir, filename)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as f:
                f.write(content)

    @staticmethod
    def compute_hash(source_files: dict[str, str]) -> str:
        """SHA-256 hash of concatenated file contents (sorted by name)."""
        h = hashlib.sha256()
        for name in sorted(source_files.keys()):
            h.update(name.encode())
            h.update(source_files[name].encode())
        return h.hexdigest()

    def list_snapshots(self) -> list[int]:
        """List available snapshot node IDs."""
        if not os.path.isdir(self._dir):
            return []
        ids: list[int] = []
        for entry in os.listdir(self._dir):
            if entry.startswith("node_") and os.path.isdir(
                os.path.join(self._dir, entry)
            ):
                try:
                    ids.append(int(entry.removeprefix("node_")))
                except ValueError:
                    continue
        return sorted(ids)

    def delete_snapshot(self, node_id: int) -> None:
        """Remove a snapshot directory."""
        node_dir = self._node_dir(node_id)
        if os.path.isdir(node_dir):
            shutil.rmtree(node_dir)
