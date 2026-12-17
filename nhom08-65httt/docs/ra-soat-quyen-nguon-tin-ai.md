# Rà soát quyền dùng dữ liệu và tin cho AI

**Ngày đối chiếu:** 14/12/2026 (giờ Việt Nam)
**Phạm vi:** ICO, Giacaphe, Vietcombank và VietnamBiz.
**Ý nghĩa:** rà soát trang/điều khoản công khai để nhóm chốt policy; đây không phải ý kiến pháp lý hay giấy phép do chủ nguồn cấp.

## Kết luận để chốt policy

Chưa nguồn nào xác nhận công khai đủ cả bốn quyền của dự án: **thu thập định kỳ, lưu dữ liệu thô/đoạn trích, hiển thị lại và gửi dữ liệu cho AI**. Trang mở được, có RSS/XML/PDF hoặc nút tải Excel chỉ chứng minh có đường truy cập; không tự cấp phép cho crawl thường xuyên, lưu lâu dài, tái phân phối hoặc xử lý qua nhà cung cấp AI.

Tạm áp dụng cho tới khi có xác nhận theo từng mục đích: chỉ đọc để khảo sát và ghi nguồn/URL; không nạp toàn văn hay excerpt tin vào corpus; không hiển thị lại dữ liệu nguồn ra ngoài nhóm; không gửi tin, PDF/raw hoặc tỷ giá nguồn tới dịch vụ AI. Mọi bản raw đã có trong môi trường kỹ thuật cần được giữ ở vùng hạn chế truy cập theo hồ sơ dự án hiện hành, không đưa vào bộ đánh giá hoặc phát hành lại khi chưa chốt phạm vi quyền.

## Ma trận quyền theo nguồn

“Chưa xác nhận” nghĩa là chưa có điều khoản cấp quyền đủ rõ hoặc văn bản cho dự án; không khẳng định việc sử dụng chắc chắn bị cấm.

| Nguồn | Thu thập | Lưu raw/metadata/excerpt | Hiển thị lại | Gửi dữ liệu cho AI | Quyết định vận hành tạm thời |
| --- | --- | --- | --- | --- | --- |
| **ICO — I-CIP** | PDF giá công khai và lịch công bố công khai. ICO nói giá đăng hằng ngày, tải lên trước 10:00 GMT; Excel miễn phí theo yêu cầu cho thành viên ICO, tổ chức liên chính phủ và nhà nghiên cứu học thuật; nhóm khác liên hệ để nhận báo giá. Chưa thấy giấy phép crawl tự động. | Chưa thấy giấy phép mở hoặc thời hạn lưu raw/copy. Miễn phí truy cập học thuật không đồng nghĩa với quyền lưu và tái phân phối. | Trang ghi © ICO; chưa thấy quyền phát hành lại bảng/chuỗi đã trích xuất. Cần xác nhận nếu dashboard ra ngoài nhóm. | Không thấy điều khoản cho phép gửi dữ liệu hoặc PDF vào mô hình AI. | Chỉ dùng để khảo sát/đối chiếu hạn chế; giữ nguồn, ngày và đơn vị; xin xác nhận cho collector lưu định kỳ, dashboard và AI. |
| **Giacaphe — giá và RSS tin** | Trang giá và RSS truy cập công khai. Điều khoản tại thời điểm đối chiếu chỉ ghi “Nội dung đang được cập nhật…”. Chưa xác nhận quyền crawl tự động. | Chưa xác nhận lưu giá, tiêu đề, excerpt hay raw RSS. Giới hạn excerpt 220 ký tự trong collector là giới hạn kỹ thuật, không phải giấy phép. | Chưa xác nhận quyền phát lại giá/tiêu đề/excerpt. Trang giá nói dữ liệu tham khảo và có thể khác theo thời điểm, khu vực, đơn vị thu mua. | Chưa xác nhận quyền gửi RSS description, tiêu đề hay thân bài cho AI. | Tắt nạp RSS vào corpus; giữ URL để xin phép. Với giá, không phát hành lại số liệu cho tới khi có phạm vi dùng được chốt. |
| **Vietcombank — FX** | Trang chính thức có nút Excel và liên kết XML; trang ghi thời điểm cập nhật và giá chỉ mang tính tham khảo. Chưa thấy điều khoản về tần suất thu thập tự động hoặc giới hạn gọi XML. | Chưa thấy quyền lưu raw XML dài hạn hoặc lưu/đồng bộ lịch sử. | Chưa thấy quyền phát lại bảng FX trong dashboard; cần ghi nguồn/timestamp nếu được cấp phép. | Không thấy điều khoản cho phép gửi FX/XML tới dịch vụ AI; hiện chưa có nhu cầu gửi số FX cho AI. | Chỉ lấy mẫu kỹ thuật để đối chiếu khi môi trường được bật; không phát hành/đồng bộ định kỳ nếu chưa chốt. Gửi số FX ra AI: tắt. |
| **VietnamBiz — tin** | Metadata/bài viết đọc được trên web. Yêu cầu dẫn đúng cơ quan báo chí phát hành khi trích dẫn không phải giấy phép crawl định kỳ. | Chưa xác nhận quyền lưu tiêu đề, excerpt hoặc bài. Với bài tổng hợp/đăng lại, chưa rõ VietnamBiz có quyền cấp phép toàn bộ nội dung. | Chưa xác nhận quyền hiển thị lại excerpt/toàn văn. Dẫn nguồn không thay cho giấy phép. | Chưa xác nhận quyền gửi excerpt/toàn văn cho mô hình AI; cần xác định thêm quyền của chủ bài gốc và điều kiện lưu/huấn luyện của nhà cung cấp AI. | Không đưa vào danh mục AI “đã sạch” cho tới khi có xác nhận bằng văn bản hoặc điều khoản cấp phép phù hợp. |

## Điều khoản pháp luật cần lưu ý khi Hiếu chốt

Luật sửa đổi Luật Sở hữu trí tuệ 131/2025/QH15 có hiệu lực 01/04/2026; Nghị định 134/2026/NĐ-CP có hiệu lực 09/04/2026. Nghị định bổ sung cơ chế có điều kiện cho việc dùng văn bản/dữ liệu được bảo hộ nhằm nghiên cứu khoa học, thử nghiệm hoặc huấn luyện AI phi thương mại: phải có quyền tiếp cận hợp pháp, không né biện pháp bảo vệ, không gây thiệt hại bất hợp lý, tôn trọng quyền bảo lưu và không tạo đầu ra thay thế thị trường của tác phẩm. Cơ chế này không phải giấy phép chung để crawl, giữ raw, phát hành lại hoặc gửi dữ liệu cho bất kỳ nhà cung cấp nào. Nhóm nên ghi rõ mục đích, người nhận dữ liệu, retention/training của provider và căn cứ áp dụng trước khi coi một tin là “được phép”.

## Cần hỏi chủ nguồn trước khi đưa vào corpus 60 tin

Xin trả lời bằng văn bản hoặc điều khoản/API license có hiệu lực cho các câu hỏi sau:

1. Có được thu thập tự động những trường nào, theo tần suất nào, qua RSS/API nào và có giới hạn request không?
2. Có được lưu raw, tiêu đề, ngày, URL, excerpt bao nhiêu ký tự, trong bao lâu; cần xóa/ẩn dữ liệu khi nào?
3. Có được hiển thị lại nội bộ và công khai không; attribution, link, số liệu/đồ thị nào bắt buộc?
4. Có được gửi dữ liệu sang AI phục vụ nghiên cứu/thử nghiệm không; provider có được lưu, dùng để huấn luyện, chuyển tiếp hoặc lưu ngoài lãnh thổ không?
5. Quyền có bao gồm bài viết bên thứ ba/đăng lại, ảnh, bảng và nội dung người dùng gửi không?

Trong hồ sơ mỗi nguồn cần có `permission_ref`, phiên bản URL điều khoản, ngày kiểm tra, người xác nhận, phạm vi trường/mục đích, nơi nhận, thời hạn lưu và ngày hết hiệu lực. Chỉ gán `ready_for_ai=true` sau khi các trường bắt buộc được chốt.

## Nguồn công khai đã đối chiếu

- [ICO Public Market Information](https://ico.org/resources/public-market-information/) — công bố hằng ngày trước 10:00 GMT; Excel theo yêu cầu miễn phí cho thành viên, tổ chức liên chính phủ và nhà nghiên cứu học thuật; trang ghi © ICO.
- [Điều khoản sử dụng Giacaphe](https://giacaphe.com/gioi-thieu/dieu-khoan-su-dung/) — nội dung đang cập nhật; [RSS](https://feeds.feedburner.com/giacaphe) được liên kết trên site.
- [Trang giá Giacaphe](https://giacaphe.com/gia-ca-phe-noi-dia/) — ngày giá và tuyên bố dữ liệu tham khảo.
- [Tỷ giá Vietcombank](https://www.vietcombank.com.vn/vi-VN/KHCN/Cong-cu-Tien-ich/Ty-gia) — timestamp, tải Excel, liên kết XML và ghi chú “chỉ mang tính chất tham khảo”.
- [VietnamBiz](https://vietnambiz.vn/) — trang chủ và thông tin bản quyền/trách nhiệm nguồn đã đối chiếu; cần làm rõ quyền với nguồn bài gốc khi đăng lại.
- [Luật 131/2025/QH15](https://vanban.chinhphu.vn/?classid=1&docid=216511&org=&pageid=27160) · [Nghị định 134/2026/NĐ-CP](https://vanban.chinhphu.vn/?docid=217833&pageid=27160&typegroupid=4).

## Bổ sung: nguồn thay thế có điều khoản công khai

**Đối chiếu ngày 14/12/2026.** Các quyền dưới đây chỉ áp dụng cho loại tài liệu ghi ở cột phạm vi. “Có” không thay thế việc chốt cách thu tự động, chính sách retention của nhà cung cấp AI, hoặc quyền của thành phần bên thứ ba. Chưa thu bài/tin thật vào danh mục 60.

| `permission_ref` | Nguồn và phạm vi phù hợp | Thu thập | Lưu | Hiển thị lại | Gửi AI | Điều kiện và quyết định |
| --- | --- | --- | --- | --- | --- | --- |
| `PR-ICO-CMR-01` | [ICO Coffee Market Reports](https://ico.org/resources/coffee-market-report/), chỉ tài liệu báo cáo có ghi chú cấp quyền tái sử dụng. Ghi chú trong [một báo cáo mẫu của ICO](https://ico.org/documents/cy2021-22/cmr-0222-e.pdf) cho phép sử dụng, sao chép và truyền tải toàn bộ/một phần, bằng bất kỳ phương tiện nào, với điều kiện ghi rõ ICO là nguồn. | **Có điều kiện:** lấy báo cáo cụ thể từ trang chính thức; quyền crawl toàn site/lập lịch tự động không được nêu. | **Có** đối với nội dung báo cáo thuộc ghi chú; lưu nguồn, phiên bản/ngày và ghi nhận thay đổi. | **Có** đối với tài liệu trong phạm vi ghi chú; ghi nguồn ICO. | **Chưa chốt theo provider:** điều khoản cho phép truyền tải nhưng không nêu riêng AI, lưu prompt hay huấn luyện/retention của provider. Chỉ đưa vào AI nội bộ/đã duyệt sau khi chốt các mục này. | Ứng viên tin thị trường tốt nhất, nhưng mỗi báo cáo phải kiểm tra có đúng ghi chú đó. Không suy rộng sang I-CIP hằng ngày/API/thống kê trả phí. |
| `PR-FAO-NR-01` | [Thông cáo báo chí FAO](https://www.fao.org/newsroom/), chỉ news release do FAO phát hành; trang điều khoản nói FAO khuyến khích sử dụng không hạn chế và không cần xin phép chính thức để tái tạo news releases. Có [tin về cà phê](https://www.fao.org/geneva/news/8/en) trong newsroom. | **Có điều kiện:** được dùng news release chính thức; điều khoản không quy định rõ tần suất crawler/RSS harvesting. | **Có điều kiện:** giữ bản tin FAO-owned và metadata; loại ảnh, bảng hoặc đoạn ghi rõ thuộc bên thứ ba. | **Có** đối với news release trong phạm vi điều khoản; ghi trích dẫn FAO, không hàm ý FAO bảo trợ. | **Chưa chốt theo provider:** điều khoản không nêu xử lý AI, data retention hoặc huấn luyện. | Ứng viên phù hợp để tổ chức bài phát hành của tổ chức; trước khi thu định kỳ phải duyệt chính sách retrieval và AI provider. |
| `PR-WB-PINK-01` | [World Bank Commodity Prices / Pink Sheet](https://datacatalog.worldbank.org/search/dataset/0038238/commodity-prices-history-and-projections), gồm chuỗi giá hàng tháng, không phải bài báo. Trang dataset ghi rõ CC BY 4.0; [trang giá chính thức](https://www.worldbank.org/en/research/commodity-markets) liên kết file tháng. | **Có** theo giấy phép dataset cho bản được gắn CC BY; tải qua file/link chính thức, theo giới hạn truy cập hợp lý. | **Có** theo CC BY 4.0. | **Có** theo CC BY 4.0 khi ghi công và chỉ rõ thay đổi. | **Có theo giấy phép dữ liệu CC BY 4.0** (sao chép/chuyển đổi/phân phối mọi định dạng, mọi mục đích); vẫn cần dùng provider đã duyệt. Metadata mô tả Coffee (ICO), nên phải giữ attribution/provenance và kiểm tra phần dữ liệu bên thứ ba trước khi dùng đúng chuỗi cà phê. | Dùng được làm đối chứng giá tháng, không dùng để lấp danh mục bài tin. Xác minh đúng series và nguồn phụ trong workbook tháng hiện hành trước khi nạp. |
| `PR-FAOSTAT-01` | [Điều khoản cơ sở dữ liệu thống kê FAO](https://www.fao.org/contact-us/terms/db-terms-of-use/en), áp dụng FAOSTAT và các CSDL thống kê liệt kê, dữ liệu cà phê sản xuất/thương mại chứ không phải tin. | **Có** khi metadata của dataset không đưa giấy phép khác. | **Có**, kèm citation và tuân thủ điều khoản bổ sung. | **Có điều kiện:** CC BY 4.0 cho phép tái phổ biến; không được dùng dữ liệu để quảng bá doanh nghiệp/sản phẩm/dịch vụ; kiểm tra quyền của bên thứ ba. | **Chưa chốt:** điều khoản không nêu riêng xử lý AI/provider. Chỉ dùng cho nghiên cứu không quảng bá thương mại, và sau khi xử lý rủi ro third-party/provider. | Dùng được làm ngữ cảnh sản lượng/thương mại trong nghiên cứu phù hợp; không phải nguồn tin. |

### Nguồn đã khảo sát nhưng chưa đưa vào danh sách đủ quyền

[USDA FAS PSD Online](https://apps.fas.usda.gov/psdonline/) có API chính thức và dữ liệu cung-cầu cà phê, nhưng trang/API tìm thấy chỉ chứng minh cách truy cập; chưa tìm thấy giấy phép/điều khoản tái sử dụng gắn với PSD cụ thể. Vì vậy chưa gán quyền lưu, hiển thị hoặc gửi AI và không tính là nguồn đã đạt tiêu chí.

### Chốt vận hành cho bộ 60 tin

- Mã `PR-*` trong sổ quyền là **tham chiếu ứng viên**, không phải trạng thái được duyệt cho dự án. Các trường `permission_ref` của 60 slot để trống cho tới khi Hiếu chốt phạm vi sử dụng và provider AI.
- Nguồn tin phù hợp để tiếp tục xét là ICO Coffee Market Reports và FAO news releases. Phạm vi của chúng là tài liệu phát hành chính thức; không tự động bao gồm bài của báo bên thứ ba, ảnh, biểu đồ bên thứ ba hoặc nội dung được đăng lại.
- Trước lần thu thật, ghi nhận người duyệt, phiên bản điều khoản, phương thức/tần suất thu, thời hạn lưu, quyền hiển thị, AI endpoint, retention/training và attribution trong `permission_ref`. Khi thiếu một mục, trạng thái vẫn là `BLOCKED_PENDING_RIGHTS`.
- Nguồn giá/thống kê World Bank và FAOSTAT là ứng viên cho đối chứng định lượng riêng; không được gán vào tập tin chỉ vì có giấy phép dữ liệu mở.

### Artifact liên quan

- [Khung 60 tin (20 development / 40 holdout)](testing/danh-muc-60-tin-template.xlsx) — 60 slot rỗng, chưa có bài thật.
- [Bảng 20 mẫu giá/FX](testing/doi-chieu-20-mau-gia-fx.xlsx) — ghi riêng kiểm PDF nguồn và trạng thái đối chiếu hệ thống.
- [Provenance ba mẫu VCB cũ](provenance-vcb-mau-cu.md) — phân biệt bản ghi biên bản với raw XML gốc còn thiếu.
