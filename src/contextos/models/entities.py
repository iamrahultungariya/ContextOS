"""
ContextOS Domain Entities & Schemas
Implements models corresponding to SQLite schemas defined in Section 5.
"""

import hashlib
import time
from typing import Any, Dict, List, Optional, Union
from pydantic import BaseModel, Field

from contextos.models.enums import (
    ExecutionMode,
    MemoryCategory,
    RelationType,
    SourceType,
    TaskStatus,
    VerificationStatus,
)

def compute_sha256(content: str) -> str:
    """Compute SHA-256 hex digest for string content."""
    return hashlib.sha256(content.encode("utf-8")).hexdigest()

class Project(BaseModel):
    project_id: str
    project_name: str
    description: str = ""
    created_at: Union[float, str] = Field(default_factory=time.time)
    updated_at: Union[float, str] = Field(default_factory=time.time)
    status: str = "active"

class Chat(BaseModel):
    chat_id: str
    project_id: str
    title: str = "Untitled Chat"
    created_at: Union[float, str] = Field(default_factory=time.time)
    updated_at: Union[float, str] = Field(default_factory=time.time)
    status: str = "active"
    summary_version: int = 1

class Message(BaseModel):
    message_id: str
    chat_id: str
    sequence_number: int
    role: str  # user, assistant, system, tool
    content: str
    content_reference: Optional[str] = None
    content_hash: str = ""
    timestamp: Union[float, str] = Field(default_factory=time.time)
    message_type: str = "text"  # text, tool_call, tool_output, checkpoint

    def model_post_init(self, __context: Any) -> None:
        if not self.content_hash and self.content:
            self.content_hash = compute_sha256(self.content)

class ChatMemory(BaseModel):
    memory_id: str
    chat_id: str
    category: str = MemoryCategory.GENERAL.value
    content: str
    source_message_id: Optional[str] = None
    confidence: float = 1.0
    importance: float = 0.5
    created_at: Union[float, str] = Field(default_factory=time.time)
    updated_at: Union[float, str] = Field(default_factory=time.time)
    status: str = "active"

class ProjectFact(BaseModel):
    fact_id: str
    project_id: str
    category: str = MemoryCategory.GENERAL.value
    content: str
    source_chat_id: Optional[str] = None
    source_message_id: Optional[str] = None
    source_type: SourceType = SourceType.OBSERVED_FACT
    confidence: float = 1.0
    verification_status: VerificationStatus = VerificationStatus.VERIFIED
    version: int = 1
    created_at: Union[float, str] = Field(default_factory=time.time)
    updated_at: Union[float, str] = Field(default_factory=time.time)
    status: str = "active"

class Decision(BaseModel):
    decision_id: str
    project_id: str
    chat_id: str
    decision: str
    rationale: str
    source_reference: Optional[str] = None
    status: str = "active"
    supersedes_decision_id: Optional[str] = None
    timestamp: Union[float, str] = Field(default_factory=time.time)

class TaskCheckpoint(BaseModel):
    checkpoint_id: str
    chat_id: str
    project_id: str
    task_id: str
    stage_id: str
    state_json: Dict[str, Any] = Field(default_factory=dict)
    completed_items: List[str] = Field(default_factory=list)
    pending_items: List[str] = Field(default_factory=list)
    blockers: List[str] = Field(default_factory=list)
    next_action: str = ""
    created_at: Union[float, str] = Field(default_factory=time.time)

class TaskState(BaseModel):
    task_id: str
    project_id: str
    chat_id: str
    objective: str
    execution_mode: ExecutionMode = ExecutionMode.DEEP
    status: TaskStatus = TaskStatus.READY
    priority: int = 1
    plan_reference: Optional[str] = None
    created_at: Union[float, str] = Field(default_factory=time.time)
    updated_at: Union[float, str] = Field(default_factory=time.time)

class Artifact(BaseModel):
    artifact_id: str
    project_id: str
    chat_id: str
    name: str
    file_path: str
    artifact_type: str = "document"
    content_hash: str = ""
    version: int = 1
    created_at: Union[float, str] = Field(default_factory=time.time)

class MemoryRelation(BaseModel):
    relation_id: str
    source_memory_id: str
    target_memory_id: str
    relation_type: RelationType = RelationType.RELATES_TO
    confidence: float = 1.0

class EmbeddingRecord(BaseModel):
    embedding_id: str
    memory_id: str
    model_id: str
    dimensions: int
    vector: List[float] = Field(default_factory=list)

class FileIndexRecord(BaseModel):
    file_id: str
    project_id: str
    file_path: str
    content_hash: str
    last_modified: Union[float, str]
    indexed_at: Union[float, str] = Field(default_factory=time.time)

# Global entities
class GlobalPreference(BaseModel):
    pref_id: str
    key: str
    value: str
    description: str = ""
    updated_at: Union[float, str] = Field(default_factory=time.time)

class GlobalKnowledge(BaseModel):
    knowledge_id: str
    category: str
    title: str
    content: str
    source: str = "user"
    created_at: Union[float, str] = Field(default_factory=time.time)
    updated_at: Union[float, str] = Field(default_factory=time.time)
