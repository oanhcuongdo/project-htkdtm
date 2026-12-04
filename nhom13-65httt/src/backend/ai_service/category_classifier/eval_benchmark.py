"""
Tập đánh giá giả lập độc lập cố định (AI-NLP-05) cho bài toán phân loại giao dịch tiếng Việt.
Chứa 75 mẫu giả lập (5 mẫu/danh mục x 15 danh mục seed), đa dạng tiếng Việt có dấu,
không dấu, viết tắt và mã ngân hàng mới. Không chứa dữ liệu cá nhân và không đưa vào tập huấn luyện.
"""

import re
from collections import Counter
from typing import Any, Dict, List, Optional, Sequence, Tuple

from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score

from .nlp_classifier import VietnameseTransactionClassifier
from .rule_based_matcher import CATEGORY_NAMES
from .vietnamese_text import preprocess_banking_text

INDEPENDENT_VN_BENCHMARK: List[Tuple[str, int, str]] = [
    # 1: Ăn uống & Cà phê (EXPENSE)
    ("TT tien bun bo nam bo trua nay", 1, "EXPENSE"),
    ("mua tra dao cam sa quan quen", 1, "EXPENSE"),
    ("FT250301 ck tien an toi mi quang", 1, "EXPENSE"),
    ("order do an sang banh cuon nong", 1, "EXPENSE"),
    ("di sieu thi aeon mua thuc pham tuoi song", 1, "EXPENSE"),
    # 2: Tiền thuê nhà & Phòng trọ (EXPENSE)
    ("ck tien thue can ho studio t2 cho chu nha", 2, "EXPENSE"),
    ("tt phi quan ly van hanh toa nha chung cu", 2, "EXPENSE"),
    ("dat coc thue nha nguyen can quan cau giay", 2, "EXPENSE"),
    ("chuyen khoan tien phong tro ky nay cho anh tuan", 2, "EXPENSE"),
    ("dong tien thue mat bang o ghep thang moi", 2, "EXPENSE"),
    # 3: Điện nước & Internet (EXPENSE)
    ("tt hoa don dien sinh hoat ky t11", 3, "EXPENSE"),
    ("dong tien nuoc may khu chung cu", 3, "EXPENSE"),
    ("gia han cuoc cap quang internet fpt 6 thang", 3, "EXPENSE"),
    ("nap data 5g mang di dong mobifone", 3, "EXPENSE"),
    ("ck tien dien nuoc va wifi phong tro", 3, "EXPENSE"),
    # 4: Xăng xe & Đi lại (EXPENSE)
    ("do day binh xang a95 cho xe tay ga", 4, "EXPENSE"),
    ("dat cuoc be car di hop khach hang", 4, "EXPENSE"),
    ("bao duong thay nhot loc gio xe may", 4, "EXPENSE"),
    ("thanh toan phi gui o to bai do xe thang", 4, "EXPENSE"),
    ("mua ve tau hoa ve que nghi cuoi tuan", 4, "EXPENSE"),
    # 5: Chăm sóc sức khỏe & Y tế (EXPENSE)
    ("kham noi khoa va sieu am benh vien dai hoc y", 5, "EXPENSE"),
    ("mua thuoc khang sinh va men tieu hoa nha thuoc", 5, "EXPENSE"),
    ("tt chi phi tram rang tai phong kham nha khoa", 5, "EXPENSE"),
    ("dong phi bao hiem suc khoe ca nhan dinh ky", 5, "EXPENSE"),
    ("dang ky the tap pilates va yoga 3 thang", 5, "EXPENSE"),
    # 6: Mua sắm & Đồ dùng (EXPENSE)
    ("order noi com dien tu tren san lazada", 6, "EXPENSE"),
    ("mua giay chay bo va ao khoac gio tai store", 6, "EXPENSE"),
    ("tt don hang shopee mua den ban va ke sach", 6, "EXPENSE"),
    ("mua kem duong am tay trang tai guardian", 6, "EXPENSE"),
    ("sam ban lam viec ghe cong thai hoc online", 6, "EXPENSE"),
    # 7: Giải trí & Phim ảnh (EXPENSE)
    ("dat cap ve xem phim chieu rap imax toi thu bay", 7, "EXPENSE"),
    ("gia han goi nghe nhac apple music va spotify", 7, "EXPENSE"),
    ("nap the steam mua game ban quyen cuoi tuan", 7, "EXPENSE"),
    ("mua ve vao cong trien lam nghe thuat va nhac song", 7, "EXPENSE"),
    ("thue san pickleball choi the thao giai tri", 7, "EXPENSE"),
    # 8: Gặp gỡ bạn bè & Tiệc tùng (EXPENSE)
    ("share bill an lau thai cung hoi ban than", 8, "EXPENSE"),
    ("ck mung dam cuoi ban dong nghiep cu", 8, "EXPENSE"),
    ("chia tien nhau bia thu cong toi cuoi tuan", 8, "EXPENSE"),
    ("lien hoan chia tay thanh vien team tai nha hang", 8, "EXPENSE"),
    ("gop tien mua banh kem va qua sinh nhat ban", 8, "EXPENSE"),
    # 9: Du lịch & Nghỉ dưỡng (EXPENSE)
    ("dat ve may bay khu hoi ha noi phu quoc bamboo", 9, "EXPENSE"),
    ("tt phong khach san 4 sao gan bien da nang", 9, "EXPENSE"),
    ("ck dat coc homestay view nui tai da lat", 9, "EXPENSE"),
    ("thanh toan tour du lich ninh binh trang an 2 ngay", 9, "EXPENSE"),
    ("mua ve tau cao toc ra dao ly son nghi duong", 9, "EXPENSE"),
    # 10: Quỹ tiết kiệm dự phòng (EXPENSE)
    ("trich thu nhap gui so tiet kiem online ky han 3 thang", 10, "EXPENSE"),
    ("nop tien vao quy du phong khan cap ca nhan", 10, "EXPENSE"),
    ("mo tai khoan tiet kiem tich luy dinh ky ngan hang", 10, "EXPENSE"),
    ("ck bo heo dat tiet kiem muc tieu cuoi nam", 10, "EXPENSE"),
    ("gui tiet kiem tu dong hang thang du phong rui ro", 10, "EXPENSE"),
    # 11: Chứng khoán & Tích lũy (EXPENSE)
    ("nop tien vao tai khoan chung khoan ssi mua co phieu", 11, "EXPENSE"),
    ("ck mua chung chi quy mo co phieu dinh ky thang nay", 11, "EXPENSE"),
    ("dau tu tich san mua trai phieu doanh nghiep tcbs", 11, "EXPENSE"),
    ("mua 1 chi vang nhan tron tich luy tai san", 11, "EXPENSE"),
    ("nap tien giao dich chung khoan vps mua etf", 11, "EXPENSE"),
    # 12: Lương cố định hàng tháng (INCOME)
    ("CTY TNHH GIAI PHAP SO TRA LUONG THANG 11", 12, "INCOME"),
    ("nhan chuyen khoan luong co ban ky 2 tu cty", 12, "INCOME"),
    ("cong ty chi tra luong va phu cap trach nhiem", 12, "INCOME"),
    ("payroll monthly salary payment november", 12, "INCOME"),
    ("ke toan ck tam ung luong thang nay cho nhan vien", 12, "INCOME"),
    # 13: Thưởng & Thu nhập ngoài (Freelance) (INCOME)
    ("khach hang tt tien du an freelance lap trinh app", 13, "INCOME"),
    ("nhan thuong nong dat kpi doanh so quy 4", 13, "INCOME"),
    ("thu lao cong tac vien dich thuat va viet content", 13, "INCOME"),
    ("nhan hoa hong gioi thieu khach moi cho doi tac", 13, "INCOME"),
    ("thu nhap day them gia su tieng anh buoi toi", 13, "INCOME"),
    # 14: Lãi tiền gửi & Cổ tức (INCOME)
    ("ngan hang tra lai tien gui tiet kiem ky han", 14, "INCOME"),
    ("nhan tien chia co tuc co phieu doanh nghiep", 14, "INCOME"),
    ("lai suat nhap goc tai khoan tiet kiem online", 14, "INCOME"),
    ("thanh toan tien lai trai phieu ky han 6 thang", 14, "INCOME"),
    ("tra lai khong ky han so du tai khoan thanh toan", 14, "INCOME"),
    # 15: Chuyển tiền nội bộ giữa các ví (TRANSFER)
    ("chuyen tien noi bo tu tk techcombank sang vcb", 15, "TRANSFER"),
    ("nap tien tu ngan hang lien ket vao vi momo", 15, "TRANSFER"),
    ("rut so du tu vi dien tu zalopay ve tk ngan hang", 15, "TRANSFER"),
    ("ck dieu chuyen tien giua hai tai khoan chinh chu", 15, "TRANSFER"),
    ("nap vi dien tu shopeepay tu the noi dia", 15, "TRANSFER"),
]


def _template_group_key(text: str) -> str:
    proc = preprocess_banking_text(text)
    if not proc:
        return ""
    key = re.sub(r"\b(thang|nam|ky|dot|lan|so)\s+\d+\b", r"\1 <num>", proc)
    key = re.sub(r"\b\d+\b", "<num>", key)
    return re.sub(r"\s+", " ", key).strip()


def _evaluate_mode(
    clf: VietnameseTransactionClassifier,
    benchmark: Sequence[Tuple[str, int, str]],
    use_rules_first: bool,
    pass_direction: bool,
) -> Dict[str, Any]:
    y_true = [int(cat_id) for _, cat_id, _ in benchmark]
    y_pred: List[int] = []
    methods: Counter = Counter()

    for raw_text, _, direction in benchmark:
        res = clf.predict(
            raw_text,
            direction=direction if pass_direction else None,
            use_rules_first=use_rules_first,
        )
        y_pred.append(int(res["category_id"]))
        methods[str(res.get("method", "unknown"))] += 1

    all_labels = sorted(CATEGORY_NAMES.keys())
    label_names = [CATEGORY_NAMES[c] for c in all_labels]
    cls_report = classification_report(
        y_true,
        y_pred,
        labels=all_labels,
        target_names=label_names,
        output_dict=True,
        zero_division=0,
    )
    cm = confusion_matrix(y_true, y_pred, labels=all_labels).tolist()

    focus = {}
    for cid in (9, 11):
        cname = CATEGORY_NAMES[cid]
        stats = cls_report[cname]
        correct = sum(1 for yt, yp in zip(y_true, y_pred) if yt == cid and yp == cid)
        total = sum(1 for yt in y_true if yt == cid)
        focus[str(cid)] = {
            "category_name": cname,
            "correct": correct,
            "support": total,
            "precision": round(float(stats["precision"]), 4),
            "recall": round(float(stats["recall"]), 4),
            "f1_score": round(float(stats["f1-score"]), 4),
        }

    return {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "f1_weighted": round(float(f1_score(y_true, y_pred, average="weighted", zero_division=0)), 4),
        "f1_macro": round(float(f1_score(y_true, y_pred, average="macro", zero_division=0)), 4),
        "correct_count": sum(1 for yt, yp in zip(y_true, y_pred) if yt == yp),
        "total_samples": len(y_true),
        "method_counts": dict(methods),
        "focus_categories": focus,
        "labels": all_labels,
        "confusion_matrix": cm,
        "classification_report": cls_report,
    }


def evaluate_classifier_on_benchmark(
    pipeline: Any,
    benchmark: Sequence[Tuple[str, int, str]] = INDEPENDENT_VN_BENCHMARK,
    training_texts: Optional[Sequence[str]] = None,
    training_groups: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    """Đánh giá pipeline trên tập giả lập độc lập theo cả ML thuần và luồng hybrid."""
    clf = VietnameseTransactionClassifier.__new__(VietnameseTransactionClassifier)
    clf.model_path = ""
    clf.pipeline = pipeline

    bench_procs = [preprocess_banking_text(text) for text, _, _ in benchmark]
    bench_groups = [_template_group_key(text) for text, _, _ in benchmark]

    text_overlap_count = 0
    group_overlap_count = 0
    if training_texts is not None:
        text_overlap_count = len(set(bench_procs) & set(training_texts))
    if training_groups is not None:
        group_overlap_count = len(set(bench_groups) & set(training_groups))

    model_classes = sorted(int(c) for c in getattr(pipeline, "classes_", []))
    return {
        "benchmark_name": "INDEPENDENT_VN_BENCHMARK_75",
        "total_samples": len(benchmark),
        "num_categories": len({cat_id for _, cat_id, _ in benchmark}),
        "model_num_classes": len(model_classes),
        "model_classes": model_classes,
        "overlap_with_training_texts": text_overlap_count,
        "overlap_with_training_groups": group_overlap_count,
        "pure_ml_no_direction": _evaluate_mode(clf, benchmark, use_rules_first=False, pass_direction=False),
        "pure_ml_with_direction": _evaluate_mode(clf, benchmark, use_rules_first=False, pass_direction=True),
        "hybrid_with_direction": _evaluate_mode(clf, benchmark, use_rules_first=True, pass_direction=True),
    }
