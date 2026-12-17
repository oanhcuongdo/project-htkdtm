# Kiểm thử hệ thống và phân tích chỉ số KPI (Hotel BI)

Tài liệu mô tả phần phân tích chỉ số KPI và bộ kiểm thử tự động cho ứng dụng frontend tại `src/frontend`.

## 1. Các chỉ số KPI chính được chuẩn hóa tại `src/frontend/src/kpiAnalytics.js`

- **ADR (Average Daily Rate)**:
  $$\text{ADR} = \frac{\text{Doanh thu phòng}}{\text{Số phòng đã bán}}$$
- **Công suất phòng (Occupancy Rate)**:
  $$\text{Occupancy (\%)} = \frac{\text{Số phòng đã bán}}{\text{Tổng số phòng sẵn có}} \times 100\%$$
- **RevPAR (Revenue Per Available Room)**:
  $$\text{RevPAR} = \frac{\text{Doanh thu phòng}}{\text{Tổng số phòng sẵn có}} \approx \text{ADR} \times \frac{\text{Occupancy}}{100}$$
- **Tăng trưởng doanh thu (Revenue Growth)**:
  $$\text{Growth (\%)} = \left(\frac{\text{Doanh thu cuối kỳ}}{\text{Doanh thu đầu kỳ}} - 1\right) \times 100\%$$

## 2. Bộ kiểm thử tự động (`src/frontend/tests/`)

Sử dụng trình chạy kiểm thử tích hợp sẵn của Node.js (`node --test`), không cần cài thêm thư viện ngoài:

1. `tests/data.test.js`: Kiểm tra tính toàn vẹn dữ liệu demo (`hotels`, `priceRecords`, `monthlyMetrics`, `businessMetrics`), ràng buộc khóa ngoại `hotelId`, định dạng ngày và sự nhất quán giữa `ADR`, `Occupancy` và `RevPAR`.
2. `tests/kpi.test.js`: Kiểm tra công thức tính KPI, định dạng tiền tệ VNĐ, tổng hợp Dashboard theo kỳ (3/6/12 tháng), bộ lọc đa điều kiện, xếp hạng RevPAR, import CSV/Excel (hỗ trợ tiêu đề tiếng Việt/tiếng Anh và kiểm tra lỗi dữ liệu) và export CSV có UTF-8 BOM.
3. `tests/system.test.js`: Kiểm tra cấu trúc dự án frontend, các script trong `package.json`, đầy đủ 10 tuyến đường (routes) trong `App.jsx` và tích hợp module `kpiAnalytics.js`.

## 3. Hướng dẫn chạy kiểm thử

Mở terminal tại thư mục `nhom10-65httt/src/frontend` và chạy:

```bash
npm test
```
