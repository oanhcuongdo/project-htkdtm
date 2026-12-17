# Nâng cấp và Tích hợp vận hành n8n (`1.106.3` → `1.123.110`)

## 1. Căn cứ bảo mật & Chọn phiên bản

- `n8nio/n8n:1.106.3` nằm trong dải ảnh hưởng **CVE-2026-21858** (CVSS 10.0, `< 1.121.0`) và **CVE-2025-68613** (CVSS 9.9, `0.211.0–1.120.4`). Các bản `1.122.0` và `1.123` đầu cũng còn advisory sandbox escape cuối 2026 (yêu cầu `>= 1.123.102` trên nhánh 1.x hoặc nhánh `2.x`/`3.x`).
- Chọn ghim **`n8nio/n8n:1.123.110`** (Digest `sha256:e51301cfc3c21119956e6858e7f0802d39d9cb6af27d5a80e473fb37ddf59cd0`): bản vá mới nhất nhánh 1.x trên Docker Hub, giữ tương thích hoàn toàn schema 5 workflow hiện có mà không phát sinh migration phá vỡ cấu trúc của 2.x/3.x.
- **Lưu ý phạm vi bảo mật:** Không tuyên bố `1.123.110` tuyệt đối an toàn trước mọi lỗ hổng chưa công bố; chỉ xác nhận đã xử lý các advisory đã biết của dải `1.106.3–1.123.102` khi kết hợp bind loopback và không mở Internet.

## 2. Sao lưu, Rollback & Cô lập mạng

- **Sao lưu trước nâng cấp:** Lưu bản nén volume cũ (`n8n-data-1.106.3.tar.gz`) và 5 file workflow JSON ngoài repository trước khi tạo volume mới `n8n-patched-data`. Không khởi động lại `1.106.3`.
- **Bind loopback:** n8n chỉ lắng nghe `127.0.0.1:15680:5678`, không mở ra Internet, giữ `TZ=Asia/Ho_Chi_Minh` và `GENERIC_TIMEZONE=Asia/Ho_Chi_Minh`.
- **Kết nối tới Django thật (`18100` / `cafeflow_unified`):** Dịch vụ proxy nội bộ `web:8000` (chỉ trong mạng Docker nội bộ, không mở cổng ra host) chuyển tiếp tới `host.docker.internal:18100` với header `Host: 127.0.0.1:18100`, giữ nguyên 5 workflow JSON (`http://web:8000/...`) và xác thực `X-Internal-Token` mà không mở Django ra `0.0.0.0`.

```yaml
services:
  web:
    image: n8nio/n8n:1.123.110
    entrypoint: ["node", "-e", "require('http').createServer((q,s)=>{const u=require('http').request({host:'host.docker.internal',port:18100,path:q.url,method:q.method,headers:{...q.headers,host:'127.0.0.1:18100'}},r=>{s.writeHead(r.statusCode,r.headers);r.pipe(s);});u.on('error',e=>{s.writeHead(502);s.end(e.message);});q.pipe(u);}).listen(8000,'0.0.0.0')"]
    extra_hosts: ["host.docker.internal:host-gateway"]
```

- **Đơn vị `CollectionRun` và KPI chất lượng:** `rows_received=11` và `rejected_count=0` tính theo số ngày nguồn trong PDF (`valid_rate_pct = (11 - 0)/11 * 100 = 100.00%` tại `reporting.v_latest_collection_runs`), trong khi `unchanged_count=55` tính theo số quan sát (`11 ngày × 5 chuỗi`).
- **Lịch tự động (`scheduler`):** Chỉ kích hoạt riêng `CafeFlow - ICO Daily Collection` (`active=true`, lịch `14:30 ICT` `Asia/Ho_Chi_Minh`); phân biệt execution chạy tay qua CLI (`mode=cli`) với execution tự động theo lịch (`mode=trigger`). 4 workflow VCB/Giacaphe giữ `active=false`.

## 3. Trạng thái 5 Workflow & Rà soát quyền nguồn

| Workflow | Quyền nguồn (16/12/2026) | Trạng thái vận hành |
| --- | --- | --- |
| `CafeFlow - ICO Daily Collection` | Cho phép lưu trữ/phân tích nội bộ | Đã kiểm chứng execution thật → Django `18100` → `cafeflow_unified` (`run_id=19, 20`, `http=200`, `unchanged=55`, bảo toàn `380` ICO) |
| `CafeFlow - Vietcombank FX Collection` | **BLOCKED** (bảng tỷ giá ghi chỉ mang tính tham khảo; thiếu quyền crawl/lưu/BI) | Giữ `active=false`, chỉ test offline |
| `CafeFlow - Giacaphe Price Collection` | **BLOCKED** (`dieu-khoan-su-dung` ghi *"Nội dung đang được cập nhật…"*) | Giữ `active=false`, chỉ test offline |
| `CafeFlow - Giacaphe News Daily Collection` | **BLOCKED** (như trên) | Giữ `active=false`, giữ cờ `CAFEFLOW_GIACAPHE_*` OFF |
| `CafeFlow - Giacaphe News Freshness Monitor` | **BLOCKED** (chỉ giám sát nội bộ khi bật nguồn) | Giữ `active=false` |
