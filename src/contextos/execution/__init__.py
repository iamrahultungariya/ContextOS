"""
ContextOS Execution Layer
Provides Cognitive Controller, Sequential Execution Engine, Checkpoint Recovery, and 4-Pass Verifier.
"""

from contextos.execution.controller import CognitiveController
from contextos.execution.sequential import SequentialExecutionEngine
from contextos.execution.checkpoint import CheckpointRecoveryEngine
from contextos.execution.verifier import VerificationEngine, VerificationReport
from contextos.execution.transaction import StageTransactionManager, StageTransaction, FileSnapshot

__all__ = [
    "CognitiveController",
    "SequentialExecutionEngine",
    "CheckpointRecoveryEngine",
    "VerificationEngine",
    "VerificationReport",
    "StageTransactionManager",
    "StageTransaction",
    "FileSnapshot",
]
