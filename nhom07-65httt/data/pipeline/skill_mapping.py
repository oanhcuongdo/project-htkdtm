import json
from pathlib import Path

import yaml

from .cleaner import normalize_key


# Inference keywords shorter than this (after normalization) are too ambiguous
# to search for in free text ("py", "js", "ts"). They are still valid aliases
# for skills that a source states directly.
MIN_KEYWORD_LENGTH = 3


def load_taxonomy(path: str | Path | None):
    """Load a skill taxonomy from JSON or YAML.

    Accepts the shared ``taxonomy/skills.json`` format (``skill_id``, ``name``,
    ``aliases``, ``synonyms``) as well as the older YAML format with
    ``keywords``. Returns ``None`` when no taxonomy is configured.
    """
    if not path:
        return None
    source = Path(path)
    if not source.exists():
        return None
    text = source.read_text(encoding="utf-8")
    values = json.loads(text) if source.suffix.casefold() == ".json" else (yaml.safe_load(text) or {})
    skills = values.get("skills", []) if isinstance(values, dict) else []
    if not isinstance(skills, list):
        raise ValueError("Trường taxonomy 'skills' phải là một danh sách")
    normalized = []
    for entry in skills:
        if not isinstance(entry, dict) or not entry.get("name"):
            continue
        aliases = _strings(entry.get("aliases"))
        synonyms = _strings(entry.get("synonyms"))
        keywords = _strings(entry.get("keywords")) or list(dict.fromkeys([str(entry["name"]).strip(), *aliases, *synonyms]))
        normalized.append({
            "skill_id": str(entry.get("skill_id") or "").strip() or None,
            "name": str(entry["name"]).strip(),
            "aliases": list(dict.fromkeys([*aliases, *synonyms])),
            "keywords": keywords,
        })
    return normalized


def taxonomy_version(path: str | Path | None) -> str | None:
    if not path or not Path(path).exists() or Path(path).suffix.casefold() != ".json":
        return None
    values = json.loads(Path(path).read_text(encoding="utf-8"))
    return values.get("taxonomy_version") if isinstance(values, dict) else None


def _strings(values) -> list[str]:
    if not isinstance(values, list):
        return []
    return [str(x).strip() for x in values if str(x).strip()]


def _direct_skills(record: dict) -> list[str]:
    source = record.get("source_metadata") or {}
    direct_source = source.get("direct_skills") or source.get("skills")
    if isinstance(direct_source, list):
        return [str(x).strip() for x in direct_source if str(x).strip()]
    if direct_source:
        text = str(direct_source).strip()
        if text.startswith("["):
            try:
                decoded = json.loads(text)
                if isinstance(decoded, list):
                    return [str(x).strip() for x in decoded if str(x).strip()]
            except ValueError:
                pass
        return [x.strip() for x in text.replace(";", ",").split(",") if x.strip()]
    return []


def _contains_phrase(haystack: str, phrase: str) -> bool:
    return bool(phrase) and f" {phrase} " in f" {haystack} "


def map_skills(record: dict, taxonomy: list[dict] | None) -> dict:
    """Map source skills to the taxonomy and infer candidates when the source has none.

    * Skills stated by the source (``direct_skills``) are mapped through names,
      aliases and synonyms. Unknown strings are kept and reported in
      ``unmapped_skills`` instead of being dropped.
    * Only when the source states no skills, candidates are inferred from the
      title and description. Inferred skills always carry ``review_required``.
    """
    direct = _direct_skills(record)
    record["unmapped_skills"] = None
    if not taxonomy:
        record["direct_skills"] = direct or None
        record["inferred_skills"] = None
        record["skills"] = direct or None
        record["skill_ids"] = None
        return record

    alias_map = {}
    for item in taxonomy:
        for name in [item["name"], *item["aliases"]]:
            alias_map.setdefault(normalize_key(name), item)
    mapped, unmapped = [], []
    for skill in direct:
        item = alias_map.get(normalize_key(skill))
        if item is None:
            unmapped.append(skill)
        elif item["name"] not in mapped:
            mapped.append(item["name"])

    inferred = []
    if not direct:
        evidence = normalize_key(" ".join(filter(None, [record.get("title"), record.get("subtitle"), record.get("clean_description")])))
        for item in taxonomy:
            hits = []
            for keyword in item["keywords"]:
                key = normalize_key(keyword)
                if len(key) >= MIN_KEYWORD_LENGTH and _contains_phrase(evidence, key) and keyword not in hits:
                    hits.append(keyword)
            if hits:
                inferred.append({
                    "skill": item["name"],
                    "skill_id": item["skill_id"],
                    "confidence": round(min(0.85, 0.55 + 0.1 * (len(hits) - 1)), 2),
                    "evidence": hits,
                    "review_required": True,
                })

    by_name = {item["name"]: item for item in taxonomy}
    skills = list(dict.fromkeys([*mapped, *unmapped, *(item["skill"] for item in inferred)]))
    skill_ids = [by_name[name]["skill_id"] for name in skills if name in by_name and by_name[name]["skill_id"]]
    record["direct_skills"] = list(dict.fromkeys([*mapped, *unmapped])) or None
    record["inferred_skills"] = inferred or None
    record["unmapped_skills"] = unmapped or None
    record["skills"] = skills or None
    record["skill_ids"] = list(dict.fromkeys(skill_ids)) or None
    return record
