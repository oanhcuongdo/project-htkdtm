# Nhật Ký Kiểm Thử An Toàn Mạng – Thành viên 5

**Người thực hiện:** Đặng Thị Thu Hương  
**Mã sinh viên:** 2351160527  
**Chức năng kiểm thử:** Tra cứu chuỗi URL bằng Streamlit  
**Ngày lập:** 29/11/2026  
**Mục tiêu:** Chứng minh luồng kiểm tra URL không gửi request ra ngoài.

## 1. Phạm vi

Kiểm thử bao phủ:

1. Giao diện nhập URL tại `src/web_app/app.py`.
2. Hàm suy luận `src/ml_url/predict.py`.
3. Module trích đặc trưng `src/ml_url/url_features.py`.
4. Luật danh sách đen/trắng được thực thi nội bộ bằng thao tác chuỗi.

## 2. Các kiểm soát đã thực hiện

| Kiểm soát | Kết quả mong đợi | Cách kiểm chứng |
|---|---|---|
| Không dùng HTTP request | Không phát hiện thư viện `requests` hoặc `urllib.request` | Quét AST Python |
| Không tạo socket | Không gọi `socket.socket`/`socket.create_connection` | Patch các hàm socket trong unittest |
| Không phân giải DNS | Không gọi `socket.getaddrinfo` | Patch hàm DNS trong unittest |
| Không truy cập URL đích | Không có điều hướng hoặc mở trình duyệt trong luồng phân tích | Review mã nguồn app và module ML |
| Không hiển thị link bấm được | URL đầu ra phải ở dạng `hxxp(s)://...[.]...` | Kiểm tra trường `url_hien_thi` |
| Không khẳng định chắc chắn | Kết quả chỉ mức nghi ngờ + khuyến cáo bổ sung | Review nội dung giao diện |

## 3. Quy trình chạy kiểm thử

Từ thư mục `src/`:

```powershell
python web_app/test_network_safety.py
```

Nếu hệ thống có Python 2–3 năm, cách tương thích cũng có thể dùng:

```powershell
python -m unittest web_app/test_network_safety.py
```

## 4. Tiêu chí nghiệm thu

- `0` ngoại lệ mạng xảy ra trong kiểm thử socket/DNS.
- `0` import thư viện HTTP/network trong các file tra cứu URL.
- `1` kết quả suy luận được tạo ra hoàn toàn offline.
- URL hiển thị đã được defang và không thể truy cập bằng cách bấm.

## 5. Ghi chú vận hành

Máy chủ Streamlit có thể phải mở cổng cục bộ để người dùng truy cập giao diện.
Cổng này chỉ phục vụ giao diện Web; nó không đồng nghĩa với việc ứng dụng gửi
HTTP request tới URL mà người dùng nhập để kiểm tra.

## 6. Kết quả thực nghiệm

Ngày 29/11/2026 đã chạy:

```text
python web_app/test_network_safety.py
```

Kết quả:

```text
Ran 2 tests
OK
```

- Kiểm thử suy luận mô hình ML: **Đạt**.
- Kiểm thử quét import mạng trong mã nguồn: **Đạt**.
- Luồng kiểm tra không phát sinh ngoại lệ socket/DNS trong bài test.
- Mô hình tải và trả kết quả bằng chuỗi URL offline trong môi trường Windows/Python 3.12.
