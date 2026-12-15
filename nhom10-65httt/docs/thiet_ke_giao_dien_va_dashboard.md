# Báo Cáo Chuyên Đề: Thiết Kế Giao Diện, Xây Dựng Dashboard Và Trực Quan Hóa Dữ Liệu

- **Đề tài:** Hệ thống kinh doanh thông minh phân tích giá phòng và hiệu quả kinh doanh khách sạn
- **Nhóm thực hiện:** Nhóm 10 – Lớp 65HTTT (`nhom10-65httt`)
- **Sinh viên phụ trách:** Nguyễn Tuấn Kiệt – MSV: `2351160533`
- **Vai trò phân công:** Thiết kế giao diện, xây dựng dashboard và trực quan hóa dữ liệu

---

## 1. Mục Tiêu Và Công Nghệ Giao Diện

Phân hệ giao diện (tại `src/kiet-frontend/` trên nhánh `kiet_nhom10`, tương ứng `src/frontend/` trên nhánh `nhom10-65httt`) đóng vai trò lớp trình bày dữ liệu và tương tác phân tích BI cho người dùng cuối và quản trị viên.

### 1.1. Ngăn xếp công nghệ (`package.json`)
- **React 18 (`react`, `react-dom` `^18.3.1`)** và **Vite (`^6.0.5`)**: dựng giao diện thành phần (component-based) và đóng gói ứng dụng SPA.
- **React Router (`react-router-dom` `^7.18.7`)**: điều hướng đa màn hình trong `BrowserRouter`.
- **Recharts (`^2.15.0`)**: thư viện trực quan hóa dữ liệu tương tác (`ResponsiveContainer`, `LineChart`, `BarChart`, `PieChart`, `ScatterChart`, `RadarChart`).
- **Lucide React (`^0.468.0`)**: bộ biểu tượng nhất quán cho thanh điều hướng, thẻ KPI, bộ lọc và thao tác bảng.
- **Supabase JS (`@supabase/supabase-js` `^2.120.0`)** & **`read-excel-file` (`^9.3.20`)**: kết nối dữ liệu/xác thực qua `AuthProvider`, `HotelDataProvider` và hỗ trợ nhập dữ liệu giá từ Excel/CSV.

### 1.2. Nguyên tắc trình bày dữ liệu trên giao diện
- **Không tự tạo dữ liệu giả:** Khi chưa cấu hình Supabase hoặc chưa có bản ghi nguồn, các biểu đồ và bảng hiển thị trạng thái trống (`EmptyData`) hoặc dấu `—` thay vì sinh số liệu mẫu.
- **Tách biệt giá quan sát và hiệu quả vận hành:** Giá niêm yết/khởi điểm (`room_price_snapshots`) chỉ dùng cho phân tích giá; doanh thu, `ADR`, `Occupancy` và `RevPAR` được tính riêng từ dữ liệu vận hành (`hotel_monthly_performance`).
- **Minh bạch dữ liệu ước tính:** Ở chế độ production (`import.meta.env.PROD`), hệ thống hiển thị nhãn `ƯỚC TÍNH` (`estimate-notice` / `estimate-badge`) cho các trường hoặc bản ghi ước tính tham khảo.

---

## 2. Kiến Trúc Giao Diện, Điều Hướng Và Phân Quyền Hiển Thị

### 2.1. Khung bố cục tổng thể (`App.jsx`, `styles.css`)
Ứng dụng sử dụng bố cục vỏ ứng dụng `.app-shell` gồm 3 vùng chính:
1. **Thanh điều hướng bên trái (`.sidebar`):**
   - Logo thương hiệu `HOTEL BI` và nút thu gọn menu (`.collapse-button`, chuyển trạng thái `.sidebar-collapsed`, thu hẹp chiều rộng từ `244px` xuống `68px`).
   - Liên kết gốc **Trang tổng quan** (`/`) và 3 nhóm điều hướng gập/mở (`NAV_GROUPS`):
     - **Phân tích kinh doanh (`analysis`):** `/prices`, `/revenue`, `/performance`, `/hotels`, `/competitors`.
     - **Cảnh báo & đề xuất (`intelligence`):** `/anomalies`, `/insights`.
     - **Quản lý hệ thống (`management`, chỉ hiển thị khi `role === 'admin'`):** `/reports`, `/data`, `/users`.
   - Khu vực cuối sidebar gồm liên kết **Cài đặt** (`/settings`), khối trợ giúp và nút thu gọn.
2. **Thanh đầu trang (`.topbar`):**
   - Nút mở menu di động (`.mobile-menu`), breadcrumb động theo route hiện tại, ô tìm kiếm nhanh, bộ chọn khoảng thời gian toàn cục (`12 tháng qua`, `6 tháng qua`, `3 tháng qua`, `Năm 2025`), nút thông báo và thông tin tài khoản/đăng nhập.
3. **Vùng nội dung chính (`.main-area` → `.page-wrap`):**
   - Banner trạng thái nguồn dữ liệu Supabase (`.demo-banner`), thông báo dữ liệu ước tính (nếu có), trạng thái đang tải (`.loading-spinner`) hoặc lỗi kết nối, nội dung từng tuyến đường và chân trang (`.footer`).

### 2.2. Bản đồ tuyến đường (`Routes` trong `App.jsx`)

| Đường dẫn | Component | Quyền truy cập | Chức năng giao diện chính |
| :--- | :--- | :--- | :--- |
| `/` | `Dashboard` | Công khai / `user` / `admin` | 6 thẻ KPI tổng hợp và 7 biểu đồ trực quan hóa danh mục |
| `/prices` | `PriceAnalysis` | Công khai / `user` / `admin` | Bộ lọc 6 chiều, biểu đồ giá theo tháng/khu vực, bảng phân trang & xuất CSV |
| `/anomalies` | `PriceAnomalyAnalysis` | Công khai / `user` / `admin` | Bản đồ vị thế giá–công suất (`ScatterChart`) và bảng snapshot lệch giá $\ge 30\%$ |
| `/revenue` | `RevenueAnalysis` | Công khai / `user` / `admin` | 4 thẻ chỉ số doanh thu, biểu đồ doanh thu theo tháng & top 10 khách sạn |
| `/performance` | `Performance` | Công khai / `user` / `admin` | Thẻ `ADR`, `Occupancy`, `RevPAR`, ghi chú công thức và 3 biểu đồ vận hành |
| `/hotels` | `HotelAnalysis` | Công khai / `user` / `admin` | Lưới thẻ khách sạn (`.hotel-grid`); `admin` có thêm nút Thêm/Sửa/Xóa (`HotelEditor`) |
| `/hotels/:hotelId` | `HotelDetail` | Công khai / `user` / `admin` | Hero ảnh bìa, thẻ giá trung bình, biểu đồ giá theo tháng và danh sách loại phòng |
| `/competitors` | `CompetitorAnalysis` | Công khai / `user` / `admin` | Chọn 2–5 khách sạn qua chip, biểu đồ đường so sánh giá và bảng min/max/TB |
| `/insights` | `InsightWorkbench` | Công khai / `user` / `admin` | Thẻ tín hiệu thông minh, bộ mô phỏng giá–công suất 30 ngày, watchlist và `AiInsightsPanel` |
| `/reports` | `Reports` | Chỉ `admin` | Thiết lập loại báo cáo, xem trước bảng, xuất CSV (UTF-8 BOM) và in/lưu PDF |
| `/data` | `DataManagement` | Chỉ `admin` | Thống kê chất lượng dữ liệu, CRUD giá (`PriceEditor`), nhập file/AI (`PriceImportDialog`) |
| `/users` | `UserManagement` | Chỉ `admin` | Danh sách tài khoản và đổi quyền `user`/`admin` qua RPC Supabase |
| `/settings` | `SettingsPage` | Công khai / `user` / `admin` | Tùy chọn giao diện thu gọn, thông báo, hiển thị đơn vị tiền tệ và nguồn dữ liệu |
| `/login`, `/register` | `AuthPage` | Công khai | Giao diện đăng nhập và đăng ký email–mật khẩu (`auth.css`) |

*(Khi tài khoản không phải `admin` truy cập `/reports`, `/data`, `/users`, giao diện hiển thị `AccessDenied`.)*

---

## 3. Thiết Kế Dashboard Tổng Quan Và Hệ Thống Trực Quan Hóa Dữ Liệu

### 3.1. Hàng thẻ KPI trên Dashboard (`kpi-grid`)
Dashboard hiển thị 6 thẻ KPI tóm tắt theo khoảng thời gian đang chọn (`period`):
1. **Tổng khách sạn:** số cơ sở trong danh mục `hotels`.
2. **Bản ghi giá phòng:** tổng số snapshot giá trong `priceRecords`.
3. **Giá phòng trung bình:** trung bình cộng giá snapshot trong kỳ (`compactMoney`, đơn vị triệu VNĐ).
4. **Doanh thu phòng:** tổng `roomRevenue` trong kỳ (`compactRevenue`, đơn vị tỷ VNĐ).
5. **Công suất phòng:** tỷ lệ `(roomsSold / roomsAvailable) * 100` (làm tròn 1 chữ số thập phân).
6. **RevPAR:** doanh thu trên mỗi đêm phòng khả dụng (`compactMoney`, đơn vị triệu VNĐ).

### 3.2. Danh mục biểu đồ trên Dashboard (`/`)
1. **Xu hướng giá phòng ghi nhận (`LineChart`):**
   - Trục X: tháng ghi nhận (`YYYY-MM`); trục Y: giá trung bình (`tr` VNĐ); tooltip tùy biến `ChartTooltip`.
2. **Phân khúc khách sạn (`PieChart` dạng Donut):**
   - Thể hiện tỷ lệ `%` phân bổ các khách sạn có hạng sao từ 1 đến 5 sao (`innerRadius={57}`, `outerRadius={80}`), hiển thị tổng số khách sạn có hạng sao ở tâm biểu đồ.
3. **Doanh thu phòng theo tháng (`BarChart`):**
   - Biểu đồ cột đứng tổng hợp `roomRevenue` theo từng tháng trong kỳ lọc.
4. **Top khách sạn theo giá ghi nhận (`BarChart` ngang, `layout="vertical"`):**
   - Xếp hạng tối đa 10 khách sạn có giá snapshot trung bình cao nhất (triệu VNĐ).
5. **Ma trận hiệu suất khách sạn (`ScatterChart` + `buildHotelPerformanceMatrix`):**
   - Dữ liệu xử lý từ `src/services/dashboardCharts.js`: tính trung vị **Công suất (`medianOccupancy`)** và trung vị **RevPAR (`medianRevpar`)** để kẻ 2 đường tham chiếu (`ReferenceLine`) và tô nền 3 vùng (`ReferenceArea`), chia khách sạn thành 4 góc phần tư (`quadrant`):
     - `leader`: Công suất $\ge$ trung vị và RevPAR $\ge$ trung vị (màu `#27a77a` – Dẫn đầu).
     - `optimize-rate`: Công suất $\ge$ trung vị và RevPAR $<$ trung vị (màu `#df9a43` – Tối ưu giá).
     - `balance-demand`: Công suất $<$ trung vị và RevPAR $\ge$ trung vị (màu `#4d7cf3` – Cân bằng công suất).
     - `improve`: Cả hai chỉ số đều $<$ trung vị (màu `#9ba6b5` – Cần cải thiện).
   - Trục `ZAxis` ánh xạ theo `revenue` (`range={[55, 280]}`), tooltip `PortfolioMatrixTooltip` hiển thị đầy đủ Công suất, RevPAR, ADR và Doanh thu kỳ.
6. **Chân dung hiệu suất top khách sạn (`RadarChart` + `buildHotelPerformanceRadar`):**
   - Chọn tối đa 3 khách sạn có `RevPAR` cao nhất và chuẩn hóa độc lập 4 trục chỉ số (`ADR`, `Công suất`, `RevPAR`, `Doanh thu`) về thang `0–100` theo giá trị lớn nhất trong kỳ để so sánh hình dạng hiệu suất đa chiều.
7. **Công suất phòng theo tháng (`LineChart`, `panel-full`):**
   - Đường xu hướng công suất phòng (`domain={[0, 100]}`, đơn vị `%`) theo các tháng trong kỳ.

### 3.3. Biểu đồ trên các trang phân tích chuyên sâu
- **Biến động giá phòng (`/prices`):** kết hợp `LineChart` (giá trung bình theo tháng) và `BarChart` (giá trung bình theo khu vực).
- **Phát hiện giá bất thường (`/anomalies`):** `ScatterChart` (*Bản đồ vị thế giá & công suất*, dùng `buildPricePositionData`) với trục X là độ lệch giá `%` so với trung vị nhóm đối chứng (`ReferenceLine` tại `0%`, `+30%`, `-30%`), trục Y là công suất (`ReferenceLine` tại `70%`), `ZAxis` theo doanh thu (`range={[65, 360]}`), tô màu phân biệt điểm trong ngưỡng (`#5282e8`), giá cao bất thường (`#e8795f`) và giá thấp bất thường (`#e6ae4b`).
- **Tổng quan doanh thu (`/revenue`):** `LineChart` doanh thu theo tháng và `BarChart` ngang top 10 khách sạn theo doanh thu.
- **Hiệu quả vận hành (`/performance`):** `LineChart` 2 đường so sánh `ADR` và `RevPAR`, `BarChart` công suất phòng theo tháng, và `BarChart` ngang top 10 khách sạn theo `RevPAR`.
- **Chi tiết khách sạn (`/hotels/:hotelId`) & So sánh cạnh tranh (`/competitors`):** `LineChart` chuỗi giá phòng theo tháng (hỗ trợ so sánh tối đa 5 đường màu riêng biệt).

---

## 4. Thiết Kế Thành Phần Tương Tác, Responsive Và In Báo Cáo

### 4.1. Thành phần dùng chung và luồng tương tác (`App.jsx`)
- **Bộ lọc & tìm kiếm:** `SelectFilter` (dropdown chuẩn hóa có tùy chọn `Tất cả`), thanh lọc `.filter-bar` (hỗ trợ lọc khu vực, hạng sao, loại phòng, tháng, khoảng giá min/max) và ô tìm kiếm `.table-search`.
- **Phân trang & xuất dữ liệu:** `Pagination` chia 10 dòng/trang; hàm `exportCsv` thêm ký tự `\ufeff` (UTF-8 BOM) để mở tiếng Việt không lỗi font trong Excel.
- **Hộp thoại nhập liệu & thông báo:** Modal thêm/sửa khách sạn (`HotelEditor`), thêm/sửa giá (`PriceEditor`), nhập giá từ file/ảnh (`PriceImportDialog`, `AiPriceCapture`) và thông báo nổi `.toast` tự đóng sau `2800ms`.

### 4.2. Thiết kế thích ứng đa màn hình & chế độ in (`styles.css`)
- **Breakpoint `<= 1250px`:** thu gọn `.kpi-grid` từ 6 cột xuống 3 cột, `.hotel-grid` từ 3 cột xuống 2 cột, giảm chiều rộng `.sidebar` xuống `220px`.
- **Breakpoint `<= 900px`:** ẩn cố định `.sidebar` ra ngoài màn hình (`translateX(-100%)`), kích hoạt nút `.mobile-menu` và lớp phủ `.mobile-backdrop` để trượt menu trên tablet/mobile; `.scenario-grid` chuyển về 1 cột.
- **Breakpoint `<= 650px`:** `.kpi-grid`, `.metric-strip`, `.data-stats` chuyển về lưới 2 cột; `.dashboard-grid` và `.price-chart-grid` xếp dọc 1 cột; `.hotel-grid` hiển thị 1 cột; `.filter-bar` cho phép cuộn ngang gọn trên màn hình nhỏ.
- **Chế độ in/xuất PDF (`@media print`):** tự động ẩn `.sidebar`, `.topbar`, `.demo-banner`, `.footer`, `.button`, `.filter-bar`, `.page-actions` và áp dụng `break-inside: avoid` cho `.panel`, `.metric-card`, `.kpi-card` để nội dung báo cáo và biểu đồ in thành PDF sạch sẽ.

### 4.3. Chế độ tối (Dark Mode — `services/theme.js`, `darkmode.css`)
- **Quản lý và lưu trữ trạng thái (`services/theme.js`):** tự động đọc lựa chọn đã lưu trong `localStorage` (`hotel-bi-theme`), fallback về `prefers-color-scheme` của hệ điều hành và cập nhật thuộc tính `data-theme="dark"` + `colorScheme` trên `document.documentElement` ngay từ `main.jsx`.
- **Điều khiển chuyển đổi:** hỗ trợ bật/tắt nhanh qua nút biểu tượng Mặt trăng/Mặt trời (`.theme-toggle`) trên thanh Topbar và công tắc trong trang Cài đặt (`/settings`).
- **Phạm vi giao diện (`darkmode.css`):** đồng bộ bảng màu tối cho toàn bộ dashboard, thẻ KPI, bảng dữ liệu, modal nhập liệu, trang đăng nhập/đăng ký, hệ thống lưới/trục/chú thích biểu đồ Recharts và tự động khôi phục nền sáng khi in PDF (`@media print`).

---

## 5. Kiểm Thử Logic Giao Diện Và Trực Quan Hóa (`tests/dashboardCharts.test.js`, `tests/theme.test.js`)

Logic tính toán cho biểu đồ ma trận, radar và chuyển đổi giao diện được kiểm thử tự động bằng `node --test`:
- Kiểm tra chia đúng 4 góc phần tư (`leader`, `optimize-rate`, `balance-demand`, `improve`) theo trung vị công suất và trung vị `RevPAR`.
- Kiểm tra xếp hạng top khách sạn theo `RevPAR` và chuẩn hóa độc lập từng chỉ số về thang `100` cho biểu đồ `RadarChart`.
- Kiểm tra trả về trạng thái rỗng an toàn khi đầu vào chưa có dữ liệu KPI hợp lệ.
- Kiểm tra logic `getInitialTheme`, `toggleTheme` và `applyTheme` cho Dark Mode (`tests/theme.test.js`).
