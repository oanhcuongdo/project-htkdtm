"""Validate SmartEdu Skill Taxonomy and Prerequisite DAG files."""

from __future__ import annotations

import heapq
import json
import re
import sys
from pathlib import Path

SKILL_ID_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
ALLOWED_LEVELS = {"BEGINNER", "INTERMEDIATE", "ADVANCED"}
ALLOWED_RELATION_TYPES = {"required", "recommended"}
REQUIRED_SKILL_FIELDS = (
    "skill_id",
    "name",
    "canonical_name",
    "name_vi",
    "name_en",
    "aliases",
    "synonyms",
    "tracks",
    "level_hint",
    "description",
)


def normalize_key(value: str) -> str:
    return " ".join(value.strip().casefold().split())


def load_json(path: Path) -> dict:
    if not path.exists():
        raise FileNotFoundError(f"Missing required file: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object in {path}")
    return data


def validate_skills(skills_data: dict) -> tuple[dict[str, dict], set[str]]:
    """Validate skills.json structure, uniqueness, and alias unambiguity."""
    for field in ("schema_version", "taxonomy_version", "tracks", "skills"):
        if field not in skills_data:
            raise ValueError(f"skills.json missing top-level field: {field}")

    raw_tracks = skills_data["tracks"]
    if not isinstance(raw_tracks, list) or not raw_tracks:
        raise ValueError("skills.json 'tracks' must be a non-empty list")

    track_ids: set[str] = set()
    for track in raw_tracks:
        if not isinstance(track, dict) or not track.get("track_id"):
            raise ValueError("Each track must be an object with 'track_id'")
        tid = str(track["track_id"]).strip()
        if tid in track_ids:
            raise ValueError(f"Duplicate track_id: {tid}")
        track_ids.add(tid)

    raw_skills = skills_data["skills"]
    if not isinstance(raw_skills, list) or not raw_skills:
        raise ValueError("skills.json 'skills' must be a non-empty list")

    skills_by_id: dict[str, dict] = {}
    alias_owner: dict[str, str] = {}
    covered_tracks: set[str] = set()

    for idx, entry in enumerate(raw_skills):
        if not isinstance(entry, dict):
            raise ValueError(f"skills[{idx}] must be an object")
        for field in REQUIRED_SKILL_FIELDS:
            if field not in entry:
                raise ValueError(f"skills[{idx}] missing field: {field}")

        skill_id = entry["skill_id"]
        if (
            not isinstance(skill_id, str)
            or len(skill_id) > 64
            or not SKILL_ID_PATTERN.match(skill_id)
        ):
            raise ValueError(f"Invalid skill_id format at index {idx}: {skill_id!r}")
        if skill_id in skills_by_id:
            raise ValueError(f"Duplicate skill_id: {skill_id}")

        for text_field in ("name", "canonical_name", "name_vi", "name_en", "description"):
            val = entry[text_field]
            if not isinstance(val, str) or not val.strip():
                raise ValueError(f"{skill_id}: '{text_field}' must be a non-empty string")

        if entry["name"] != entry["canonical_name"]:
            raise ValueError(
                f"{skill_id}: 'name' ({entry['name']!r}) must match "
                f"'canonical_name' ({entry['canonical_name']!r})"
            )

        if entry["level_hint"] not in ALLOWED_LEVELS:
            raise ValueError(f"{skill_id}: invalid level_hint {entry['level_hint']!r}")

        skill_tracks = entry["tracks"]
        if not isinstance(skill_tracks, list) or not skill_tracks:
            raise ValueError(f"{skill_id}: 'tracks' must be a non-empty list")
        if len(skill_tracks) != len(set(skill_tracks)):
            raise ValueError(f"{skill_id}: duplicate track entries")
        unknown_tracks = set(skill_tracks) - track_ids
        if unknown_tracks:
            raise ValueError(f"{skill_id}: unknown tracks {sorted(unknown_tracks)}")
        covered_tracks.update(skill_tracks)

        for list_field in ("aliases", "synonyms"):
            items = entry[list_field]
            if not isinstance(items, list) or not items:
                raise ValueError(f"{skill_id}: '{list_field}' must be a non-empty list")
            cleaned = [x.strip() for x in items if isinstance(x, str) and x.strip()]
            if len(cleaned) != len(items):
                raise ValueError(f"{skill_id}: '{list_field}' contains invalid/empty items")
            norm_items = [normalize_key(x) for x in cleaned]
            if len(norm_items) != len(set(norm_items)):
                raise ValueError(f"{skill_id}: '{list_field}' contains duplicate entries")

        for term in [entry["name"], *entry["aliases"]]:
            norm = normalize_key(term)
            owner = alias_owner.get(norm)
            if owner is not None and owner != skill_id:
                raise ValueError(
                    f"Ambiguous normalized name/alias {term!r} shared by "
                    f"{owner} and {skill_id}"
                )
            alias_owner[norm] = skill_id

        skills_by_id[skill_id] = entry

    uncovered = track_ids - covered_tracks
    if uncovered:
        raise ValueError(f"Tracks with no skills assigned: {sorted(uncovered)}")

    return skills_by_id, track_ids


def validate_prerequisites(prereq_data: dict, skill_ids: set[str]) -> tuple[int, list[str]]:
    """Validate prerequisites.json references, edge-adjacency parity, and DAG property."""
    if "adjacency_map" in prereq_data:
        raise ValueError("Forbidden key 'adjacency_map' found; use 'adjacency_list' only")

    for field in ("schema_version", "taxonomy_version", "edges", "adjacency_list"):
        if field not in prereq_data:
            raise ValueError(f"prerequisites.json missing top-level field: {field}")

    edges = prereq_data["edges"]
    adjacency_list = prereq_data["adjacency_list"]
    if not isinstance(edges, list):
        raise ValueError("prerequisites.json 'edges' must be a list")
    if not isinstance(adjacency_list, dict):
        raise ValueError("prerequisites.json 'adjacency_list' must be an object")

    if set(adjacency_list.keys()) != skill_ids:
        missing = sorted(skill_ids - set(adjacency_list.keys()))
        extra = sorted(set(adjacency_list.keys()) - skill_ids)
        raise ValueError(
            f"adjacency_list keys mismatch skills.json (missing={missing}, extra={extra})"
        )

    edge_pairs: set[tuple[str, str]] = set()
    prereqs_from_edges: dict[str, set[str]] = {sid: set() for sid in skill_ids}

    for idx, edge in enumerate(edges):
        if not isinstance(edge, dict):
            raise ValueError(f"edges[{idx}] must be an object")
        pre_id = edge.get("prerequisite_skill_id")
        target_id = edge.get("target_skill_id")
        rel_type = edge.get("relation_type")
        rationale = edge.get("rationale")

        if pre_id not in skill_ids:
            raise ValueError(f"edges[{idx}]: unknown prerequisite_skill_id {pre_id!r}")
        if target_id not in skill_ids:
            raise ValueError(f"edges[{idx}]: unknown target_skill_id {target_id!r}")
        if pre_id == target_id:
            raise ValueError(f"edges[{idx}]: self-loop detected on {pre_id}")
        if rel_type not in ALLOWED_RELATION_TYPES:
            raise ValueError(f"edges[{idx}]: invalid relation_type {rel_type!r}")
        if not isinstance(rationale, str) or not rationale.strip():
            raise ValueError(f"edges[{idx}]: rationale must be a non-empty string")

        pair = (pre_id, target_id)
        if pair in edge_pairs:
            raise ValueError(f"edges[{idx}]: duplicate edge {pre_id} -> {target_id}")
        edge_pairs.add(pair)
        prereqs_from_edges[target_id].add(pre_id)

    for sid, prereqs in adjacency_list.items():
        if not isinstance(prereqs, list):
            raise ValueError(f"adjacency_list[{sid!r}] must be a list")
        if len(prereqs) != len(set(prereqs)):
            raise ValueError(f"adjacency_list[{sid!r}] contains duplicate entries")
        for pre_id in prereqs:
            if pre_id not in skill_ids:
                raise ValueError(f"adjacency_list[{sid!r}] references unknown skill {pre_id!r}")
            if pre_id == sid:
                raise ValueError(f"adjacency_list[{sid!r}] contains self-loop")
        if set(prereqs) != prereqs_from_edges[sid]:
            raise ValueError(
                f"adjacency_list[{sid!r}] ({sorted(prereqs)}) does not match "
                f"edges ({sorted(prereqs_from_edges[sid])})"
            )

    # Kahn's algorithm to prove the graph is a strict DAG (zero cycles).
    dependents: dict[str, list[str]] = {sid: [] for sid in skill_ids}
    indegree: dict[str, int] = {}
    for sid in skill_ids:
        prereqs = adjacency_list[sid]
        indegree[sid] = len(prereqs)
        for pre_id in prereqs:
            dependents[pre_id].append(sid)

    ready = [sid for sid, deg in indegree.items() if deg == 0]
    heapq.heapify(ready)
    topo_order: list[str] = []
    while ready:
        current = heapq.heappop(ready)
        topo_order.append(current)
        for dep in sorted(dependents[current]):
            indegree[dep] -= 1
            if indegree[dep] == 0:
                heapq.heappush(ready, dep)

    if len(topo_order) != len(skill_ids):
        cyclic = sorted(sid for sid, deg in indegree.items() if deg > 0)
        raise ValueError(f"Cycle detected in prerequisite graph: {cyclic}")

    return len(edges), topo_order


def validate_internal_courses_coverage(
    skills_by_id: dict[str, dict],
    courses_path: Path,
) -> tuple[int, list[str]]:
    """Verify every skill string in data/datasets/internal/courses.json resolves to a taxonomy skill."""
    if not courses_path.exists():
        return 0, []
    courses_data = load_json(courses_path)
    course_list = courses_data.get("courses", [])

    lookup: dict[str, str] = {}
    for sid, entry in skills_by_id.items():
        for term in [entry["name"], entry["canonical_name"], *entry["aliases"], *entry["synonyms"]]:
            lookup[normalize_key(term)] = sid

    unique_course_skills = sorted(
        {
            str(skill).strip()
            for course in course_list
            for skill in course.get("skills", [])
            if str(skill).strip()
        }
    )
    missing = [s for s in unique_course_skills if normalize_key(s) not in lookup]
    if missing:
        raise ValueError(f"Internal courses skills not covered by taxonomy: {missing}")

    return len(unique_course_skills), unique_course_skills


def main() -> int:
    taxonomy_dir = Path(__file__).resolve().parent
    nhom_root = taxonomy_dir.parent

    skills_path = taxonomy_dir / "skills.json"
    prereqs_path = taxonomy_dir / "prerequisites.json"
    internal_courses_path = nhom_root / "data" / "datasets" / "internal" / "courses.json"

    skills_data = load_json(skills_path)
    prereq_data = load_json(prereqs_path)

    skills_by_id, track_ids = validate_skills(skills_data)
    edge_count, topo_order = validate_prerequisites(prereq_data, set(skills_by_id.keys()))
    covered_count, covered_skills = validate_internal_courses_coverage(
        skills_by_id, internal_courses_path
    )

    roots = sorted(
        sid for sid, prereqs in prereq_data["adjacency_list"].items() if not prereqs
    )
    print("TAXONOMY VALIDATION PASSED")
    print(f"- Tracks: {len(track_ids)} ({', '.join(sorted(track_ids))})")
    print(f"- Skills: {len(skills_by_id)}")
    print(f"- Prerequisite edges: {edge_count}")
    print(f"- Root skills (no prerequisites): {len(roots)} ({', '.join(roots)})")
    print(f"- Topological sort nodes verified (DAG, 0 cycles): {len(topo_order)}")
    print(f"- Internal courses.json unique skills covered: {covered_count}/{len(covered_skills)}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"TAXONOMY VALIDATION FAILED: {exc}", file=sys.stderr)
        raise SystemExit(1)
