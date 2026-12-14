"""
ContextOS Pre-Emptive Tool Payload Sanitizer
Intercepts tool stdout/stderr before context injection, stashing oversized payloads
into disk attachments and providing a structured summary with error frames.
"""

from dataclasses import dataclass
from pathlib import Path
import re
import time
import uuid
from contextos.storage.files import contained_path, validate_id, atomic_write
from typing import Optional


@dataclass
class SanitizedPayload:
    is_sanitized: bool
    original_bytes: int
    estimated_tokens: int
    content: str
    attachment_path: Optional[str] = None
    error_summary: Optional[str] = None


class ToolPayloadSanitizer:
    """Safeguards agent context by intercepting and summarizing large tool outputs."""

    def __init__(
        self,
        storage_root: Optional[Path] = None,
        max_tokens: int = 1200,
        max_bytes: int = 15000,
    ):
        self.storage_root = Path(storage_root) if storage_root else Path("contextos")
        self.max_tokens = max_tokens
        self.max_bytes = max_bytes

    def estimate_tokens(self, text: str) -> int:
        """Heuristic token estimation: ~4 chars per token for English text/code."""
        if not text:
            return 0
        return max(1, len(text) // 4)

    def extract_error_summary(self, text: str, max_lines: int = 20) -> str:
        """Extracts critical error frames, tracebacks, and test failures."""
        lines = text.splitlines()
        if len(lines) <= max_lines:
            return text

        error_lines = []
        is_capturing_tb = False
        tb_count = 0

        for line in lines:
            line_strip = line.strip()
            # Capture traceback block
            if "Traceback (most recent call last)" in line:
                is_capturing_tb = True
                error_lines.append(line)
                continue

            if is_capturing_tb:
                error_lines.append(line)
                tb_count += 1
                if tb_count > 15 or (line_strip and not line.startswith(" ") and not line.startswith("\t")):
                    is_capturing_tb = False
                continue

            # Capture failure lines, error patterns
            if re.search(r"\b(FAILED|ERROR|Exception|Error:|AssertionError|SyntaxError|TypeError|ValueError)\b", line):
                error_lines.append(line)

        # Include header & footer context if error lines are sparse
        summary_parts = []
        # First 3 lines
        summary_parts.append("\n".join(lines[:3]))

        if error_lines:
            summary_parts.append("... [Detected Error / Diagnostics Frames] ...")
            summary_parts.append("\n".join(error_lines[:15]))

        # Last 5 lines
        summary_parts.append("... [Tail Output] ...")
        summary_parts.append("\n".join(lines[-5:]))

        return "\n".join(summary_parts)

    def sanitize(
        self,
        project_id: str,
        chat_id: str,
        tool_name: str,
        raw_output: str,
        call_id: Optional[str] = None,
    ) -> SanitizedPayload:
        """Sanitizes raw output: stashes to disk if oversize, returns safe summary."""
        raw_bytes = len(raw_output.encode("utf-8", errors="replace"))
        tokens = self.estimate_tokens(raw_output)

        if raw_bytes <= self.max_bytes and tokens <= self.max_tokens:
            return SanitizedPayload(
                is_sanitized=False,
                original_bytes=raw_bytes,
                estimated_tokens=tokens,
                content=raw_output,
            )

        # Oversize: Generate attachment storage path
        cid = validate_id(call_id) if call_id else f"output_{uuid.uuid4().hex}"
        attachment_dir = contained_path(self.storage_root, "projects", validate_id(project_id), "attachments", validate_id(chat_id))
        attachment_dir.mkdir(parents=True, exist_ok=True)
        attachment_file = attachment_dir / f"{cid}.log"

        atomic_write(attachment_file, raw_output)

        # Extract diagnostics
        error_summary = self.extract_error_summary(raw_output)
        sanitized_content = (
            f"[CONTEXTOS PAYLOAD SANITIZER: OUTPUT TRUNCATED]\n"
            f"- Original Size: {raw_bytes:,} bytes (~{tokens:,} tokens)\n"
            f"- Tool: {tool_name}\n"
            f"- Stored Attachment: {attachment_file.as_posix()}\n"
            f"\n--- Diagnostic & Error Snippet ---\n"
            f"{error_summary}\n"
            f"--- End of Sanitized Output (Retrieve full output via disk if needed) ---"
        )

        return SanitizedPayload(
            is_sanitized=True,
            original_bytes=raw_bytes,
            estimated_tokens=tokens,
            content=sanitized_content,
            attachment_path=str(attachment_file),
            error_summary=error_summary,
        )
