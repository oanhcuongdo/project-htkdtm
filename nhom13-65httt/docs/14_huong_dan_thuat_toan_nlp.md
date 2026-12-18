# HƯỚNG DẪN THUẬT TOÁN PHÂN LOẠI GIAO DỊCH NLP

- **Đề tài**: Hệ thống Quản lý Tài chính Cá nhân Thông minh tích hợp Thu thập Dữ liệu Tự động, AI phân loại & dự báo, trực quan hóa bằng Apache Superset
- **Nhóm**: Nhóm 13 — Lớp 65HTTT
- **Phạm vi tài liệu**: Mô tả thuật toán phân loại danh mục giao dịch tiếng Việt đang triển khai trong `nhom13-65httt/src/backend/ai_service/category_classifier/` (đối chiếu mã nguồn tại commit `29016cf`).
- **Phân tách phạm vi tài liệu**: Các phần đánh giá chuyên sâu (phương pháp chia nhóm chống data leakage, cross-validation, confusion matrix chi tiết và phân tích lỗi) được trình bày riêng trong tài liệu **AI-DOC-NLP-02**.

### Phân biệt nền tảng ban đầu và các cải tiến tiếp theo
- **Nền tảng ban đầu (Nhóm trưởng Thiều Quang Gia Bảo — commit `32183ce`)**: Xây dựng khung kiến trúc Hybrid (`RuleBasedMatcher` + `TF-IDF Word/Char` + `Calibrated LinearSVC`), lớp `VietnameseTransactionClassifier`, kịch bản huấn luyện `train_classifier.py` và kết nối ban đầu vào AI API/ETL.
- **Các cải tiến tiếp theo (Trương Quốc Thái — chuỗi `AI-NLP-01` → `AI-NLP-05`, `AI-SEC-04`)**:
  - `da561db` (*AI-NLP-01*): Chuẩn hóa tiền xử lý tiếng Việt (`NFC`/`NFKD`, `đ/Đ`, loại mã rác ngân hàng có chọn lọc, mở rộng từ viết tắt theo ranh giới từ).
  - `c9c54a7` (*AI-NLP-02*): Ràng buộc chặt danh mục theo chiều giao dịch `INCOME` / `EXPENSE` / `TRANSFER` và khớp word-boundary cho bộ luật.
  - `751a7c0` (*AI-NLP-03*): Bổ sung dữ liệu huấn luyện đầy đủ 15 danh mục theo seed database (bổ sung ID 9 và ID 11).
  - `2b5e8c5` (*AI-NLP-04*): Kiểm soát data leakage bằng `StratifiedGroupKFold` và fit TF-IDF riêng trong từng fold calibration.
  - `29016cf` (*AI-NLP-05*): Đánh giá trên tập giả lập độc lập 75 mẫu và cập nhật artifact 15 lớp (`category_classifier.joblib`, `classifier_eval.json`).
  - *AI-SEC-04*: Yêu cầu JWT cho các API AI và khóa endpoint `POST /api/v1/ai/train-classifier` (`403 Forbidden`) để bảo vệ mô hình dùng chung.

---

## 1. Mục đích bài toán phân loại giao dịch

Trong sao kê ngân hàng và biên lai tại Việt Nam, nội dung giao dịch thường ngắn, không dấu, viết tắt hoặc viết dính và lẫn mã tham chiếu tự sinh (ví dụ: `MBVCB.987654321.ck tien com trua cty t11`).

Module `category_classifier` tự động ánh xạ mô tả giao dịch sang một trong **15 danh mục chuẩn** trong bảng `dim_category`, tạo đầu vào cho:
- Thống kê cơ cấu thu/chi và theo dõi hạn mức ngân sách trên dashboard BI (Apache Superset).
- Phát hiện giao dịch bất thường theo từng danh mục (`anomaly_detection`).
- Dự báo dòng tiền và tốc độ đốt ngân sách (`forecasting`).

---

## 2. Luồng xử lý tổng quan

Đầu vào của hàm `VietnameseTransactionClassifier.predict(raw_description, counterparty="", direction=None, use_rules_first=True)` gồm mô tả thô, đối tác thụ hưởng và chiều dòng tiền (`INCOME`, `EXPENSE`, `TRANSFER`).

```mermaid
flowchart TD
    A["Đầu vào: raw_description, counterparty, direction"] --> B["normalize_direction(direction)"]
    B --> C{"use_rules_first = True?"}
    C -- "Có" --> D["RuleBasedMatcher.match (word-boundary + kiểm tra direction)"]
    D -- "Khớp luật" --> E["Trả về kết quả method = rule_based"]
    D -- "Không khớp" --> F["preprocess_banking_text(raw_description, counterparty)"]
    C -- "Không" --> F
    F --> G{"norm_dir == TRANSFER?"}
    G -- "Có" --> H["Trả về ID 15 (method = direction_transfer hoặc fallback)"]
    G -- "Không" --> I{"Pipeline sẵn sàng & chuỗi sạch không rỗng?"}
    I -- "Không" --> J["Fallback: ID 13 (INCOME) hoặc ID 1 (EXPENSE), conf = 0.50"]
    I -- "Có" --> K["predict_proba: CalibratedClassifierCV(Word+Char TF-IDF + LinearSVC)"]
    K --> L["Lọc xác suất bằng valid_mask theo direction"]
    L --> M{"Có ít nhất 1 lớp hợp lệ?"}
    M -- "Không" --> J
    M -- "Có" --> N["Chọn argmax + Top 3 hợp lệ (method = ml_nlp_tfidf)"]
```

---

## 3. Tiền xử lý tiếng Việt (`vietnamese_text.py`)

Hàm `preprocess_banking_text(text, counterparty="")` thực hiện tuần tự 5 bước để đưa chuỗi sao kê về dạng chuẩn hóa đồng nhất:

1. **Xử lý đầu vào an toàn (`_safe_str`)**: Chuyển `None`, `float('nan')` hoặc kiểu không phải chuỗi thành chuỗi an toàn; ghép `raw_description` với `counterparty` (nếu có).
2. **Bỏ dấu và chuẩn hóa chữ cái (`strip_vietnamese_accents`)**:
   - Đưa về chuẩn Unicode `NFC`, đổi `đ` → `d`, `Đ` → `D`.
   - Tách dấu bằng `NFKD`, loại bỏ ký tự tổ hợp (`unicodedata.combining`), sau đó đưa về chữ thường (`.lower()`).
3. **Loại bỏ mã rác ngân hàng có chọn lọc**:
   - Xóa mã giao dịch gắn số: `\b(?:mbvcb|vcb|mbct|mb|ft|acsp|trace|ref)(?:[.\-/]?\d+)+\b`.
   - Xóa mã tiền tố thừa: `\b(?:mbvcb|mbct|acsp|ma\s*gd)\b`, từ `customer`, chuỗi số dài từ 5 chữ số trở lên (`\b\d{5,}\b`).
   - Giữ lại tên ngân hàng khi đứng độc lập có ý nghĩa ngữ cảnh (ví dụ `mb bank`).
   - Loại bỏ ký tự không phải chữ/số (`[^a-z0-9\s]`) và gom khoảng trắng thừa.
4. **Chuẩn hóa ký hiệu tháng**: Token khớp `^t(?:1[0-2]|0?[1-9])$` (như `t1`..`t12`, `t01`..`t09`) được đổi thành `thang`.
5. **Mở rộng từ viết tắt theo đúng ranh giới từ**: Duyệt từng token tách bằng khoảng trắng và tra từ điển `VN_ABBREVIATIONS` (34 mục, ví dụ: `ck` → `chuyen khoan`, `cty` → `cong ty`, `cf`/`cafe`/`caphe` → `ca phe`, `ts`/`trasua` → `tra sua`, `bh` → `bao hiem`, `tt` → `thanh toan`, `hd` → `hoa don`, `tiendien` → `tien dien`, `phongtro` → `phong tro`, `traluong` → `tra luong`). Việc tra theo từng token tránh thay thế nhầm bên trong từ khác.

---

## 4. Thuật toán Rule-based (`rule_based_matcher.py`)

`RuleBasedMatcher` đóng vai trò **đường dẫn nhanh độ chính xác cao (High-Precision Fast Path)** với 9 nhóm từ khóa trong `HIGH_PRECISION_RULES`:

| Nhóm từ khóa tiêu biểu | `category_id` | Danh mục | `confidence` |
| :--- | :---: | :--- | :---: |
| `momo cashin`, `ap cashin`, `bank2wallet`, `nap tien vi`, `nap vi momo`, `chuyen tien noi bo` | 15 | Chuyển tiền nội bộ giữa các ví | 0.99 |
| `tra lai tien gui`, `lai tien gui`, `co tuc chung khoan` | 14 | Lãi tiền gửi & Cổ tức | 0.99 |
| `tra luong thang`, `thanh toan luong`, `nhan luong`, `salary` | 12 | Lương cố định hàng tháng | 0.98 |
| `highlands coffee`, `phuc long`, `starbucks`, `the coffee house`, `winmart` | 1 | Ăn uống & Cà phê | 0.97 |
| `evn`, `hoa don tien dien`, `tien nuoc sinh hoat`, `viettel topup`, `iris topup`, `muathecao` | 3 | Điện nước & Internet | 0.97 |
| `cgv cinemas`, `lotte cinema`, `galaxy cinema`, `netflix` | 7 | Giải trí & Phim ảnh | 0.97 |
| `petrolimex`, `pvoil`, `grabbike`, `grabcar`, `xanh sm` | 4 | Xăng xe & Đi lại | 0.96 |
| `nha thuoc long chau`, `pharmacity`, `thu phi gia han bao hiem` | 5 | Chăm sóc sức khỏe & Y tế | 0.96 |
| `gui tiet kiem online`, `trich gui tiet kiem` | 10 | Quỹ tiết kiệm dự phòng | 0.98 |

Hai cơ chế bảo vệ chống khớp nhầm của `RuleBasedMatcher`:
- **Ranh giới từ (`\b...\b`)**: Dùng `re.search(rf"\b{re.escape(kw)}\b", cleaned)`, tránh trường hợp từ khóa `evn` khớp nhầm vào `devnet` hoặc `sevenn`.
- **Kiểm tra chiều giao dịch trước khi khớp**: Chỉ xét luật nếu `is_category_valid_for_direction(cat_id, norm_dir)` là `True`. Nếu mô tả có `evn` nhưng `direction = "INCOME"` (ví dụ hoàn tiền điện), luật ID 3 bị bỏ qua để chuyển sang nhánh ML lọc theo nhóm thu nhập.

---

## 5. Trích xuất đặc trưng TF-IDF Word N-gram và Character N-gram

Để biểu diễn văn bản ngắn thành vector số, `train_classifier.py` sử dụng `FeatureUnion` kết hợp hai bộ `TfidfVectorizer`:

1. **Word N-gram (`word_tfidf`)**: `ngram_range=(1, 2)`, `min_df=1`, `max_features=6000`, `sublinear_tf=True`.
   - Bắt cụm 1–2 từ mang nghĩa trực tiếp như `tien nha`, `chung khoan`, `ve may bay`, `com trua`.
2. **Character-WB N-gram (`char_tfidf`)**: `analyzer="char_wb"`, `ngram_range=(3, 5)`, `min_df=1`, `max_features=12000`, `sublinear_tf=True`.
   - Cắt chuỗi ký tự 3–5 chữ trong phạm vi ranh giới từ, giúp mô hình bền vững trước lỗi gõ thiếu dấu cách, biến thể chính tả hoặc tên thương hiệu lạ.

**Công thức TF-IDF sử dụng trong scikit-learn (`sublinear_tf=True`, `smooth_idf=True`, chuẩn hóa L2)**:

$$\text{tf}_{\text{sub}}(t, d) = \begin{cases} 1 + \ln(\text{tf}(t, d)) & \text{nếu } \text{tf}(t, d) > 0 \\ 0 & \text{nếu } \text{tf}(t, d) = 0 \end{cases}$$

$$\text{idf}(t) = \ln\left(\frac{1 + N}{1 + \text{df}(t)}\right) + 1$$

$$w(t, d) = \frac{\text{tf}_{\text{sub}}(t, d) \cdot \text{idf}(t)}{\sqrt{\sum_{k} \left(\text{tf}_{\text{sub}}(k, d) \cdot \text{idf}(k)\right)^2}}$$

Trong đó $N$ là số văn bản huấn luyện, $\text{tf}(t, d)$ là số lần xuất hiện của đặc trưng $t$ trong văn bản $d$, và $\text{df}(t)$ là số văn bản chứa $t$.

---

## 6. LinearSVC và hiệu chỉnh xác suất bằng Calibration

### 6.1. Bộ phân loại tuyến tính LinearSVC
Mô hình lõi là `LinearSVC(C=1.2, class_weight="balanced", random_state=42)`:
- Phù hợp với không gian đặc trưng thưa, số chiều lớn do TF-IDF sinh ra, huấn luyện và suy luận nhanh trên CPU mà không cần GPU.
- Với mỗi lớp $c$, mô hình học siêu phẳng tuyến tính có hàm quyết định:

$$f_c(x) = w_c^\top x + b_c$$

- Tham số `class_weight="balanced"` tự động tăng trọng số cho các lớp có ít mẫu hơn (ví dụ ID 14 có 16 mẫu so với ID 1 có 24 mẫu trong tập 288 mẫu curated) nhằm hạn chế thiên lệch về lớp lớn.

### 6.2. Hiệu chỉnh xác suất bằng Platt Sigmoid (`CalibratedClassifierCV`)
`LinearSVC` chỉ trả về khoảng cách có dấu tới siêu phẳng ($f_c(x)$), không phải xác suất trong đoạn $[0, 1]$. Vì vậy, mô hình được bọc trong `CalibratedClassifierCV(..., method="sigmoid")` để ánh xạ điểm quyết định sang xác suất:

$$P(y = c \mid f_c(x)) = \frac{1}{1 + \exp(A_c f_c(x) + B_c)}$$

Trong mã nguồn hiện tại (`fit_pipeline_grouped`), toàn bộ `Pipeline([("features", _build_feature_union()), ("svc", _build_base_svc(42))])` được đặt **bên trong** `CalibratedClassifierCV` với các fold chia theo nhóm (`StratifiedGroupKFold(n_splits=3)`). Nhờ đó TF-IDF được fit độc lập trong từng fold huấn luyện calibration, tránh rò rỉ từ vựng sang fold hiệu chỉnh.

---

## 7. Cơ chế kết hợp Hybrid, ràng buộc chiều giao dịch, `confidence` và `fallback`

Hệ thống kết hợp 4 mức xử lý theo thứ tự ưu tiên:

1. **`rule_based`**: Khớp từ khóa độ tin cậy cao (`0.96`–`0.99`) và đúng chiều giao dịch.
2. **`direction_transfer`**: Khi `direction = "TRANSFER"` (không ép thành thu nhập hay chi tiêu) → luôn trả về ID `15` với `confidence = 0.90` (nếu mô tả sau làm sạch không rỗng).
3. **`ml_nlp_tfidf`**: Tính vector xác suất `probs = self.pipeline.predict_proba([cleaned])[0]`, tạo mặt nạ hợp lệ `valid_mask` theo `direction`:
   - `INCOME` → chỉ giữ `{12, 13, 14}`.
   - `EXPENSE` → chỉ giữ `{1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11}`.
   - `TRANSFER` → chỉ giữ `{15}`.
   - Thiếu hoặc `direction` không hợp lệ → `normalize_direction` trả `None` (không khóa cứng lớp).
   - Chọn lớp có xác suất lớn nhất trong các lớp hợp lệ (`argmax`) làm `category_id` và xuất tối đa 3 gợi ý hợp lệ vào `top_predictions`.
4. **`fallback`**: Kích hoạt khi mô tả rỗng sau tiền xử lý, model chưa sẵn sàng, hoặc `valid_mask` không còn lớp nào hợp lệ:
   - `INCOME` → ID `13` (*Thưởng & Thu nhập ngoài (Freelance)*), `confidence = 0.50`.
   - `TRANSFER` → ID `15` (*Chuyển tiền nội bộ giữa các ví*), `confidence = 0.50`.
   - `EXPENSE` hoặc không rõ chiều → ID `1` (*Ăn uống & Cà phê*), `confidence = 0.50`.

**Phân biệt ý nghĩa trường `confidence` giữa các nhánh:**
- **`rule_based` (`0.96`–`0.99`), `direction_transfer` (`0.90`) và `fallback` (`0.50`)**: là **hằng số độ tin cậy quy ước (heuristic)** gán cứng trong mã nguồn theo mức chắc chắn của luật/nhánh dự phòng, không phải xác suất thống kê học từ dữ liệu.
- **`ml_nlp_tfidf`**: là **xác suất ước lượng sau hiệu chỉnh Calibration** (`CalibratedClassifierCV` với Platt sigmoid) trích từ `predict_proba` cho lớp được chọn, có tổng phân bố trên toàn bộ 15 lớp bằng `1.0`.

---

## 8. Danh sách 15 danh mục theo Seed Database thực tế

Đối chiếu trực tiếp từ `nhom13-65httt/src/database/seeds/01_seed_master_data.sql` và `rule_based_matcher.py`:

| ID | Tên danh mục (`category_name`) | Nhóm (`parent_category`) | `category_type` (DB) | Nhóm chiều trong NLP | Hạn mức mẫu (VND/tháng) |
| :---: | :--- | :--- | :---: | :---: | ---: |
| 1 | Ăn uống & Cà phê | Thiết yếu | `EXPENSE` | `EXPENSE` | 4,000,000 |
| 2 | Tiền thuê nhà & Phòng trọ | Thiết yếu | `EXPENSE` | `EXPENSE` | 3,500,000 |
| 3 | Điện nước & Internet | Thiết yếu | `EXPENSE` | `EXPENSE` | 800,000 |
| 4 | Xăng xe & Đi lại | Thiết yếu | `EXPENSE` | `EXPENSE` | 600,000 |
| 5 | Chăm sóc sức khỏe & Y tế | Thiết yếu | `EXPENSE` | `EXPENSE` | 500,000 |
| 6 | Mua sắm & Đồ dùng | Linh hoạt | `EXPENSE` | `EXPENSE` | 1,500,000 |
| 7 | Giải trí & Phim ảnh | Linh hoạt | `EXPENSE` | `EXPENSE` | 800,000 |
| 8 | Gặp gỡ bạn bè & Tiệc tùng | Linh hoạt | `EXPENSE` | `EXPENSE` | 1,200,000 |
| 9 | Du lịch & Nghỉ dưỡng | Linh hoạt | `EXPENSE` | `EXPENSE` | 1,000,000 |
| 10 | Quỹ tiết kiệm dự phòng | Tiết kiệm / Đầu tư | `EXPENSE` | `EXPENSE` | 2,000,000 |
| 11 | Chứng khoán & Tích lũy | Tiết kiệm / Đầu tư | `EXPENSE` | `EXPENSE` | 1,500,000 |
| 12 | Lương cố định hàng tháng | Thu nhập | `INCOME` | `INCOME` | 0 |
| 13 | Thưởng & Thu nhập ngoài (Freelance) | Thu nhập | `INCOME` | `INCOME` | 0 |
| 14 | Lãi tiền gửi & Cổ tức | Thu nhập | `INCOME` | `INCOME` | 0 |
| 15 | Chuyển tiền nội bộ giữa các ví | Khác | `EXPENSE`* | `TRANSFER` | 0 |

*\*Ghi chú*: Trong `dim_category`, ID 15 lưu `category_type = 'EXPENSE'` theo ràng buộc schema, nhưng ở tầng ETL và NLP được đánh dấu `is_internal_transfer = TRUE` / chiều `TRANSFER` để loại trừ khi tính tổng thu/chi thực tế.

---

## 9. Tích hợp với AI REST API và ETL Pipeline

### 9.1. Tích hợp AI REST API (`nhom13-65httt/src/backend/api/routers/ai_routes.py`)
Tất cả endpoint đều yêu cầu xác thực JWT qua `Depends(get_current_user)`:
- `POST /api/v1/ai/classify`: Nhận `description`, `counterparty` (mặc định `""`), `direction` (tùy chọn); gọi `get_classifier().predict(...)`.
- `POST /api/v1/ai/classify-batch`: Phân loại danh sách giao dịch trong một yêu cầu.
- `GET /api/v1/ai/evaluation-report`: Đọc `classifier_eval.json` qua `load_evaluation_report()` để trả báo cáo đánh giá cùng báo cáo dự báo dòng tiền.
- `POST /api/v1/ai/train-classifier`: Trả `403 Forbidden` (vô hiệu hóa qua HTTP để tránh người dùng thường ghi đè mô hình dùng chung).

### 9.2. Tích hợp ETL Pipeline (`nhom13-65httt/src/backend/etl_pipeline/pipeline_runner.py`)
Trong `ETLPipelineRunner.run(...)`:
1. Giao dịch đi qua `DataCleaner.is_internal_transfer(...)`, `DataNormalizer.normalize_amount_and_direction(...)` và `DataCleaner.infer_category_and_merchant(...)`.
2. Nếu **không phải chuyển khoản nội bộ** (`not is_internal`) và **chưa nhận diện được merchant mặc định** (`merch_id is None`), ETL gọi:
   ```python
   ai_pred = get_classifier().predict(
       raw_description=dto.raw_description,
       counterparty=dto.counterparty_name or "",
       direction=norm_dir,
   )
   if ai_pred.get("confidence", 0.0) >= 0.55:
       cat_id = int(ai_pred["category_id"])
   ```
3. Chỉ khi độ tin cậy `confidence >= 0.55`, kết quả AI mới được dùng để cập nhật `cat_id` trước khi ghi vào `fact_transactions`; nếu thấp hơn, hệ thống giữ danh mục dự phòng từ `DataCleaner`.

---

## 10. Ví dụ đầu vào / đầu ra đã kiểm chứng

Các ví dụ dưới đây được đối chiếu trực tiếp từ bộ kiểm thử tự động (`test_vietnamese_text.py`, `test_phase3_ai.py`, `test_classifier_direction.py`, `test_nlp_model_artifact.py` — 98/98 test PASSED trên artifact hiện tại; **đây là dữ liệu kiểm thử giả lập, không phải kết quả production**):

| Đầu vào (`description`) | `direction` | Chuỗi sau tiền xử lý (`preprocessed_text`) | Dự đoán (`category_id` — Danh mục) | `method` |
| :--- | :---: | :--- | :--- | :---: |
| `MBVCB.987654321.ck tien an trua cty t11` | `EXPENSE` | `chuyen khoan tien an trua cong ty thang` | `1` — Ăn uống & Cà phê | `ml_nlp_tfidf` |
| `Highlands Coffee ca phe sang` | `EXPENSE` | `highlands coffee ca phe sang` | `1` — Ăn uống & Cà phê | `rule_based` |
| `dat ve may bay khu hoi ha noi phu quoc bamboo` | `EXPENSE` | `dat ve may bay khu hoi ha noi phu quoc bamboo` | `9` — Du lịch & Nghỉ dưỡng | `ml_nlp_tfidf` |
| `nop tien vao tai khoan chung khoan ssi mua co phieu` | `EXPENSE` | `nop tien vao tai khoan chung khoan ssi mua co phieu` | `11` — Chứng khoán & Tích lũy | `ml_nlp_tfidf` |
| `CTY ABC tra luong thang 10` | `INCOME` | `cong ty abc tra luong thang 10` | `12` — Lương cố định hàng tháng | `rule_based` |
| `hoan tien hoa don evn` | `INCOME` | `hoan tien hoa don evn` | Nhóm `INCOME` (`12..14`, bỏ qua luật `evn` của `EXPENSE`) | `ml_nlp_tfidf` |
| `chuyen tien noi bo sang vi momo` | `TRANSFER` | `chuyen tien noi bo sang vi momo` | `15` — Chuyển tiền nội bộ giữa các ví | `rule_based` |
| `chuyen khoan giua hai tai khoan ca nhan` | `TRANSFER` | `chuyen khoan giua hai tai khoan ca nhan` | `15` — Chuyển tiền nội bộ giữa các ví | `direction_transfer` |
| `"   "` (chuỗi rỗng) | `INCOME` | `""` | `13` — Thưởng & Thu nhập ngoài (`conf = 0.50`) | `fallback` |

---

## 11. Hạn chế hiện tại và câu hỏi bảo vệ thường gặp

### 11.1. Hạn chế hiện tại
- **Dữ liệu huấn luyện còn nhỏ và ở dạng giả lập**: Mô hình hiện tại (`category_classifier.joblib`) được huấn luyện trên 288 mẫu curated (`include_db=False`, 16–24 mẫu/lớp), chưa huấn luyện hay đánh giá trên dữ liệu sao kê người dùng thật trong PostgreSQL production.
- **Giao dịch mơ hồ / giao thoa ngữ nghĩa**: Các chuỗi ngắn không rõ mục đích (ví dụ `"mua ve tau hoa ve que nghi cuoi tuan"` giữa ID 4 *Đi lại* và ID 9 *Du lịch*) dễ nhầm khi chỉ dựa vào văn bản mà chưa dùng số tiền hoặc lịch sử theo người dùng.
- **Chưa cá nhân hóa theo từng người dùng**: Toàn hệ thống dùng chung một artifact NLP; chưa có vòng phản hồi (user feedback loop) để học thói quen gán nhãn riêng của từng cá nhân.

### 11.2. Câu hỏi bảo vệ thường gặp

1. **Tại sao chọn TF-IDF + LinearSVC thay vì PhoBERT hay mô hình Deep Learning lớn?**
   - *Trả lời*: Dữ liệu hiện có quy mô nhỏ (288 mẫu) và câu mô tả sao kê rất ngắn, nhiều viết tắt/không dấu. TF-IDF (Word + Char) kết hợp `LinearSVC` nhẹ (~1.86 MB), chạy nhanh trên CPU trong container Docker, ít overfitting hơn mô hình Transformer lớn khi dữ liệu ít, và dễ giải thích khi kiểm thử.
2. **Tại sao phải dùng đồng thời Word N-gram và Character N-gram?**
   - *Trả lời*: Word N-gram `(1, 2)` nắm cụm từ có nghĩa (`tien nha`, `chung khoan`), còn Character-WB N-gram `(3, 5)` bắt được các biến thể gõ sai, viết dính hoặc từ viết tắt chưa có trong từ điển.
3. **Tại sao cần `CalibratedClassifierCV` sau `LinearSVC`?**
   - *Trả lời*: `LinearSVC` chỉ xuất điểm khoảng cách lề (`decision_function`), không phải xác suất. Hiệu chỉnh sigmoid (Platt scaling) chuyển điểm này thành xác suất tin cậy trong `[0, 1]` để hiển thị cho người dùng và làm căn cứ cho ngưỡng lọc `confidence >= 0.55` ở ETL.
4. **Hệ thống xử lý thế nào nếu mô tả chứa từ khóa chi tiêu (như `evn`, `highlands`) nhưng thực tế là giao dịch thu tiền hoàn (`INCOME`)?**
   - *Trả lời*: Cả `RuleBasedMatcher` và nhánh ML đều áp dụng kiểm tra chiều giao dịch (`is_category_valid_for_direction`). Luật `EXPENSE` bị bỏ qua khi `direction = "INCOME"`, và nhánh ML chỉ chọn xác suất cao nhất trong tập lớp thu nhập `{12, 13, 14}`.
5. **Vì sao ETL chỉ áp dụng nhãn AI khi `confidence >= 0.55`?**
   - *Trả lời*: Ngưỡng `0.55` giúp tránh ghi đè danh mục khi mô hình phân vân giữa nhiều lớp gần nhau trên mô tả quá ngắn hoặc nhiễu.
6. **Các chỉ số đánh giá hiện tại có phản ánh độ chính xác ngoài thực tế (production) không?**
   - *Trả lời*: Chưa. Các chỉ số hiện tại đo trên dữ liệu giả lập (holdout 58 mẫu và tập độc lập 75 mẫu) với `include_db=False`; khi triển khai thực tế cần thu thập thêm dữ liệu được gắn nhãn và đánh giá lại trên phân bố sao kê thật.
