"""Bounded tail reads for append-only JSON logs."""
import json


def last_record(path):
    if not path.exists() or path.stat().st_size == 0:
        return None
    with path.open("rb") as stream:
        stream.seek(0, 2)
        position = stream.tell()
        tail = b""
        while position:
            length = min(position, 65536)
            position -= length
            stream.seek(position)
            tail = stream.read(length) + tail
            lines = tail.rstrip(b"\r\n").split(b"\n")
            if len(lines) > 1 or position == 0:
                return json.loads(lines[-1])
