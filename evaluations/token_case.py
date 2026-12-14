"""Run from repository root with ContextOS and tiktoken installed."""
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from time import perf_counter
import statistics

import tiktoken
from contextos.mcp.tools import ContextOSToolHandlers
from contextos.storage.db import DatabaseManager

REV = "3ecf99f217e22e848b26ab40f43af1faadebfcf6"
ENC = tiktoken.get_encoding("o200k_base")


def tokens(value):
    if not isinstance(value, str):
        value = json.dumps(value, ensure_ascii=False, separators=(",", ":"), default=str)
    return len(ENC.encode_ordinary(value))


def git(*args):
    return subprocess.check_output(["git", *args]).decode("utf8").strip()


def measure(root):
    records = git("log", REV, "--format=%x1e%h %s", "--name-only", "--abbrev=7").split("\x1e")
    records = [r.strip() for r in records if r.strip()]
    db = DatabaseManager(root_dir=root)
    host = ContextOSToolHandlers(db)
    host.runner.initialize_all()
    writes = 0
    for name, args in [
        ("init_project", dict(project_id="repo", name="ContextOS")),
        ("register_chat", dict(project_id="repo", chat_id="history")),
    ]:
        writes += tokens(dict(name="contextos_" + name, arguments=args))
        writes += tokens(getattr(host, name)(**args))
    start = perf_counter()
    for content in records:
        args = dict(project_id="repo", chat_id="history", role="user", content=content)
        result = host.record_message(**args)
        assert result["success"] and not result["archive_pending"]
        writes += tokens(dict(name="contextos_record_message", arguments=args)) + tokens(result)
    elapsed = perf_counter() - start
    rows = []
    for term, target in [("daemon", "3ecf99f"), ("permission", "7ba2056"),
                         ("checkpoint", "fae3625"), ("bootstrap", "97878ac"),
                         ("authorization", "7ba2056")]:
        direct = [r for r in records if term in r.splitlines()[0].lower()]
        args = dict(project_id="repo", query=term, mode="fts", top_k=3)
        times = []
        for _ in range(11):
            start = perf_counter()
            result = host.hybrid_search(**args)
            times.append((perf_counter() - start) * 1000)
        call = tokens(dict(name="contextos_hybrid_search", arguments=args))
        expected = next(r for r in records if r.startswith(target))
        rows.append(dict(query=term, target=target, git_filtered=tokens("\n\n".join(direct)),
                         git_call=tokens(dict(name="shell", arguments=dict(
                             command=f"git log --format='%h %s' --name-only -i --grep={term}"))),
                         call=call, response=tokens(result), total=call + tokens(result),
                         matches=len(result["results"]), complete_hit=any(
                             expected == item["content"] for item in result["results"]),
                         median_ms=round(statistics.median(times), 2)))
    return dict(revision=REV, tokenizer=tiktoken.__version__, encoding=ENC.name,
                records=len(records), full=tokens("\n\n".join(records)),
                write_payload_tokens=writes, ingest_seconds=round(elapsed, 3),
                storage_bytes=sum(p.stat().st_size for p in root.rglob("*") if p.is_file()),
                queries=rows)


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        report = measure(Path(tmp))
    data = json.dumps(report, indent=2)
    Path(__file__).with_name("token_case.json").write_text(data + "\n", encoding="utf8")
    print(data)
