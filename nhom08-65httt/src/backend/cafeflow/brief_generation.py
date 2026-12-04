"""Allow a model to prioritize grounded findings in a server-rendered brief."""

import hashlib
import json

from .llm_service import InvalidJSONResponse, LLMError, LLMMessage, LLMService, parse_json_object


PROMPT_VERSION = "market-brief-v1"
SCHEMA_VERSION = "1.0.0"
SYSTEM_PROMPT = (
    "Sắp xếp các nhận định thị trường đã kiểm chứng theo mức cần đọc trước. "
    "Giữ đủ mỗi finding_id đúng một lần, giữ nguyên evidence_ids và metric_ids của từng nhận định. "
    "Ưu tiên việc cần rà soát khi dữ liệu hoặc cảnh báo yêu cầu chú ý. "
    "Tách dữ kiện, sự kiện do nguồn nêu và nhận định của nguồn theo kind. "
    "Chỉ trả JSON object gồm schema_version và findings. Mỗi phần tử findings "
    "chỉ có finding_id, evidence_ids, metric_ids. Không thêm văn bản, giá hay tỷ lệ. "
    "Backend dùng metric_ids để chèn số liệu gốc. Nếu danh sách rỗng, trả danh sách rỗng."
)
PROMPT_HASH = hashlib.sha256(SYSTEM_PROMPT.encode()).hexdigest()


class BriefOutputError(ValueError):
    def __init__(self, code, path="$"):
        self.code = code
        self.path = path
        super().__init__(code)


def brief_prompt(snapshot):
    # Do not send article text, quotations, source URLs, IDs from the database or numbers.
    # References are local to the prompt to avoid encoding database IDs in the output.
    entries, allowed = [], {}
    aliases = {item["id"]: f"e{i}" for i, item in enumerate(snapshot["evidence"], 1)}
    metrics = {item["id"]: f"m{i}" for i, item in enumerate(snapshot["metrics"], 1)}
    for index, finding in enumerate(snapshot["findings"], 1):
        identifier = f"f{index}"
        entry = {
            "finding_id": identifier,
            "evidence_ids": [aliases[key] for key in finding["evidence_ids"]],
            "metric_ids": [metrics[key] for key in finding["metric_ids"]],
        }
        allowed[identifier] = (entry, finding)
        entries.append({**entry, "kind": finding["kind"]})

    payload = {
        "schema_version": SCHEMA_VERSION,
        "period": snapshot["period"],
        "findings": entries,
        "limitations": [notice["code"] for notice in snapshot["notices"]],
    }
    return (
        LLMMessage("system", SYSTEM_PROMPT),
        LLMMessage("user", json.dumps(payload, ensure_ascii=False, separators=(",", ":"))),
    ), allowed


def validate_brief_output(value, allowed):
    """Check one exact set of approved findings and reference pairs, then rehydrate server data."""
    if isinstance(value, str):
        try:
            value = parse_json_object(value)
        except InvalidJSONResponse as error:
            raise BriefOutputError(error.reason) from None
    if not isinstance(value, dict) or value.keys() != {"schema_version", "findings"}:
        raise BriefOutputError("invalid_schema")
    if value["schema_version"] != SCHEMA_VERSION:
        raise BriefOutputError("schema_version", "$.schema_version")
    items = value["findings"]
    if not isinstance(items, list) or len(items) != len(allowed):
        raise BriefOutputError("incomplete_findings", "$.findings")
    ordered = []
    seen = set()
    for index, item in enumerate(items):
        path = f"$.findings[{index}]"
        if not isinstance(item, dict) or item.keys() != {"finding_id", "evidence_ids", "metric_ids"}:
            raise BriefOutputError("invalid_finding", path)
        identifier = item["finding_id"]
        if not isinstance(identifier, str) or identifier not in allowed or identifier in seen:
            raise BriefOutputError("invalid_finding_id", f"{path}.finding_id")
        expected, finding = allowed[identifier]
        for field, code in (("evidence_ids", "invalid_evidence"), ("metric_ids", "invalid_metric")):
            if item[field] != expected[field]:
                raise BriefOutputError(code, f"{path}.{field}")
        seen.add(identifier)
        ordered.append(finding)
    return ordered


def generate_brief(snapshot, *, config=None, transport=None, approved_for_external_processing=False):
    generation = {
        "mode": "backend", "schema_version": SCHEMA_VERSION,
        "prompt_version": None, "prompt_hash": None, "provider": None, "model": None,
        "error_code": None, "error_path": None,
    }
    if approved_for_external_processing is not True or not snapshot["findings"]:
        return {**snapshot, "generation": generation}

    if config is None or transport is None:
        raise ValueError("An approved external request needs configuration and a transport")
    messages, allowed = brief_prompt(snapshot)
    generation.update(provider=config.provider, model=config.model, prompt_version=PROMPT_VERSION,
                      prompt_hash=PROMPT_HASH)
    try:
        response = LLMService(config, transport).complete_json(messages)
        ordered = validate_brief_output(response, allowed)
    except InvalidJSONResponse as error:
        generation.update(error_code=error.reason, error_path="$")
    except LLMError as error:
        generation["error_code"] = error.code.value
    except BriefOutputError as error:
        generation.update(error_code=error.code, error_path=error.path)
    else:
        generation["mode"] = "ai_assisted"
        return {**snapshot, "findings": ordered, "generation": generation}
    return {**snapshot, "generation": generation}
