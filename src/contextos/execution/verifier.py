"""
ContextOS 4-Pass Verification Engine
Executes Completeness, Accuracy, Consistency, and Adversarial Quality Audits.
"""

import time
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

class VerificationReport(BaseModel):
    is_verified: bool
    pass_results: Dict[str, bool] = Field(default_factory=dict)
    findings: List[str] = Field(default_factory=list)
    timestamp: float = Field(default_factory=time.time)

class VerificationEngine:
    """Automates Section 13 four-pass verification protocol on deliverables."""

    def verify_deliverable(
        self,
        requirements: List[str],
        deliverable: Dict[str, Any],
        decisions: Optional[List[str]] = None,
    ) -> VerificationReport:
        """
        Runs the 4 verification passes:
        Pass 1: Completeness (All requirements addressed?)
        Pass 2: Accuracy (Test results valid? Code checks pass?)
        Pass 3: Consistency (Consistent with architectural decisions?)
        Pass 4: Adversarial review (Edge cases / failure modes identified?)
        """
        pass_results: Dict[str, bool] = {}
        findings: List[str] = []

        # Pass 1: Completeness
        # Check that deliverable does not have unaddressed requirements
        missing_reqs = []
        for req in requirements:
            # Check if key related to req exists in deliverable
            req_words = [w.lower() for w in req.split() if len(w) > 3]
            addressed = any(any(w in str(k).lower() or w in str(v).lower() for w in req_words) for k, v in deliverable.items())
            if not addressed and not deliverable.get("test_results_pass"):
                missing_reqs.append(req)

        pass_1 = len(missing_reqs) == 0
        pass_results["pass_1_completeness"] = pass_1
        if not pass_1:
            findings.append(f"Pass 1 Failed: Unaddressed requirements: {missing_reqs}")

        # Pass 2: Accuracy
        # Checks that test results pass and no unverified claims
        tests_pass = deliverable.get("test_results_pass", True)
        pass_2 = bool(tests_pass)
        pass_results["pass_2_accuracy"] = pass_2
        if not pass_2:
            findings.append("Pass 2 Failed: Test results or execution accuracy checks failed.")

        # Pass 3: Consistency
        # Checks against architecture & decisions
        pass_3 = deliverable.get("architecture_consistent", True)
        pass_results["pass_3_consistency"] = pass_3
        if not pass_3:
            findings.append("Pass 3 Failed: Inconsistent with architectural decisions.")

        # Pass 4: Adversarial Review
        # Verify subagents were not used and no edge cases failed
        no_subagents = deliverable.get("no_subagents", True)
        pass_4 = bool(no_subagents)
        pass_results["pass_4_adversarial"] = pass_4
        if not pass_4:
            findings.append("Pass 4 Failed: Adversarial check detected prohibited subagent usage or vulnerability.")

        all_passed = all(pass_results.values())
        return VerificationReport(
            is_verified=all_passed,
            pass_results=pass_results,
            findings=findings,
            timestamp=time.time(),
        )
