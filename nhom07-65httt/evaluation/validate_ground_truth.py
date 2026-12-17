#!/usr/bin/env python3
"""
validate_ground_truth.py — Kiểm định Rubric & Bộ nhãn Ground Truth SmartEdu
Nhóm 07 – 65HTTT

Chạy từ thư mục nhom07-65httt/:
    python evaluation/validate_ground_truth.py
    python evaluation/validate_ground_truth.py --schema-only
    python evaluation/validate_ground_truth.py --courses path/to/approved-courses.json

Phân tách 3 nhóm kết quả:
  1. critical_errors        : Lỗi cấu trúc/schema/logic khiến dữ liệu không thể sử dụng.
  2. warnings               : Cảnh báo cần con người rà soát.
  3. unmet_benchmark_gates  : Chỉ tiêu benchmark chưa đạt do thiếu dữ liệu thật.

Không báo BENCHMARK_READY_PASSED nếu dữ liệu thực tế chưa đạt tối thiểu 300 cặp nhãn thật,
>= 20% gán nhãn chéo, >= 250 khóa đã duyệt và tách dev/test hợp lệ theo learner_key.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
import json
import math
from pathlib import Path
import re
import sys
from typing import Any

# Đường dẫn mặc định tính theo vị trí script nhom07-65httt/evaluation/validate_ground_truth.py
EVAL_DIR = Path(__file__).resolve().parent
PROJECT_DIR = EVAL_DIR.parent
TAXONOMY_DIR = PROJECT_DIR / "taxonomy"
DEFAULT_GROUND_TRUTH = EVAL_DIR / "ground_truth.json"
DEFAULT_ANNOTATION_LOG = EVAL_DIR / "annotation_log.json"
DEFAULT_COURSES = PROJECT_DIR / "data" / "datasets" / "internal" / "courses.json"
DEFAULT_SKILLS = TAXONOMY_DIR / "skills.json"
DEFAULT_PREREQUISITES = TAXONOMY_DIR / "prerequisites.json"
AI_ROOT = PROJECT_DIR / "src" / "ai"

VALID_LEVELS = {"BEGINNER", "INTERMEDIATE", "ADVANCED"}
VALID_SPLITS = {"dev", "test"}
VALID_ANNOTATION_STATUSES = {"pending", "completed", "needs_review", "adjudicated", "DEMO_ONLY"}
SENSITIVE_PII_KEYS = {
    "email",
    "phone",
    "phone_number",
    "mobile",
    "cccd",
    "cmnd",
    "national_id",
    "passport",
    "full_name",
    "address",
    "password",
}
EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
VN_PHONE_RE = re.compile(r"(?<!\d)(?:\+84|0)(?:3|5|7|8|9)\d{8}(?!\d)")
DEMO_MARKER_RE = re.compile(r"DEMO_ONLY|PREVIEW|UNRELEASED", re.IGNORECASE)


def _load_json(path: Path, label: str, errors: list[str]) -> Any:
    if not path.exists():
        errors.append(f"Thiếu file bắt buộc ({label}): {path}")
        return None
    try:
        with path.open(encoding="utf-8-sig") as f:
            return json.load(f)
    except json.JSONDecodeError as exc:
        errors.append(f"{label}: JSON không hợp lệ tại dòng {exc.lineno} — {exc.msg}")
        return None


def _scan_pii(obj: Any, path: str, errors: list[str]) -> None:
    """Quét đệ quy phát hiện khóa hoặc chuỗi nghi ngờ chứa PII."""
    if isinstance(obj, dict):
        for key, value in obj.items():
            key_lower = str(key).strip().lower()
            cur_path = f"{path}.{key}"
            if key_lower in SENSITIVE_PII_KEYS and value not in (None, "", []):
                errors.append(f"Phát hiện trường nhạy cảm PII '{cur_path}'")
            _scan_pii(value, cur_path, errors)
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _scan_pii(item, f"{path}[{idx}]", errors)
    elif isinstance(obj, str):
        if EMAIL_RE.search(obj):
            errors.append(f"Phát hiện chuỗi giống email (PII) tại {path}")
        elif VN_PHONE_RE.search(obj):
            errors.append(f"Phát hiện chuỗi giống số điện thoại VN (PII) tại {path}")


def _extract_skill_ids_from_field(value: Any) -> list[str]:
    ids: list[str] = []
    if isinstance(value, list):
        for item in value:
            if isinstance(item, dict):
                sid = item.get("skill_id")
                if isinstance(sid, str) and sid.strip():
                    ids.append(sid.strip())
            elif isinstance(item, str) and item.strip():
                ids.append(item.strip())
    return ids


def _compute_agreement(double_pairs: list[tuple[int, int]]) -> tuple[float | None, float | None]:
    """Tính Raw Agreement và Cohen's Kappa cho nhãn {0, 1, 2} từ cặp gán chéo thật."""
    n = len(double_pairs)
    if n == 0:
        return None, None
    agree = sum(1 for a, b in double_pairs if a == b)
    raw = round(agree / n, 4)

    counts_1 = {0: 0, 1: 0, 2: 0}
    counts_2 = {0: 0, 1: 0, 2: 0}
    for a, b in double_pairs:
        if a in counts_1:
            counts_1[a] += 1
        if b in counts_2:
            counts_2[b] += 1

    pe = sum((counts_1[k] / n) * (counts_2[k] / n) for k in (0, 1, 2))
    if math.isclose(1.0 - pe, 0.0, abs_tol=1e-12):
        return raw, None
    kappa = round((agree / n - pe) / (1.0 - pe), 4)
    return raw, kappa


def validate_ground_truth(
    *,
    ground_truth_path: Path = DEFAULT_GROUND_TRUTH,
    annotation_log_path: Path | None = DEFAULT_ANNOTATION_LOG,
    courses_path: Path | None = DEFAULT_COURSES,
    skills_path: Path = DEFAULT_SKILLS,
    prerequisites_path: Path = DEFAULT_PREREQUISITES,
    min_profiles: int = 30,
    min_labeled_pairs: int = 300,
    min_test_labeled_pairs: int = 1,
    min_double_annotation_ratio: float = 0.20,
    min_approved_courses: int = 250,
    verify_ai_loader: bool = True,
) -> dict[str, Any]:
    """Kiểm định toàn diện Ground Truth và trả về báo cáo phân loại chi tiết."""
    critical_errors: list[str] = []
    warnings: list[str] = []
    unmet_gates: list[str] = []

    # 1. Load taxonomy & prerequisites
    skills_raw = _load_json(skills_path, "skills.json", critical_errors)
    prereq_raw = _load_json(prerequisites_path, "prerequisites.json", critical_errors)
    gt_raw = _load_json(ground_truth_path, "ground_truth.json", critical_errors)

    valid_skill_ids: set[str] = set()
    valid_track_ids: set[str] = set()
    if isinstance(skills_raw, dict):
        for s in skills_raw.get("skills", []):
            if isinstance(s, dict) and isinstance(s.get("skill_id"), str) and s["skill_id"].strip():
                valid_skill_ids.add(s["skill_id"].strip())
        for t in skills_raw.get("tracks", []):
            if isinstance(t, dict) and isinstance(t.get("track_id"), str) and t["track_id"].strip():
                valid_track_ids.add(t["track_id"].strip())
    if not valid_skill_ids:
        critical_errors.append("skills.json không chứa danh sách skill_id hợp lệ.")

    required_prereqs_map: dict[str, set[str]] = defaultdict(set)
    if isinstance(prereq_raw, dict):
        for edge in prereq_raw.get("edges", []):
            if not isinstance(edge, dict):
                continue
            pre = edge.get("prerequisite_skill_id")
            tgt = edge.get("target_skill_id")
            rtype = edge.get("relation_type")
            if isinstance(pre, str) and pre not in valid_skill_ids:
                critical_errors.append(f"prerequisites.json tham chiếu prerequisite_skill_id không tồn tại: {pre}")
            if isinstance(tgt, str) and tgt not in valid_skill_ids:
                critical_errors.append(f"prerequisites.json tham chiếu target_skill_id không tồn tại: {tgt}")
            if rtype == "required" and isinstance(pre, str) and isinstance(tgt, str):
                required_prereqs_map[tgt].add(pre)

    # 2. Load course catalog (tùy chọn hoặc mặc định)
    catalog_by_id: dict[str, dict[str, Any]] = {}
    approved_course_count = 0
    catalog_load_error = False
    if courses_path is not None:
        courses_raw = _load_json(courses_path, f"catalog ({courses_path.name})", critical_errors)
        if courses_raw is not None:
            records = courses_raw.get("courses") if isinstance(courses_raw, dict) else courses_raw
            if not isinstance(records, list):
                critical_errors.append(f"Catalog {courses_path} phải là JSON array hoặc object chứa mảng 'courses'.")
                catalog_load_error = True
            else:
                for idx, rec in enumerate(records):
                    if not isinstance(rec, dict):
                        critical_errors.append(f"Catalog[{idx}] không phải JSON object.")
                        continue
                    cid = rec.get("course_id")
                    if not isinstance(cid, str) or not cid.strip():
                        critical_errors.append(f"Catalog[{idx}] thiếu course_id hợp lệ.")
                        continue
                    cid = cid.strip()
                    if cid in catalog_by_id:
                        critical_errors.append(f"Catalog bị trùng course_id: '{cid}'")
                    catalog_by_id[cid] = rec
                    approval = str(rec.get("approval_status") or "").strip().lower()
                    quality = str(rec.get("quality_status") or "").strip().lower()
                    if approval == "approved" and (not quality or quality == "approved_candidate"):
                        approved_course_count += 1
        else:
            catalog_load_error = True

    if courses_path is not None and not catalog_load_error:
        if approved_course_count == 0:
            warnings.append(
                f"Catalog {courses_path.name} hiện có 0 khóa đạt trạng thái approved "
                f"(tổng {len(catalog_by_id)} bản ghi). Không đủ điều kiện benchmark chính thức."
            )
        if approved_course_count < min_approved_courses:
            unmet_gates.append(
                f"Khóa học đã duyệt: {approved_course_count}/{min_approved_courses} (chưa đạt ngưỡng benchmark)."
            )

    # 3. Load & validate ground_truth.json
    dataset_version_id: str | None = None
    gt_pairs: dict[tuple[str, str], int] = {}
    demo_gt_pairs: dict[tuple[str, str], int] = {}
    profile_splits: dict[str, str] = {}
    real_profile_keys: set[str] = set()
    demo_profile_keys: set[str] = set()
    is_root_demo = False

    if isinstance(gt_raw, dict):
        _scan_pii(gt_raw, "ground_truth", critical_errors)

        if gt_raw.get("schema_version") != 1:
            critical_errors.append(
                f"ground_truth.schema_version phải là số nguyên 1 theo load_ground_truth(), nhận {gt_raw.get('schema_version')!r}"
            )
        if gt_raw.get("split_strategy") != "group_by_learner":
            critical_errors.append(
                f"ground_truth.split_strategy phải là 'group_by_learner', nhận {gt_raw.get('split_strategy')!r}"
            )

        dvid = gt_raw.get("dataset_version_id")
        if not isinstance(dvid, str) or not dvid.strip():
            critical_errors.append("ground_truth.dataset_version_id bắt buộc là chuỗi không rỗng.")
        else:
            dataset_version_id = dvid.strip()
            if DEMO_MARKER_RE.search(dataset_version_id):
                warnings.append(f"dataset_version_id đang mang nhãn thử nghiệm/chưa phát hành: '{dataset_version_id}'.")

        if str(gt_raw.get("data_status") or "").upper() == "DEMO_ONLY":
            is_root_demo = True
            warnings.append("ground_truth.json đang được đánh dấu data_status='DEMO_ONLY'.")

        profiles = gt_raw.get("profiles")
        if not isinstance(profiles, list):
            critical_errors.append("ground_truth.profiles bắt buộc là mảng JSON theo load_ground_truth().")
            profiles = []
        elif len(profiles) == 0:
            warnings.append(
                "ground_truth.profiles hiện đang rỗng (template chưa có dữ liệu thật; "
                "AI load_ground_truth() yêu cầu mảng không rỗng khi chạy benchmark)."
            )
            unmet_gates.append(
                "ground_truth.profiles đang rỗng (0 hồ sơ dev/test thật)."
            )

        seen_learners: dict[str, str] = {}
        splits_present: set[str] = set()
        test_pair_count = 0

        for idx, rec in enumerate(profiles):
            src = f"profiles[{idx}]"
            if not isinstance(rec, dict):
                critical_errors.append(f"{src} phải là JSON object.")
                continue

            lk = rec.get("learner_key")
            if not isinstance(lk, str) or not lk.strip():
                critical_errors.append(f"{src}.learner_key bắt buộc là chuỗi không rỗng.")
                continue
            lk = lk.strip()

            split = rec.get("split")
            if split not in VALID_SPLITS:
                critical_errors.append(f"{src}.split phải thuộc {{'dev', 'test'}}, nhận {split!r}")
            else:
                splits_present.add(split)

            if lk in seen_learners:
                if seen_learners[lk] != split:
                    critical_errors.append(
                        f"Rò rỉ dữ liệu: learner_key '{lk}' xuất hiện ở cả tập '{seen_learners[lk]}' và '{split}'."
                    )
                else:
                    critical_errors.append(f"Trùng learner_key '{lk}' trong cùng tập '{split}'.")
            else:
                seen_learners[lk] = str(split)
                profile_splits[lk] = str(split)

            is_profile_demo = (
                is_root_demo
                or str(rec.get("data_status") or "").upper() == "DEMO_ONLY"
                or lk.lower().startswith("demo-only-")
            )
            if is_profile_demo:
                demo_profile_keys.add(lk)
            else:
                real_profile_keys.add(lk)

            # Kiểm tra cấu trúc profile lồng nhau hoặc phẳng
            prof_obj = rec.get("profile")
            if prof_obj is not None and not isinstance(prof_obj, dict):
                critical_errors.append(f"{src}.profile phải là object hoặc null.")
                prof_obj = {}
            prof_source = prof_obj if isinstance(prof_obj, dict) else rec

            target_level = prof_source.get("target_level")
            if target_level is not None and target_level not in VALID_LEVELS:
                critical_errors.append(f"{src}.profile.target_level '{target_level}' không hợp lệ.")

            # Kiểm tra skill_id trong current_skills (chấp nhận cả str hoặc dict; bỏ qua chuỗi mục tiêu kiểu tự do nếu không phải skill_id?
            # Quy định Task 3: dùng skill_id chuẩn từ taxonomy/skills.json)
            cs_raw = prof_source.get("current_skills")
            if cs_raw is not None:
                if not isinstance(cs_raw, list):
                    critical_errors.append(f"{src}.profile.current_skills phải là mảng hoặc null.")
                else:
                    for sidx, item in enumerate(cs_raw):
                        if isinstance(item, dict):
                            sid = item.get("skill_id")
                            if not isinstance(sid, str) or sid.strip() not in valid_skill_ids:
                                critical_errors.append(
                                    f"{src}.profile.current_skills[{sidx}].skill_id '{sid}' không tồn tại trong skills.json."
                                )
                        elif isinstance(item, str):
                            if item.strip() not in valid_skill_ids:
                                critical_errors.append(
                                    f"{src}.profile.current_skills[{sidx}] '{item}' không tồn tại trong skills.json."
                                )
                        else:
                            critical_errors.append(f"{src}.profile.current_skills[{sidx}] sai kiểu.")

            # Kiểm tra current_skill_ids
            csi = rec.get("current_skill_ids")
            current_skill_set: set[str] = set()
            if csi is not None:
                if not isinstance(csi, list) or any(not isinstance(x, str) or not x.strip() for x in csi):
                    critical_errors.append(f"{src}.current_skill_ids phải là mảng chuỗi không rỗng hoặc null.")
                else:
                    if len(csi) != len(set(csi)):
                        critical_errors.append(f"{src}.current_skill_ids chứa phần tử trùng.")
                    for sid in csi:
                        if sid.strip() not in valid_skill_ids:
                            critical_errors.append(f"{src}.current_skill_ids chứa skill_id không hợp lệ: '{sid}'.")
                        current_skill_set.add(sid.strip())

            # Kiểm tra target_skills
            ts_raw = rec.get("target_skills")
            target_skill_ids: set[str] = set()
            if ts_raw is not None:
                if not isinstance(ts_raw, list):
                    critical_errors.append(f"{src}.target_skills phải là mảng hoặc null.")
                else:
                    for tidx, item in enumerate(ts_raw):
                        if not isinstance(item, dict):
                            critical_errors.append(f"{src}.target_skills[{tidx}] phải là object.")
                            continue
                        sid = item.get("skill_id")
                        lbl = item.get("label")
                        wt = item.get("weight")
                        if not isinstance(sid, str) or not sid.strip():
                            critical_errors.append(f"{src}.target_skills[{tidx}].skill_id không được rỗng.")
                        else:
                            sid_s = sid.strip()
                            if sid_s not in valid_skill_ids:
                                critical_errors.append(f"{src}.target_skills[{tidx}].skill_id '{sid_s}' không có trong skills.json.")
                            if sid_s in target_skill_ids:
                                critical_errors.append(f"{src}.target_skills bị trùng skill_id '{sid_s}'.")
                            target_skill_ids.add(sid_s)
                        if not isinstance(lbl, str) or not lbl.strip():
                            critical_errors.append(f"{src}.target_skills[{tidx}].label không được rỗng.")
                        if isinstance(wt, bool) or not isinstance(wt, (int, float)) or not math.isfinite(wt) or wt <= 0:
                            critical_errors.append(f"{src}.target_skills[{tidx}].weight phải là số dương hữu hạn.")

                    if len(ts_raw) > 0 and csi is None:
                        critical_errors.append(
                            f"{src}.current_skill_ids bắt buộc khác null khi target_skills được cung cấp."
                        )

            # Kiểm tra skill_prerequisites
            sp_raw = rec.get("skill_prerequisites")
            if sp_raw is not None:
                if not isinstance(sp_raw, dict):
                    critical_errors.append(f"{src}.skill_prerequisites phải là object hoặc null.")
                else:
                    for sid, deps in sp_raw.items():
                        if sid not in valid_skill_ids:
                            critical_errors.append(f"{src}.skill_prerequisites chứa khóa '{sid}' không có trong skills.json.")
                        if deps is not None:
                            if not isinstance(deps, list) or any(not isinstance(d, str) or not d.strip() for d in deps):
                                critical_errors.append(f"{src}.skill_prerequisites['{sid}'] phải là mảng chuỗi hoặc null.")
                            else:
                                if len(deps) != len(set(deps)):
                                    critical_errors.append(f"{src}.skill_prerequisites['{sid}'] chứa phần tử trùng.")
                                for d in deps:
                                    if d.strip() not in valid_skill_ids:
                                        critical_errors.append(
                                            f"{src}.skill_prerequisites['{sid}'] tham chiếu skill_id không tồn tại '{d}'."
                                        )
            elif target_skill_ids and csi is not None and (target_skill_ids - current_skill_set):
                critical_errors.append(
                    f"{src}.skill_prerequisites bắt buộc khác null khi còn kỹ năng mục tiêu chưa đạt."
                )

            # Kiểm tra completed_course_ids trong constraints
            constraints_obj = rec.get("constraints") if isinstance(rec.get("constraints"), dict) else {}
            completed_courses = set(constraints_obj.get("completed_course_ids") or [])

            # Kiểm tra relevance
            rel = rec.get("relevance")
            if not isinstance(rel, dict):
                critical_errors.append(f"{src}.relevance phải là object {{course_id: 0|1|2}}.")
            else:
                for cid, grade in rel.items():
                    if isinstance(grade, bool) or not isinstance(grade, int) or grade not in (0, 1, 2):
                        critical_errors.append(
                            f"{src}.relevance['{cid}'] phải là số nguyên 0, 1 hoặc 2, nhận {grade!r}"
                        )
                        continue
                    if catalog_by_id and cid not in catalog_by_id:
                        critical_errors.append(
                            f"{src}.relevance['{cid}'] không tồn tại trong catalog khóa học ({courses_path.name})."
                        )
                    elif catalog_by_id and cid in catalog_by_id:
                        course_rec = catalog_by_id[cid]
                        # Kiểm tra vi phạm prerequisite_course_ids với nhãn > 0
                        prereq_cids = course_rec.get("prerequisite_course_ids")
                        if grade > 0 and isinstance(prereq_cids, list):
                            missing_c = [p for p in prereq_cids if p not in completed_courses]
                            if missing_c:
                                critical_errors.append(
                                    f"{src}.relevance['{cid}'] = {grade} vi phạm prerequisite_course_ids chưa hoàn thành: {missing_c}."
                                )
                        # Cảnh báo nếu thiếu tiên quyết kỹ năng bắt buộc trong taxonomy
                        course_skills = set(
                            _extract_skill_ids_from_field(course_rec.get("skill_ids"))
                            or _extract_skill_ids_from_field(course_rec.get("skills"))
                        )
                        if grade > 0 and csi is not None and course_skills:
                            for cs_id in course_skills:
                                reqs = required_prereqs_map.get(cs_id, set())
                                missing_req = [
                                    r for r in reqs if r not in current_skill_set and r not in course_skills
                                ]
                                if missing_req:
                                    warnings.append(
                                        f"{src} - khóa '{cid}' (nhãn {grade}) dạy '{cs_id}' nhưng học viên thiếu tiên quyết bắt buộc {sorted(missing_req)}."
                                    )

                    if is_profile_demo:
                        demo_gt_pairs[(lk, cid)] = grade
                    else:
                        gt_pairs[(lk, cid)] = grade
                        if split == "test":
                            test_pair_count += 1

        if profiles and splits_present != {"dev", "test"}:
            critical_errors.append(
                f"Ground Truth phải có cả hai tập 'dev' và 'test' (hiện chỉ có {sorted(splits_present)})."
            )
    elif gt_raw is not None:
        critical_errors.append("ground_truth.json phải có root là JSON object.")

    # 4. Kiểm tra annotation_log.json
    real_annotations_by_pair: dict[tuple[str, str], dict[str, int]] = defaultdict(dict)
    real_double_pairs: list[tuple[int, int]] = []
    needs_review_count = 0
    demo_annotation_count = 0
    log_entries_count = 0

    if annotation_log_path is not None:
        log_raw = _load_json(annotation_log_path, "annotation_log.json", critical_errors)
        if isinstance(log_raw, dict):
            _scan_pii(log_raw, "annotation_log", critical_errors)
            if str(log_raw.get("log_status") or "").upper().startswith("DEMO_ONLY"):
                warnings.append("annotation_log.json đang ở trạng thái DEMO_ONLY_TEMPLATE.")
            entries = log_raw.get("annotations")
            if not isinstance(entries, list):
                critical_errors.append("annotation_log.json: 'annotations' phải là mảng.")
                entries = []

            seen_annotator_pair: set[tuple[str, str, str]] = set()
            pair_adjudications: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
            required_entry_keys = {
                "pair_id",
                "learner_key",
                "course_id",
                "annotator_id",
                "label",
                "rationale",
                "evidence",
                "annotation_status",
                "created_at",
                "adjudication",
                "final_label",
            }
            for idx, entry in enumerate(entries):
                log_entries_count += 1
                esrc = f"annotation_log.annotations[{idx}]"
                if not isinstance(entry, dict):
                    critical_errors.append(f"{esrc} phải là object.")
                    continue
                missing_keys = sorted(required_entry_keys - set(entry.keys()))
                if missing_keys:
                    critical_errors.append(f"{esrc} thiếu trường bắt buộc: {missing_keys}")
                    continue

                lk = str(entry["learner_key"]).strip()
                cid = str(entry["course_id"]).strip()
                ann_id = str(entry["annotator_id"]).strip()
                status = str(entry["annotation_status"]).strip()
                lbl = entry["label"]
                flbl = entry["final_label"]

                if not lk or not cid or not ann_id or not str(entry["pair_id"]).strip():
                    critical_errors.append(f"{esrc}: pair_id, learner_key, course_id, annotator_id không được rỗng.")
                    continue
                if status not in VALID_ANNOTATION_STATUSES:
                    critical_errors.append(f"{esrc}.annotation_status '{status}' không hợp lệ.")

                triple = (lk, cid, ann_id)
                if triple in seen_annotator_pair:
                    critical_errors.append(f"{esrc}: trùng lượt gán nhãn của '{ann_id}' cho cặp ({lk}, {cid}).")
                seen_annotator_pair.add(triple)

                if lbl is not None and (isinstance(lbl, bool) or not isinstance(lbl, int) or lbl not in (0, 1, 2)):
                    critical_errors.append(f"{esrc}.label phải thuộc {{0, 1, 2}} hoặc null.")
                if flbl is not None and (isinstance(flbl, bool) or not isinstance(flbl, int) or flbl not in (0, 1, 2)):
                    critical_errors.append(f"{esrc}.final_label phải thuộc {{0, 1, 2}} hoặc null.")

                if status == "needs_review":
                    needs_review_count += 1
                    continue
                if status == "DEMO_ONLY":
                    demo_annotation_count += 1
                    continue

                # Bản ghi gán nhãn thật
                if lbl is None:
                    critical_errors.append(f"{esrc}.label không được null khi annotation_status='{status}'.")
                elif isinstance(lbl, int):
                    real_annotations_by_pair[(lk, cid)][ann_id] = lbl
                pair_adjudications[(lk, cid)].append(entry)

            # Kiểm tra đồng thuận & phân xử trên các cặp thật
            for pair, ann_map in real_annotations_by_pair.items():
                labels_list = list(ann_map.values())
                if len(labels_list) >= 2:
                    real_double_pairs.append((labels_list[0], labels_list[1]))
                    if len(set(labels_list)) > 1:
                        # Bắt buộc phải có adjudication resolved + final_label
                        resolved = [
                            e for e in pair_adjudications[pair]
                            if isinstance(e.get("adjudication"), dict)
                            and e["adjudication"].get("status") == "resolved"
                            and e.get("final_label") in (0, 1, 2)
                        ]
                        if not resolved:
                            critical_errors.append(
                                f"Cặp bất đồng {pair} (nhãn {labels_list}) chưa có adjudication 'resolved' và final_label."
                            )
                # Kiểm tra khớp với ground_truth.json nếu cặp nằm trong tập nhãn thật
                if pair in gt_pairs:
                    finals = {e.get("final_label") for e in pair_adjudications[pair] if e.get("final_label") is not None}
                    if finals and gt_pairs[pair] not in finals:
                        critical_errors.append(
                            f"Cặp {pair}: ground_truth.relevance={gt_pairs[pair]} không khớp final_label={sorted(finals)} trong annotation_log.json."
                        )

            if needs_review_count > 0:
                warnings.append(f"Có {needs_review_count} cặp trong annotation_log.json đang chờ xử lý ('needs_review').")
        elif log_raw is not None:
            critical_errors.append("annotation_log.json phải có root là JSON object.")

    # 5. Đối chiếu thực tế với load_ground_truth() của AI Service nếu có catalog + profiles
    ai_loader_checked = False
    ai_loader_ok = False
    if verify_ai_loader and isinstance(gt_raw, dict) and gt_raw.get("profiles") and catalog_by_id and dataset_version_id:
        if str(AI_ROOT) not in sys.path:
            sys.path.insert(0, str(AI_ROOT))
        try:
            from src.recommendations.run_model_evaluation import load_ground_truth as ai_load_gt

            ai_loader_checked = True
            ai_load_gt(
                ground_truth_path,
                dataset_version_id=dataset_version_id,
                course_ids=set(catalog_by_id.keys()),
            )
            ai_loader_ok = True
        except ImportError:
            warnings.append("Không import được src.recommendations.run_model_evaluation (bỏ qua kiểm tra AI loader trực tiếp).")
        except Exception as exc:
            ai_loader_checked = True
            critical_errors.append(f"AI load_ground_truth() từ chối file ground_truth.json: {exc}")

    # 6. Tổng hợp chỉ tiêu dữ liệu thật & Benchmark Readiness Gates
    real_profile_count = len(real_profile_keys)
    real_pair_count = len(gt_pairs)
    real_double_count = len(real_double_pairs)
    double_ratio = (real_double_count / real_pair_count) if real_pair_count > 0 else 0.0
    raw_agreement, cohens_kappa = _compute_agreement(real_double_pairs)

    if is_root_demo or demo_profile_keys or demo_annotation_count > 0:
        unmet_gates.append(
            f"Dữ liệu hiện tại chứa bản ghi DEMO_ONLY ({len(demo_profile_keys)} demo profiles, "
            f"{len(demo_gt_pairs)} demo pairs); không hợp lệ để chạy benchmark chính thức."
        )
    if real_profile_count < min_profiles:
        warnings.append(f"Số hồ sơ thật hiện có {real_profile_count}/{min_profiles} (khuyến nghị 30–50 hồ sơ).")
    if real_pair_count < min_labeled_pairs:
        unmet_gates.append(f"Số cặp nhãn thật hiện có {real_pair_count}/{min_labeled_pairs} (còn thiếu {min_labeled_pairs - real_pair_count} cặp).")
    if test_pair_count < min_test_labeled_pairs:
        unmet_gates.append(f"Số cặp nhãn thật trên tập test hiện có {test_pair_count}/{min_test_labeled_pairs}.")
    if real_pair_count == 0 or double_ratio < min_double_annotation_ratio:
        unmet_gates.append(
            f"Tỷ lệ gán nhãn chéo thật hiện là {double_ratio:.1%} ({real_double_count}/{real_pair_count}), "
            f"chưa đạt tối thiểu {min_double_annotation_ratio:.0%}."
        )

    is_schema_valid = len(critical_errors) == 0
    is_benchmark_ready = is_schema_valid and len(unmet_gates) == 0

    return {
        "status": (
            "BENCHMARK_READY_PASSED"
            if is_benchmark_ready
            else ("INCOMPLETE_FOR_BENCHMARK" if is_schema_valid else "FAILED_CRITICAL_ERRORS")
        ),
        "is_schema_valid": is_schema_valid,
        "is_benchmark_ready": is_benchmark_ready,
        "dataset_version_id": dataset_version_id,
        "ai_loader_checked": ai_loader_checked,
        "ai_loader_ok": ai_loader_ok,
        "stats": {
            "taxonomy_skill_count": len(valid_skill_ids),
            "taxonomy_track_count": len(valid_track_ids),
            "catalog_course_count": len(catalog_by_id),
            "approved_course_count": approved_course_count,
            "real_profile_count": real_profile_count,
            "demo_profile_count": len(demo_profile_keys),
            "real_labeled_pair_count": real_pair_count,
            "real_test_labeled_pair_count": test_pair_count,
            "demo_labeled_pair_count": len(demo_gt_pairs),
            "real_double_annotated_count": real_double_count,
            "real_double_annotation_ratio": round(double_ratio, 4) if real_pair_count > 0 else None,
            "raw_agreement": raw_agreement,
            "cohens_kappa": cohens_kappa,
            "needs_review_count": needs_review_count,
        },
        "critical_errors": critical_errors,
        "warnings": warnings,
        "unmet_benchmark_gates": unmet_gates,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Kiểm định Rubric & Ground Truth SmartEdu")
    parser.add_argument("--ground-truth", type=Path, default=DEFAULT_GROUND_TRUTH)
    parser.add_argument("--annotation-log", type=Path, default=DEFAULT_ANNOTATION_LOG)
    parser.add_argument("--courses", type=Path, default=DEFAULT_COURSES)
    parser.add_argument("--skills", type=Path, default=DEFAULT_SKILLS)
    parser.add_argument("--prerequisites", type=Path, default=DEFAULT_PREREQUISITES)
    parser.add_argument("--min-profiles", type=int, default=30)
    parser.add_argument("--min-labeled-pairs", type=int, default=300)
    parser.add_argument("--min-approved-courses", type=int, default=250)
    parser.add_argument(
        "--schema-only",
        action="store_true",
        help="Chỉ trả exit code 0 nếu không có critical_errors (dù dữ liệu benchmark chưa đủ 300 cặp).",
    )
    args = parser.parse_args(argv)

    report = validate_ground_truth(
        ground_truth_path=args.ground_truth,
        annotation_log_path=args.annotation_log,
        courses_path=args.courses,
        skills_path=args.skills,
        prerequisites_path=args.prerequisites,
        min_profiles=args.min_profiles,
        min_labeled_pairs=args.min_labeled_pairs,
        min_approved_courses=args.min_approved_courses,
    )

    stats = report["stats"]
    print("=" * 68)
    print("validate_ground_truth.py — Nhóm 07 / 65HTTT / SmartEdu")
    print("=" * 68)
    print(f"Dataset version      : {report['dataset_version_id']}")
    print(f"Taxonomy             : {stats['taxonomy_skill_count']} skills | {stats['taxonomy_track_count']} tracks")
    print(f"Catalog              : {stats['catalog_course_count']} courses ({stats['approved_course_count']} approved)")
    print(
        f"Profiles (real/demo) : {stats['real_profile_count']} thật / {stats['demo_profile_count']} demo"
    )
    print(
        f"Pairs (real/demo)    : {stats['real_labeled_pair_count']} thật "
        f"(test={stats['real_test_labeled_pair_count']}) / {stats['demo_labeled_pair_count']} demo"
    )
    print(
        f"Double annotation    : {stats['real_double_annotated_count']} cặp thật "
        f"(ratio={stats['real_double_annotation_ratio']}, "
        f"raw_agreement={stats['raw_agreement']}, kappa={stats['cohens_kappa']})"
    )
    print(
        f"AI loader check      : "
        f"{'OK' if report['ai_loader_ok'] else ('FAILED' if report['ai_loader_checked'] else 'SKIPPED')}"
    )

    if report["critical_errors"]:
        print("\n[CRITICAL ERRORS - Dữ liệu không hợp lệ / không thể sử dụng]")
        for item in report["critical_errors"]:
            print(f"  - {item}")

    if report["warnings"]:
        print("\n[WARNINGS - Cần con người xem xét]")
        for item in report["warnings"]:
            print(f"  - {item}")

    if report["unmet_benchmark_gates"]:
        print("\n[UNMET BENCHMARK GATES - Thiếu dữ liệu thật để chạy benchmark]")
        for item in report["unmet_benchmark_gates"]:
            print(f"  - {item}")

    print("\n" + "=" * 68)
    if report["is_benchmark_ready"]:
        print("STATUS: BENCHMARK_READY_PASSED")
        print("=" * 68)
        return 0
    if report["is_schema_valid"]:
        if args.schema_only:
            print("STATUS: SCHEMA_VALID_TEMPLATE (--schema-only; CHƯA ĐỦ ĐIỀU KIỆN BENCHMARK)")
            print("=" * 68)
            return 0
        print("STATUS: INCOMPLETE_FOR_BENCHMARK (Schema hợp lệ, nhưng CHƯA ĐẠT ngưỡng dữ liệu thật)")
        print("=" * 68)
        return 2
    print("STATUS: FAILED_CRITICAL_ERRORS")
    print("=" * 68)
    return 1


if __name__ == "__main__":
    sys.exit(main())
