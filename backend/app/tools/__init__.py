"""AIOS FastMCP Tool Servers."""
from app.tools.fs_server import (
    mcp as fs_mcp,
    read_file,
    write_file,
    apply_unified_diff,
    rollback_file,
    list_directory,
)
from app.tools.git_server import (
    mcp_git as git_mcp,
    create_task_branch,
    stage_and_commit,
    cleanup_task_branch,
    merge_task_branch,
    get_git_status,
)
from app.tools.knowledge_server import (
    mcp as knowledge_mcp,
    store_knowledge_node,
    search_knowledge_hybrid,
    get_knowledge_node,
    promote_knowledge_rule,
    link_knowledge_nodes,
)

__all__ = [
    "fs_mcp",
    "read_file",
    "write_file",
    "apply_unified_diff",
    "rollback_file",
    "list_directory",
    "git_mcp",
    "create_task_branch",
    "stage_and_commit",
    "cleanup_task_branch",
    "merge_task_branch",
    "get_git_status",
    "knowledge_mcp",
    "store_knowledge_node",
    "search_knowledge_hybrid",
    "get_knowledge_node",
    "promote_knowledge_rule",
    "link_knowledge_nodes",
]

