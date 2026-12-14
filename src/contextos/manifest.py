"""ContextOS Installation Manifest & State Diagnostics.

Maintains an immutable, cryptographically verifiable installation manifest
tracking OS, runtime, schema versions, installed adapters, checksums, and recovery states.
"""

from __future__ import annotations

from contextos.storage.files import atomic_write
import hashlib
import json
import os
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class AdapterRecord(BaseModel):
    name: str
    config_path: str
    status: str = "installed"
    installed_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class InstallationManifest(BaseModel):
    project_id: str
    version: str = "2.0.0"
    schema_version: int = 2
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    os_info: str = Field(default_factory=lambda: f"{platform.system()} {platform.release()} ({platform.machine()})")
    python_version: str = Field(default_factory=lambda: sys.version.split()[0])
    adapters_installed: List[str] = Field(default_factory=list)
    adapter_records: List[AdapterRecord] = Field(default_factory=list)
    checksums: Dict[str, str] = Field(default_factory=dict)
    manifest_hash: Optional[str] = None

    def compute_hash(self) -> str:
        """Deterministic SHA-256 hash of canonical manifest representation."""
        data = self.model_dump(exclude={"manifest_hash"})
        canonical_json = json.dumps(data, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()


class ManifestManager:
    """Manages creation, persistence, loading, and integrity verification of manifests."""

    def __init__(self, root_dir: Optional[Path] = None):
        self.root_dir = Path(root_dir) if root_dir else Path("contextos")
        self.manifest_path = self.root_dir / "manifest.json"

    def initialize_manifest(
        self,
        project_id: str,
        version: str = "2.0.0",
        adapters_installed: Optional[List[str]] = None,
        adapter_records: Optional[List[AdapterRecord]] = None,
        checksums: Optional[Dict[str, str]] = None,
    ) -> InstallationManifest:
        manifest = InstallationManifest(
            project_id=project_id,
            version=version,
            adapters_installed=adapters_installed or [],
            adapter_records=adapter_records or [],
            checksums=checksums or {},
        )
        manifest.manifest_hash = manifest.compute_hash()
        return manifest

    def save_manifest(self, manifest: InstallationManifest) -> Path:
        self.root_dir.mkdir(parents=True, exist_ok=True)
        manifest.updated_at = datetime.now(timezone.utc).isoformat()
        manifest.manifest_hash = manifest.compute_hash()
        atomic_write(self.manifest_path, manifest.model_dump_json(indent=2))
        return self.manifest_path

    def load_manifest(self, path: Optional[Path] = None) -> Optional[InstallationManifest]:
        target = path or self.manifest_path
        if not target.exists():
            return None
        try:
            content = target.read_text(encoding="utf-8")
            data = json.loads(content)
            return InstallationManifest(**data)
        except Exception:
            return None

    def verify_integrity(self, manifest: InstallationManifest) -> Dict[str, Any]:
        if not manifest.manifest_hash:
            return {
                "valid": False,
                "tampered": True,
                "reason": "Missing manifest hash",
            }
        expected_hash = manifest.compute_hash()
        if expected_hash != manifest.manifest_hash:
            return {
                "valid": False,
                "tampered": True,
                "reason": f"Hash mismatch. Stored: {manifest.manifest_hash}, Computed: {expected_hash}",
            }
        return {
            "valid": True,
            "tampered": False,
            "hash": expected_hash,
        }
