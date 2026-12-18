# TV4 – Hệ thống Dashboard Phân tích Kinh doanh Thông minh (BI)

Người thực hiện: Lê Duy Khánh – Nhóm 09, 65HTTT  
Vai trò: BI & Visualization Developer | Hạn hoàn thành: Hết ngày 29/11/2026

---

## 1. Cài đặt môi trường
Đứng tại thư mục `src/` và chạy:
```bash
pip install -r bi/requirements.txt
```

---

## 2. Chạy lại từ đầu & Kiểm thử tự động (Replication & Testing)
Đứng tại thư mục `src/`:
```bash
# 1. Sinh lại toàn bộ 5 biểu đồ đồ họa độ nét cao và file kiểm toán dữ liệu JSON:
python bi/generate_bi_assets.py

# 2. Sinh lại tệp Báo cáo nghiệm thu Word (.docx):
python bi/build_word_report.py

# 3. Chạy bộ kiểm thử tự động toàn diện (6/6 bài test):
python bi/test_bi_system.py
```

---

## 3. Xem trước Dashboard tương tác (Preview)
* **Cách 1 (Mở bằng trình duyệt - Offline, không cần cài đặt):**  
  Nhấp đúp chuột vào tệp [`bi/dashboard_preview.html`](dashboard_preview.html) để mở trên trình duyệt web.
* **Cách 2 (Mở bằng Streamlit):**
  ```bash
  streamlit run bi/dashboard_streamlit.py
  ```

---

## 4. Dựng môi trường Apache Superset bằng Docker
Đề cương hiện ghi Power BI; phần BI được triển khai bằng Apache Superset. Đây là khác biệt công nghệ so với đề cương, cần được nhóm xác nhận trước khi nộp. Cấu hình Docker Compose chuẩn bị Superset và PostgreSQL như sau:
```bash
docker-compose -f bi/docker-compose-superset.yml up -d
```
* Truy cập giao diện Superset tại: `http://localhost:8088` (Tài khoản mặc định: `admin` / `admin`).
* Nạp tệp cấu hình Dashboard: Vào menu **Settings** $\rightarrow$ **Import Dashboards** $\rightarrow$ Chọn tệp `bi/dashboard_export_superset.json`.

---

## 5. Bàn giao cho TV5 (Web App Developer & System Integrator)
Thành viên 5 có thể tích hợp trực tiếp phần Dashboard BI vào Web App chính của nhóm theo một trong hai cách:

### Cách 5.1: Nhúng module Streamlit có sẵn
```python
import sys
sys.path.append("src/bi")
from dashboard_streamlit import render_bi_dashboard

# Trong trang Dashboard của Streamlit app:
render_bi_dashboard()
```

### Cách 5.2: Nhúng mã HTML Dashboard bằng Streamlit Components
```python
import streamlit.components.v1 as components

with open("src/bi/dashboard_preview.html", "r", encoding="utf-8") as f:
    html_content = f.read()

components.html(html_content, height=1200, scrolling=True)
```

---

## 6. Danh mục tệp chính trong thư mục `bi/`

| Tệp tin | Vai trò / Nội dung |
| :--- | :--- |
| `bi/bi_queries.sql` | Toàn bộ câu lệnh SQL cho 4 trang Dashboard và các truy vấn đối soát dữ liệu CSDL. |
| `bi/dashboard_export_superset.json` | Tệp xuất cấu hình metadata chuẩn của Apache Superset (OpenAPI schema). |
| `bi/BI_DECISION_GUIDE.md` | Tài liệu hướng dẫn giải thích ý nghĩa các chỉ số và quy trình ra quyết định. |
| `bi/dashboard_preview.html` | Ứng dụng Web Dashboard BI tương tác offline phục vụ nghiệm thu. |
| `bi/dashboard_streamlit.py` | Module giao diện Streamlit bàn giao cho TV5 tích hợp vào Web App chính. |
| `bi/docker-compose-superset.yml` | Cấu hình Docker Compose dựng Superset và PostgreSQL cho phương án triển khai hiện tại. |
| `bi/generate_bi_assets.py` | Script Python tự động tính toán số liệu và vẽ 5 biểu đồ đồ họa độ nét cao. |
| `bi/build_word_report.py` | Script Python biên soạn và định dạng tự động báo cáo Word `.docx`. |
| `bi/test_bi_system.py` | Bộ kiểm thử tự động kiểm tra tính toàn vẹn 6 tiêu chuẩn kỹ thuật của hệ thống. |
| `bi/requirements.txt` | Danh mục các thư viện phụ thuộc phục vụ phần việc của TV4. |
