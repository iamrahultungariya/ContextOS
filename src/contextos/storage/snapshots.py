"""
ContextOS Markdown Snapshot Generator
Generates human-readable Markdown snapshots for project state and chat state.
"""

from pathlib import Path
from contextos.storage.files import validate_id
import time
import uuid
from typing import Dict, List, Optional
from contextos.storage.db import DatabaseManager

class SnapshotManager:
    """Creates and manages human-readable Markdown snapshots for projects and chats."""

    def __init__(self, db_manager: DatabaseManager):
        self.db_manager = db_manager

    def generate_project_snapshot(self, project_id: str) -> Path:
        """Generate a structured Markdown snapshot of the project's state."""
        proj_dir = self.db_manager.ensure_project_directories(project_id)
        snapshots_dir = proj_dir / "snapshots"
        ts = int(time.time())
        snapshot_file = snapshots_dir / f"project_state_{ts}_{uuid.uuid4().hex}.md"
        latest_file = snapshots_dir / "latest.md"

        with self.db_manager.get_project_connection(project_id) as conn:
            proj_row = conn.execute("SELECT * FROM projects WHERE project_id = ?;", (project_id,)).fetchone()
            proj_name = proj_row["project_name"] if proj_row else project_id
            proj_desc = proj_row["description"] if proj_row else ""

            # Fetch active facts
            facts = conn.execute(
                "SELECT category, content, confidence, verification_status FROM project_facts WHERE project_id = ? AND status = 'active' ORDER BY category;",
                (project_id,),
            ).fetchall()

            # Fetch active decisions
            decisions = conn.execute(
                "SELECT decision, rationale, timestamp FROM decisions WHERE project_id = ? AND status = 'active' ORDER BY timestamp DESC;",
                (project_id,),
            ).fetchall()

            # Fetch active task states
            tasks = conn.execute(
                "SELECT task_id, objective, execution_mode, status FROM task_states WHERE project_id = ? ORDER BY priority;",
                (project_id,),
            ).fetchall()

        # Build Markdown content
        lines = [
            f"# Project State Snapshot: {proj_name}",
            f"**Project ID:** `{project_id}`  ",
            f"**Generated:** `{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(ts))}`  ",
            f"**Description:** {proj_desc}\n",
            "---",
            "## 1. Project Facts & Architecture",
        ]

        if not facts:
            lines.append("_No project facts recorded yet._\n")
        else:
            by_category: Dict[str, List[str]] = {}
            for f in facts:
                cat = f["category"].capitalize()
                by_category.setdefault(cat, []).append(
                    f"- **{f['content']}** (Verification: `{f['verification_status']}`, Confidence: {f['confidence']:.2f})"
                )
            for cat, items in by_category.items():
                lines.append(f"### {cat}")
                lines.extend(items)
                lines.append("")

        lines.extend([
            "---",
            "## 2. Active Decisions",
        ])

        if not decisions:
            lines.append("_No decisions recorded yet._\n")
        else:
            for d in decisions:
                lines.append(f"- **Decision:** {d['decision']}")
                lines.append(f"  - **Rationale:** {d['rationale']}")
            lines.append("")

        lines.extend([
            "---",
            "## 3. Tasks & Execution States",
        ])

        if not tasks:
            lines.append("_No task states recorded._\n")
        else:
            for t in tasks:
                lines.append(f"- **Task `{t['task_id']}`:** {t['objective']} (Mode: `{t['execution_mode']}`, Status: `{t['status']}`)")
            lines.append("")

        content = "\n".join(lines)
        with open(snapshot_file, "w", encoding="utf-8") as f:
            f.write(content)

        with open(latest_file, "w", encoding="utf-8") as f:
            f.write(content)

        return snapshot_file

    def generate_chat_snapshot(self, project_id: str, chat_id: str) -> Path:
        """
        Generate chat state snapshot strictly conforming to Section 6 Chat State Template.
        """
        validate_id(chat_id)
        proj_dir = self.db_manager.ensure_project_directories(project_id)
        snapshots_dir = proj_dir / "snapshots"
        ts = int(time.time())
        snapshot_file = snapshots_dir / f"chat_{chat_id}_{ts}_{uuid.uuid4().hex}.md"
        latest_file = snapshots_dir / f"chat_{chat_id}_latest.md"

        objective = "Unspecified objective"
        current_stage = "initial"
        completed: List[str] = []
        pending: List[str] = []
        decisions: List[str] = []
        constraints: List[str] = []
        blockers: List[str] = []
        next_action = ""
        last_cp = str(ts)

        with self.db_manager.get_project_connection(project_id) as conn:
            # Check latest task checkpoint for chat
            cp_row = conn.execute(
                "SELECT * FROM task_checkpoints WHERE chat_id = ? ORDER BY created_at DESC LIMIT 1;",
                (chat_id,),
            ).fetchone()
            if cp_row:
                current_stage = cp_row["stage_id"] or "in_progress"
                next_action = cp_row["next_action"] or ""
                last_cp = str(cp_row["created_at"])
                import json
                try:
                    if cp_row["completed_items"]:
                        completed = json.loads(cp_row["completed_items"])
                    if cp_row["pending_items"]:
                        pending = json.loads(cp_row["pending_items"])
                    if cp_row["blockers"]:
                        blockers = json.loads(cp_row["blockers"])
                except Exception:
                    pass

            # Check task state
            task_row = conn.execute(
                "SELECT objective FROM task_states WHERE chat_id = ? ORDER BY updated_at DESC LIMIT 1;",
                (chat_id,),
            ).fetchone()
            if task_row:
                objective = task_row["objective"]

            # Check decisions in chat
            dec_rows = conn.execute(
                "SELECT decision FROM decisions WHERE chat_id = ? AND status = 'active';",
                (chat_id,),
            ).fetchall()
            decisions = [r["decision"] for r in dec_rows]

            # Check constraints in chat memory
            con_rows = conn.execute(
                "SELECT content FROM chat_memory WHERE chat_id = ? AND category = 'constraint' AND status = 'active';",
                (chat_id,),
            ).fetchall()
            constraints = [r["content"] for r in con_rows]

        # Format according to Section 6
        content = f"""# Chat State Snapshot

```yaml
chat_id: {chat_id}
project_id: {project_id}

objective: {objective}

context:
  current_stage: {current_stage}

completed:
{self._format_yaml_list(completed)}

pending:
{self._format_yaml_list(pending)}

decisions:
{self._format_yaml_list(decisions)}

constraints:
{self._format_yaml_list(constraints)}

blockers:
{self._format_yaml_list(blockers)}

next_action: {next_action or 'Awaiting user instruction'}

last_checkpoint: {last_cp}
```
"""
        with open(snapshot_file, "w", encoding="utf-8") as f:
            f.write(content)

        with open(latest_file, "w", encoding="utf-8") as f:
            f.write(content)

        return snapshot_file

    def _format_yaml_list(self, items: List[str]) -> str:
        if not items:
            return "  []"
        return "\n".join([f"  - {item}" for item in items])
