import hashlib
import json
import pytest

@pytest.fixture
def executor(tmp_path):
    """A real local test adapter: persist an objective digest for each stage."""
    def run(inputs):
        digest = hashlib.sha256(inputs["objective"].encode()).hexdigest()
        artifact = tmp_path / (inputs["task_id"] + ".result.json")
        artifact.write_text(json.dumps({"objective": inputs["objective"], "digest": digest}))
        return {"digest": digest, "evidence": str(artifact), **{name: True for name in ("context_valid", "result_valid", "stage_analysis_complete", "changes_verified", "verification_clean")}}
    return run
