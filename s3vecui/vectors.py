import json
import math
import re

from .errors import UserError

NUM = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")


def parse_vector(text):
    text = (text or "").strip()
    if not text:
        raise UserError("Vector is empty")
    if text.startswith("["):
        try:
            data = json.loads(text)
        except ValueError as e:
            raise UserError(f"Vector is not valid JSON: {e}") from e
        if not isinstance(data, list):
            raise UserError("Vector must be a JSON array of numbers")
    else:
        data = [float(x) for x in NUM.findall(text)]
    try:
        out = [float(x) for x in data]
    except (TypeError, ValueError) as e:
        raise UserError("Vector must contain only numbers") from e
    if not out:
        raise UserError("Vector is empty")
    if any(math.isnan(x) or math.isinf(x) for x in out):
        raise UserError("Vector contains NaN or Inf")
    return out


def parse_metadata(text):
    text = (text or "").strip()
    if not text:
        return None
    try:
        data = json.loads(text)
    except ValueError as e:
        raise UserError(f"Metadata is not valid JSON: {e}") from e
    if not isinstance(data, dict):
        raise UserError("Metadata must be a JSON object")
    return data


def parse_json_object(text, label="Input"):
    text = (text or "").strip()
    if not text:
        return None
    try:
        data = json.loads(text)
    except ValueError as e:
        raise UserError(f"{label} is not valid JSON: {e}") from e
    if not isinstance(data, dict):
        raise UserError(f"{label} must be a JSON object")
    return data


def _normalize(item, i):
    if not isinstance(item, dict):
        raise UserError(f"Item {i}: must be an object")
    key = item.get("key")
    if not isinstance(key, str) or not key:
        raise UserError(f"Item {i}: missing 'key'")
    data = item.get("data", item.get("vector"))
    if isinstance(data, dict):
        data = data.get("float32")
    if not isinstance(data, list):
        raise UserError(f"Item {i}: missing 'data' array")
    try:
        data = [float(x) for x in data]
    except (TypeError, ValueError) as e:
        raise UserError(f"Item {i}: vector must contain only numbers") from e
    out = {"key": key, "data": {"float32": data}}
    meta = item.get("metadata")
    if meta is not None:
        if not isinstance(meta, dict):
            raise UserError(f"Item {i}: metadata must be an object")
        out["metadata"] = meta
    return out


def parse_batch(text):
    text = (text or "").strip()
    if not text:
        raise UserError("Batch is empty")
    if text.startswith("["):
        try:
            items = json.loads(text)
        except ValueError as e:
            raise UserError(f"Batch is not valid JSON: {e}") from e
    else:
        items = []
        for n, line in enumerate(text.splitlines(), 1):
            if not line.strip():
                continue
            try:
                items.append(json.loads(line))
            except ValueError as e:
                raise UserError(f"Line {n}: not valid JSON: {e}") from e
    if not isinstance(items, list) or not items:
        raise UserError("Batch must be a non-empty JSON array or JSONL")
    return [_normalize(it, i) for i, it in enumerate(items, 1)]


def check_dimension(vectors, dimension):
    for v in vectors:
        n = len(v["data"]["float32"])
        if n != dimension:
            raise UserError(f"Vector '{v['key']}' has {n} dimensions, index expects {dimension}")


def chunked(items, size=500):
    for i in range(0, len(items), size):
        yield items[i : i + size]


def stats(data):
    n = len(data)
    mean = sum(data) / n
    norm = math.sqrt(sum(x * x for x in data))
    return {
        "dim": n,
        "min": min(data),
        "max": max(data),
        "mean": mean,
        "norm": norm,
    }


def type_of(v):
    if isinstance(v, bool):
        return "bool"
    if isinstance(v, int | float):
        return "num"
    if isinstance(v, str):
        return "str"
    if isinstance(v, list):
        return "list"
    if isinstance(v, dict):
        return "obj"
    return "null"


def fields(vectors):
    counts = {}
    for v in vectors:
        for k, val in (v.get("metadata") or {}).items():
            f = counts.setdefault(k, {"key": k, "count": 0, "types": set()})
            f["count"] += 1
            f["types"].add(type_of(val))
    out = []
    for f in sorted(counts.values(), key=lambda f: f["key"]):
        f["type"] = "/".join(sorted(f["types"]))
        del f["types"]
        out.append(f)
    return out
