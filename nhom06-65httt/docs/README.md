# TÀI LIỆU GIỚI THIỆU TỔNG QUAN & HƯỚNG DẪN TRIỂN KHAI DỰ ÁN (README)

**Đề tài:** Xây dựng hệ thống Business Intelligence phân tích thị hiếu tiêu dùng quốc tế và hỗ trợ ra quyết định đặt hàng xuất khẩu gốm sứ Việt Nam (**KilnScope BI & DSS**)  
**Học phần:** Hệ thống Kinh doanh Thông minh (HTKDTM) — **Nhóm 06 (Lớp 65HTTT)**  
**Giảng viên hướng dẫn:** ThS. Đỗ Oanh Cường

---

## 1. Giới Thiệu Tổng Quan Về Dự Án

### 1.1. Bối cảnh và bài toán thực tế
Dự án **KilnScope BI & DSS** được xây dựng cho mô hình doanh nghiệp thương mại chuyên xuất khẩu các sản phẩm gốm sứ Việt Nam ra thị trường quốc tế. Doanh nghiệp không trực tiếp sản xuất mà thu mua gốm sứ từ các cơ sở sản xuất và làng nghề lớn trong nước (Minh Long I, Làng nghề Gốm Bát Tràng, Thế Giới Gốm), sau đó tuyển chọn mẫu mã, kiểm soát chất lượng, đóng gói và phân phối sang các thị trường trọng điểm như Mỹ, Nhật Bản, Đức, Pháp, Anh, Hàn Quốc, Úc và Canada.

Trong thực tiễn kinh doanh xuất khẩu, người tiêu dùng tại mỗi quốc gia có sự khác biệt rõ rệt về thị hiếu thẩm mỹ (màu men, kiểu dáng, chất liệu, phong cách thiết kế, công năng sử dụng và mức giá sẵn sàng chi trả). Tuy nhiên, dữ liệu thương mại quốc tế, xu hướng tìm kiếm, phản hồi khách hàng trên các sàn thương mại điện tử (Amazon, Etsy) và danh mục nhà cung cấp nội địa đang nằm phân tán ở nhiều nguồn khác nhau. Việc lựa chọn sản phẩm đặt hàng theo cảm tính dễ dẫn đến tồn kho, lệch thị hiếu hoặc chọn sai nhà cung cấp.

Hệ thống **KilnScope BI & DSS** giải quyết trọn vẹn bài toán trên bằng cách tích hợp dữ liệu đa nguồn vào cơ sở dữ liệu tập trung **PostgreSQL (`ceramic_bi_db`)**, ứng dụng mô hình Học máy / Xử lý ngôn ngữ tự nhiên (**AI/NLP**) để phân tích cảm xúc và trích xuất khía cạnh đánh giá của người tiêu dùng, đồng thời cung cấp hệ thống **4 Dashboard BI tương tác** kết hợp **Module Hỗ trợ ra quyết định (DSS)** đề xuất danh mục sản phẩm, nhà cung cấp và số lượng đặt hàng tối ưu.

### 1.2. Thông tin nhóm thực hiện (`nhom06-65httt`)

| STT | Họ và Tên | MSSV | Vai Trò | Nhiệm Vụ Phân Công Chính | Tỷ Lệ | Email |
| :-: | :--- | :-: | :--- | :--- | :-: | :--- |
| 1 | Trần Mai Ngọc Anh | 2351160504 | Nhóm trưởng | Phân tích nghiệp vụ, thiết kế CSDL (OLTP ERD & OLAP Star Schema), tích hợp hệ thống | 25% | Tranmaingocanh1999.btf@gmail.com |
| 2 | Trần Thị Thùy Dương | 2351160513 | Thành viên | Xây dựng ETL Pipeline thu thập, làm sạch, chuẩn hóa dữ liệu từ 8 nguồn & nạp PostgreSQL | 25% | tranduong9125@gmail.com |
| 3 | Nguyễn Thế Nguyên | 2351160539 | Thành viên | Phân tích tiềm năng thị trường, thị hiếu & xây dựng mô hình AI/NLP (Sentiment & ABSA) | 25% | nguyenthenguyen01222@gmail.com |
| 4 | Hồ Sỹ Trung | 2351160560 | Thành viên | Phát triển FastAPI Backend, giao diện React, 4 Dashboard BI & Module đề xuất đặt hàng DSS | 25% | trunghosy152@gmail.com |

---

## 2. Mục Tiêu Của Dự Án

1. **Thu thập và tích hợp dữ liệu đa nguồn:** Tự động thu thập, làm sạch, chuẩn hóa và kiểm định chất lượng dữ liệu từ 5 nhóm nguồn công khai (UN Comtrade, ITC Trade Map, Google Trends, Amazon & Etsy, Website các nhà sản xuất gốm sứ Việt Nam) với tổng cộng hơn **37.200 bản ghi sạch**.
2. **Phân tích quy mô, xu hướng và tiềm năng thị trường nhập khẩu:** Tổng hợp kim ngạch nhập khẩu (USD, FOB, CIF), sản lượng (tấn/kg), tốc độ tăng trưởng YoY, tốc độ tăng trưởng kép CAGR (2019–2023), thị phần gốm sứ Việt Nam so với các quốc gia đối thủ và xếp hạng tiềm năng **224 quốc gia/vùng lãnh thổ**.
3. **Phân tích chuyên sâu thị hiếu tiêu dùng theo từng quốc gia:** Thống kê và so sánh mức độ ưa chuộng tại 8 thị trường trọng điểm (`US`, `JP`, `DE`, `FR`, `GB`, `KR`, `AU`, `CA`) trên 5 nhóm thuộc tính sản phẩm: Dòng sản phẩm (HS 6911, 6912, 6913), Màu sắc, Hình dạng, Chất liệu, Phong cách thiết kế và Phân khúc giá bán lẻ.
4. **Ứng dụng AI/NLP phân tích đánh giá khách hàng quốc tế:** Tự động phân loại cảm xúc đánh giá (Tích cực, Trung lập, Tiêu cực) và trích xuất 5 nhóm khía cạnh sản phẩm được khen ngợi hoặc phàn nàn (*Độ bền men, Đóng gói & Vận chuyển, Thiết kế & Màu sắc, Chịu nhiệt/Máy rửa bát, Giá trị so với giá bán*) để cảnh báo sớm rủi ro chất lượng.
5. **Quản trị dữ liệu tập trung và kết nối nguồn cung nội địa:** Lưu trữ đồng bộ trên hệ quản trị CSDL **PostgreSQL (`ceramic_bi_db`)** gồm 13 bảng OLTP ERD và 8 bảng OLAP Star Schema; quản lý năng lực cung ứng, thời gian giao hàng (Lead Time), MOQ, giá nhập và tự động chấm điểm mức độ phù hợp thị trường (`Market Fit %`) cho từng sản phẩm nội địa.
6. **Trực quan hóa BI và hỗ trợ ra quyết định đặt hàng (DSS):** Xây dựng ứng dụng Web cung cấp 4 Dashboard BI chuyên sâu và Module DSS tự động gợi ý danh mục sản phẩm, nhà cung cấp và phân bổ số lượng đặt hàng tham khảo theo ngân sách và chiến lược kinh doanh.

---

## 3. Các Công Nghệ Được Sử Dụng (Technology Stack)

| Tầng Kiến Trúc | Công Nghệ / Thư Viện | Vai Trò & Ứng Dụng Trong Dự Án |
| :--- | :--- | :--- |
| **Thu thập & Xử lý dữ liệu (ETL Pipeline)** | Python 3.10+, Pandas, Requests, BeautifulSoup4 | Thu thập dữ liệu thương mại, xu hướng tìm kiếm, sản phẩm TMĐT và nhà cung cấp; chuẩn hóa schema, khử trùng lặp, kiểm định chất lượng (`QualityValidator`) và cách ly lỗi (`Quarantine`). |
| **Cơ sở dữ liệu & Kho dữ liệu (DB / DW)** | PostgreSQL 15+ (`ceramic_bi_db`), `psycopg2-binary`, SQL DDL | Lưu trữ dữ liệu tập trung trên **21 bảng**: 13 bảng quan hệ OLTP chuẩn 3NF (ERD) và 8 bảng kho dữ liệu đa chiều OLAP Star Schema (5 bảng `dim_*` và 3 bảng `fact_*`). |
| **Trí tuệ nhân tạo & Xử lý ngôn ngữ (AI/NLP)** | Scikit-learn, TF-IDF (1–2 ngram), `CalibratedLinearSVC`, Joblib | Huấn luyện và đánh giá mô hình phân loại cảm xúc 3 lớp qua Stratified 5-Fold CV (đạt Accuracy **97.90%**, Macro-F1 **97.93%**) kết hợp bộ trích xuất khía cạnh khen/chê ABSA. |
| **Backend REST API** | FastAPI, Pydantic v2, Uvicorn ASGI | Cung cấp 16 REST API endpoints truy vấn trực tiếp từ PostgreSQL, thực hiện suy luận AI/NLP thời gian thực, xử lý CRUD sản phẩm nội địa và lưu kế hoạch đặt hàng xuất khẩu. |
| **Giao diện Frontend & Trực quan hóa BI** | React 19, TypeScript, Vite 6, Tailwind CSS 4, Lucide Icons, SVG Charts | Xây dựng giao diện SPA hiện đại gồm 4 Dashboard BI tương tác, biểu đồ đa trục, ma trận Heatmap, Module mô phỏng quyết định đặt hàng (DSS) và trình xem trực tiếp dữ liệu 21 bảng CSDL. |
| **Kiểm thử & Quản lý chất lượng mã nguồn** | Pytest, FastAPI TestClient, TypeScript Compiler (`tsc`), Git | Bộ **464 bài kiểm thử tự động** (Unit & Integration Tests) kiểm tra toàn bộ luồng ETL, mô hình AI/NLP và các endpoints Backend kết nối PostgreSQL. |

---

## 4. Cấu Trúc Thư Mục Dự Án

```text
nhom06-65httt/
├── danhsachnhom.md                     # Thông tin thành viên, phân công nhiệm vụ và hướng dẫn nhanh
├── README.md                           # Tài liệu README định dạng Markdown hiển thị trên GitHub
├── pyrefly.toml                        # Cấu hình công cụ kiểm tra kiểu tĩnh cho Python
├── data/                               # Kho lưu trữ dữ liệu qua các giai đoạn của ETL Pipeline
│   ├── incoming/                       # Dữ liệu CSV xu hướng tìm kiếm Google Trends đầu vào
│   ├── raw/                            # Dữ liệu thô thu thập từ 8 nguồn công khai
│   ├── processed/                      # Dữ liệu JSONL đã làm sạch và chuẩn hóa
│   ├── quarantine/                     # Các bản ghi không đạt kiểm định chất lượng bị cách ly
│   └── integrated/                     # Bộ 12 file CSV sạch tích hợp (37.216 bản ghi) sẵn sàng nạp CSDL
├── docs/                               # Thư mục chứa toàn bộ tài liệu đặc tả, báo cáo và README
│   ├── README.docx                     # Tài liệu giới thiệu tổng quan & hướng dẫn triển khai dự án (Word)
│   ├── README.md                       # Bản Markdown của tài liệu giới thiệu tổng quan dự án
│   ├── BÁO CÁO ĐỀ CƯƠNG BTL HỆ THỐNG KINH DOANH THÔNG MINH.pdf
│   ├── BÁO CÁO BTL HỆ THỐNG KINH DOANH THÔNG MINH.docx
│   ├── PHÂN TÍCH YÊU CẦU NGHIỆP VỤ.md
│   ├── TÀI LIỆU THU THẬP VÀ XỬ LÝ DỮ LIỆU.md
│   ├── ĐẶC TẢ TỪ ĐIỂN DỮ LIỆU.md
│   ├── thiet_ke_erd.md                 # Đặc tả mô hình dữ liệu quan hệ OLTP ERD (13 bảng)
│   ├── thiet_ke_star_schema.md         # Đặc tả mô hình kho dữ liệu OLAP Star Schema (8 bảng)
│   ├── bao_cao_phan_tich_thi_truong_va_thi_hieu.md
│   ├── danh_gia_mo_hinh_ai_nlp.md
│   ├── huong_dan_cai_dat_CSDL.md
│   └── images/                         # Sơ đồ thiết kế erd_diagram.jpg & star_schema.png
└── src/                                # Thư mục chứa toàn bộ mã nguồn của hệ thống
    ├── conftest.py                     # Cấu hình đường dẫn tự động cho bộ kiểm thử Pytest
    ├── database/                       # Các script SQL khởi tạo CSDL PostgreSQL (ceramic_bi_db)
    │   ├── 01_init_oltp_erd_schema.sql # Tạo 13 bảng OLTP ERD chuẩn 3NF, ràng buộc & chỉ mục
    │   └── 02_init_olap_star_schema.sql# Tạo 8 bảng OLAP Star Schema (5 bảng dim_* & 3 bảng fact_*)
    ├── etl/                            # Phân hệ 1: Thu thập, làm sạch, tích hợp dữ liệu & nạp CSDL
    │   ├── pipeline.py                 # Điều phối toàn bộ luồng ETL từ raw -> processed / quarantine
    │   ├── integrated_dataset_exporter.py # Kết xuất bộ dữ liệu tích hợp chuẩn 3NF ra data/integrated/
    │   ├── db_loader.py                # Công cụ tự động tạo CSDL và nạp dữ liệu vào 21 bảng PostgreSQL
    │   └── tests/                      # Bộ kiểm thử đơn vị và tích hợp cho phân hệ ETL
    ├── ai_nlp/                         # Phân hệ 2: Phân tích thị trường, thị hiếu & mô hình AI/NLP
    │   ├── config.py & db_connector.py # Kết nối đọc/ghi 2 chiều với PostgreSQL ceramic_bi_db
    │   ├── market_analysis.py          # Phân tích kim ngạch, YoY, CAGR, xếp hạng tiềm năng 224 quốc gia
    │   ├── trend_analysis.py           # Phân tích Google Trends 52 tuần, mùa vụ & từ khóa bứt phá
    │   ├── taste_analysis.py           # Phân tích thị hiếu 5 nhóm thuộc tính, công năng & phân khúc giá
    │   ├── sentiment_model.py          # Mô hình CalibratedLinearSVC phân loại cảm xúc đánh giá
    │   ├── aspect_extractor.py         # Bộ trích xuất khía cạnh khen/chê ABSA (5 nhóm khía cạnh)
    │   ├── run_pipeline.py             # Script chạy toàn bộ phân tích & đồng bộ kết quả xuống PostgreSQL
    │   ├── models/ & outputs/          # Lưu trữ file mô hình (.joblib), metrics đánh giá & kết quả phân tích
    │   └── tests/                      # Bộ kiểm thử tự động cho phân hệ AI/NLP
    ├── backend/                        # Phân hệ 3: FastAPI Backend Server kết nối PostgreSQL & Frontend
    │   ├── config.py                   # Cấu hình kết nối PostgreSQL từ biến môi trường / .env
    │   ├── database.py                 # Quản lý kết nối, thực thi truy vấn SQL trực tiếp trên 21 bảng
    │   ├── schemas.py                  # Định nghĩa Pydantic schemas cho toàn bộ request/response
    │   ├── services.py                 # Xử lý nghiệp vụ 4 Dashboard BI, suy luận AI/NLP & thuật toán DSS
    │   ├── app.py & __main__.py        # Khởi tạo ứng dụng FastAPI và định nghĩa 16 REST API endpoints
    │   └── tests/test_backend_api.py   # Kiểm thử tự động toàn bộ REST API trên dữ liệu PostgreSQL
    └── frontend/                       # Phân hệ 4: Giao diện Web Dashboard BI & Hỗ trợ quyết định (React)
        ├── package.json & vite.config.ts # Cấu hình dự án React + TypeScript + Vite + Proxy /api
        └── src/
            ├── App.tsx                 # Khung ứng dụng chính & Dashboard 1 (Tổng quan thị trường)
            ├── services/api.ts         # Tầng giao tiếp HTTP REST API với FastAPI Backend
            ├── data/                   # Định nghĩa TypeScript interfaces & hàm tính toán chỉ số động
            └── components/             # Các component biểu đồ, Dashboard 2, 3, 4, Module DSS & Modal CSDL
```

---

## 5. Các Chức Năng Chính Của Hệ Thống

### 5.1. Phân hệ Thu thập, Chuẩn hóa và Tích hợp Dữ liệu Đa nguồn (ETL)
- **Tích hợp 8 nguồn dữ liệu thực tế:** Thu thập dữ liệu xuất nhập khẩu gốm sứ (mã HS 6911, 6912, 6913, 6914) từ UN Comtrade và ITC Trade Map; dữ liệu xu hướng tìm kiếm 52 tuần và từ khóa thịnh hành từ Google Trends; dữ liệu sản phẩm và đánh giá khách hàng từ Amazon và Etsy; dữ liệu danh mục sản phẩm và năng lực cung ứng từ Minh Long I, Gốm Bát Tràng và Thế Giới Gốm.
- **Kiểm định chất lượng & Cách ly lỗi tự động:** Chuẩn hóa tiền tệ (VND/USD), trọng lượng (kg/tấn), mã quốc gia ISO-3/ISO-2, trích xuất thuộc tính sản phẩm và cô lập các bản ghi lỗi vào `data/quarantine/` kèm nhật ký kiểm toán.

### 5.2. Phân hệ Cơ sở dữ liệu Quan hệ & Kho dữ liệu Đa chiều trên PostgreSQL
- **Mô hình OLTP ERD chuẩn 3NF (13 bảng):** `countries`, `market_regions`, `product_categories`, `trade_statistics`, `search_trends`, `trending_keywords`, `market_products`, `customers`, `product_reviews`, `review_aspects`, `suppliers`, `supplier_products`, `order_recommendations`.
- **Mô hình Kho dữ liệu OLAP Star Schema (8 bảng):** 5 bảng chiều (`dim_time`, `dim_market`, `dim_product`, `dim_supplier`, `dim_sentiment_aspect`) và 3 bảng sự kiện (`fact_market_demand`, `fact_customer_review`, `fact_supplier_recommendation`).

### 5.3. Phân hệ Phân tích Thị hiếu & Mô hình AI/NLP
- **Phân loại cảm xúc đánh giá (Sentiment Analysis):** Tiền xử lý văn bản bảo toàn cấu trúc phủ định kết hợp TF-IDF và mô hình `CalibratedLinearSVC`, đạt **Accuracy 97.90%** và **Macro-F1 97.93%** trên tập kiểm thử.
- **Trích xuất khía cạnh khen/chê (ABSA):** Bóc tách chi tiết từng câu nhận xét vào 5 nhóm khía cạnh (*Độ bền men, Đóng gói & Vận chuyển, Thiết kế & Màu sắc, Chịu nhiệt & Máy rửa bát, Giá trị so với giá bán*).
- **Kiểm thử mô hình trực tiếp (Live Inference):** Cho phép người dùng nhập nhận xét tiếng Anh mới ngay trên giao diện Web để dự đoán nhãn cảm xúc, độ tự tin (%) và các khía cạnh ABSA.

### 5.4. Hệ thống 4 Dashboard BI & Module Hỗ trợ Ra quyết định (DSS)
- **Dashboard 1 – Tổng quan thị trường:** Lọc đa chiều theo Năm thực tế (`2019–2023`), Quý, Nhóm sản phẩm (HS) và Quốc gia; hiển thị 4 thẻ KPI, biểu đồ xu hướng nhập khẩu & tăng trưởng YoY, biểu đồ Donut thị phần, Ma trận định vị thị trường (Quy mô × Tăng trưởng), bảng đối thủ cạnh tranh nguồn cung, bảng xếp hạng chi tiết và Drawer hồ sơ quốc gia.
- **Dashboard 2 – Phân tích thị hiếu:** Lọc theo Thị trường, Nhóm sản phẩm và Sàn TMĐT (Amazon / Etsy); thống kê tỷ trọng Màu sắc, Phong cách, Hình dạng, Chất liệu, Phân khúc giá bán lẻ (USD); Ma trận Heatmap (%) so sánh thị hiếu giữa 8 quốc gia và bảng tổ hợp thuộc tính sản phẩm phổ biến.
- **Dashboard 3 – Phân tích khách hàng (AI/NLP):** Hiển thị điểm đánh giá và tỷ lệ 3 lớp cảm xúc theo từng quốc gia; bảng chỉ số đánh giá mô hình AI/NLP trên tập kiểm thử; biểu đồ thanh phân kỳ (Diverging Bar) Khen ngợi vs Phàn nàn trên 5 khía cạnh ABSA; khung kiểm thử AI/NLP trực tiếp và danh sách đánh giá thực tế từ CSDL.
- **Dashboard 4 – Sản phẩm & Nhà cung cấp:** Quản lý hồ sơ năng lực 3 nhà sản xuất nội địa (`Công ty TNHH Minh Long I`, `Gốm Bát Tràng`, `Thế Giới Gốm`); tự động tính điểm phù hợp thị trường (`Market Fit %`) và hỗ trợ **Thêm mới, Chỉnh sửa, Xóa sản phẩm (CRUD)** đồng bộ trực tiếp xuống PostgreSQL.
- **Module 5 (DSS) – Đề xuất đặt hàng xuất khẩu:** Thiết lập Thị trường mục tiêu, Quý đặt hàng, Ngân sách (USD) và 4 Chiến lược ưu tiên; tự động chấm điểm DSS, phân bổ ngân sách, gợi ý số lượng đặt hàng (tuân thủ MOQ & công suất tháng), hỗ trợ **Lưu kế hoạch trực tiếp vào bảng `order_recommendations` trong PostgreSQL** và xuất phiếu đặt hàng CSV.
- **Cửa sổ CSDL & Schema:** Theo dõi trạng thái kết nối PostgreSQL (`ceramic_bi_db`), số lượng dòng thực tế và xem mẫu dữ liệu trực tiếp (Live Table Preview) của toàn bộ 21 bảng.

---

## 6. Hướng Dẫn Triển Khai Và Sử Dụng Hệ Thống

### 6.1. Yêu cầu hệ thống (Prerequisites)
- **Hệ điều hành:** Windows 10/11 (64-bit), macOS hoặc Linux (Ubuntu 22.04+)
- **Python:** Phiên bản >= 3.10 (đã cài đặt `pip`)
- **Node.js & npm:** Phiên bản >= 18.x
- **Hệ quản trị CSDL:** PostgreSQL >= 15 (đang chạy dịch vụ tại cổng mặc định `5432`)

### 6.2. Các bước cài đặt và triển khai hệ thống

#### Bước 1: Cài đặt các thư viện phụ thuộc cho Backend, AI/NLP và Frontend
```powershell
py -m pip install -r nhom06-65httt/src/ai_nlp/requirements.txt
py -m pip install -r nhom06-65httt/src/backend/requirements.txt

cd nhom06-65httt/src/frontend
npm install
```

#### Bước 2: Cấu hình thông số kết nối PostgreSQL (`.env`)
Tạo hoặc cập nhật tệp `.env` trong `nhom06-65httt/src/backend/.env` và `nhom06-65httt/src/ai_nlp/.env`:
```env
DB_HOST=localhost
DB_PORT=5432
DB_NAME=ceramic_bi_db
DB_USER=postgres
DB_PASSWORD=MAT_KHAU_POSTGRES_CUA_BAN
DB_SCHEMA=public

API_HOST=0.0.0.0
API_PORT=8000
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

#### Bước 3: Khởi tạo CSDL PostgreSQL (`ceramic_bi_db`) và nạp dữ liệu sạch vào 21 bảng
```powershell
cd nhom06-65httt
py src/etl/integrated_dataset_exporter.py
py src/etl/db_loader.py --password "MAT_KHAU_POSTGRES_CUA_BAN"
```

#### Bước 4: Chạy Pipeline AI/NLP và đồng bộ kết quả xuống PostgreSQL
```powershell
cd nhom06-65httt
py -m src.ai_nlp.run_pipeline --source db --save-db
```

#### Bước 5: Khởi chạy FastAPI Backend Server và Giao diện React Frontend
```powershell
# [Terminal 1] Khởi chạy FastAPI Backend Server (http://127.0.0.1:8000)
cd nhom06-65httt
py -m src.backend --host 127.0.0.1 --port 8000 --reload

# [Terminal 2] Khởi chạy Giao diện Web React Frontend (http://127.0.0.1:5173)
cd nhom06-65httt/src/frontend
npm run dev -- --host 127.0.0.1 --port 5173
```
- **Địa chỉ truy cập Website BI & DSS:** http://127.0.0.1:5173/ (hoặc http://localhost:5173/)
- **Tài liệu REST API tương tác (Swagger UI):** http://127.0.0.1:8000/docs
- **Endpoint kiểm tra sức khỏe hệ thống & CSDL:** http://127.0.0.1:8000/api/health

### 6.3. Hướng dẫn chạy kiểm thử tự động & đóng gói Production
```powershell
# 1. Chạy toàn bộ 464 bài kiểm thử tự động (ETL, AI/NLP, FastAPI Backend + PostgreSQL)
cd nhom06-65httt
py -m pytest -q -p no:cacheprovider src

# 2. Kiểm tra kiểu tĩnh TypeScript và đóng gói bản Production cho Frontend
cd nhom06-65httt/src/frontend
npm run build
```
