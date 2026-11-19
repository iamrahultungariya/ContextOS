import pytest
from pathlib import Path

def test_manifest_lifecycle_and_integrity(tmp_path: Path):
    from contextos.manifest import ManifestManager, InstallationManifest

    mgr = ManifestManager(root_dir=tmp_path)
    manifest = mgr.initialize_manifest(
        project_id="test-proj",
        version="2.0.0",
        adapters_installed=["claude_desktop", "cursor"]
    )
    assert isinstance(manifest, InstallationManifest)
    assert manifest.project_id == "test-proj"
    assert manifest.version == "2.0.0"
    assert manifest.manifest_hash is not None

    # Verify integrity
    check = mgr.verify_integrity(manifest)
    assert check["valid"] is True
    assert check["tampered"] is False

    # Corrupt a field and verify detection
    manifest.version = "9.9.9"
    tampered_check = mgr.verify_integrity(manifest)
    assert tampered_check["valid"] is False
    assert tampered_check["tampered"] is True

def test_manifest_persistence_and_loading(tmp_path: Path):
    from contextos.manifest import ManifestManager

    mgr = ManifestManager(root_dir=tmp_path)
    manifest = mgr.initialize_manifest(project_id="persist-proj", version="2.0.0")
    saved_path = mgr.save_manifest(manifest)
    assert saved_path.exists()

    loaded = mgr.load_manifest()
    assert loaded is not None
    assert loaded.project_id == "persist-proj"
    assert loaded.manifest_hash == manifest.manifest_hash
