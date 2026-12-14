import pytest
from pathlib import Path

def test_benchmark_runner_execution(tmp_path):
    from evaluations.run_benchmarks import BenchmarkRunner

    runner = BenchmarkRunner(root_dir=tmp_path)
    # Run a sample benchmark test with 3 tasks across categories
    results = runner.run_sample_suite(sample_size=3)

    assert "tasks" in results
    assert len(results["tasks"]) == 3
    assert "metrics" in results
    assert "baseline" in results["metrics"]
    assert "contextos" in results["metrics"]
    assert "percentage_change" in results["metrics"]

    # Verify key comparative metrics are tracked
    metrics = results["metrics"]["contextos"]
    assert "task_completion_rate" in metrics
    assert "retrieval_precision" in metrics
    assert "recovery_success_rate" in metrics
    assert "memory_corruption_rate" in metrics
    assert metrics["memory_corruption_rate"] is None
    assert results["metrics"]["baseline"] is None
    assert results["metrics"]["percentage_change"] is None
    assert metrics["task_completion_rate"] == 100 * sum(t["status"] == "passed" for t in results["tasks"]) / len(results["tasks"])

def test_benchmark_documentation_exists():
    eval_dir = Path("evaluations")
    assert (eval_dir / "benchmark_tasks.md").exists()
    assert (eval_dir / "test_scenarios.md").exists()
    assert (eval_dir / "evaluation_rubric.md").exists()

    # Verify 30 tasks documented
    tasks_content = (eval_dir / "benchmark_tasks.md").read_text(encoding="utf-8")
    assert "Task 30" in tasks_content
