from __future__ import annotations

import csv
import json
from collections import defaultdict, deque
from functools import lru_cache
from pathlib import Path
from typing import Any


def _find_data_dir(folder_name: str) -> Path:
    here = Path(__file__).resolve()
    for parent in here.parents:
        candidate = parent / folder_name
        if candidate.is_dir():
            return candidate
        nested = parent / "data" / folder_name
        if nested.is_dir():
            return nested
    raise FileNotFoundError(f"Could not locate {folder_name} directory from {here}")


@lru_cache(maxsize=1)
def load_skills_data() -> dict[str, Any]:
    path = _find_data_dir("taxonomy") / "skills.json"
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def load_prerequisites_data() -> dict[str, Any]:
    path = _find_data_dir("taxonomy") / "prerequisites.json"
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def load_intake_questions_data() -> dict[str, Any]:
    path = _find_data_dir("taxonomy") / "intake_questions.json"
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def load_level_conversion_rules() -> dict[str, Any]:
    path = _find_data_dir("taxonomy") / "level_conversion_rules.json"
    return json.loads(path.read_text(encoding="utf-8"))


def load_internal_courses_seed() -> list[dict[str, Any]]:
    datasets_dir = _find_data_dir("datasets")
    path = datasets_dir / "internal" / "courses.json"
    if not path.is_file():
        return []
    raw = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(raw, list):
        return raw
    if isinstance(raw, dict):
        return raw.get("courses", [])
    return []


def load_udemy_csv_summary(sample_limit: int = 12) -> dict[str, Any]:
    datasets_dir = _find_data_dir("datasets")
    csv_path = datasets_dir / "udemy_courses.csv"
    if not csv_path.is_file():
        return {"total": 0, "clean": 0, "flagged": 0, "samples": []}

    total = 0
    flagged = 0
    samples: list[dict[str, Any]] = []
    seen_urls: set[str] = set()

    with csv_path.open("r", encoding="utf-8", errors="ignore", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            total += 1
            title = (row.get("course_title") or row.get("title") or "").strip()
            url = (row.get("url") or row.get("source_url") or "").strip()
            level = (row.get("level") or "beginner").strip().lower()
            flags: list[str] = []
            if not title:
                flags.append("missing_title")
            if not url:
                flags.append("missing_url")
            elif url in seen_urls:
                flags.append("duplicate_url")
            else:
                seen_urls.add(url)
            duration = (row.get("content_duration") or row.get("duration") or "").strip()
            if not duration or duration == "0":
                flags.append("missing_duration")
            if flags:
                flagged += 1
            if len(samples) < sample_limit:
                samples.append(
                    {
                        "id": f"udemy-{total}",
                        "title": title or f"Course #{total}",
                        "source_platform": "Udemy",
                        "source_url": url or "https://www.udemy.com/",
                        "level": "advanced" if "expert" in level or "advanced" in level else "intermediate" if "inter" in level else "beginner",
                        "quality_flags": flags,
                    }
                )

    return {
        "total": total,
        "clean": max(0, total - flagged),
        "flagged": flagged,
        "samples": samples,
    }


def _score_to_threshold(score: float, thresholds: list[dict[str, Any]]) -> dict[str, Any]:
    for item in thresholds:
        min_inc = float(item.get("min_inclusive", 0.0))
        if "max_inclusive" in item:
            if min_inc <= score <= float(item["max_inclusive"]):
                return item
        else:
            if min_inc <= score < float(item.get("max_exclusive", 1.0)):
                return item
    return thresholds[0]


def evaluate_intake_submission(answers: dict[str, int]) -> dict[str, Any]:
    intake = load_intake_questions_data()
    rules = load_level_conversion_rules()
    skills_data = load_skills_data()

    weights = rules.get("difficulty_weights", {"BEGINNER": 1.0, "INTERMEDIATE": 2.0, "ADVANCED": 3.0})
    prof_thresholds = rules.get("proficiency_thresholds", [])
    overall_thresholds = rules.get("overall_level_thresholds", [])
    current_rule = rules.get("current_skill_ids_rule", {"min_questions_assessed": 2, "min_proficiency": 0.8})
    decimals = int(rules.get("proficiency_rounding_decimals", 4))

    skill_map = {s["skill_id"]: s for s in skills_data.get("skills", [])}
    questions = [q for q in intake.get("questions", []) if q.get("is_active", True)]

    total_correct = 0
    total_weight = 0.0
    earned_weight = 0.0

    skill_totals: dict[str, float] = defaultdict(float)
    skill_earned: dict[str, float] = defaultdict(float)
    skill_counts: dict[str, int] = defaultdict(int)
    track_scores: dict[str, float] = defaultdict(float)

    for q in questions:
        qid = q["question_id"]
        diff = str(q.get("difficulty", "BEGINNER")).upper()
        w = float(weights.get(diff, 1.0))
        sid = q["skill_id"]
        total_weight += w
        skill_totals[sid] += w
        skill_counts[sid] += 1

        chosen = answers.get(qid)
        is_correct = chosen is not None and int(chosen) == int(q["correct_index"])
        if is_correct:
            total_correct += 1
            earned_weight += w
            skill_earned[sid] += w
            for tr in q.get("tracks", []):
                track_scores[tr] += w

    overall_ratio = round(earned_weight / total_weight, decimals) if total_weight > 0 else 0.0
    overall_band = _score_to_threshold(overall_ratio, overall_thresholds)
    percentage = round(overall_ratio * 100)

    assessed_skills: list[dict[str, Any]] = []
    achieved_skill_ids: list[str] = []
    achieved_skill_names: list[str] = []

    min_q = int(current_rule.get("min_questions_assessed", 2))
    min_prof = float(current_rule.get("min_proficiency", 0.8))

    for sid, total_w in skill_totals.items():
        prof = round(skill_earned[sid] / total_w, decimals) if total_w > 0 else 0.0
        band = _score_to_threshold(prof, prof_thresholds)
        s_info = skill_map.get(sid, {})
        assessed_skills.append(
            {
                "skill_id": sid,
                "name": s_info.get("name_vi") or s_info.get("name") or sid,
                "proficiency": prof,
                "level": band["level"],
                "label_vi": band.get("label_vi", band["level"]),
                "questions_assessed": skill_counts[sid],
                "source": "intake_test",
            }
        )
        if skill_counts[sid] >= min_q and prof >= min_prof:
            achieved_skill_ids.append(sid)
            achieved_skill_names.append(s_info.get("name") or sid)

    # Pick recommended track based on highest weighted score (default backend-developer)
    tracks_by_id = {t["track_id"]: t for t in skills_data.get("tracks", [])}
    best_track_id = (
        max(track_scores.items(), key=lambda kv: kv[1])[0]
        if track_scores
        else "backend-developer"
    )
    track_info = tracks_by_id.get(best_track_id, {})
    recommended_track = track_info.get("name_vi") or track_info.get("name_en") or "Lập trình viên Backend"

    level_en = overall_band["level"].lower()
    level_vi = overall_band.get("label_vi", "Cơ bản")

    return {
        "score": total_correct,
        "total": len(questions),
        "weighted_score": overall_ratio,
        "percentage": percentage,
        "level": level_vi,
        "level_code": level_en,
        "recommended_track_id": best_track_id,
        "recommended_track": recommended_track,
        "achieved_skill_ids": achieved_skill_ids,
        "achieved_skill_names": achieved_skill_names,
        "skill_breakdown": assessed_skills,
        "untested_skill_policy": rules.get("untested_skill_policy", {}).get("proficiency"),
    }


def _match_track_id(career_goal: str | None) -> tuple[str, str]:
    skills_data = load_skills_data()
    tracks = skills_data.get("tracks", [])
    goal = (career_goal or "").strip().lower()
    if goal:
        # 1. Exact phrase match first
        for t in tracks:
            hay = f"{t['track_id']} {t.get('name_en', '')} {t.get('name_vi', '')}".lower()
            if goal in hay or goal.replace(" ", "-") in t["track_id"].lower():
                return t["track_id"], t.get("name_vi") or t.get("name_en") or t["track_id"]
        # 2. Best token overlap excluding generic role words
        stopwords = {"developer", "engineer", "basics", "lập", "trình", "viên", "chuyên", "kỹ", "sư"}
        tokens = [tok for tok in goal.replace("-", " ").split() if len(tok) >= 2 and tok not in stopwords]
        best = max(
            tracks,
            key=lambda t: sum(
                1
                for tok in tokens
                if tok in f"{t['track_id']} {t.get('name_en', '')} {t.get('name_vi', '')}".lower()
            ),
            default=None,
        )
        if best is not None and any(
            tok in f"{best['track_id']} {best.get('name_en', '')} {best.get('name_vi', '')}".lower()
            for tok in tokens
        ):
            return best["track_id"], best.get("name_vi") or best.get("name_en") or best["track_id"]
    default_t = tracks[1] if len(tracks) > 1 else tracks[0]
    return default_t["track_id"], default_t.get("name_vi") or default_t.get("name_en") or default_t["track_id"]


def build_dag_roadmap(
    career_goal: str | None,
    user_skills: list[str],
    published_courses: list[Any],
    max_steps: int = 8,
) -> dict[str, Any]:
    skills_data = load_skills_data()
    prereq_data = load_prerequisites_data()

    track_id, track_label = _match_track_id(career_goal)
    all_skills = {s["skill_id"]: s for s in skills_data.get("skills", [])}

    # Filter skills belonging to this track
    track_skill_ids = {
        s["skill_id"]
        for s in skills_data.get("skills", [])
        if track_id in (s.get("tracks") or [])
    }
    if not track_skill_ids:
        track_skill_ids = set(list(all_skills.keys())[:max_steps])

    # Build DAG restricted to track_skill_ids (plus direct required prerequisites)
    prereqs_of: dict[str, list[str]] = defaultdict(list)
    children_of: dict[str, list[str]] = defaultdict(list)
    for edge in prereq_data.get("edges", []):
        src = edge["prerequisite_skill_id"]
        dst = edge["target_skill_id"]
        if dst in track_skill_ids and src in all_skills:
            track_skill_ids.add(src)
            prereqs_of[dst].append(src)
            children_of[src].append(dst)

    # Topological sort (Kahn's algorithm)
    in_degree = {sid: len(prereqs_of.get(sid, [])) for sid in track_skill_ids}
    queue = deque(sorted([sid for sid, deg in in_degree.items() if deg == 0]))
    topo_order: list[str] = []
    while queue:
        node = queue.popleft()
        topo_order.append(node)
        for nxt in sorted(children_of.get(node, [])):
            in_degree[nxt] -= 1
            if in_degree[nxt] == 0:
                queue.append(nxt)

    # Normalize user skills for matching against skill_id, name, name_vi, aliases
    user_skill_tokens = {s.strip().lower() for s in user_skills if s and s.strip()}

    def _is_achieved(s_obj: dict[str, Any]) -> bool:
        candidates = {
            s_obj["skill_id"].lower(),
            (s_obj.get("name") or "").lower(),
            (s_obj.get("name_vi") or "").lower(),
            (s_obj.get("name_en") or "").lower(),
            *(a.lower() for a in s_obj.get("aliases") or []),
        }
        return bool(user_skill_tokens & candidates)

    selected_ids = topo_order[:max_steps]
    steps: list[dict[str, Any]] = []
    for idx, sid in enumerate(selected_ids, start=1):
        s_obj = all_skills[sid]
        achieved = _is_achieved(s_obj)
        has_dependents = any(c in selected_ids for c in children_of.get(sid, []))
        status = "achieved" if achieved else ("prerequisite" if has_dependents else "target")

        # Match a real published course from PostgreSQL
        s_name = s_obj.get("name") or sid
        s_vi = s_obj.get("name_vi") or s_name
        keywords = {
            sid.replace("-", " ").lower(),
            s_name.lower(),
            s_vi.lower(),
            *(a.lower() for a in (s_obj.get("aliases") or [])[:4]),
        }
        matched_course = None
        for course in published_courses:
            hay = f"{course.title} {course.description or ''} {course.tags or ''}".lower()
            if any(kw and kw in hay for kw in keywords):
                matched_course = course
                break
        if matched_course is None and published_courses:
            matched_course = published_courses[(idx - 1) % len(published_courses)]

        prereq_names = [
            all_skills[p].get("name_vi") or all_skills[p].get("name") or p
            for p in prereqs_of.get(sid, [])
            if p in all_skills
        ]

        step_courses: list[dict[str, Any]] = []
        if matched_course is not None:
            raw_lv = (getattr(matched_course, "level", None) or "BEGINNER").strip().upper()
            lv_label = "Nâng cao" if raw_lv == "ADVANCED" else ("Trung cấp" if raw_lv == "INTERMEDIATE" else "Cơ bản")
            step_courses.append(
                {
                    "course_id": str(matched_course.id),
                    "title": matched_course.title,
                    "level_label": lv_label,
                    "duration_hours": max(4, int(s_obj.get("estimated_hours") or 10)),
                    "is_external": False,
                    "external_url": None,
                    "source_name": "SmartEdu Internal",
                    "price": int(matched_course.price_vnd or 0),
                }
            )

        steps.append(
            {
                "id": f"step-{sid}",
                "order": idx,
                "skill_id": sid,
                "skill_name": s_vi,
                "description": s_obj.get("description")
                or f"Nắm vững {s_vi} ({s_name}) trong lộ trình {track_label}.",
                "status": status,
                "prerequisites": prereq_names,
                "estimated_hours": int(s_obj.get("estimated_hours") or (10 + (idx % 3) * 4)),
                "courses": step_courses,
                "course_id": str(matched_course.id) if matched_course else None,
                "course_title": matched_course.title if matched_course else None,
                "course_price": int(matched_course.price_vnd or 0) if matched_course else None,
            }
        )

    return {
        "career_goal": career_goal or track_label,
        "track_id": track_id,
        "steps": steps,
    }
