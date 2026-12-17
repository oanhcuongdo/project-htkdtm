# Dấu vết nguồn cho ba mẫu tỷ giá Vietcombank trong biên bản cũ

**Lần rà soát:** 14/12/2026 (Asia/Ho_Chi_Minh)  
**Mức chứng cứ:** có bản ghi nội bộ và liên kết nguồn chính thức; thiếu raw XML gốc nên chưa đạt kiểm chứng độc lập/cryptographic của đúng snapshot lịch sử.

## Ba quan sát được ghi lại

| ID bảng | Trường XML được ghi trong biên bản | Thời điểm hiệu lực được ghi | Giá trị | Đơn vị |
| --- | --- | --- | ---: | --- |
| S18 | USD `Buy` — mua tiền mặt | 2026-11-28 00:58:28 ICT | 25.620 | VND/USD |
| S19 | USD `Transfer` — mua chuyển khoản | 2026-11-28 00:58:28 ICT | 25.650 | VND/USD |
| S20 | USD `Sell` — bán | 2026-11-28 00:58:28 ICT | 26.030 | VND/USD |

## Chuỗi nguồn và giới hạn

1. **Bản ghi gần nguồn nhất còn trong workspace:** [docs/kiem-chung-ico.md](kiem-chung-ico.md#nguồn-và-ý-nghĩa-dữ-liệu), mục “Nguồn và ý nghĩa dữ liệu”, ghi rằng XML Vietcombank đã được tải/đọc, có `DateTime` và ba trường USD trên. SHA-256 của chính tệp ghi nhận hiện lưu trong workspace là `1BC3B1D3324E8D056A3AEFAE9C121A356D447574174AFC2FC6B848BFB631BC1C`. Hash này định danh bản ghi nội bộ, **không phải hash XML nguồn**.
2. **Điểm nguồn chính thức:** [Trang tỷ giá Vietcombank](https://www.vietcombank.com.vn/vi-VN/KHCN/Cong-cu-Tien-ich/Ty-gia) · [XML tỷ giá](https://portal.vietcombank.com.vn/Usercontrols/TVPortal.TyGia/pXML.aspx?b=10). XML endpoint hiện là URL nguồn được cấu hình trong collector; liên kết hiện tại tự nó không chứng minh nội dung lịch sử ngày 28/11.
3. **Đối chiếu tên trường/parser:** [kiểm thử parser VCB](../src/backend/market/tests/test_vcb.py) ánh xạ `Buy` → `cash_buy`, `Transfer` → `transfer_buy`, `Sell` → `sell`. Fixture kiểm thử là dữ liệu mẫu kỹ thuật, không được dùng làm bằng chứng gốc cho ba giá lịch sử.
4. **Đối chiếu CSDL:** các truy vấn [đối chiếu 20 mẫu](../src/database/doi-chieu-20-mau-gia-fx.sql) và [đối chiếu FX Vietcombank](../src/database/doi-chieu-ty-gia-vcb.sql) đã được chuẩn bị. Lần rà soát này không đọc được PostgreSQL: Docker Engine không khởi động được và cổng localhost:5432 không lắng nghe. Vì vậy chưa xác nhận row ID, run ID, raw document, giá trị hoặc thời điểm trong CSDL.

## Trạng thái minh chứng

- **Có:** ba giá, ba loại tỷ giá, thời điểm ICT, VND/USD, URL trang/XML chính thức, vị trí bản ghi nội bộ và SHA-256 của tệp ghi nhận nội bộ.
- **Thiếu:** payload XML nguyên gốc của lần 28/11, kích thước/hash của payload đó, headers/HTTP response của lần tải lịch sử, và row/run/raw_document tương ứng trong PostgreSQL.
- **Cách diễn giải:** S18–S20 là mẫu **có provenance gián tiếp qua biên bản**, không gắn nhãn “raw đã xác minh” hoặc “đã khớp hệ thống”. Muốn nâng mức, cần khôi phục raw/SQL evidence lưu cùng run gốc; XML endpoint hiện tại chỉ có thể chứng minh một snapshot mới, không thay cho snapshot 28/11.
