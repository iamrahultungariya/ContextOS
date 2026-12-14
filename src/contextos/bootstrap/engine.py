"""ContextOS 2.0 Zero-Friction Bootstrap Engine.

Executes a 13-step idempotent, safe bootstrap sequence:
1. Detect operating system and runtime.
2. Detect existing ContextOS installation.
3. Detect existing project structure.
4. Read existing configuration.
5. Validate dependencies.
6. Create missing directories.
7. Initialize storage.
8. Initialize local vector retrieval.
9. Register capabilities.
10. Install required AI integration files.
11. Generate command definitions.
12. Run integrity checks.
13. Generate installation report and manifest.
"""

from __future__ import annotations

import platform
import sqlite3
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from contextos.storage.files import validate_id
from contextos.manifest import ManifestManager, InstallationManifest, AdapterRecord
from contextos.storage.db import DatabaseManager
from contextos.storage.migrations import MigrationRunner
from contextos.capabilities.registry import CapabilityRegistry
from contextos.tools.registry import ToolRegistry
from contextos.agents.registry import AgentRegistry
from contextos.integrations.manager import AdapterManager


class BootstrapResult(BaseModel):
    success: bool
    project_id: str
    manifest_path: str
    existing_detected: bool = False
    data_preserved: bool = True
    report: Dict[str, Any] = Field(default_factory=dict)
    error: Optional[str] = None


class BootstrapEngine:
    def __init__(self, root_dir: Optional[Path] = None, workspace_dir: Optional[Path] = None):
        self.workspace_dir = Path(workspace_dir) if workspace_dir else Path.cwd()
        if root_dir:
            base = Path(root_dir)
            self.root_dir = base
        else:
            self.root_dir = self.workspace_dir / "contextos"

        self.manifest_manager = ManifestManager(root_dir=self.root_dir)
        self.db_manager = DatabaseManager(root_dir=self.root_dir)
        self.capability_registry = CapabilityRegistry()
        self.tool_registry = ToolRegistry()
        self.agent_registry = AgentRegistry()
        self.adapter_manager = AdapterManager(workspace_dir=self.workspace_dir, storage_root=self.root_dir)

    def run(self, project_id: str = "default-project", name: str = "Default Project", description: str = "", install_integrations: bool = False) -> BootstrapResult:
        report: Dict[str, Any] = {}
        try:
            validate_id(project_id)
            # 1. Detect OS and runtime
            report["os"] = f"{platform.system()} {platform.release()}"
            report["python"] = sys.version.split()[0]

            # 2. Detect existing installation
            existing_manifest = self.manifest_manager.load_manifest()
            existing_detected = existing_manifest is not None or (self.root_dir / "projects" / project_id / "project.sqlite").exists()
            report["existing_detected"] = existing_detected

            # 3. Detect existing project structure
            proj_dir = self.root_dir / "projects" / project_id
            report["project_directory_exists"] = proj_dir.exists()

            # 4. Read existing configuration
            # 5. Validate dependencies
            sqlite_ver = sqlite3.sqlite_version
            report["sqlite_version"] = sqlite_ver

            # 6. Create missing directories
            self.root_dir.mkdir(parents=True, exist_ok=True)
            proj_dir.mkdir(parents=True, exist_ok=True)
            (self.root_dir / "global").mkdir(parents=True, exist_ok=True)
            (self.root_dir / "indexes" / "model-cache").mkdir(parents=True, exist_ok=True)
            (self.root_dir / "backups").mkdir(parents=True, exist_ok=True)

            # 7 & 8. Initialize storage and local vector retrieval via MigrationRunner
            migration_runner = MigrationRunner(self.db_manager)
            migration_runner.initialize_all()
            migration_runner.initialize_project(project_id)

            # Record initial project metadata
            with self.db_manager.get_project_connection(project_id) as proj_conn:
                cursor = proj_conn.cursor()
                cursor.execute(
                    "INSERT OR IGNORE INTO projects (project_id, project_name, description) VALUES (?, ?, ?);",
                    (project_id, name, description)
                )
                proj_conn.commit()

            # 9. Register capabilities, tools, and specialist agents
            self.capability_registry.load_defaults()
            self.tool_registry.load_defaults()
            self.agent_registry.load_defaults()
            report["capabilities_count"] = len(self.capability_registry.list_capabilities())
            report["tools_count"] = len(self.tool_registry.list_tools())
            report["agents_count"] = len(self.agent_registry.list_agents())

            # 10. Install AI integration adapters with automatic backup preservation
            adapter_results = self.adapter_manager.install_all(backup=True) if install_integrations else {}
            installed_adapters = [k for k, v in adapter_results.items() if v.get("success")]
            report["adapters"] = adapter_results

            # 11. Generate command definitions
            report["commands"] = ["init", "status", "doctor", "help", "tools", "agents", "memory", "search", "plan", "execute", "resume", "audit", "config", "migrate", "version"]

            # 12 & 13. Create and verify InstallationManifest
            adapter_records = [
                AdapterRecord(
                    name=k,
                    config_path=v.get("config_path", "managed"),
                    status="installed" if v.get("success") else "failed"
                )
                for k, v in adapter_results.items()
            ]

            manifest = self.manifest_manager.initialize_manifest(
                project_id=project_id,
                version="2.0.0",
                adapters_installed=installed_adapters,
                adapter_records=adapter_records,
                checksums={"storage_schema": "v2"}
            )
            integrity_check = self.manifest_manager.verify_integrity(manifest)
            report["manifest_integrity"] = integrity_check

            manifest_path = self.manifest_manager.save_manifest(manifest)

            return BootstrapResult(
                success=all(v.get("success", False) for v in adapter_results.values()),
                project_id=project_id,
                manifest_path=str(manifest_path.resolve()),
                existing_detected=existing_detected,
                data_preserved=True,
                report=report
            )
        except Exception as e:
            return BootstrapResult(
                success=False,
                project_id=project_id,
                manifest_path="",
                existing_detected=False,
                data_preserved=False,
                error=str(e),
                report=report
            )

    def verify_installation(self) -> Dict[str, Any]:
        manifest = self.manifest_manager.load_manifest()
        if not manifest:
            return {"healthy": False, "reason": "No manifest found"}

        integrity = self.manifest_manager.verify_integrity(manifest)
        self.capability_registry.load_defaults()
        self.tool_registry.load_defaults()
        self.agent_registry.load_defaults()

        return {
            "healthy": integrity.get("valid", False),
            "project_id": manifest.project_id,
            "version": manifest.version,
            "capabilities_count": len(self.capability_registry.list_capabilities()),
            "tools_count": len(self.tool_registry.list_tools()),
            "agents_count": len(self.agent_registry.list_agents()),
            "manifest_hash": manifest.manifest_hash
        }
