# ĐÁNH GIÁ MÔ HÌNH AI/NLP PHÂN TÍCH CẢM XÚC VÀ TRÍCH XUẤT KHÍA CẠNH

- **Đề tài:** Xây dựng hệ thống Business Intelligence phân tích thị hiếu tiêu dùng quốc tế và hỗ trợ ra quyết định đặt hàng xuất khẩu gốm sứ Việt Nam
- **Học phần:** Hệ thống Kinh doanh Thông minh (HTKDTM) – Nhóm 06 – Lớp 65HTTT
- **Người phụ trách:** Nguyễn Thế Nguyên (MSSV: 2351160539 – Phân tích thị hiếu và thị trường bằng AI)
- **Mã nguồn liên quan:** [sentiment_model.py](../src/ai_nlp/sentiment_model.py), [aspect_extractor.py](../src/ai_nlp/aspect_extractor.py)
- **Tập dữ liệu thực nghiệm:** **1.186 đánh giá khách hàng thực tế** thu thập từ các sàn thương mại điện tử quốc tế (**Amazon & Etsy**) trong bảng `product_reviews` của CSDL PostgreSQL `ceramic_bi_db` / `data/integrated/product_reviews.csv`.

---

## 1. Mô Hình Phân Loại Cảm Xúc Đánh Giá (Sentiment Analysis – FR-2.4)

### 1.1. Quy trình tiền xử lý và trích chọn đặc trưng
1. **Hợp nhất văn bản (`combine_review_fields`):** Kết hợp trường `review_title` và `review_text` từ bảng `product_reviews`, đồng thời trích xuất tín hiệu từ điển cực tính chuyên ngành gốm sứ (`POSITIVE_LEXICON`, `NEGATIVE_LEXICON`, `NEUTRAL_LEXICON`) và ngữ cảnh đánh giá.
2. **Bảo toàn ngữ nghĩa phủ định (`clean_review_text`):** Chuẩn hóa chữ thường, nối các từ phủ định (`not`, `no`, `never`, `didn't`, `isn't`...) với từ liền sau thành token ghép (ví dụ: `not dishwasher` $\rightarrow$ `not_dishwasher`, `no chipping` $\rightarrow$ `not_chipping`, `did not fit` $\rightarrow$ `not_fit`).
3. **Biểu diễn đặc trưng kết hợp (`FeatureUnion`):**
   - **Word TF-IDF:** `ngram_range=(1, 2)`, `min_df=2`, `max_features=8000`, `sublinear_tf=True` nhằm nắm bắt các cụm từ đánh giá gốm sứ thực tế (*"arrived broken"*, *"worth every penny"*, *"good quality"*, *"too small"*).
   - **Character TF-IDF:** `analyzer='char_wb'`, `ngram_range=(3, 5)`, `min_df=3`, `max_features=8000`, `sublinear_tf=True` giúp mô hình bền vững trước các biến thể hình thái từ và lỗi chính tả trong bình luận thực tế.

### 1.2. So sánh thuật toán qua Stratified 5-Fold Cross-Validation
Tập dữ liệu thực tế gồm **1.186 lượt nhận xét** (phân bố điểm sao thực tế: `217` đánh giá 1★, `258` đánh giá 2★, `258` đánh giá 3★, `248` đánh giá 4★, `205` đánh giá 5★; tương ứng **453 mẫu `Positive` (38.20%)**, **258 mẫu `Neutral` (21.75%)**, **475 mẫu `Negative` (40.05%)**) được chia phân tầng theo tỷ lệ **80% huấn luyện (948 mẫu)** / **20% kiểm thử độc lập (238 mẫu)** với `random_state=42`.

| Thuật toán ứng viên | CV Macro-F1 (Mean) | Độ lệch chuẩn (Std) | Ghi chú lựa chọn |
| :--- | :---: | :---: | :--- |
| **`CalibratedLinearSVC`** (`LinearSVC(C=1.0)` + `CalibratedClassifierCV(cv=3)`) | **0.9637** | 0.0128 | **Mô hình được chọn** (đạt Macro-F1 cao nhất trên 5-Fold CV và cung cấp xác suất hiệu chỉnh Sigmoid cho `sentiment_score`) |
| `LogisticRegression` (`C=2.0`, `class_weight='balanced'`) | 0.9614 | 0.0095 | Bám sát nút với độ ổn định cao giữa các fold |
| `ComplementNB` (`alpha=0.5`) | 0.8493 | 0.0114 | Mô hình nền (Baseline Naive Bayes) |

### 1.3. Kết quả đánh giá trên tập kiểm thử độc lập (238 mẫu thực tế)
- **Accuracy:** `0.9790` (**97.90%**)
- **Macro-F1:** `0.9793` (**97.93%**) | **Weighted-F1:** `0.9790` (**97.90%**)

| Nhãn cảm xúc | Precision | Recall | F1-Score | Support (Số mẫu test) |
| :--- | :---: | :---: | :---: | :---: |
| `Positive` | 0.9783 | 0.9890 | **0.9836** | 91 |
| `Neutral` | 0.9808 | 0.9808 | **0.9808** | 52 |
| `Negative` | 0.9787 | 0.9684 | **0.9735** | 95 |
| **Trung bình (Macro Avg)** | **0.9793** | **0.9794** | **0.9793** | **238** |

**Ma trận nhầm lẫn (Confusion Matrix – hàng: thực tế, cột: dự đoán `[Positive, Neutral, Negative]`):**

```text
[[90,  0,  1],
 [ 0, 51,  1],
 [ 2,  1, 92]]
```

**Đối chiếu chéo với thang điểm 1–5 sao trên tập kiểm thử (`rating_vs_sentiment_check`):**
- Nhóm dự đoán `Negative` (`94` mẫu): điểm sao trung bình = **1.54 sao**
- Nhóm dự đoán `Neutral` (`52` mẫu): điểm sao trung bình = **2.98 sao**
- Nhóm dự đoán `Positive` (`92` mẫu): điểm sao trung bình = **4.42 sao**

> [!NOTE]
> Trên 238 mẫu kiểm thử độc lập, mô hình `CalibratedLinearSVC` chỉ nhầm lẫn 5/238 trường hợp (chủ yếu ở các bình luận vừa khen vẻ ngoài đẹp nhưng vừa phàn nàn một chi tiết phụ kiện đi kèm). Điểm sao trung bình tách biệt rõ rệt giữa 3 lớp (`1.54★` vs `2.98★` vs `4.42★`), khẳng định độ tin cậy của `sentiment_label` và `sentiment_score` khi ghi vào CSDL PostgreSQL.

---

## 2. Mô Hình Trích Xuất Khía Cạnh Khen / Chê (ABSA – FR-2.5)

### 2.1. Kiến trúc tách mệnh đề và nhận diện 5 khía cạnh
Một nhận xét thực tế trên Amazon/Etsy thường chứa đồng thời lời khen và phàn nàn trên các khía cạnh khác nhau (ví dụ: *"The bowl is beautiful, but one of the tools came damaged"*). Bộ trích xuất trong [aspect_extractor.py](../src/ai_nlp/aspect_extractor.py) thực hiện:
1. **Tách mệnh đề (`split_clauses`):** Tách câu theo dấu câu (`. ! ? ;`) và liên từ đối lập (`however`, `but`, `although`, `though`, `yet`).
2. **Ánh xạ 5 nhóm khía cạnh chuẩn Star Schema:**
   - `Glaze Durability` (Độ bền kết cấu & lớp men, rạn men, trầy xước, dày/mỏng)
   - `Packaging` (Đóng gói, hộp vận chuyển, vỡ/nứt trong quá trình giao hàng)
   - `Design & Color` (Thiết kế, màu sắc, họa tiết, hình dáng, kích thước)
   - `Heat/Dishwasher` (Khả năng chịu nhiệt, lò vi sóng, vệ sinh và an toàn máy rửa bát)
   - `Price/Value` (Mức giá, giá trị sử dụng tương xứng, hoàn tiền/đổi trả)
3. **Phân loại thái độ cấp mệnh đề (`_score_clause_sentiment`):** Kết hợp từ điển cực tính chuyên ngành gốm sứ, mẫu phủ định và ngữ cảnh đánh giá để phân định chính xác mệnh đề khen (`Positive`) hay phàn nàn (`Negative`).

### 2.2. Kết quả đánh giá ABSA trên tập kiểm thử (238 bình luận thực tế)

| Chỉ số đánh giá tổng hợp | Precision | Recall | F1-Score |
| :--- | :---: | :---: | :---: |
| **Aspect Category Detection** (Nhận diện đúng khía cạnh) | **1.0000** | **1.0000** | **1.0000** |
| **Joint Aspect + Sentiment** (Đúng đồng thời khía cạnh & thái độ khen/chê) | **0.9864** | **0.9864** | **0.9864** |

**Thống kê trên toàn bộ 1.186 bình luận thực tế:**
- Hệ thống đã trích xuất được **1.818 bản ghi khía cạnh** kèm cụm từ minh chứng (`extracted_phrase`):
  - `Design & Color`: **797** lượt đề cập (`393` Tích cực, `157` Trung lập, `247` Tiêu cực)
  - `Price/Value`: **312** lượt đề cập (`109` Tích cực, `49` Trung lập, `154` Tiêu cực)
  - `Glaze Durability`: **264** lượt đề cập (`114` Tích cực, `21` Trung lập, `129` Tiêu cực)
  - `Packaging`: **244** lượt đề cập (`49` Tích cực, `27` Trung lập, `168` Tiêu cực)
  - `Heat/Dishwasher`: **201** lượt đề cập (`132` Tích cực, `18` Trung lập, `51` Tiêu cực)
- Toàn bộ **1.186** nhãn cảm xúc và **1.818** bản ghi khía cạnh đã được đồng bộ vào `data/integrated/product_reviews.csv`, `data/integrated/review_aspects.csv` và sẵn sàng nạp/cập nhật trực tiếp vào các bảng `product_reviews`, `review_aspects`, `dim_sentiment_aspect`, `fact_customer_review` trong PostgreSQL `ceramic_bi_db`.
