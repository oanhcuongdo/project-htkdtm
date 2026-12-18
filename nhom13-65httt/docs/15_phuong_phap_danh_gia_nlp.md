# PHƯƠNG PHÁP ĐÁNH GIÁ MÔ HÌNH PHÂN LOẠI NLP

- **Đề tài**: Hệ thống Quản lý Tài chính Cá nhân Thông minh tích hợp Thu thập Dữ liệu Tự động, AI phân loại & dự báo, trực quan hóa bằng Apache Superset
- **Nhóm**: Nhóm 13 — Lớp 65HTTT
- **Phạm vi tài liệu**: Trình bày phương pháp xây dựng tập dữ liệu đánh giá, kiểm soát data leakage, bộ chỉ số đo lường, kết quả thực nghiệm đối chiếu trực tiếp từ `nhom13-65httt/src/backend/ai_service/models/classifier_eval.json` (tại commit `29016cf`) và hướng dẫn tái lập an toàn.
- **Liên kết tài liệu trước**: Kiến trúc thuật toán (tiền xử lý, Rule-based, TF-IDF, LinearSVC, Calibration, ràng buộc chiều giao dịch) được trình bày tại [14_huong_dan_thuat_toan_nlp.md](14_huong_dan_thuat_toan_nlp.md) và không lặp lại ở đây.

> **Lưu ý về phạm vi kết luận**: Toàn bộ chỉ số đánh giá trong tài liệu này được đo trên dữ liệu mô tả giao dịch giả lập (`include_db=False`), **không đồng nghĩa** với độ chính xác đã được kiểm chứng trên dữ liệu người dùng thật ở môi trường production. Đồng thời, kết quả **98/98 test PASSED** tại AI-NLP-05 là kết quả kiểm thử phần mềm tự động, không phải độ chính xác của mô hình AI.

---

## 1. Nguồn và phân bố dữ liệu huấn luyện (288 mẫu curated)

Tập huấn luyện hiện hành là `CURATED_VN_DATASET` trong `nhom13-65httt/src/backend/ai_service/category_classifier/train_classifier.py`, gồm **288 mẫu giả lập** phủ đủ **15/15 danh mục** của seed database (`01_seed_master_data.sql`), không chứa dữ liệu tài chính cá nhân thực tế (`include_db=False`):

| ID | Danh mục | Số mẫu | ID | Danh mục | Số mẫu |
| :---: | :--- | :---: | :---: | :--- | :---: |
| 1 | Ăn uống & Cà phê | 24 | 9 | Du lịch & Nghỉ dưỡng | 18 |
| 2 | Tiền thuê nhà & Phòng trọ | 20 | 10 | Quỹ tiết kiệm dự phòng | 18 |
| 3 | Điện nước & Internet | 20 | 11 | Chứng khoán & Tích lũy | 18 |
| 4 | Xăng xe & Đi lại | 20 | 12 | Lương cố định hàng tháng | 18 |
| 5 | Chăm sóc sức khỏe & Y tế | 20 | 13 | Thưởng & Thu nhập ngoài (Freelance) | 18 |
| 6 | Mua sắm & Đồ dùng | 20 | 14 | Lãi tiền gửi & Cổ tức | 16 |
| 7 | Giải trí & Phim ảnh | 20 | 15 | Chuyển tiền nội bộ giữa các ví | 18 |
| 8 | Gặp gỡ bạn bè & Tiệc tùng | 20 | | **Tổng cộng (15 lớp)** | **288** |

---

## 2. Phát hiện mẫu trùng, mâu thuẫn nhãn và kiểm soát data leakage

Trước khi chia tập dữ liệu, `train_classifier.py` chạy quy trình làm sạch và kiểm toán qua `deduplicate_and_group_dataset(...)`:

1. **Khử trùng lặp trước và sau tiền xử lý**: Đếm `raw_duplicate_count` (chuẩn hóa chữ thường và khoảng trắng) và `preprocessed_duplicate_count` (sau `preprocess_banking_text`), chỉ giữ mỗi nội dung sau chuẩn hóa đúng 1 lần.
2. **Phát hiện mâu thuẫn nhãn (`label_conflict_count`)**: Nếu cùng một chuỗi sau tiền xử lý gắn từ 2 `category_id` khác nhau trở lên, toàn bộ mẫu mâu thuẫn được ghi nhận vào `label_conflicts` và loại khỏi tập huấn luyện để tránh nhiễu nhãn.
3. **Gom nhóm theo khuôn mẫu (`build_template_group_key`)**: Thay thế các biến thể số và kỳ thanh toán (`thang/nam/ky/dot/lan/so <num>`, `\b\d+\b`) thành `<num>`. Cơ chế này gom các giao dịch lặp lại chỉ khác tháng hoặc mã tham chiếu ngân hàng (ví dụ khi nối thêm dữ liệu DB `fact_transactions`) vào cùng một group để không bao giờ bị tách nửa vào train, nửa vào test.

Kết quả kiểm toán ghi nhận trong `classifier_eval.json` trên 288 mẫu curated:
- `raw_duplicate_count = 0` | `preprocessed_duplicate_count = 0` | `label_conflict_count = 0`
- `group_overlap_count = 0` | `text_overlap_count = 0`

---

## 3. `StratifiedGroupKFold` và cô lập TF-IDF trong từng calibration fold

Để kiểm soát và giảm thiểu hai nguồn rò rỉ thường gặp (rò rỉ nhóm mẫu giữa train/test và rò rỉ từ vựng/IDF trong calibration — không khẳng định loại bỏ tuyệt đối mọi dạng data leakage ngoài phạm vi chuẩn hóa template/group), quy trình huấn luyện áp dụng ba lớp bảo vệ với `random_state = 42`:

1. **Chia Holdout theo nhóm (`split_train_test_grouped`)**: Sử dụng `StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42)` và chọn fold giữ đủ độ phủ 15/15 lớp ở cả train và test. Kết quả chia: **230 mẫu train / 58 mẫu holdout** (tỷ lệ ~80/20), với `group_overlap_count = 0` và `text_overlap_count = 0`.
2. **Đánh giá chéo theo nhóm (`_evaluate_grouped_cv`)**: Chạy 5-Fold `StratifiedGroupKFold` trên 288 mẫu; mỗi fold đều fit pipeline mới hoàn toàn trên fold train và ghi nhận `cv_fold_group_overlaps = [0, 0, 0, 0, 0]` (`max_cv_group_overlap = 0`).
3. **Cô lập TF-IDF trong từng fold calibration (`fit_pipeline_grouped`)**: Toàn bộ `Pipeline([("features", _build_feature_union()), ("svc", _build_base_svc(42))])` được đặt **bên trong** `CalibratedClassifierCV(..., cv=cal_folds, method="sigmoid")`, trong đó `cal_folds` sinh từ `StratifiedGroupKFold(n_splits=3, shuffle=True, random_state=42)`. Nhờ đó, mỗi calibration fold tự học bộ từ vựng và trọng số IDF riêng trên phần train của fold đó (`tfidf_fit_scope = "per_calibration_fold_train_only"`, `max_calibration_group_overlap = 0`).

> **Minh bạch về `curated_unseen`**: Khi `include_db=False` (`db_samples_added = 0`), nhánh `curated_unseen` và tập holdout chính là **cùng một tập 58 mẫu** (`curated_eval_same_as_main_test = true`, `curated_eval_is_independent_from_main_test = false`). Chỉ tập benchmark 75 mẫu ở Mục 4 mới là tập đánh giá ngoài độc lập.

---

## 4. Tập đánh giá giả lập độc lập 75 mẫu (`INDEPENDENT_VN_BENCHMARK_75`)

Tập benchmark cố định được định nghĩa trong `nhom13-65httt/src/backend/ai_service/category_classifier/eval_benchmark.py`:
- **Quy mô**: **75 mẫu** (`5 mẫu/lớp × 15 danh mục`), kèm nhãn chiều giao dịch (`EXPENSE` cho ID `1..11`, `INCOME` cho ID `12..14`, `TRANSFER` cho ID `15`).
- **Đặc điểm**: Sử dụng cách diễn đạt mới, kết hợp tiếng Việt không dấu, từ viết tắt (`ck`, `tt`, `cty`, `t11`, `tk`) và mã giao dịch mới (`FT250301`), không chứa thông tin cá nhân.
- **Nguyên tắc đánh giá**: Tập benchmark được chốt cố định trước khi chấm điểm, **không tham gia huấn luyện và không dùng để điều chỉnh siêu tham số**. Kiểm toán tự động xác nhận `overlap_with_training_texts = 0` và `overlap_with_training_groups = 0` với toàn bộ 288 mẫu huấn luyện.

---

## 5. Công thức và ý nghĩa các chỉ số đánh giá

Với bài toán phân loại đa lớp gồm $K = 15$ danh mục và tổng số mẫu $N$, ký hiệu với mỗi lớp $c$: $TP_c$ (dự đoán đúng lớp $c$), $FP_c$ (dự đoán nhầm sang lớp $c$), $FN_c$ (bỏ sót mẫu thuộc lớp $c$), và $n_c = TP_c + FN_c$ là số mẫu thực tế (`support`) của lớp $c$:

$$\text{Accuracy} = \frac{\sum_{c=1}^{K} TP_c}{N}$$

$$\text{Precision}_c = \frac{TP_c}{TP_c + FP_c}, \qquad \text{Recall}_c = \frac{TP_c}{TP_c + FN_c}, \qquad \text{F1}_c = \frac{2 \cdot \text{Precision}_c \cdot \text{Recall}_c}{\text{Precision}_c + \text{Recall}_c}$$

$$\text{Macro F1} = \frac{1}{K} \sum_{c=1}^{K} \text{F1}_c, \qquad \text{Weighted F1} = \sum_{c=1}^{K} \frac{n_c}{N} \cdot \text{F1}_c$$

- **Accuracy**: Tỷ lệ dự đoán đúng trên toàn bộ tập kiểm thử.
- **Precision / Recall**: Đo độ chính xác khi gán nhãn lớp $c$ (tránh gán nhầm) và độ phủ trên các mẫu thực tế của lớp $c$ (tránh bỏ sót).
- **Macro F1**: Trung bình cộng không trọng số trên 15 lớp — nhạy với các lớp yếu hoặc bị thiếu (như ID 9 và ID 11 ở mô hình cũ).
- **Weighted F1**: Trung bình có trọng số theo số lượng mẫu từng lớp (`support`) — dùng làm chỉ tiêu KPI nội bộ (`>= 85%`).

---

## 6. Kết quả đánh giá Holdout (58 mẫu) và Cross-Validation

Đối chiếu trực tiếp từ `classifier_eval.json` (`include_db=False`, `random_seed=42`, `Python 3.10.22`, `scikit-learn 1.7.2`, `numpy 2.2.6`, `joblib 1.6.0`):

| Phép đánh giá | Số mẫu | Accuracy | Weighted F1 | Macro F1 | Ghi chú |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **Holdout theo nhóm (`eval_pipe`)** | 58 (230 train) | **89.66%** (`0.8966`) | **89.80%** (`0.8980`) | **88.97%** (`0.8897`) | 52/58 mẫu đúng, đủ 15 lớp |
| **5-Fold Grouped CV** | 288 (5 fold) | — | **90.49%** ± **3.19%** | — | `cv5_f1_mean = 0.9049`, `std = 0.0319` |

---

## 7. So sánh mô hình cũ (13 lớp) và mô hình mới (15 lớp) trên cùng benchmark 75 mẫu

Thử nghiệm so sánh artifact cũ (`category_classifier.joblib` trước AI-NLP-05, `5,453,321 bytes`, thiếu ID 9 & ID 11) với mô hình mới (`1,946,904 bytes`, đủ 15 lớp) trên **cùng tập benchmark 75 mẫu** (`INDEPENDENT_VN_BENCHMARK_75`) và **đối chiếu ngang theo đúng 3 chế độ dự đoán tương ứng** (ML thuần không direction, ML thuần có direction, Hybrid thực tế):

| Mô hình / Chế độ đánh giá | Số lớp | Đúng / Tổng | Accuracy | Weighted F1 | Macro F1 | ID 9 (F1) | ID 11 (F1) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Cũ** — ML thuần (không direction) | 13 | 63 / 75 | 84.00% | 78.68% | 78.68% | 0.0000 (`0/5`) | 0.0000 (`0/5`) |
| **Cũ** — ML thuần (có direction) | 13 | 65 / 75 | 86.67% | 81.52% | 81.52% | 0.0000 (`0/5`) | 0.0000 (`0/5`) |
| **Cũ** — Hybrid thực tế | 13 | 65 / 75 | 86.67% | 81.52% | 81.52% | 0.0000 (`0/5`) | 0.0000 (`0/5`) |
| **Mới** — ML thuần (không direction) | **15** | **73 / 75** | **97.33%** | **97.31%** | **97.31%** | **0.9091** (`5/5`) | **1.0000** (`5/5`) |
| **Mới** — ML thuần (có direction) | **15** | **73 / 75** | **97.33%** | **97.31%** | **97.31%** | **0.9091** (`5/5`) | **1.0000** (`5/5`) |
| **Mới** — Hybrid thực tế (`67 ml + 4 rule + 4 transfer`) | **15** | **73 / 75** | **97.33%** | **97.31%** | **97.31%** | **0.9091** (`5/5`) | **1.0000** (`5/5`) |

---

## 8. Confusion Matrix và phân tích 2 trường hợp dự đoán sai (Benchmark 75 mẫu)

*Hàng: Nhãn thực tế (True ID) — Cột: Nhãn dự đoán (Predicted ID) ở luồng Hybrid thực tế (tương đồng với ML thuần trên tập 75 mẫu):*

| T \ P | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 |
| :---: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: |
| **1** | **5** | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| **2** | 0 | **5** | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| **3** | 0 | 0 | **5** | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| **4** | 0 | 0 | 0 | **4** | 0 | 0 | 0 | 0 | **1** | 0 | 0 | 0 | 0 | 0 | 0 |
| **5** | 0 | 0 | 0 | 0 | **5** | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| **6** | 0 | 0 | 0 | 0 | 0 | **4** | 0 | **1** | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| **7** | 0 | 0 | 0 | 0 | 0 | 0 | **5** | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| **8** | 0 | 0 | 0 | 0 | 0 | 0 | 0 | **5** | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| **9** | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | **5** | 0 | 0 | 0 | 0 | 0 | 0 |
| **10** | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | **5** | 0 | 0 | 0 | 0 | 0 |
| **11** | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | **5** | 0 | 0 | 0 | 0 |
| **12** | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | **5** | 0 | 0 | 0 |
| **13** | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | **5** | 0 | 0 |
| **14** | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | **5** | 0 |
| **15** | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | **5** |

- **11/15 lớp đạt `Precision = Recall = F1 = 1.0000`**: ID `1, 2, 3, 5, 7, 10, 11, 12, 13, 14, 15`.
- **Phân tích 2 trường hợp dự đoán sai (tác động tới 4 lớp)**:
  1. **Lớp `4` (*Xăng xe & Đi lại*) → dự đoán sang Lớp `9` (*Du lịch & Nghỉ dưỡng*)**: Lớp `4` đạt `P=1.0000, R=0.8000, F1=0.8889`, còn Lớp `9` đạt `P=0.8333, R=1.0000, F1=0.9091`. Nguyên nhân là giao thoa ngữ nghĩa giữa di chuyển đường dài về quê dịp cuối tuần (có cụm `ve tau hoa`, `nghi cuoi tuan`) với nhóm du lịch nghỉ dưỡng.
  2. **Lớp `6` (*Mua sắm & Đồ dùng*) → dự đoán sang Lớp `8` (*Gặp gỡ bạn bè & Tiệc tùng*)**: Lớp `6` đạt `P=1.0000, R=0.8000, F1=0.8889`, còn Lớp `8` đạt `P=0.8333, R=1.0000, F1=0.9091`. Nguyên nhân là mô tả mua sắm ngắn thiếu tên sàn TMĐT quen thuộc có thể giao thoa với cụm từ `mua ...` xuất hiện trong các mẫu mua quà tặng ở lớp `8`.

---

## 9. Kết quả riêng danh mục 9 và danh mục 11

Hai danh mục từng bị thiếu ở artifact cũ đã được khôi phục đầy đủ và đạt kết quả ổn định trên cả hai tập đánh giá:

| Danh mục | Holdout 58 mẫu (`eval_pipe`) | Benchmark 75 mẫu — Mô hình cũ | Benchmark 75 mẫu — Mô hình mới (`final_pipe`) |
| :--- | :---: | :---: | :---: |
| **ID 9 — Du lịch & Nghỉ dưỡng** | `P=1.0000, R=1.0000, F1=1.0000` (`support=2`) | `0/5` (`F1=0.0000`) | `5/5` (`P=0.8333, R=1.0000, F1=0.9091`) |
| **ID 11 — Chứng khoán & Tích lũy** | `P=1.0000, R=0.8333, F1=0.9091` (`support=6`) | `0/5` (`F1=0.0000`) | `5/5` (`P=1.0000, R=1.0000, F1=1.0000`) |

---

## 10. Phân biệt `eval_pipe` và `final_pipe`

Trong `train_and_evaluate_classifier(...)`, có hai đối tượng mô hình riêng biệt:
- **`eval_pipe`**: Huấn luyện trên **230 mẫu** (`X_train`) và đánh giá trên **58 mẫu** (`X_test`) để tạo các chỉ số holdout (`accuracy`, `f1_weighted`, `f1_macro`, `confusion_matrix` 58 mẫu). Không được lưu ra đĩa.
- **`final_pipe`**: **Refit trên toàn bộ 288 mẫu curated** (`X_all, y_all, g_all`) bằng `fit_pipeline_grouped(..., cv_splits=3, random_state=42)` để tận dụng tối đa dữ liệu huấn luyện. Mô hình này được đánh giá trên tập độc lập `INDEPENDENT_VN_BENCHMARK_75` (`0` overlap với cả 288 mẫu) và được lưu thành `category_classifier.joblib` khi `save_model=True`.

---

## 11. Hướng dẫn tái lập đánh giá an toàn (không ghi đè artifact)

Chạy hoàn toàn trong bộ nhớ (`save_model=False, include_db=False`) trên image Docker cô lập mạng (`--network none`), không kết nối PostgreSQL thật và không ghi đè `category_classifier.joblib` / `classifier_eval.json`:

```powershell
# 1. Tái lập đánh giá trong bộ nhớ và in metrics + leakage_audit
docker run --rm --network none -e PYTHONDONTWRITEBYTECODE=1 htkdtm-backend-test:ai-nlp-05 `
  python -c "import json; from ai_service.category_classifier.train_classifier import train_and_evaluate_classifier; r = train_and_evaluate_classifier(save_model=False, include_db=False); print(json.dumps({'metrics': r['metrics'], 'benchmark_hybrid': {k: r['independent_benchmark']['hybrid_with_direction'][k] for k in ['accuracy','f1_weighted','f1_macro','correct_count','total_samples']}, 'leakage_audit': {'group_overlap_count': r['leakage_audit']['group_overlap_count'], 'max_cv_group_overlap': r['leakage_audit']['max_cv_group_overlap'], 'max_calibration_group_overlap': r['leakage_audit']['max_calibration_group_overlap']}}, ensure_ascii=False, indent=2))"

# 2. Chạy bộ kiểm thử tự động kiểm soát leakage và artifact 15 lớp
docker run --rm --network none -e PYTHONDONTWRITEBYTECODE=1 htkdtm-backend-test:ai-nlp-05 `
  python -m pytest tests/test_training_data_leakage.py tests/test_nlp_model_artifact.py -v -p no:cacheprovider
```

---

## 12. Hạn chế và câu hỏi bảo vệ thường gặp

### 12.1. Hạn chế hiện tại
- Quy mô mẫu mỗi lớp còn nhỏ (16–24 mẫu/lớp ở train; 1–7 mẫu/lớp ở holdout 58 mẫu; 5 mẫu/lớp ở benchmark 75 mẫu), nên mỗi mẫu dự đoán sai làm biến động rõ rệt chỉ số Precision/Recall của lớp đó.
- Cả tập huấn luyện và tập benchmark đều là mô tả giả lập (`include_db=False`), chưa đánh giá trên phân bố sao kê thật đa ngân hàng của người dùng cuối.
- Chưa tách thêm tập validation riêng cho tinh chỉnh siêu tham số nếu sau này mở rộng dữ liệu lên hàng nghìn mẫu từ DB thật.

### 12.2. 5 câu hỏi bảo vệ thường gặp

1. **Vì sao điểm Benchmark 75 mẫu (97.33%) lại cao hơn điểm Holdout 58 mẫu (89.66%)?**
   - *Trả lời*: Holdout 58 mẫu đánh giá `eval_pipe` học từ 230 mẫu (một số lớp chỉ còn ~12–15 mẫu train), còn benchmark 75 mẫu đánh giá `final_pipe` đã refit trên đủ 288 mẫu và có nhiều cụm từ đặc trưng rõ ràng hơn; dù vậy cả hai đều là dữ liệu giả lập nên không được diễn giải thành kết quả production.
2. **Tại sao phải dùng `StratifiedGroupKFold` và đặt TF-IDF vào bên trong `CalibratedClassifierCV`?**
   - *Trả lời*: `StratifiedGroupKFold` ngăn các biến thể cùng khuôn mẫu (như hóa đơn khác tháng/mã FT) rơi vào cả train và test; đặt TF-IDF bên trong `CalibratedClassifierCV` ngăn từ vựng và trọng số IDF của fold calibration rò rỉ vào mô hình cơ sở.
3. **Vì sao cần báo cáo cả Macro F1 lẫn Weighted F1?**
   - *Trả lời*: Nếu chỉ nhìn Accuracy hoặc Weighted F1 khi dữ liệu lệch lớp, mô hình thiếu lớp hiếm (như mô hình cũ thiếu ID 9 và ID 11) vẫn có thể cho điểm tổng khá cao; Macro F1 phạt nặng ngay khi bất kỳ lớp nào có F1 thấp.
4. **Kết quả 98/98 test PASSED có nghĩa là mô hình NLP chính xác 100% không?**
   - *Trả lời*: Không. `98/98 test PASSED` xác nhận toàn bộ logic phần mềm (tiền xử lý, ràng buộc direction, chống leakage, nạp artifact 15 lớp, API/ETL/bảo mật) hoạt động đúng thiết kế; độ chính xác thực tế của mô hình được phản ánh bởi Holdout (89.66%) và Benchmark (97.33%).
5. **Artifact `category_classifier.joblib` đang lưu mô hình nào — mô hình train 230 mẫu hay 288 mẫu?**
   - *Trả lời*: Artifact lưu `final_pipe` đã refit trên toàn bộ 288 mẫu curated (`include_db=False`, `random_seed=42`), còn `eval_pipe` (230 train / 58 test) chỉ dùng để đo độ tổng quát hóa holdout và không ghi đè ra đĩa.
