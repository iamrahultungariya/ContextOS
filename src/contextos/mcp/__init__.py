"""
ContextOS MCP Server Module
"""

from contextos.mcp.tools import ContextOSToolHandlers
def create_mcp_server(handlers=None):
    from contextos.mcp.server import create_mcp_server as create
    return create(handlers)

__all__ = ["ContextOSToolHandlers", "create_mcp_server"]
