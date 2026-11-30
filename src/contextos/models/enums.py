"""
ContextOS System Enums
Strictly aligns with Section 3, Section 5, and Section 10 of ContextOS Specification.
"""

from enum import Enum

class ExecutionMode(str, Enum):
    QUICK = "quick"
    DEEP = "deep"
    LONG_HORIZON = "long_horizon"

class SourceType(str, Enum):
    USER_INSTRUCTION = "user_instruction"
    VERIFIED_FACT = "verified_fact"
    OBSERVED_FACT = "observed_fact"
    AI_INFERENCE = "ai_inference"
    ASSUMPTION = "assumption"
    EXTERNAL_REFERENCE = "external_reference"
    OUTDATED_INFORMATION = "outdated_information"
    VERIFICATION_BRIDGE = "verification_bridge"

class VerificationStatus(str, Enum):
    VERIFIED = "verified"
    UNVERIFIED = "unverified"
    DISPUTED = "disputed"
    SUPERSEDED = "superseded"
    INVALID = "invalid"

class TaskStatus(str, Enum):
    PENDING = "pending"
    READY = "ready"
    RUNNING = "running"
    COMPLETED = "completed"
    BLOCKED = "blocked"
    FAILED = "failed"
    SKIPPED = "skipped"

class MemoryCategory(str, Enum):
    ARCHITECTURE = "architecture"
    REQUIREMENT = "requirement"
    CONVENTION = "convention"
    DECISION = "decision"
    DEPENDENCY = "dependency"
    IMPLEMENTATION = "implementation"
    BUG = "bug"
    LIMITATION = "limitation"
    USER_PREFERENCE = "user_preference"
    GENERAL = "general"

class RelationType(str, Enum):
    SUPERSEDES = "supersedes"
    DEPENDS_ON = "depends_on"
    CONTRADICTS = "contradicts"
    SUPPORTS = "supports"
    RELATES_TO = "relates_to"
