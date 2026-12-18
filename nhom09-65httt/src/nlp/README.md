# TV2 – Phân loại bài viết cảnh báo theo nhóm thủ đoạn lừa đảo (NLP)

Người thực hiện: Nguyễn Minh Phú – Nhóm 09, 65HTTT

## Cài đặt
```bash
pip install -r nlp/requirements.txt
# torch bản CPU: pip install torch --index-url https://download.pytorch.org/whl/cpu
```

## Chạy lại (đứng ở thư mục `src/`)
```bash
python nlp/train_baseline.py      # tạo data/nlp/articles_labeled.csv, chia fold, chạy baseline (vài giây)
python nlp/train_phobert.py --final   # fine-tune PhoBERT 5 fold + mô hình cuối (CPU khoảng 1 giờ)
python nlp/evaluate.py            # bảng so sánh, ma trận nhầm lẫn, phân tích lỗi, thống kê thực thể
```

## Bàn giao cho TV4 / TV5
```python
import sys; sys.path.append("src/nlp")
from predict import classify_article
kq = classify_article("Giả danh công an, ép nữ sinh thuê nhà nghỉ ... chuyển 300 triệu đồng")
# kq["nhom_thu_doan"], kq["do_tin_cay"], kq["ma_scam_lien_quan"],
# kq["to_chuc_bi_gia_mao"], kq["kenh_lien_lac"], kq["la_bai_lua_dao"]
```
Gán nhãn hàng loạt cho bảng tin tức để nạp vào PostgreSQL / Superset:
```bash
python nlp/predict.py --csv data/processed/news_articles.csv --out data/nlp/news_articles_predicted.csv
```
Mặc định hàm dùng TF-IDF + từ khóa + Logistic Regression (`models/nlp_tfidf_lr.pkl`), mô hình có Macro-F1
cao nhất khi đánh giá 5-fold, chạy nhẹ, không cần GPU. Muốn dùng PhoBERT đã fine-tune thì đặt
`NLP_MODEL=phobert` (cần torch, transformers và thư mục `models/phobert_scam_cls/`,
khoảng 270 MB; tạo lại bằng notebook `nlp/PhoBERT_Colab.ipynb`).

## Giải thích kết quả
```python
from explain import explain_article
gt = explain_article("Giả danh công an gọi điện yêu cầu chuyển tiền ...")
# gt["ung_ho"], gt["phan_doi"]: các từ đẩy điểm của nhóm lên / kéo xuống, kèm mức đóng góp
```
Chạy thử: `python nlp/explain.py "nội dung"`. Đóng góp được tính trực tiếp từ hệ số của mô hình tuyến tính,
cho biết mô hình dựa vào từ nào, không phải bằng chứng nội dung là lừa đảo. Không dùng cho PhoBERT.
Chưa hiển thị trên web app.

## Tệp chính
| Tệp | Nội dung |
|---|---|
| `nlp/ANNOTATION_GUIDELINE.md` | Hướng dẫn gán nhãn, 10 nhóm thủ đoạn, ánh xạ sang SCAM_xx |
| `nlp/manual_labels.py` | Nhãn gán thủ công 247 bài |
| `nlp/text_utils.py` | Làm sạch, tách từ PyVi, trích thực thể (tổ chức bị giả mạo, kênh liên lạc) |
| `nlp/keyword_features.py` | Đặc trưng từ khóa theo nhóm, lấy từ định nghĩa nhãn |
| `nlp/train_baseline.py` | Baseline từ khóa, TF-IDF + LR, TF-IDF + SVM, TF-IDF + từ khóa + LR; kiểm tra độ ổn định |
| `nlp/train_phobert.py` | Fine-tune PhoBERT |
| `nlp/PhoBERT_Colab.ipynb` | Chạy `train_phobert.py` trên Google Colab (tải lên `phobert_colab_input.zip`) |
| `nlp/evaluate.py` | Đánh giá tổng hợp, biểu đồ |
| `nlp/predict.py` | Hàm suy luận |
| `nlp/explain.py` | Giải thích từ nào ảnh hưởng tới nhóm được chọn (kiểm thử: `nlp/test_explain.py`) |
| `data/nlp/articles_labeled.csv` | 247 bài đã gán nhãn |
| `reports/nlp/` | Kết quả, biểu đồ, danh sách lỗi |

## Kết quả (chạy lại 15/12/2026, 247 bài)

| Mô hình | Macro-F1 (5-fold chính) | TB 10 cách chia 5-fold | 50 bài mới nhất |
|---|---|---|---|
| TF-IDF + LR (cũ) | 0,644 | 0,671 ± 0,023 | 0,588 |
| TF-IDF + SVM | 0,612 | 0,671 ± 0,010 | 0,591 |
| **TF-IDF + từ khóa + LR (đang dùng)** | **0,729** | **0,753 ± 0,014** | **0,779** |
| PhoBERT fine-tune (15 epoch) | 0,699 | – | – |

- **Chưa đạt mục tiêu 0,80 của đề cương.** Accuracy ở 5-fold chính là 76,1%, PhoBERT là 78,1%.
- "50 bài mới nhất": học từ 197 bài cũ hơn, kiểm tra trên khoảng 20% bài đăng sau cùng. Tập này nhỏ, nhiều nhóm chỉ có 2–3 bài, nên con số dao động mạnh.
- Cấu hình được chọn sau khi so khoảng 10 biến thể trên chính 247 bài, nên kết quả có thể hơi lạc quan. Từ khóa chỉ lấy từ định nghĩa nhãn trong `ANNOTATION_GUIDELINE.md`. Dùng toàn bộ từ khóa của baseline cho kết quả CV cao hơn (khoảng 0,79), nhưng không chọn vì không loại trừ được việc từ khóa đã được viết theo chính các bài này.
- PhoBERT chạy lại 15/12/2026 trên Colab (GPU T4), cùng 5 fold với các mô hình khác. Lần đầu dùng 6 epoch chỉ đạt 0,534 vì chưa học đủ, sau đó tăng lên 15 epoch.
- Nhóm còn yếu: chạy việc/chạy án (F1 0,40, chỉ 7 bài) và lừa đảo khác (0,59).
- Chi tiết: `reports/nlp/ket_qua_baseline.csv`, `do_on_dinh.csv`, `chi_so_tung_nhom.csv`, `loi_du_doan.csv`.
