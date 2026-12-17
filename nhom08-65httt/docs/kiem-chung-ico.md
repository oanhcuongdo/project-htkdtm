# Kiểm chứng luồng giá ICO

Kiểm tra ngày 28/11/2026 theo giờ Việt Nam trên Windows với Python 3.13.9, Django 5.2.19, Wagtail 7.4.4, DRF 3.18.3 và PostgreSQL 17.11 chạy cục bộ. Dùng nguồn HTTPS thật và một CSDL PostgreSQL kiểm thử riêng.

## Bổ sung lịch sử ba tháng — 29/11/2026

Trước khi nạp, CSDL Compose cục bộ có 22 ngày của tháng 10 và 19 ngày của tháng 11, chưa có tháng 9. Đã thêm tùy chọn `collect_ico --months 3`, chạy theo thứ tự tháng 9, tháng 10, rồi PDF hiện hành tháng 11. Mỗi PDF được kiểm tra đúng tháng trong tiêu đề trước khi ghi dữ liệu.

| Tháng | PDF ICO | Ngày nguồn có đủ 5 giá | Parser hợp lệ / bị loại | Giá mới / sửa / giữ nguyên |
| --- | --- | ---: | ---: | ---: |
| 2026-09 | [PDF tháng 9](https://ico.org/documents/prices/I-CIP_09.2026.pdf) | 22 | 22 / 0 | 110 / 0 / 0 |
| 2026-10 | [PDF tháng 10](https://ico.org/documents/prices/I-CIP_10.2026.pdf) | 22 | 22 / 0 | 0 / 0 / 110 |
| 2026-11 | [PDF hiện hành](https://ico.org/documents/I-CIP.pdf) | 19 | 19 / 0 | 0 / 0 / 95 |

Đối chiếu trực tiếp văn bản trong PDF ICO cho cùng số ngày: tháng 9 có 22 ngày, tháng 10 có 22 ngày, tháng 11 có 19 ngày đến 26/11. Parser trả đúng 22/22/19 ngày và không có dòng bị loại. SQL sau nạp xác nhận 63 ngày hiệu lực từ 01/09 đến 26/11, đủ 5 chuỗi mỗi ngày và tổng 315 quan sát hiện hành. Các ngày 27 và 30/11 trên PDF hiện hành chưa có giá nên được bỏ qua.

Lượt nạp tạo run 6–8 và cả ba nhận HTTP 200. Run tháng 9 thêm 110 giá; tháng 10 giữ nguyên 110; tháng 11 giữ nguyên 95. CSDL hiện có ba PDF raw ICO tương ứng tháng 9–11. Kiểm tra này dùng CSDL Compose cục bộ `cafeflow-nhom08`; các preview demo dùng CSDL khác và không bị thay đổi.

## Rà soát lại bộ ba tháng và mẫu đối chiếu — 16/12/2026

Đối chiếu lại PDF archive ICO hiện có cho thấy bộ số **315** trong lượt 29/11 là đúng với snapshot lúc đó, nhưng đã cũ so với nguồn hiện tại. PDF tháng 11 nay có thêm ngày 27 và 30/11. Đếm ngày có đủ năm chuỗi trong PDF chính thức: tháng 9 **22 ngày**, tháng 10 **22 ngày**, tháng 11 **21 ngày**; tổng hiện tại là **65 ngày / 325 giá**. Phần tăng so với 315 là 10 giá của hai ngày 27 và 30/11, không phải thiếu một chuỗi trong 63 ngày cũ. [PDF tháng 9](https://ico.org/documents/prices/I-CIP_09.2026.pdf) · [PDF tháng 10](https://ico.org/documents/prices/I-CIP_10.2026.pdf) · [PDF tháng 11](https://ico.org/documents/prices/I-CIP_11.2026.pdf)

Đối chiếu nguồn cho 17 mẫu ICO S01–S17 trong bảng 20 mẫu: S01–S15 khớp các giá ngày 26, 27 và 30/11 trong PDF tháng 11; S16–S17 khớp giá ngày 10/12 trong PDF hiện hành. Đây chỉ xác nhận mẫu với tài liệu nguồn. Năm mẫu S16–S20 vẫn là các mẫu **chưa tìm thấy trong DB BI tháng 11** theo lượt SQL CF-005B ngày 14/12: S16–S17 là ICO ngày 10/12, còn S18–S20 là VCB ngày 28/11. Lượt này không xác nhận đủ 325 giá trong PostgreSQL vì Docker Engine không chạy được; chưa chạy lại collector hoặc thay đổi dữ liệu CSDL.

| Mẫu | Giá trị kỳ vọng | Đối chiếu nguồn | DB BI tháng 11 (SQL 14/12) |
| --- | --- | --- | --- |
| S16 · ICO I-CIP, 10/12 | 242,55 US cents/lb | Khớp PDF ICO hiện hành | `NOT_FOUND` |
| S17 · ICO Robustas, 10/12 | 135,76 US cents/lb | Khớp PDF ICO hiện hành | `NOT_FOUND` |
| S18 · VCB USD mua tiền mặt, 28/11 00:58:28 ICT | 25.620 VND/USD | Biên bản cũ; thiếu XML gốc/hash | `NOT_FOUND` |
| S19 · VCB USD mua chuyển khoản, 28/11 00:58:28 ICT | 25.650 VND/USD | Biên bản cũ; thiếu XML gốc/hash | `NOT_FOUND` |
| S20 · VCB USD bán, 28/11 00:58:28 ICT | 26.030 VND/USD | Biên bản cũ; thiếu XML gốc/hash | `NOT_FOUND` |

Ba mẫu VCB S18–S20 vẫn chỉ có provenance gián tiếp từ biên bản ngày 28/11, thiếu raw XML và chưa xác nhận row/run/raw trong CSDL. Rà soát quyền nguồn ngày 16/12 tiếp tục đánh dấu VCB là `BLOCKED` đối với nạp/lưu lịch sử; giá nội địa Giacaphe cũng `BLOCKED` do chưa có căn cứ crawl/lưu/tái công bố. Vì vậy bảng hiện có **0 mẫu giá nội địa**. Năm mẫu S16–S20 nói trên là thiếu đối chiếu với DB BI tháng 11; không thể dùng snapshot ICO tháng 12 hoặc tỷ giá VCB hiện thời để thay mẫu lịch sử. [Provenance VCB](provenance-vcb-mau-cu.md) · [Rà soát quyền nguồn](khao-sat-nguon-du-lieu-va-quyen-ai.md)

## Kiểm tra URL archive tháng 11 — 29/11/2026

GET trực tiếp xác nhận `https://ico.org/documents/prices/I-CIP_11.2026.pdf` trả **404** (`text/html`), còn `https://ico.org/documents/I-CIP.pdf` trả **200** (`application/pdf`) và có tiêu đề “ICO Indicator Prices - November 2026”. Đối chứng archive tháng 10 `I-CIP_10.2026.pdf` trả 200. Trang [Public Market Information của ICO](https://ico.org/resources/public-market-information/) cũng tách “Current Month of I-CIP” khỏi danh sách “Previous Months of I-CIP”, bắt đầu bằng October 2026. Vì vậy 404 xảy ra do tháng 11 là tháng hiện tại và chưa có PDF archive riêng, không phải lỗi parser.

Đã sửa cả `collect_ico --month 2026-11` và endpoint n8n để dùng `I-CIP.pdf` cho tháng hiện tại; các tháng trước tiếp tục dùng archive, tháng tương lai bị từ chối trước khi gọi nguồn. Kiểm thử toàn bộ sau sửa: 100/100 đạt.

## Nguồn và ý nghĩa dữ liệu

| Nguồn | Kiểm tra và cách sử dụng |
| --- | --- |
| ICO | Trang công bố dẫn đến PDF hiện tại và kho tháng trước. Collector đã tải trực tiếp ba PDF tháng 9–11, đọc năm chuỗi chỉ báo theo ngày, đơn vị US cents/lb. Ngày không có giá trong PDF hiện hành được bỏ qua. [Trang công bố ICO](https://ico.org/resources/public-market-information/) · [PDF hiện tại](https://ico.org/documents/I-CIP.pdf) · [PDF tháng 10](https://ico.org/documents/prices/I-CIP_10.2026.pdf) · [PDF tháng 9](https://ico.org/documents/prices/I-CIP_09.2026.pdf) |
| Giacaphe | Trang bảng giá hiển thị giá nội địa VND/kg theo ngày 27/11 trong lần khảo sát. Khi tích hợp, lưu nội địa và kỳ hạn do Giacaphe công bố lại ở hai loại giá riêng; đối chiếu mã kỳ hạn, thị trường và giá/đơn vị ở từng dòng. [Bảng giá Giacaphe](https://giacaphe.com/gia-ca-phe-noi-dia/) |
| ICE | Đặc tả hợp đồng Robusta (RC) niêm yết USD/tấn. Tình trạng truy cập feed trực tiếp vẫn cần xác nhận. [Đặc tả ICE](https://www.ice.com/products/37089079/Robusta-Coffee-Futures) |
| Vietcombank | Tải và đọc XML trực tiếp, xác nhận trường `DateTime` và USD `Buy` / `Transfer` / `Sell`. Mẫu lúc 00:58:28 ngày 28/11 có lần lượt 25.620, 25.650 và 26.030 VND/USD. Chưa nạp FX vào CSDL. [Trang tỷ giá](https://www.vietcombank.com.vn/vi-VN/KHCN/Cong-cu-Tien-ich/Ty-gia) · [XML nguồn](https://portal.vietcombank.com.vn/Usercontrols/TVPortal.TyGia/pXML.aspx) |

Đợt này kiểm chứng khả năng tải và phân tích kỹ thuật. Nhóm còn phải chốt quyền lưu, hiển thị và tái phân phối theo từng nguồn, cũng như yêu cầu nguồn trực tiếp từ sàn với giảng viên. ICO công bố PDF và có kênh yêu cầu dữ liệu dạng bảng qua `stats@ico.org`. [Thông tin cung cấp dữ liệu ICO](https://ico.org/resources/public-market-information/)

## Kết quả theo lần chạy

| Run | Thời điểm thu thập UTC+07 | HTTP | Ngày có giá | Giá mới / sửa / giữ nguyên | Raw |
| --- | --- | --- | --- | --- | --- |
| 1, ICO tháng 11 | 28/11 01:11:06 | 200 | 19 | 95 / 0 / 0 | 1 |
| 2, nạp lặp tháng 11 | 28/11 01:11:10 | 200 | 19 | 0 / 0 / 95 | 1 |
| 3, ICO tháng 10 | 28/11 01:11:17 | 200 | 22 | 110 / 0 / 0 | 2 |
| 4, lỗi kết nối trong môi trường chặn HTTPS | chưa tải được | chưa nhận phản hồi | 0 | 0 / 0 / 0 | — |

- Raw 1 có 110.806 byte, SHA-256 `d275d4761c35ac7053ed8d695b52debfdc1a452df8ba83fd74c2546f4c4234a8`. Raw 2 có 115.523 byte, SHA-256 `90e03c0390d58cdccd4bac215f26f854cee75f8cf299c64bdf2298ae32cae56c`.
- PostgreSQL có 205 quan sát hiện hành, 2 PDF raw, 3 run thành công. Run 4 lưu lỗi kết nối và thời điểm kết thúc, giữ nguyên 205 quan sát. Hai PDF nguồn có 0 dòng bị loại. Khóa PostgreSQL chặn lần chạy chồng khi một session khác đang giữ khóa.
- API `/api/v1/prices/?series=robustas` trả HTTP 200, 41 quan sát và 25 quan sát trên trang đầu. Bản gần nhất có ID 95, ngày hiệu lực 26/11/2026, giá `140.2700`, loại `indicator`, run 1. Trang `/` qua HTTP cục bộ trả 200 và hiển thị cùng giá 140,27 cùng liên kết PDF. SQL trả cùng ngày, nguồn, giá và đơn vị. Kiểm tra thêm truy vấn rỗng và trang đăng nhập Wagtail qua Django test client.
- `pip check`, `manage.py check`, migration PostgreSQL, `makemigrations --check --dry-run` và [truy vấn đối chiếu](../src/database/kiem-tra-ico.sql) đều chạy thành công.

## Kiểm tra lại bằng Docker Compose

Ngày 28/11/2026, Docker Desktop chạy hai dịch vụ `web` và `db` với CSDL kiểm thử riêng. `docker compose config --quiet`, build image và migration đều qua. Trang và API trả HTTP 200 từ CSDL trống. Hai lần chạy `collect_ico --month 2026-10` cùng nhận HTTP 200. Lần đầu ghi 110 giá trong 22 ngày và lần sau giữ nguyên cả 110 giá với cùng tài liệu raw.

SQL, API và trang web khớp giá chỉ báo Robustas ngày 30/10/2026 là 156,84 US cents/lb. Sau `docker compose stop` và `docker compose start`, API vẫn trả 22 quan sát Robustas với cùng giá gần nhất và SHA-256. PostgreSQL gắn volume tại `/var/lib/postgresql/data` và dừng với mã 0. Container web kết thúc với mã 137, Docker ghi `OOMKilled=false`. Cần kiểm tra dừng web bằng tín hiệu kết thúc thông thường. Các container kiểm thử đã dừng và volume được giữ lại.

Còn chờ kiểm chứng bản sửa giá thực giữa hai lần tải, cách ly dòng lỗi có sẵn trong PDF ICO, quyền Admin/Analyst và lịch n8n. Lịch sử ba tháng đã có trong CSDL Compose cục bộ; cần nạp lại bằng `collect_ico --months 3` nếu dựng một volume PostgreSQL mới. Các mã R01–R17 vẫn chờ nghiệm thu theo tiêu chí tương ứng.
