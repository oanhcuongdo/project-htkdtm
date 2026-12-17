#!/usr/bin/env python3
"""
validate_intake.py — Kiểm định Intake Test & Level Conversion
Nhóm 07 – 65HTTT – SmartEdu

Chạy từ thư mục nhom07-65httt/:
    python taxonomy/validate_intake.py

Yêu cầu: Python 3.8+, chỉ dùng thư viện chuẩn.
Exit code 0 nếu tất cả kiểm tra qua; khác 0 nếu có lỗi.
"""

import json
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Đường dẫn file (tính từ thư mục nhom07-65httt/)
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).parent          # nhom07-65httt/taxonomy/
TAXONOMY_DIR = BASE_DIR                   # taxonomy/
SKILLS_FILE = TAXONOMY_DIR / "skills.json"
QUESTIONS_FILE = TAXONOMY_DIR / "intake_questions.json"
RULES_FILE = TAXONOMY_DIR / "level_conversion_rules.json"

VALID_DIFFICULTIES = {"BEGINNER", "INTERMEDIATE", "ADVANCED"}
VALID_TRACK_IDS = {
    "frontend-developer",
    "backend-developer",
    "data-analyst",
    "ai-ml-engineer",
    "devops-basics",
}

errors: list[str] = []
warnings: list[str] = []


def err(msg: str) -> None:
    errors.append(f"  [ERROR] {msg}")


def warn(msg: str) -> None:
    warnings.append(f"  [WARN]  {msg}")


def load_json(path: Path, label: str) -> dict | list | None:
    if not path.exists():
        err(f"File không tồn tại: {path}")
        return None
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        err(f"{label}: JSON không hợp lệ — {e}")
        return None


# ---------------------------------------------------------------------------
# 1. Load tất cả file
# ---------------------------------------------------------------------------
print("=" * 60)
print("validate_intake.py — Nhóm 07 / 65HTTT / SmartEdu")
print("=" * 60)

skills_raw = load_json(SKILLS_FILE, "skills.json")
questions_raw = load_json(QUESTIONS_FILE, "intake_questions.json")
rules_raw = load_json(RULES_FILE, "level_conversion_rules.json")

if any(x is None for x in [skills_raw, questions_raw, rules_raw]):
    print("\n[FATAL] Không thể load file — dừng kiểm tra.")
    for e in errors:
        print(e)
    sys.exit(1)

# ---------------------------------------------------------------------------
# 2. Thu thập skill_id hợp lệ từ skills.json
# ---------------------------------------------------------------------------
print("\n[1] Kiểm tra skills.json …")
if not isinstance(skills_raw, dict) or "skills" not in skills_raw:
    err("skills.json: thiếu trường 'skills'")
    valid_skill_ids: set[str] = set()
else:
    skills_list = skills_raw["skills"]
    if not isinstance(skills_list, list):
        err("skills.json: trường 'skills' phải là mảng")
        valid_skill_ids = set()
    else:
        valid_skill_ids = set()
        for s in skills_list:
            sid = s.get("skill_id", "")
            if sid:
                valid_skill_ids.add(sid)
        print(f"     OK — {len(valid_skill_ids)} skill_id tìm thấy trong skills.json")

# ---------------------------------------------------------------------------
# 3. Kiểm tra intake_questions.json
# ---------------------------------------------------------------------------
print("\n[2] Kiểm tra intake_questions.json …")

if not isinstance(questions_raw, dict):
    err("intake_questions.json: root phải là object")
    questions_list = []
else:
    questions_list = questions_raw.get("questions", [])
    if not isinstance(questions_list, list):
        err("intake_questions.json: trường 'questions' phải là mảng")
        questions_list = []

n_q = len(questions_list)
print(f"     Số câu hỏi: {n_q}")

# 3a. Số lượng câu hỏi
if n_q < 15:
    err(f"Số câu hỏi ({n_q}) < 15 (tối thiểu)")
elif n_q > 25:
    err(f"Số câu hỏi ({n_q}) > 25 (tối đa)")
else:
    print(f"     OK — số câu hỏi trong [15, 25]")

# 3b. Kiểm tra từng câu hỏi
seen_qids: set[str] = set()
assessed_qids_in_file = set(questions_raw.get("assessed_skill_ids", []) if isinstance(questions_raw, dict) else [])

for i, q in enumerate(questions_list):
    prefix = f"Câu {i+1} (index {i})"

    # question_id
    qid = q.get("question_id", "")
    if not qid:
        err(f"{prefix}: thiếu hoặc rỗng 'question_id'")
    elif qid in seen_qids:
        err(f"{prefix}: 'question_id' trùng = '{qid}'")
    else:
        seen_qids.add(qid)

    # skill_id
    sid = q.get("skill_id", "")
    if not sid:
        err(f"{prefix}: thiếu hoặc rỗng 'skill_id'")
    elif valid_skill_ids and sid not in valid_skill_ids:
        err(f"{prefix}: skill_id '{sid}' không tồn tại trong skills.json")

    # tracks
    tracks = q.get("tracks", [])
    if not isinstance(tracks, list) or len(tracks) == 0:
        err(f"{prefix}: 'tracks' phải là mảng không rỗng")
    else:
        for t in tracks:
            if t not in VALID_TRACK_IDS:
                err(f"{prefix}: track_id '{t}' không hợp lệ")

    # difficulty
    diff = q.get("difficulty", "")
    if diff not in VALID_DIFFICULTIES:
        err(f"{prefix}: difficulty '{diff}' không hợp lệ (phải là BEGINNER/INTERMEDIATE/ADVANCED)")

    # options (đúng 4)
    opts = q.get("options", [])
    if not isinstance(opts, list):
        err(f"{prefix}: 'options' phải là mảng")
    elif len(opts) != 4:
        err(f"{prefix}: 'options' phải có đúng 4 phần tử, hiện có {len(opts)}")

    # correct_index
    ci = q.get("correct_index")
    if ci is None:
        err(f"{prefix}: thiếu 'correct_index'")
    elif not isinstance(ci, int) or ci not in (0, 1, 2, 3):
        err(f"{prefix}: 'correct_index' phải là số nguyên trong {{0,1,2,3}}, hiện = {ci!r}")

    # prompt
    prompt = q.get("prompt", "")
    if not isinstance(prompt, str) or not prompt.strip():
        err(f"{prefix}: 'prompt' phải là chuỗi không rỗng")

    # explanation
    explanation = q.get("explanation", "")
    if not isinstance(explanation, str) or not explanation.strip():
        err(f"{prefix}: 'explanation' phải là chuỗi không rỗng")

    # estimated_seconds
    es = q.get("estimated_seconds")
    if es is None:
        err(f"{prefix}: thiếu 'estimated_seconds'")
    elif not isinstance(es, (int, float)) or es <= 0:
        err(f"{prefix}: 'estimated_seconds' phải > 0, hiện = {es!r}")

    # is_active (tùy chọn nhưng kiểm tra kiểu)
    ia = q.get("is_active")
    if ia is not None and not isinstance(ia, bool):
        warn(f"{prefix}: 'is_active' nên là boolean, hiện = {ia!r}")

n_errors_so_far = len(errors)
if n_errors_so_far == 0:
    print(f"     OK — tất cả {n_q} câu hỏi hợp lệ")

# 3c. Phân bố độ khó
diff_counts: dict[str, int] = {"BEGINNER": 0, "INTERMEDIATE": 0, "ADVANCED": 0}
for q in questions_list:
    d = q.get("difficulty", "")
    if d in diff_counts:
        diff_counts[d] += 1
print(f"     Phân bố độ khó: {diff_counts}")

# ---------------------------------------------------------------------------
# 4. Kiểm tra level_conversion_rules.json
# ---------------------------------------------------------------------------
print("\n[3] Kiểm tra level_conversion_rules.json …")

if not isinstance(rules_raw, dict):
    err("level_conversion_rules.json: root phải là object")
    rules_raw = {}

# 4a. difficulty_weights
dw = rules_raw.get("difficulty_weights", {})
print("     difficulty_weights …")
if not isinstance(dw, dict):
    err("difficulty_weights phải là object")
else:
    for d in VALID_DIFFICULTIES:
        v = dw.get(d)
        if v is None:
            err(f"difficulty_weights: thiếu key '{d}'")
        elif not isinstance(v, (int, float)) or v <= 0:
            err(f"difficulty_weights['{d}'] phải > 0, hiện = {v!r}")
    print(f"     OK — {dw}")

# 4b. Hàm kiểm tra threshold list
def check_thresholds(key: str, thresholds: list) -> bool:
    """Kiểm tra danh sách ngưỡng: không chồng lặp, không khoảng trống, bao phủ [0,1].
    Hỗ trợ cả 'min_inclusive'/'min' cho cạnh dưới và 'max_exclusive'/'max_inclusive' cho cạnh trên.
    """
    if not isinstance(thresholds, list) or len(thresholds) == 0:
        err(f"{key}: phải là mảng không rỗng")
        return False
    ok = True
    for item in thresholds:
        lo = item.get("min_inclusive", item.get("min", None))
        hi_excl = item.get("max_exclusive", None)
        hi_incl = item.get("max_inclusive", None)
        if lo is None:
            err(f"{key}: mỗi phần tử phải có 'min_inclusive' hoặc 'min'")
            ok = False
        if hi_excl is None and hi_incl is None:
            err(f"{key}: mỗi phần tử phải có 'max_exclusive' hoặc 'max_inclusive'")
            ok = False
    if not ok:
        return False

    def get_lo(item: dict) -> float:
        return item.get("min_inclusive", item.get("min", 0.0))

    def get_hi_as_exclusive(item: dict) -> float:
        """Trả về cạnh trên dưới dạng exclusive để so sánh liên tục."""
        if item.get("max_exclusive") is not None:
            return item["max_exclusive"]
        # max_inclusive: cạnh trên là inclusive → next min bắt đầu từ đây
        return item["max_inclusive"]

    sorted_t = sorted(thresholds, key=get_lo)

    # Bắt đầu từ 0.0
    if abs(get_lo(sorted_t[0]) - 0.0) > 1e-9:
        err(f"{key}: phần tử đầu tiên phải bắt đầu tại 0.0, hiện = {get_lo(sorted_t[0])}")
        ok = False
    # Liên tục: max của bucket j = min của bucket j+1 (exclusive tiếp exclusive, inclusive tiếp inclusive)
    for j in range(len(sorted_t) - 1):
        cur_hi = get_hi_as_exclusive(sorted_t[j])
        nxt_lo = get_lo(sorted_t[j + 1])
        if abs(cur_hi - nxt_lo) > 1e-9:
            err(f"{key}: khoảng trống hoặc chồng lặp giữa {cur_hi} và {nxt_lo}")
            ok = False
    # Kết thúc >= 1.0
    last = sorted_t[-1]
    last_hi = last.get("max_inclusive", last.get("max_exclusive", None))
    if isinstance(last_hi, (int, float)) and last_hi < 1.0 - 1e-9:
        err(f"{key}: ngưỡng cuối cùng không bao phủ đến 1.0 (hiện max = {last_hi})")
        ok = False
    return ok

# 4c. proficiency_thresholds
print("     proficiency_thresholds …")
pt = rules_raw.get("proficiency_thresholds", [])
if check_thresholds("proficiency_thresholds", pt):
    print(f"     OK — {len(pt)} mức, bao phủ [0, 1]")

    # Kiểm tra boundary 0.0, 0.5, 0.8, 1.0
    def classify(score: float, thresholds: list) -> str | None:
        for item in sorted(thresholds, key=lambda x: x.get("min_inclusive", x.get("min", 0.0))):
            lo = item.get("min_inclusive", item.get("min", 0.0))
            hi_excl = item.get("max_exclusive", None)
            hi_incl = item.get("max_inclusive", None)
            if hi_incl is not None:
                if lo <= score <= hi_incl:
                    return item.get("level")
            elif hi_excl is not None:
                if lo <= score < hi_excl:
                    return item.get("level")
        return None

    boundary_cases = [
        (0.0, "BEGINNER"),
        (0.49, "BEGINNER"),
        (0.5, "INTERMEDIATE"),
        (0.79, "INTERMEDIATE"),
        (0.8, "ADVANCED"),
        (1.0, "ADVANCED"),
    ]
    for score, expected in boundary_cases:
        got = classify(score, pt)
        if got != expected:
            err(f"proficiency_thresholds: score={score} → kỳ vọng {expected}, nhận {got!r}")
        else:
            print(f"     OK — boundary check score={score} → {got}")

# 4d. overall_level_thresholds
print("     overall_level_thresholds …")
olt = rules_raw.get("overall_level_thresholds", [])
if check_thresholds("overall_level_thresholds", olt):
    print(f"     OK — {len(olt)} mức, bao phủ [0, 1]")

# 4e. current_skill_ids_rule
print("     current_skill_ids_rule …")
csr = rules_raw.get("current_skill_ids_rule", {})
min_q = csr.get("min_questions_assessed")
min_p = csr.get("min_proficiency")
if min_q is None or not isinstance(min_q, int) or min_q < 1:
    err(f"current_skill_ids_rule.min_questions_assessed phải là int ≥ 1, hiện = {min_q!r}")
else:
    print(f"     OK — min_questions_assessed = {min_q}")
if min_p is None or not isinstance(min_p, (int, float)) or not (0 < min_p <= 1):
    err(f"current_skill_ids_rule.min_proficiency phải trong (0, 1], hiện = {min_p!r}")
else:
    print(f"     OK — min_proficiency = {min_p}")

# 4f. untested_skill_policy.proficiency phải null
print("     untested_skill_policy …")
usp = rules_raw.get("untested_skill_policy", {})
if usp.get("proficiency") is not None:
    err(f"untested_skill_policy.proficiency phải là null cho kỹ năng chưa được kiểm tra")
else:
    print(f"     OK — untested_skill_policy.proficiency = null")

# ---------------------------------------------------------------------------
# 5. Tổng kết
# ---------------------------------------------------------------------------
print("\n" + "=" * 60)
if warnings:
    print("CẢNH BÁO:")
    for w in warnings:
        print(w)
    print()

if errors:
    print(f"INTAKE VALIDATION FAILED — {len(errors)} lỗi phát hiện:")
    for e in errors:
        print(e)
    print("=" * 60)
    sys.exit(1)
else:
    print("INTAKE VALIDATION PASSED")
    print(f"  Câu hỏi: {n_q} | Phân bố: {diff_counts}")
    print(f"  Skill ID hợp lệ: {len(valid_skill_ids)} (skills.json)")
    print(f"  Ngưỡng proficiency: {len(pt)} mức | Overall: {len(olt)} mức")
    print("=" * 60)
    sys.exit(0)
