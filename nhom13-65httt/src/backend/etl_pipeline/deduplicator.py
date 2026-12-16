from datetime import datetime, timedelta
from typing import Optional, Tuple
from rapidfuzz.distance import JaroWinkler
from sqlalchemy import text
from sqlalchemy.orm import Session


class DeduplicationEngine:
    """
    Động cơ khử trùng lặp đa nguồn ưu tiên tuyệt đối mã giao dịch ngân hàng:
    1. Quy tắc 1 (EXACT_REF_CODE — Ưu tiên tuyệt đối): Khi giao dịch có mã tham chiếu (`reference_code`,
       VD: FT26350989905206), chỉ khử trùng theo chính xác mã giao dịch trên cùng (user_id, account_id),
       không phân biệt hoa/thường và khoảng trắng thừa. Nếu mã giao dịch mới chưa tồn tại -> chấp nhận
       luôn (không chạy so mờ để tránh gộp nhầm 2 giao dịch thật khác mã).
    2. Quy tắc 2 (FUZZY_TIME_AMOUNT_NAME — Dự phòng khi thiếu mã giao dịch): Chỉ áp dụng cho nguồn
       không có `reference_code` (như ảnh hóa đơn giấy OCR) dựa trên cùng (user, tài khoản, chiều & số tiền),
       chênh lệch thời gian <= 10 phút và độ tương đồng Jaro-Winkler >= 0.80.
    """

    SIMILARITY_THRESHOLD = 0.80
    TIME_WINDOW_MINUTES = 10

    @classmethod
    def check_duplicate(
        cls,
        db: Session,
        account_id: int,
        amount: float,
        tx_time: datetime,
        reference_code: Optional[str],
        clean_description: str,
        user_id: int = 1,
    ) -> Tuple[bool, Optional[int], Optional[str], float]:
        """
        Trả về (is_duplicate, master_transaction_id, applied_rule, similarity_score).
        """
        incoming_ref = (reference_code or "").strip()

        # 1. Quy tắc 1: Khử trùng chính xác theo mã giao dịch ngân hàng (reference_code)
        if incoming_ref:
            exact_row = db.execute(
                text("""
                    SELECT transaction_id
                    FROM fact_transactions
                    WHERE user_id = :uid
                      AND account_id = :acc_id
                      AND UPPER(TRIM(reference_code)) = UPPER(:ref_code)
                    LIMIT 1
                """),
                {"uid": user_id, "acc_id": account_id, "ref_code": incoming_ref},
            ).first()
            if exact_row:
                return True, int(exact_row[0]), "EXACT_REF_CODE", 1.0
            # Đã có mã giao dịch ngân hàng hợp lệ và chưa từng xuất hiện -> chắc chắn là giao dịch mới
            return False, None, None, 0.0

        # 2. Quy tắc 2 (chỉ chạy khi giao dịch KHÔNG có mã reference_code, VD: hóa đơn giấy OCR)
        candidates = db.execute(
            text("""
                SELECT f.transaction_id, f.clean_description, f.raw_description, f.reference_code
                FROM fact_transactions f
                WHERE f.user_id = :uid
                  AND f.account_id = :acc_id
                  AND f.amount = :exact_amt
                  AND f.created_at BETWEEN :start_time AND :end_time
            """),
            {
                "uid": user_id,
                "acc_id": account_id,
                "exact_amt": float(amount),
                "start_time": tx_time - timedelta(minutes=cls.TIME_WINDOW_MINUTES),
                "end_time": tx_time + timedelta(minutes=cls.TIME_WINDOW_MINUTES),
            },
        ).fetchall()

        target_text = (clean_description or "").lower().strip()
        for cand in candidates:
            cand_id = int(cand[0])
            cand_desc = (cand[1] or cand[2] or "").lower().strip()

            # Tính điểm tương đồng Jaro-Winkler
            score = JaroWinkler.similarity(target_text, cand_desc)
            if score >= cls.SIMILARITY_THRESHOLD:
                return True, cand_id, "FUZZY_TIME_AMOUNT_NAME", round(float(score), 4)

        return False, None, None, 0.0

    @staticmethod
    def log_duplicate(
        db: Session,
        master_tx_id: int,
        applied_rule: str,
        similarity_score: float,
        reason: str,
        duplicate_record_id: int = 0,
        user_id: int = 1,
    ):
        db.execute(
            text("""
                INSERT INTO log_dedup (
                    user_id, master_transaction_id, duplicate_record_id, applied_rule, similarity_score, reason
                ) VALUES (
                    :uid, :master_id, :dup_id, :rule, :score, :reason
                )
            """),
            {
                "uid": user_id,
                "master_id": master_tx_id,
                "dup_id": duplicate_record_id,
                "rule": applied_rule,
                "score": similarity_score,
                "reason": reason,
            },
        )
