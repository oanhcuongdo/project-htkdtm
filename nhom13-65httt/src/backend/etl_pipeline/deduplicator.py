from datetime import datetime, timedelta
from typing import Optional, Tuple
from rapidfuzz.distance import JaroWinkler
from sqlalchemy import text
from sqlalchemy.orm import Session


class DeduplicationEngine:
    """
    Động cơ khử trùng lặp đa nguồn theo đúng đặc tả Đề cương:
    1. Quy tắc 1 (EXACT_REF_CODE): Trùng mã tham chiếu ngân hàng trên cùng tài khoản.
    2. Quy tắc 2 (FUZZY_TIME_AMOUNT_NAME): Cùng tài khoản, bằng số tiền, chênh lệch thời gian <= 10 phút,
       và độ tương đồng nội dung / đối tác >= 0.8 theo Jaro-Winkler.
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
        # 1. Quy tắc 1: Khớp chính xác theo mã tham chiếu ngân hàng (reference_code) trên cùng user
        if reference_code and reference_code.strip():
            exact_row = db.execute(
                text("""
                    SELECT transaction_id
                    FROM fact_transactions
                    WHERE user_id = :uid AND account_id = :acc_id AND reference_code = :ref_code
                    LIMIT 1
                """),
                {"uid": user_id, "acc_id": account_id, "ref_code": reference_code.strip()},
            ).first()
            if exact_row:
                return True, int(exact_row[0]), "EXACT_REF_CODE", 1.0

        # 2. Quy tắc 2: Khớp gần đúng theo (user, tài khoản, CÙNG CHIỀU & SỐ TIỀN, thời gian +-10 phút, Jaro-Winkler >= 0.8)
        # Lưu ý:
        # - Không được dùng ABS(f.amount) vì 1 giao dịch +50.000 đ (Thu) và 1 giao dịch -50.000 đ (Chi) cách nhau vài phút là 2 GD khác nhau.
        # - Nếu cả 2 bản ghi đều có mã tham chiếu ngân hàng (reference_code) khác nhau (VD: FT...8805 vs FT...5206),
        #   tuyệt đối KHÔNG gộp trùng mờ (chỉ dùng fuzzy khi ít nhất 1 nguồn thiếu mã tham chiếu như OCR biên lai).
        incoming_ref = (reference_code or "").strip()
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
            cand_ref = (cand[3] or "").strip() if len(cand) > 3 else ""

            if incoming_ref and cand_ref and incoming_ref.upper() != cand_ref.upper():
                continue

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
