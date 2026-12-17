"""Mô hình tin nhắn (mức 3): phát hiện tin RÁC HOẶC NGHI NGỜ LỪA ĐẢO. Lớp mô hình, hàm dự đoán và quy tắc kết hợp,
dùng chung cho huấn luyện và web app."""
import os
import sys

from scipy.sparse import hstack
from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from message_signals import strip_accents  # noqa: E402

THRESHOLD = 0.5
MODEL_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models", "message_scam_clf.pkl")
_CACHE = {}


def norm(t: str) -> str:
    return strip_accents(t)


class TextClf(BaseEstimator, ClassifierMixin):
    """TF-IDF (từ, tùy chọn thêm ký tự) trên văn bản đã bỏ dấu + Logistic Regression."""

    def __init__(self, use_char=True, C=4.0):
        self.use_char, self.C = use_char, C

    def _X(self, texts, fit=False):
        t = [norm(x) for x in texts]
        if fit:
            self.word_ = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True).fit(t)
            if self.use_char:
                self.char_ = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), min_df=2,
                                             sublinear_tf=True, max_features=60000).fit(t)
        X = self.word_.transform(t)
        return hstack([X, self.char_.transform(t)]).tocsr() if self.use_char else X

    def fit(self, texts, y):
        X = self._X(texts, fit=True)
        self.lr_ = LogisticRegression(C=self.C, max_iter=3000, class_weight="balanced").fit(X, y)
        self.classes_ = self.lr_.classes_
        return self

    def predict_proba(self, texts):
        return self.lr_.predict_proba(self._X(texts))

    def predict(self, texts):
        return (self.predict_proba(texts)[:, 1] >= THRESHOLD).astype(int)



def load_message_model():
    if "m" not in _CACHE:
        import joblib
        _CACHE["m"] = joblib.load(MODEL_PATH) if os.path.exists(MODEL_PATH) else None
    return _CACHE["m"]


def predict_message(text: str):
    """Trả về {'diem': điểm 'rác hoặc nghi ngờ lừa đảo', 'la_rac_lua_dao': bool} hoặc None nếu chưa có mô hình."""
    b = load_message_model()
    if b is None:
        return None
    p = float(b["model"].predict_proba([text])[0, 1])
    return {"diem": p, "la_rac_lua_dao": p >= b["threshold"], "ten_mo_hinh": b["ten"]}


def combine_risk(signal_level: str, model_res) -> str:
    """Kết hợp mô hình tin nhắn với bộ chấm dấu hiệu thành mức nguy cơ hiển thị trên web.

    Mô hình là bên quyết định có cảnh báo hay không, vì đo trên dữ liệu thật bộ chấm dấu hiệu
    yếu hơn nhiều (F1 ~0,33, báo nhầm ~31% tin hợp lệ). Dấu hiệu chỉ dùng để nâng mức và giải thích.

    - Mô hình báo + có dấu hiệu (≥ Trung bình)                        -> Cao
    - Mô hình báo, không có dấu hiệu                                   -> Trung bình
    - Mô hình không báo, dấu hiệu Cao -> Trung bình (cần kiểm tra thêm)
    - Còn lại (kể cả khi dấu hiệu chỉ ở mức Trung bình)               -> Thấp
    Không có mô hình -> dùng mức của bộ dấu hiệu.
    """
    if model_res is None:
        return signal_level
    if model_res["la_rac_lua_dao"]:
        return "Cao" if signal_level != "Thấp" else "Trung bình"
    if signal_level == "Cao":
        return "Trung bình"
    return "Thấp"
