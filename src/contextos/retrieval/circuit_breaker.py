"""
ContextOS Fault-Tolerant Search Circuit Breaker
Protects retrieval pipeline from crashes in local ONNX / sqlite-vec runtime.
Implements CLOSED, OPEN, HALF_OPEN states with graceful fallback to FTS5 BM25 and RapidFuzz.
"""

from enum import Enum
import logging
from pathlib import Path
import time
from typing import Any, Dict, List, Optional
from rapidfuzz import fuzz

from contextos.models.entities import ProjectFact
from contextos.retrieval.hybrid import HybridRetrievalEngine, SearchResult
from contextos.storage.db import DatabaseManager

logger = logging.getLogger(__name__)


class CircuitState(str, Enum):
    CLOSED = "CLOSED"      # Normal: Hybrid search active
    OPEN = "OPEN"          # Degraded: Vector offline, fallback to FTS5 / Fuzzy
    HALF_OPEN = "HALF_OPEN"# Testing recovery probe


class RetrievalCircuitBreaker:
    """Manages circuit breaker states and cascades for resilient retrieval."""

    def __init__(
        self,
        hybrid_engine: HybridRetrievalEngine,
        failure_threshold: int = 3,
        recovery_timeout_sec: float = 30.0,
    ):
        self.hybrid_engine = hybrid_engine
        self.failure_threshold = failure_threshold
        self.recovery_timeout_sec = recovery_timeout_sec

        self.state = CircuitState.CLOSED
        self.consecutive_failures = 0
        self.last_failure_time: float = 0.0

    def _record_failure(self) -> None:
        self.consecutive_failures += 1
        self.last_failure_time = time.time()
        if self.consecutive_failures >= self.failure_threshold:
            self.state = CircuitState.OPEN
            logger.warning(
                "Vector retrieval circuit tripped to OPEN. Degrading to FTS5 lexical fallback."
            )

    def _record_success(self) -> None:
        if self.state in (CircuitState.HALF_OPEN, CircuitState.OPEN):
            logger.info("Vector retrieval recovered. Circuit reset to CLOSED.")
        self.state = CircuitState.CLOSED
        self.consecutive_failures = 0

    def _should_attempt_vector(self) -> bool:
        if self.state == CircuitState.CLOSED:
            return True
        if self.state == CircuitState.OPEN:
            if time.time() - self.last_failure_time >= self.recovery_timeout_sec:
                self.state = CircuitState.HALF_OPEN
                return True
            return False
        if self.state == CircuitState.HALF_OPEN:
            return True
        return False

    def search_resilient(
        self,
        project_id: str,
        query: str,
        top_k: int = 10,
        mode: str = "hybrid",
        category: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Executes search with multi-tier fault tolerance:
        Tier 1: Full Hybrid (Vector + FTS5) if circuit allows
        Tier 2: FTS5 BM25 Lexical search fallback
        Tier 3: RapidFuzz fuzzy in-memory search fallback
        Tier 4: Graceful empty response
        """
        if mode in {"fts", "structured"}:
            return {"results": self.hybrid_engine.search(project_id, query, top_k=top_k, mode=mode, category=category), "fidelity": mode, "circuit_state": self.state.value}
        if mode not in {"hybrid", "semantic"} or not 1 <= top_k <= 100:
            raise ValueError("Invalid search mode or top_k")
        attempt_vector = self._should_attempt_vector() if mode == "hybrid" else (mode == "semantic")

        # Tier 1: Hybrid / Vector attempt
        if attempt_vector:
            try:
                results = self.hybrid_engine.search(
                    project_id=project_id,
                    query=query,
                    top_k=top_k,
                    mode=mode,
                    category=category,
                )
                self._record_success()
                return {
                    "results": results,
                    "fidelity": "full_hybrid" if mode == "hybrid" else mode,
                    "circuit_state": self.state.value,
                }
            except Exception as e:
                logger.error(f"Vector search failed: {e}. Tripping circuit.")
                self._record_failure()

        # Tier 2: FTS5 Lexical Fallback
        try:
            # Hydrate authoritative rows so superseded facts stay excluded.
            converted_results = HybridRetrievalEngine.search(self.hybrid_engine, project_id, query, top_k=top_k, mode="fts", category=category)
            return {
                "results": converted_results,
                "fidelity": "fts_lexical_fallback",
                "circuit_state": self.state.value,
            }
        except Exception as e:
            logger.error(f"FTS5 lexical search failed: {e}. Falling back to fuzzy scan.")

        # Tier 3: RapidFuzz Structured Fallback
        try:
            with self.hybrid_engine.db_manager.get_project_connection(project_id) as conn:
                facts = conn.execute("SELECT fact_id, category, content FROM project_facts WHERE project_id = ? AND status = 'active' LIMIT 1000;", (project_id,)).fetchall()
            fuzzy_matches = []
            for f in facts:
                if category and f["category"] != category:
                    continue
                ratio = fuzz.partial_ratio(query.lower(), f["content"].lower())
                if ratio > 60:
                    fuzzy_matches.append(
                        SearchResult(
                            id=f["fact_id"],
                            type="fact",
                            category=f["category"],
                            content=f["content"],
                            score=float(ratio) / 100.0,
                            confidence=0.5,
                        )
                    )
            fuzzy_matches.sort(key=lambda x: x.score, reverse=True)
            return {
                "results": fuzzy_matches[:top_k],
                "fidelity": "fuzzy_fallback",
                "circuit_state": self.state.value,
            }
        except Exception as e:
            logger.critical(f"All retrieval tiers failed: {e}")

        # Tier 4: Graceful Empty
        return {
            "results": [],
            "fidelity": "empty_degraded",
            "circuit_state": self.state.value,
        }
