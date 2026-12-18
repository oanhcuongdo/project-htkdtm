# Phân Hệ 2: Phân Tích Thị Trường, Thị Hiếu Và Mô Hình AI/NLP

- **Người phụ trách:** Nguyễn Thế Nguyên (MSSV: 2351160539 – Lớp 65HTTT)
- **Phạm vi nghiệp vụ:** FR-2.1 đến FR-2.5 trong [PHÂN TÍCH YÊU CẦU NGHIỆP VỤ.md](../../docs/PHÂN%20TÍCH%20YÊU%20CẦU%20NGHIỆP%20VỤ.md)

## 1. Cấu Trúc Thư Mục `src/ai_nlp/`

- `config.py`: Cấu hình kết nối PostgreSQL (`ceramic_bi_db`), đường dẫn bộ dữ liệu thực tế `data/integrated/`, 4 dòng sản phẩm chuẩn hóa (`TEA_SET`, `MUG_CUP`, `DINNERWARE`, `VASE_DECOR`), 5 nhóm thuộc tính và 5 khía cạnh đánh giá ABSA.
- `db_connector.py`: Kết nối 2 chiều với PostgreSQL (`ceramic_bi_db`) để đọc dữ liệu từ các bảng OLTP và ghi kết quả AI/NLP vào `product_reviews`, `review_aspects`, đồng bộ sang các bảng Star Schema (`dim_sentiment_aspect`, `fact_customer_review`). Hỗ trợ đọc/ghi trực tiếp trên bộ dữ liệu thực tế `nhom06-65httt/data/integrated/` (`35.398` bản ghi).
- `market_analysis.py` (**FR-2.1**): Khử trùng lặp nguồn chéo UN Comtrade / ITC Trade Map, tính quy mô kim ngạch (USD, FOB, CIF, kg), thị phần, tăng trưởng YoY, CAGR (2019–2023), chỉ số sức cầu tìm kiếm và xếp hạng tiềm năng cho **224 quốc gia/vùng lãnh thổ**.
- `trend_analysis.py` (**FR-2.2**): Phân tích chuỗi thời gian Google Trends (`9.005` bản ghi, MA 4 tuần, xu hướng, chỉ số mùa vụ theo quý), phân bố 235 bang/vùng (gồm 51 bang Hoa Kỳ) và bảng xếp hạng `1.247` từ khóa thịnh hành.
- `taste_analysis.py` (**FR-2.3**): Phân tích thị hiếu trên `1.693` sản phẩm gốm sứ quốc tế (Amazon & Etsy) theo 5 nhóm thuộc tính (Dòng sản phẩm, Màu sắc, Hình dạng, Chất liệu, Phong cách), công năng (an toàn máy rửa bát, chịu nhiệt) và phân khúc giá.
- `sentiment_model.py` (**FR-2.4**): Huấn luyện, đối chiếu 3 thuật toán qua Stratified 5-Fold CV (`CalibratedLinearSVC`, `LogisticRegression`, `ComplementNB`) trên `1.186` đánh giá thực tế, đánh giá trên tập kiểm thử độc lập (238 mẫu, đạt Accuracy **97.90%**, Macro-F1 **97.93%**).
- `aspect_extractor.py` (**FR-2.5**): Trích xuất `1.818` lượt khía cạnh khen/chê thuộc 5 nhóm (`Glaze Durability`, `Packaging`, `Design & Color`, `Heat/Dishwasher`, `Price/Value`), tách cụm từ `extracted_phrase`, đánh giá Precision/Recall/F1 trên tập kiểm thử và tổng hợp tỷ lệ phàn nàn theo dòng sản phẩm.
- `dashboard_exporter.py` & `run_pipeline.py`: Xuất bộ 16 tệp kết quả CSV/JSON vào `outputs/` phục vụ Dashboard 1, 2, 3 và cập nhật CSDL PostgreSQL khi chạy với `--source db --save-db`.

## 2. Hướng Dẫn Cài Đặt Và Chạy

```powershell
cd nhom06-65httt

# 1. Chay toan bo pipeline tren bo du lieu thuc te data/integrated/
$env:PYTHONPATH = "."
py -m src.ai_nlp.run_pipeline --source integrated

# 2. Chay truc tiep voi PostgreSQL ceramic_bi_db va luu ket qua AI/NLP xuong CSDL
Copy-Item src\ai_nlp\.env.example src\ai_nlp\.env
# (Cap nhat DB_PASSWORD trong src\ai_nlp\.env theo mat khau PostgreSQL tren may)
py -m src.ai_nlp.run_pipeline --source db --save-db
```
