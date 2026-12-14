"""ContextOS Unified Command Service.

Acts as the single point of execution for all commands across CLI and AI slash-command interfaces.
"""

from __future__ import annotations

import json
import platform
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
import uuid
import os
from contextos.storage.files import atomic_write, file_lock, validate_id

from contextos.capabilities.registry import CapabilityRegistry
from contextos.tools.registry import ToolRegistry
from contextos.agents.registry import AgentRegistry
from contextos.manifest import ManifestManager
from contextos.storage.db import DatabaseManager
from contextos.storage.migrations import MigrationRunner
from contextos.mcp.tools import ContextOSToolHandlers
from contextos.orchestrator.orchestrator import CentralOrchestrator
from contextos.orchestrator.subagent_controller import ExplicitSubagentController
from contextos.execution.durable_checkpoint import DurableCheckpointManager
from contextos.execution.recovery_controller import RecoveryController
from contextos.security.permissions import PermissionEngine
from contextos.communication.store import ImmutableMessageStore
from contextos.communication.protocol import CACPMessage
from .models import CommandRequest, CommandResponse


class ContextOSCommandService:
    def __init__(self, root_dir: Optional[Path] = None, executor=None):
        self.root_dir = Path(root_dir or os.environ.get("CONTEXTOS_ROOT", "contextos")).resolve()
        self.manifest_manager = ManifestManager(root_dir=self.root_dir)
        self.db_manager = DatabaseManager(root_dir=self.root_dir)
        self.handlers = ContextOSToolHandlers(db_manager=self.db_manager)

        # Initialize registries
        self.capability_registry = CapabilityRegistry()
        self.capability_registry.load_defaults()
        self.capability_registry.get("orchestration.native").enabled = executor is not None

        self.tool_registry = ToolRegistry()
        self.tool_registry.load_defaults()

        self.agent_registry = AgentRegistry()
        self.agent_registry.load_defaults()

        # Initialize execution, checkpoint, security, and recovery engines
        self.checkpoint_manager = DurableCheckpointManager(storage_dir=self.root_dir / "checkpoints")
        self.recovery_controller = RecoveryController(checkpoint_manager=self.checkpoint_manager)
        self.permission_engine = PermissionEngine()
        self.subagent_controller = ExplicitSubagentController(agent_registry=self.agent_registry)

        self.orchestrator = CentralOrchestrator(checkpoint_manager=self.checkpoint_manager, executor=executor)
        self._message_store = None

        self.audit_path = self.root_dir / "logs" / "audit.jsonl"
        self.audit_log: List[Dict[str, Any]] = []

    @property
    def message_store(self):
        if self._message_store is None:
            self._message_store = ImmutableMessageStore(storage_dir=self.root_dir / "messages")
        return self._message_store

    def _record_audit(self, event):
        with file_lock(self.audit_path.with_suffix(".lock")):
            with self.audit_path.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(event) + "\n")
                stream.flush()
                os.fsync(stream.fileno())
        self.audit_log.append(event)
        self.audit_log = self.audit_log[-1000:]


    def execute(self, command: str, params: Optional[Dict[str, Any]] = None, caller: str = "internal") -> CommandResponse:
        params = params or {}
        req = CommandRequest(command=command, params=params, caller=caller)
        start_time = time.time()
        exec_id = str(uuid.uuid4())

        dispatch_table: Dict[str, Callable[[Dict[str, Any]], CommandResponse]] = {
            "version": self._cmd_version,
            "init": self._cmd_init,
            "bootstrap": self._cmd_bootstrap,
            "status": self._cmd_status,
            "doctor": self._cmd_doctor,
            "help": self._cmd_help,
            "tools": self._cmd_tools,
            "agents": self._cmd_agents,
            "memory": self._cmd_memory,
            "search": self._cmd_search,
            "plan": self._cmd_plan,
            "execute": self._cmd_execute,
            "resume": self._cmd_resume,
            "audit": self._cmd_audit,
            "config": self._cmd_config,
            "migrate": self._cmd_migrate,
            "daemon": self._cmd_daemon,
            "load-context": self._cmd_load_context,
            "budget": self._cmd_budget,
            "checkpoint": self._cmd_checkpoint,
            "create-checkpoint": self._cmd_checkpoint,
        }

        handler = dispatch_table.get(command)
        if not handler:
            duration = (time.time() - start_time) * 1000
            audit_event = {
                "execution_id": exec_id,
                "command": command,
                "status": "rejected",
                "caller": caller,
                "duration_ms": duration,
                "error": f"Unknown command: '{command}'"
            }
            self._record_audit(audit_event)
            return CommandResponse(
                success=False,
                command=command,
                error=f"Unknown command: '{command}'",
                audit_event=audit_event
            )

        try:
            resp = handler(params)
            duration = (time.time() - start_time) * 1000
            audit_event = {
                "execution_id": exec_id,
                "command": command,
                "status": "success" if resp.success else "failed",
                "caller": caller,
                "duration_ms": duration,
                "error": resp.error
            }
            resp.audit_event = audit_event
            self._record_audit(audit_event)
            return resp
        except Exception as e:
            duration = (time.time() - start_time) * 1000
            audit_event = {
                "execution_id": exec_id,
                "command": command,
                "status": "error",
                "caller": caller,
                "duration_ms": duration,
                "error": str(e)
            }
            self._record_audit(audit_event)
            return CommandResponse(
                success=False,
                command=command,
                error=str(e),
                audit_event=audit_event
            )

    # 1. version
    def _cmd_version(self, params: Dict[str, Any]) -> CommandResponse:
        return CommandResponse(
            success=True,
            command="version",
            data={
                "version": "2.0.0",
                "architecture": "Local project memory with optional host execution adapter",
                "protocol": "CACP/1.0"
            }
        )

    # 2. init
    def _cmd_init(self, params: Dict[str, Any]) -> CommandResponse:
        project_id = params.get("project_id") or params.get("id") or "default-project"
        name = params.get("name") or "Default Project"
        description = params.get("description", "")

        runner = MigrationRunner(self.db_manager)
        runner.initialize_all()
        res = self.handlers.init_project(project_id, name, description)
        manifest = self.manifest_manager.initialize_manifest(project_id=project_id, version="2.0.0")
        self.manifest_manager.save_manifest(manifest)

        return CommandResponse(
            success=res.get("success", True),
            command="init",
            data={"project_id": project_id, "name": name, "status": "initialized", "manifest_hash": manifest.manifest_hash}
        )

    # 2b. bootstrap
    def _cmd_bootstrap(self, params: Dict[str, Any]) -> CommandResponse:
        from contextos.bootstrap.engine import BootstrapEngine
        project_id = params.get("project_id", "default-project")
        engine = BootstrapEngine(root_dir=self.root_dir)
        res = engine.run(project_id=project_id, install_integrations=bool(params.get("install_integrations", False)))
        is_success = res.success if hasattr(res, "success") else (res.get("success", True) if isinstance(res, dict) else True)
        res_data = res.model_dump() if hasattr(res, "model_dump") else (res if isinstance(res, dict) else {"result": str(res)})
        return CommandResponse(
            success=is_success,
            command="bootstrap",
            error=res.error or (None if is_success else "Integration setup incomplete. Check manual adapter instructions."),
            data=res_data
        )

    # 3. status
    def _cmd_status(self, params: Dict[str, Any]) -> CommandResponse:
        manifest = self.manifest_manager.load_manifest()
        return CommandResponse(
            success=True,
            command="status",
            data={
                "project_id": manifest.project_id if manifest else "uninitialized",
                "version": "2.0.0",
                "subagents_authorized": False,  # Always false by default
                "capabilities_count": len(self.capability_registry.list_capabilities()),
                "tools_count": len(self.tool_registry.list_tools()),
                "agents_count": len(self.agent_registry.list_agents()),
                "root_dir": str(self.root_dir.resolve())
            }
        )

    # 4. doctor
    def _cmd_doctor(self, params: Dict[str, Any]) -> CommandResponse:
        checks = {}
        all_ok = True

        # Python
        checks["python"] = {"version": sys.version.split()[0], "ok": sys.version_info >= (3, 10)}
        if not checks["python"]["ok"]:
            all_ok = False

        # SQLite
        try:
            conn = sqlite3.connect(str(self.db_manager.logs_dir / "doctor.sqlite"))
            mode = conn.execute("PRAGMA journal_mode = WAL;").fetchone()[0]
            if mode.lower() != "wal":
                raise RuntimeError("WAL unavailable")
            conn.close()
            checks["sqlite_wal"] = {"ok": True, "version": sqlite3.sqlite_version}
        except Exception as e:
            checks["sqlite_wal"] = {"ok": False, "error": str(e)}
            all_ok = False

        # sqlite-vec
        try:
            import sqlite_vec
            conn = sqlite3.connect(":memory:")
            conn.enable_load_extension(True)
            sqlite_vec.load(conn)
            conn.close()
            checks["sqlite_vec"] = {"ok": True}
        except Exception as e:
            checks["sqlite_vec"] = {"ok": False, "error": str(e)}
            all_ok = False

        # fastembed
        try:
            from fastembed import TextEmbedding
            checks["fastembed"] = {"ok": True}
        except Exception as e:
            checks["fastembed"] = {"ok": False, "error": str(e)}
            all_ok = False

        return CommandResponse(
            success=all_ok,
            command="doctor",
            data={
                "verdict": "PASS" if all_ok else "FAIL",
                "checks": checks
            }
        )

    # 5. help
    def _cmd_help(self, params: Dict[str, Any]) -> CommandResponse:
        return CommandResponse(
            success=True,
            command="help",
            data={
                "cli_commands": [
                    "contextos init", "contextos bootstrap", "contextos status", "contextos doctor", "contextos help",
                    "contextos tools", "contextos agents", "contextos memory", "contextos search",
                    "contextos plan", "contextos execute", "contextos resume", "contextos checkpoint",
                    "contextos load-context", "contextos budget", "contextos daemon",
                    "contextos audit", "contextos config", "contextos migrate", "contextos version"
                ],
                "ai_slash_commands": [
                    "/ctx init", "/ctx bootstrap", "/ctx status", "/ctx doctor", "/ctx help", "/ctx tools",
                    "/ctx agents", "/ctx memory", "/ctx search", "/ctx plan", "/ctx execute",
                    "/ctx resume", "/ctx checkpoint", "/ctx load-context", "/ctx budget", "/ctx daemon",
                    "/ctx audit", "/ctx config", "/ctx migrate", "/ctx version",
                    "/subagents"
                ],
                "subagent_policy": "subagents_enabled = false by default; requires explicit /subagents per task"
            }
        )

    # 6. tools
    def _cmd_tools(self, params: Dict[str, Any]) -> CommandResponse:
        tools = [t.model_dump() for t in self.tool_registry.list_tools()]
        return CommandResponse(
            success=True,
            command="tools",
            data={"tools": tools, "count": len(tools)}
        )

    # 7. agents
    def _cmd_agents(self, params: Dict[str, Any]) -> CommandResponse:
        agents = [a.model_dump() for a in self.agent_registry.list_agents()]
        return CommandResponse(
            success=True,
            command="agents",
            data={"agents": agents, "count": len(agents)}
        )

    # 8. memory
    def _cmd_memory(self, params: Dict[str, Any]) -> CommandResponse:
        project_id = params.get("project_id", "default-project")
        facts = self.handlers.project_engine.list_facts(project_id)
        decisions = self.handlers.project_engine.list_decisions(project_id)
        return CommandResponse(
            success=True,
            command="memory",
            data={
                "project_id": project_id,
                "facts_count": len(facts),
                "decisions_count": len(decisions),
                "facts": [f.model_dump() if hasattr(f, "model_dump") else f for f in facts],
                "decisions": [d.model_dump() if hasattr(d, "model_dump") else d for d in decisions]
            }
        )

    # 9. search
    def _cmd_search(self, params: Dict[str, Any]) -> CommandResponse:
        project_id = params.get("project_id", "default-project")
        query = params.get("query", "")
        top_k = params.get("top_k", 5)
        results = self.handlers.resilient_search(project_id, query, top_k=top_k, mode=params.get("mode") or "hybrid")
        return CommandResponse(
            success=True,
            command="search",
            data=results
        )

    # 10. plan
    def _cmd_plan(self, params: Dict[str, Any]) -> CommandResponse:
        request = params.get("request", "Default objective")
        mode = params.get("mode")
        tasks = self.orchestrator.planner.plan(request=request, mode=mode)
        return CommandResponse(
            success=True,
            command="plan",
            data={
                "status": "ready",
                "mode": mode or self.orchestrator.planner.detect_mode(request),
                "tasks": [t.model_dump() for t in tasks],
                "execution_authority": {
                    "native_execution": True,
                    "subagents_authorized": False
                }
            }
        )

    # 11. execute
    def _cmd_execute(self, params: Dict[str, Any]) -> CommandResponse:
        request = params.get("request") or "Default execution task"
        mode = params.get("mode")
        task_id = params.get("task_id") or f"task-{uuid.uuid4().hex[:6]}"
        exec_id = params.get("execution_id") or str(uuid.uuid4())

        if params.get("subagents"):
            return CommandResponse(success=False, command="execute", error="No specialist execution adapter is installed; no work was dispatched.", data={"status": "unsupported", "execution_id": exec_id, "execution_authority": {"native_execution": False, "subagents_authorized": True}})
        project_id = validate_id(params.get("project_id") or "default-project")
        orch_res = self.orchestrator.coordinate(request=request, mode=mode, execution_id=exec_id, project_id=project_id)

        # Record verified execution outcome in immutable CACP message store
        cacp_msg = CACPMessage(
            sender="orchestrator",
            receiver="client",
            task_id=task_id,
            execution_id=exec_id,
            message_type="task_result" if orch_res["success"] else "error",
            payload={
                "request": request,
                "mode": orch_res.get("mode"),
                "results": orch_res.get("results", {})
            },
            provenance={
                "source_ids": ["orchestrator.native"],
                "verification_status": "supported" if orch_res["success"] else "unverified"
            }
        )
        self.message_store.append_message(cacp_msg)

        data = {
            "execution_id": exec_id,
            "status": "completed" if orch_res["success"] else "failed",
            "execution_authority": orch_res["execution_authority"],
            "completed_tasks": [t.model_dump() for t in orch_res.get("completed_tasks", [])],
            "cacp_message_id": cacp_msg.message_id,
            "results": orch_res.get("results", {})
        }
        return CommandResponse(
            success=orch_res["success"],
            command="execute",
            data=data,
            error=orch_res.get("error")
        )

    # 12. resume
    def _cmd_resume(self, params: Dict[str, Any]) -> CommandResponse:
        execution_id = params.get("execution_id")
        project_id = params.get("project_id") or "default-project"
        if execution_id:
            rec_state = self.recovery_controller.recover(execution_id, project_id=project_id)
            rec_state["status"] = "state_restored" if rec_state.get("success") else "not_recovered"
            rec_state["execution_resumed"] = False
            return CommandResponse(success=rec_state.get("success", False), command="resume", data=rec_state, error=rec_state.get("error"))
        chat_id = params.get("chat_id") or "default-chat"
        res = self.handlers.recover_checkpoint(project_id, chat_id)
        res["execution_resumed"] = False
        return CommandResponse(success=res.get("recovered", False), command="resume", data=res, error=None if res.get("recovered") else res.get("reason"))

    # 13. audit
    def _cmd_audit(self, params: Dict[str, Any]) -> CommandResponse:
        from collections import deque
        events = deque(maxlen=1000)
        total = 0
        with file_lock(self.audit_path.with_suffix(".lock")):
            if self.audit_path.exists():
                with self.audit_path.open(encoding="utf-8") as stream:
                    for line in stream:
                        events.append(json.loads(line))
                        total += 1
        return CommandResponse(success=True, command="audit", data={"events": list(events), "total_events": total})

    # 14. config
    def _cmd_config(self, params: Dict[str, Any]) -> CommandResponse:
        return CommandResponse(
            success=True,
            command="config",
            data={"storage_root": str(self.root_dir.resolve()), "execution_mode": "native" if self.orchestrator.executor else "unavailable"}
        )

    # 15. migrate
    def _cmd_migrate(self, params: Dict[str, Any]) -> CommandResponse:
        runner = MigrationRunner(self.db_manager)
        projects = [p.name for p in self.db_manager.projects_dir.iterdir() if (p / "project.sqlite").is_file()]
        runner.initialize_all(active_projects=projects)
        return CommandResponse(
            success=True,
            command="migrate",
            data={"status": "migrated", "version": 2, "projects": projects}
        )

    # 16. daemon
    def _cmd_daemon(self, params: Dict[str, Any]) -> CommandResponse:
        from contextos.daemon import EmbeddingDaemon, EmbeddingDaemonClient
        action = params.get("action") or params.get("subcommand") or "status"
        port = int(params.get("port") or 58421)
        client = EmbeddingDaemonClient(port=port)

        if action == "start":
            daemon = EmbeddingDaemon(port=port)
            res = daemon.start_background()
            return CommandResponse(
                success=res.get("success", False),
                command="daemon",
                data=res,
                error=res.get("error")
            )
        elif action == "stop":
            stopped = client.stop()
            return CommandResponse(
                success=True,
                command="daemon",
                data={"stopped": stopped, "port": port}
            )
        elif action == "status":
            status = client.status()
            running = status is not None
            return CommandResponse(
                success=True,
                command="daemon",
                data={"running": running, "port": port, "details": status or {}}
            )
        else:
            return CommandResponse(
                success=False,
                command="daemon",
                error=f"Unknown daemon action: '{action}'. Use start, stop, or status."
            )

    # 17. load-context
    def _cmd_load_context(self, params: Dict[str, Any]) -> CommandResponse:
        manifest = self.manifest_manager.load_manifest()
        project_id = params.get("project_id") or (manifest.project_id if manifest else "default-project")

        facts = self.handlers.project_engine.list_facts(project_id, limit=10)
        decisions = self.handlers.project_engine.list_decisions(project_id, limit=10)

        # Check for latest checkpoint
        last_checkpoint = None
        cp_dir = self.root_dir / "checkpoints"
        if cp_dir.exists():
            cp_files = sorted(cp_dir.glob("*.json"), key=lambda f: f.stat().st_mtime, reverse=True)
            for path in cp_files:
                cp = self.checkpoint_manager.load_checkpoint(path.stem)
                if cp and cp.project_id == project_id and self.checkpoint_manager.verify_integrity(cp):
                    last_checkpoint = cp
                    break

        # Build clean, high-density context block
        lines = [
            "## ContextOS 2.0 Context Block",
            f"- **Project:** {project_id} | **Architecture:** Native-First Hybrid Orchestration",
            "- **Subagent Invariant:** `subagents_enabled = false` (strict native execution; subagents require explicit user /subagents command)",
            f"- **Active Architectural Decisions ({len(decisions)}):**"
        ]
        if decisions:
            for d in decisions[:10]:
                rat = f" ({d.rationale})" if d.rationale else ""
                lines.append(f"  - [{d.decision_id}] {d.decision}{rat}")
        else:
            lines.append("  - (None recorded yet)")

        lines.append(f"- **Recorded Active Facts ({len(facts)}):**")
        if facts:
            for f in facts[:10]:
                fact_text = f.content if hasattr(f, "content") else getattr(f, "fact_statement", str(f))
                category = f.category if hasattr(f, "category") else "general"
                lines.append(f"  - [{category}] {fact_text}")
        else:
            lines.append("  - (None recorded yet)")

        lines.append("- **Execution & Checkpoint State:**")
        if last_checkpoint:
            completed_str = ", ".join(last_checkpoint.completed_stages) or "none"
            pending_str = ", ".join(last_checkpoint.pending_stages) or "none"
            lines.append(f"  - Checkpoint ID: `{last_checkpoint.checkpoint_id}` (Task: `{last_checkpoint.task_id}`)")
            lines.append(f"  - Completed Stages: {completed_str}")
            lines.append(f"  - Pending Stages: {pending_str}")
            lines.append(f"  - Resume Stage: `{last_checkpoint.next_action}`")
        else:
            lines.append("  - Status: Clean state / Ready to plan and execute next phase.")

        context_block = "\n".join(lines)
        from contextos.context.budget import ContextBudget
        budget = ContextBudget()
        cap = int(params.get("context_limit") or self.db_manager.config.execution.max_working_tokens)
        if cap < 1:
            raise ValueError("Context limit must be positive")
        while budget.estimate_tokens(context_block) > cap:
            index = next((i for i in range(len(lines)-1, -1, -1) if lines[i].startswith("  - [")), None)
            if index is None:
                raise ValueError("Checkpoint and project metadata exceed the context limit")
            lines.pop(index)
            context_block = "\n".join(lines) + "\n[Some records omitted to fit the context limit]"
        est_tokens = budget.estimate_tokens(context_block)

        return CommandResponse(
            success=True,
            command="load-context",
            data={
                "project_id": project_id,
                "context_block": context_block,
                "decisions_count": len(decisions),
                "facts_count": len(facts),
                "last_checkpoint": last_checkpoint.model_dump() if last_checkpoint else None,
                "estimated_tokens": est_tokens
            }
        )

    # 18. budget
    def _cmd_budget(self, params: Dict[str, Any]) -> CommandResponse:
        max_tokens = int(params.get("max_tokens") or 200000)
        if max_tokens <= 0:
            raise ValueError("max_tokens must be positive")
        context = self._cmd_load_context(params)
        used = context.data["estimated_tokens"]
        from contextos.context.governor import ContextBudgetGovernor
        status = ContextBudgetGovernor(default_max_tokens=max_tokens).assess(used, max_tokens)
        return CommandResponse(success=True, command="budget", data={
            "project_id": context.data["project_id"], "max_tokens": max_tokens,
            "used_tokens": used, "remaining_tokens": status.remaining_tokens,
            "remaining_percent": status.remaining_percent, "band": status.band.value,
            "status": "WARNING" if used >= max_tokens * .85 else "SAFE",
            "scope": "assembled_context_block_estimate", "model_usage_measured": False,
            "recommended_action": status.recommended_action,
            "report": f"Context Budget Report  -  assembled ContextOS block: approximately {used} tokens of {max_tokens}. Host prompt and output tokens are not measured.",
        })

    # 19. checkpoint
    def _cmd_checkpoint(self, params: Dict[str, Any]) -> CommandResponse:
        exec_id = params.get("execution_id") or str(uuid.uuid4())
        task_id = params.get("task_id") or "task-manual"
        stages_raw = params.get("stages") or params.get("stage") or ""
        stages = [s.strip() for s in stages_raw.split(",") if s.strip()] if isinstance(stages_raw, str) else list(stages_raw)
        next_action = params.get("next_action") or "continue"
        is_batch = bool(params.get("batch", False))

        if is_batch or len(stages) > 1:
            batch = self.checkpoint_manager.begin_batch(execution_id=exec_id, task_id=task_id)
            for stage in stages:
                batch.mark_stage_complete(stage)
            batch.next_action = next_action
            cp = batch.to_checkpoint(checkpoint_id=f"cp-{uuid.uuid4().hex}")
            cp.project_id = validate_id(params.get("project_id") or "default-project")
            self.checkpoint_manager.save_checkpoint(cp)
        else:
            from contextos.execution.durable_checkpoint import DurableCheckpoint
            cp_id = f"cp-{uuid.uuid4().hex}"
            cp = DurableCheckpoint(
                checkpoint_id=cp_id,
                execution_id=exec_id,
                task_id=task_id,
                completed_stages=stages,
                next_action=next_action
            )
            cp.project_id = validate_id(params.get("project_id") or "default-project")
            self.checkpoint_manager.save_checkpoint(cp)

        return CommandResponse(
            success=True,
            command="checkpoint",
            data={
                "checkpoint_id": cp.checkpoint_id,
                "execution_id": cp.execution_id,
                "completed_stages": cp.completed_stages,
                "next_action": cp.next_action,
                "integrity_hash": cp.integrity_hash
            }
        )
