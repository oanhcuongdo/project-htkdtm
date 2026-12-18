# BÁO CÁO PHÂN TÍCH THỊ TRƯỜNG, XU HƯỚNG VÀ THỊ HIẾU TIÊU DÙNG GỐM SỨ QUỐC TẾ

- **Đề tài:** Xây dựng hệ thống Business Intelligence phân tích thị hiếu tiêu dùng quốc tế và hỗ trợ ra quyết định đặt hàng xuất khẩu gốm sứ Việt Nam
- **Học phần:** Hệ thống Kinh doanh Thông minh (HTKDTM) – Nhóm 06 – Lớp 65HTTT
- **Người phụ trách:** Nguyễn Thế Nguyên (MSSV: 2351160539 – Phân tích thị hiếu và thị trường bằng AI)
- **Nguồn dữ liệu:** Kết xuất trực tiếp từ [run_pipeline.py](../src/ai_nlp/run_pipeline.py) trên bộ dữ liệu thực tế đã thu thập và tích hợp trong CSDL PostgreSQL `ceramic_bi_db` / `data/integrated/` (**224** quốc gia/vùng lãnh thổ đối tác, **15.665** bản ghi thương mại UN Comtrade & ITC Trade Map giai đoạn 2019–2023, **9.005** bản ghi Google Trends, **1.247** từ khóa thịnh hành, **1.693** sản phẩm gốm sứ quốc tế trên Amazon & Etsy, và **1.186** đánh giá khách hàng thực tế).

---

## 1. Phân Tích Quy Mô Và Tiềm Năng Thị Trường (FR-2.1 – Dashboard 1)

Hệ thống tổng hợp dữ liệu giao thương gốm sứ giai đoạn **2019–2023** của **224 quốc gia/vùng lãnh thổ đối tác** (mã HS `6911`, `6912`, `6913`, `6914` từ UN Comtrade và ITC Trade Map), khử trùng lặp nguồn chéo, tính toán thị phần xuất khẩu gốm sứ Việt Nam, tốc độ tăng trưởng kép **CAGR (2019–2023)**, chỉ số sức cầu tìm kiếm Google Trends và xếp hạng theo **Điểm tiềm năng thị trường (`market_potential_score`, thang 0–100)**.

### Bảng xếp hạng Top 10 thị trường tiềm năng nhất (năm 2023)

| Hạng | Mã QG | Quốc gia | Kim ngạch 2023 (USD) | Thị phần (%) | CAGR 2019–2023 (%) | Điểm tìm kiếm TB | Điểm tiềm năng | Phân tầng thị trường |
| :-: | :---: | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| 1 | `USA` | United States | \$57,139,681.69 | 35.60% | -4.39% | 13.93 | **80.32** | Tier 1 - High Potential |
| 2 | `IND` | India | \$1,614,786.15 | 1.01% | +47.62% | 9.70 | **57.93** | Tier 2 - Growing |
| 3 | `GBR` | United Kingdom | \$15,342,401.26 | 9.56% | -5.66% | 9.70 | **54.64** | Tier 2 - Growing |
| 4 | `ITA` | Italy | \$9,069,641.34 | 5.65% | -1.55% | 9.70 | **52.53** | Tier 2 - Growing |
| 5 | `KOR` | South Korea | \$3,193,590.78 | 1.99% | +9.65% | 9.70 | **52.16** | Tier 2 - Growing |
| 6 | `NLD` | Netherlands | \$11,977,003.98 | 7.46% | -7.10% | 9.70 | **51.25** | Tier 2 - Growing |
| 7 | `AUS` | Australia | \$9,521,078.20 | 5.93% | -6.07% | 9.70 | **49.85** | Tier 2 - Growing |
| 8 | `DNK` | Denmark | \$4,019,016.13 | 2.50% | +1.56% | 9.70 | **48.19** | Tier 2 - Growing |
| 9 | `CHN` | China | \$1,784,192.16 | 1.11% | +15.40% | 9.70 | **48.15** | Tier 2 - Growing |
| 10 | `FRA` | France | \$12,658,186.30 | 7.89% | +1.68% | 4.99 | **47.58** | Tier 2 - Growing |

*(Các thị trường trọng điểm tiếp theo trong Top 15 gồm: **Tây Ban Nha (`ESP`)** – \$2.87 triệu USD, CAGR +4.18%; **Nhật Bản (`JPN`)** – \$4.19 triệu USD, 2.61% thị phần; **Bỉ (`BEL`)** – \$2.59 triệu USD; **New Zealand (`NZL`)** – \$1.56 triệu USD; **Ba Lan (`POL`)** – \$1.70 triệu USD).*

**Nhận xét thị trường từ dữ liệu thực tế:**
- **Hoa Kỳ (`USA`)** là thị trường nhập khẩu gốm sứ Việt Nam lớn nhất tuyệt đối với kim ngạch năm 2023 đạt **\$57.14 triệu USD** (tổng lũy kế 2019–2023 đạt **\$366.56 triệu USD**, chiếm **35.60%** thị phần xuất khẩu gốm sứ Việt Nam năm 2023) và mức độ quan tâm tìm kiếm cao nhất (**13.93** điểm TB trên cả 4 dòng sản phẩm). Nếu xét tổng quy mô nhập khẩu gốm sứ toàn cầu từ mọi đối tác trên UN Comtrade, Hoa Kỳ đạt tới **\$2.02 tỷ USD** năm 2023.
- **Khối thị trường châu Âu (`GBR`, `FRA`, `NLD`, `ITA`, `DNK`, `ESP`)** đóng vai trò trụ cột thứ hai với tổng thị phần trên **34%**, trong đó **Pháp (`FRA`)**, **Đan Mạch (`DNK`)** và **Tây Ban Nha (`ESP`)** duy trì đà tăng trưởng dương ổn định sau giai đoạn điều chỉnh tồn kho hậu COVID-19 (CAGR lần lượt **+1.68%**, **+1.56%** và **+4.18%**).
- **Nhóm thị trường châu Á (`IND`, `CHN`, `KOR`)** là động lực tăng trưởng mới nổi bật nhất với tốc độ tăng trưởng kép dương cao: **Ấn Độ (`IND`)** đạt CAGR **+47.62%/năm**, **Trung Quốc (`CHN`)** đạt **+15.40%/năm** và **Hàn Quốc (`KOR`)** đạt **+9.65%/năm**.

---

## 2. Phân Tích Xu Hướng Tìm Kiếm & Từ Khóa Bứt Phá (FR-2.2 – Dashboard 1 & 2)

### 2.1. Diễn biến chuỗi thời gian Google Trends theo quốc gia và nhóm sản phẩm (`9.005` bản ghi)
- **Bát đĩa bàn ăn (`DINNERWARE` – từ khóa `ceramic`):** Là nhóm sản phẩm có mức độ quan tâm tìm kiếm lớn nhất trên toàn bộ các thị trường theo dõi, dẫn đầu tại **Ấn Độ (`IND`)** với điểm trung bình **28.37** (tăng trưởng nửa sau chu kỳ H2 so với H1 đạt **+32.18%**, `Strong Uptrend`), **Hoa Kỳ (`USA`)** đạt **23.79** (H2/H1 **+48.91%**), **Nhật Bản (`JPN`)** đạt **20.10** (H2/H1 **+195.98%**), **Pháp (`FRA`)** đạt **13.87** (**+78.95%**) và **Đức (`DEU`)** đạt **12.14** (**+108.17%**).
- **Lọ hoa mỹ nghệ (`VASE_DECOR` – từ khóa `ceramics` / `pottery`):** Giữ vị trí thứ hai về lượng tìm kiếm tại **Hoa Kỳ** (**18.40** điểm TB, ổn định theo mùa vụ `Seasonal Stable`) và tăng trưởng mạnh tại **Nhật Bản** (**10.31** điểm TB, H2/H1 **+106.78%**, `Strong Uptrend`).
- **Bộ ấm chén (`TEA_SET` – từ khóa `porcelain`):** Ghi nhận xu hướng tăng trưởng mạnh (`Strong Uptrend`) tại **Nhật Bản** (**7.88** điểm TB, H2/H1 **+112.74%**), **Hoa Kỳ** (**7.73** điểm TB, **+18.80%**), **Pháp** (**3.42** điểm TB, **+85.71%**) và **Đức** (**3.37** điểm TB, **+111.54%**).

### 2.2. Phân bố địa lý theo 235 bang/tỉnh thành (51 bang Hoa Kỳ, 47 tỉnh Nhật Bản, 36 bang Ấn Độ, 22 vùng Pháp, 16 bang Đức)
- **Tại Hoa Kỳ (51 bang/đặc khu):** Nhóm bang có tỷ trọng tìm kiếm dòng gốm nghệ thuật & thủ công (`pottery` / `VASE_DECOR`) cao nhất gồm **Connecticut** (58 điểm đỉnh), **Vermont** (57), **Maine** (56), **Massachusetts** (56), **South Carolina** (55), **Tennessee** (55) và **North Carolina** (54). Trong khi đó **Hawaii** (49) và **Wyoming** (49) nghiêng mạnh về dòng gốm bàn ăn (`ceramic` / `DINNERWARE`).
- **Tại Đức (16 bang):** Dẫn đầu bởi **Thuringia** (60), **Hesse** (59), **Lower Saxony** (56) và **Bavaria** (54).
- **Tại Pháp (22 vùng):** Dẫn đầu bởi **Champagne-Ardenne** (63), **Franche-Comté** (63), **Auvergne** (62) và **Lorraine** (62).

### 2.3. Từ khóa thịnh hành bứt phá (`1.247` từ khóa Google Trends)

| Hạng | Quốc gia | Dòng sản phẩm | Từ khóa bứt phá tiêu biểu | Nhóm xu hướng | Tăng trưởng | Phân loại |
| :-: | :---: | :--- | :--- | :---: | :---: | :---: |
| 1 | `DEU` | Bộ ấm chén (`TEA_SET`) | `prestige porcelain kindred` | `general` | **+5,000%** | Breakout |
| 2 | `USA` | Lọ hoa mỹ nghệ (`VASE_DECOR`) | `north face online ceramics` | `general` | **+5,000%** | Breakout |
| 3 | `USA` | Lọ hoa mỹ nghệ (`VASE_DECOR`) | `freestyle ceramics and tufting` | `general` | **+5,000%** | Breakout |
| 4 | `USA` | Lọ hoa mỹ nghệ (`VASE_DECOR`) | `turnagain ceramics` | `general` | **+5,000%** | Breakout |
| 5 | `DEU` | Ly cốc sứ (`MUG_CUP`) | `vancasso stoneware` | `general` | **+5,000%** | Breakout |
| 6 | `IND` | Lọ hoa mỹ nghệ (`VASE_DECOR`) | `ama ceramics pvt ltd` | `general` | **+5,000%** | Breakout |

---

## 3. Phân Tích Thị Hiếu Theo 5 Nhóm Thuộc Tính & Phân Khúc Giá (FR-2.3 – Dashboard 2)

Phân tích trên **1.693 sản phẩm gốm sứ thực tế** thu thập từ **Amazon** (`1.130` sản phẩm) và **Etsy** (`563` sản phẩm) tại thị trường Hoa Kỳ (`USA`) với tổng cộng **57.308 lượt đánh giá tích lũy trên sàn**:

### 3.1. Cơ cấu thị hiếu theo Dòng sản phẩm & Phân khúc giá

| Dòng sản phẩm | Mã danh mục | Số sản phẩm | Tỷ trọng (%) | Giá thấp nhất | Trung vị (Median) | Giá TB (Mean) | Phân vị P75 | Giá cao nhất | Điểm sao TB | An toàn máy rửa bát | Chịu nhiệt / Vi sóng |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Ly cốc sứ** | `MUG_CUP` | 652 | **38.51%** | \$0.99 | \$18.86 | **\$29.84** | \$26.68 | \$671.55 | **4.33★** | 10.43% | 8.28% |
| **Bộ ấm chén** | `TEA_SET` | 537 | **31.72%** | \$2.80 | \$18.51 | **\$25.60** | \$27.95 | \$287.00 | **4.21★** | 10.99% | 12.29% |
| **Lọ hoa mỹ nghệ** | `VASE_DECOR` | 292 | **17.25%** | \$4.39 | \$22.99 | **\$31.39** | \$37.99 | \$238.99 | **4.17★** | 0.00% | 1.03% |
| **Bát đĩa bàn ăn** | `DINNERWARE` | 212 | **12.52%** | \$0.29 | \$22.99 | **\$48.76** | \$39.99 | \$1,999.00 | **4.30★** | **19.34%** | **14.62%** |

### 3.2. Phân bố chi tiết theo Màu sắc, Hình dáng, Chất liệu, Phong cách và Mức giá
- **Màu sắc (`color`):** **Trắng (`White`)** chiếm ưu thế chủ đạo với **37.21%** (`630` SP, giá TB \$29.65, `20.154` reviews), tiếp theo là **Kem/Ngà tự nhiên (`Natural Beige`)** chiếm **11.34%** (`192` SP, điểm sao 4.29★), **Xanh Cobalt (`Cobalt Blue`)** chiếm **8.56%** (`145` SP, giá TB \$38.77), **Đen (`Black`)** và **Đỏ (`Red`)** cùng chiếm **8.15%** (`138` SP; màu Đen đạt điểm đánh giá cao **4.43★**), **Nâu đất (`Brown`)** chiếm **7.68%** (`130` SP) và **Xanh men ngọc (`Celadon Green`)** chiếm **6.62%** (`112` SP, đạt **4.40★**).
- **Hình dáng (`shape`):** Dáng **Tròn truyền thống (`Round`)** chiếm **86.24%** (`1.460` SP, giá TB \$32.14), trong khi dáng **Nghệ thuật tự nhiên (`Organic Artistic`)** chiếm **11.28%** (`191` SP) nhưng đạt điểm hài lòng cao nhất (**4.56★**). Dáng **Vuông (`Square`)** (1.65%) và **Bầu dục (`Oval`)** (0.83%) phục vụ phân khúc ngách giá cao (\$50.77 TB cho dáng Vuông).
- **Chất liệu (`material`):** **Sứ (`Porcelain`)** chiếm **94.86%** (`1.606` SP, giá TB \$30.98), **Gốm đất nung (`Earthenware`)** chiếm **3.07%** (`52` SP), **Gốm sành (`Stoneware`)** chiếm **1.71%** (`29` SP, giá TB cao **\$46.09**), và **Sứ xương (`Bone China`)** chiếm **0.30%** với mức giá cao cấp **\$82.99** (điểm đánh giá **4.55★**).
- **Phong cách (`style`):** Phong cách **Hiện đại (`Modern`)** dẫn đầu với **68.87%** (`1.166` SP), theo sau là **Thủ công mộc mạc (`Handmade Rustic`)** với **19.96%** (`338` SP, giá TB cao nhất **\$35.80** và điểm sao đạt **4.46★**), **Truyền thống (`Traditional`)** chiếm **6.50%** (`110` SP, **4.46★**) và **Tối giản (`Minimalist`)** chiếm **4.67%** (`79` SP, **4.32★**).
- **Phân khúc giá (`price_segment`):** Nhóm **Phổ thông `Budget (<$20)`** chiếm **54.46%** (`922` SP, giá TB \$13.38), nhóm **Trung cấp `Mid-range ($20-$60)`** chiếm **38.22%** (`647` SP, giá TB \$32.16, thu hút lượng đánh giá lớn nhất với **32.584** lượt review), và nhóm **Cao cấp `Premium (>$60)`** chiếm **7.32%** (`124` SP, giá TB \$157.76).

---

## 4. Phân Tích Cảm Xúc & Khía Cạnh Khen/Chê Từ Khách Hàng AI/NLP (FR-2.4 & FR-2.5 – Dashboard 3)

### 4.1. Phân bố cảm xúc theo dòng sản phẩm trên 1.186 đánh giá khách hàng thực tế

| Sàn TMĐT | Quốc gia | Dòng sản phẩm | Tổng đánh giá | Điểm sao TB | Tích cực (`Positive`) | Trung lập (`Neutral`) | Tiêu cực (`Negative`) | Tỷ lệ Tích cực (%) | Tỷ lệ Tiêu cực (%) |
| :---: | :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `Etsy` | `USA` | Ly cốc sứ (`MUG_CUP`) | 423 | 2.98★ | 152 | 104 | 167 | 35.93% | 39.48% |
| `Etsy` | `USA` | Bộ ấm chén (`TEA_SET`) | 353 | 2.99★ | 142 | 73 | 138 | **40.23%** | 39.09% |
| `Etsy` | `USA` | Lọ hoa mỹ nghệ (`VASE_DECOR`) | 272 | 2.94★ | 106 | 50 | 116 | 38.97% | 42.65% |
| `Etsy` | `USA` | Bát đĩa bàn ăn (`DINNERWARE`) | 136 | 2.98★ | 54 | 31 | 51 | 39.71% | **37.50%** |
| `Amazon` | `USA` | Lọ hoa mỹ nghệ (`VASE_DECOR`) | 2 | 2.00★ | 0 | 0 | 2 | 0.00% | 100.00% |
| **Tổng** | **`USA`** | **Toàn bộ 4 dòng SP** | **1.186** | **2.97★** | **454** | **258** | **474** | **38.28%** | **39.97%** |

### 4.2. Các điểm nghẽn chất lượng nổi bật từ trích xuất 1.818 lượt khía cạnh (`nlp_aspect_quality_notes.csv`)
Phân tích **1.818 lượt đề cập khía cạnh** trích xuất từ `1.186` bình luận thực tế chỉ ra các điểm mạnh và cảnh báo kỹ thuật quan trọng trước khi đặt hàng sản xuất trong nước:
- **Khả năng chịu nhiệt & vệ sinh máy rửa bát (`Heat/Dishwasher` – Điểm mạnh nổi bật):** Đạt tỷ lệ khen ngợi cao nhất trên cả 4 dòng sản phẩm: **Lọ hoa mỹ nghệ** (`70.18%` tích cực), **Bộ ấm chén** (`65.67%` tích cực), **Ly cốc sứ** (`64.29%` tích cực) và **Bát đĩa bàn ăn** (`57.14%` tích cực).
- **Thiết kế, màu sắc & kích thước (`Design & Color` – Khía cạnh được nhắc nhiều nhất với 797 lượt):** Tỷ lệ khen ngợi đạt từ **47.54% đến 54.08%** (khen màu men đẹp, kiểu dáng sang trọng); các phản hồi tiêu cực (`26.53%–31.69%`) chủ yếu xoay quanh việc **kích thước thực tế nhỏ hơn kỳ vọng trên ảnh chụp** $\rightarrow$ *Cần ghi rõ kích thước đường kính/dung tích theo đơn vị inch và oz trên mô tả sản phẩm xuất khẩu.*
- **Đóng gói vận chuyển (`Packaging` – Cảnh báo ưu tiên số 1):** Tỷ lệ phàn nàn vỡ/hỏng khi giao hàng xuyên biên giới ở mức cao tại nhóm **Ly cốc sứ** (`71.95%` trên 82 lượt đề cập đến đóng gói/vận chuyển), **Bát đĩa bàn ăn** (`71.88%` trên 32 lượt), **Bộ ấm chén** (`66.67%` trên 81 lượt) và **Lọ hoa mỹ nghệ** (`65.31%` trên 49 lượt) $\rightarrow$ *Bắt buộc yêu cầu nhà cung cấp Việt Nam (Minh Long 1, Bát Tràng, Thế Giới Gốm) gia cố hộp carton 2 lớp và vách ngăn xốp định hình chống sốc.*
- **Độ bền kết cấu & lớp men (`Glaze Durability`):** Ghi nhận tỷ lệ phàn nàn từ `46.15%` đến `55.17%` liên quan đến độ dày thành gốm và vết nhám bề mặt $\rightarrow$ *Cần kiểm soát chặt nhiệt độ nung và mài nhẵn chân đế trước khi đóng kiện.*

---

## 5. Danh Mục Tệp Kết Quả Bàn Giao Cho CSDL & Dashboard BI

Toàn bộ kết quả phân tích trên dữ liệu thực tế đã được đồng bộ vào `data/integrated/` (`product_reviews.csv`, `review_aspects.csv`), CSDL PostgreSQL `ceramic_bi_db` và xuất thành 16 tệp tại `src/ai_nlp/outputs/`:
- **Phục vụ Dashboard 1 (Tổng quan thị trường):** `market_yearly_metrics.csv`, `market_potential_ranking.csv`, `key_markets_hs_breakdown.csv`, `trend_regional_51_states.csv`
- **Phục vụ Dashboard 2 (Phân tích thị hiếu):** `trend_weekly_trajectory.csv`, `trend_seasonality_quarterly.csv`, `trend_breakout_keywords.csv`, `taste_attribute_preferences.csv`, `taste_country_profiles.csv`, `taste_functional_features.csv`, `taste_price_distribution.csv`
- **Phục vụ Dashboard 3 (Phân tích khách hàng AI/NLP):** `nlp_review_predictions.csv`, `nlp_sentiment_summary.csv`, `nlp_review_aspects.csv`, `nlp_aspect_market_summary.csv`, `nlp_aspect_quality_notes.csv`
- **Gói JSON tổng hợp cho API/Website:** `dashboard_analysis_bundle.json`
