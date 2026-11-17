"""
ContextOS Official MCP Server
Exposes 11 standard ContextOS tools over MCP stdio protocol using mcp 2.x MCPServer.
"""

import asyncio
from typing import Any, Dict, List, Optional
from mcp.server.mcpserver import MCPServer
from contextos.mcp.tools import ContextOSToolHandlers

def create_mcp_server(handlers: Optional[ContextOSToolHandlers] = None) -> MCPServer:
    """Create and configure the ContextOS MCPServer with all registered tools."""
    tool_handlers = handlers or ContextOSToolHandlers()
    server = MCPServer("contextos", version="1.0.0")

    @server.tool(name="contextos_init_project", description="Initialize a ContextOS project workspace, directories, and schema.")
    def init_project(project_id: str, name: str, description: str = "") -> Dict[str, Any]:
        return tool_handlers.init_project(project_id, name, description)

    @server.tool(name="contextos_register_chat", description="Register a new chat conversation session under a project.")
    def register_chat(project_id: str, chat_id: str, title: str = "Untitled Chat") -> Dict[str, Any]:
        return tool_handlers.register_chat(project_id, chat_id, title)

    @server.tool(name="contextos_record_message", description="Record a conversation event into SQLite and append-only JSONL archive.")
    def record_message(project_id: str, chat_id: str, role: str, content: str, message_type: str = "text") -> Dict[str, Any]:
        return tool_handlers.record_message(project_id, chat_id, role, content, message_type)

    @server.tool(name="contextos_record_fact", description="Record an observed or verified architectural/project fact.")
    def record_fact(project_id: str, content: str, category: str = "general", source_type: str = "verified_fact", confidence: float = 1.0, source_chat_id: Optional[str] = None) -> Dict[str, Any]:
        return tool_handlers.record_fact(project_id, content, category, source_type, confidence, source_chat_id)

    @server.tool(name="contextos_record_decision", description="Record an architectural decision and track superseding links.")
    def record_decision(project_id: str, chat_id: str, decision: str, rationale: str, supersedes_id: Optional[str] = None) -> Dict[str, Any]:
        return tool_handlers.record_decision(project_id, chat_id, decision, rationale, supersedes_id)

    @server.tool(name="contextos_create_checkpoint", description="Create an execution checkpoint preserving progress and file hashes.")
    def create_checkpoint(
        project_id: str,
        chat_id: str,
        task_id: str,
        stage_id: str,
        completed_items: List[str],
        pending_items: List[str],
        blockers: Optional[List[str]] = None,
        next_action: str = "",
        referenced_files: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        return tool_handlers.create_checkpoint(
            project_id, chat_id, task_id, stage_id, completed_items, pending_items, blockers, next_action, referenced_files
        )

    @server.tool(name="contextos_recover_checkpoint", description="Recover project execution state from the latest valid checkpoint.")
    def recover_checkpoint(project_id: str, chat_id: str) -> Dict[str, Any]:
        return tool_handlers.recover_checkpoint(project_id, chat_id)

    @server.tool(name="contextos_hybrid_search", description="Search project memories using FTS5 lexical matching and sqlite-vec cosine similarity.")
    def hybrid_search(project_id: str, query: str, top_k: int = 10, mode: str = "hybrid") -> Dict[str, Any]:
        return tool_handlers.hybrid_search(project_id, query, top_k, mode)

    @server.tool(name="contextos_export_snapshot", description="Generate a human-readable Markdown snapshot of project state and active tasks.")
    def export_snapshot(project_id: str, chat_id: Optional[str] = None) -> Dict[str, Any]:
        return tool_handlers.export_snapshot(project_id, chat_id)

    @server.tool(name="contextos_verify_integrity", description="Perform SQLite integrity checks and verify JSONL hash chaining.")
    def verify_integrity(project_id: str, chat_id: Optional[str] = None) -> Dict[str, Any]:
        return tool_handlers.verify_integrity(project_id, chat_id)

    @server.tool(name="contextos_create_backup", description="Perform an online transactional SQLite backup of the project database.")
    def create_backup(project_id: str) -> Dict[str, Any]:
        return tool_handlers.create_backup(project_id)

    return server

def main():
    """Run ContextOS MCP server on stdio transport."""
    server = create_mcp_server()
    server.run(transport="stdio")

if __name__ == "__main__":
    main()
