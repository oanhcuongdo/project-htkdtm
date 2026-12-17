# Vận hành n8n đa nguồn và cảnh báo (CF-003K)

## Luồng và điều kiện trước khi bật

| Nguồn | Workflow | Lịch trong bản xuất |
| --- | --- | --- |
| ICO | `ico-daily-collection.json` | 14:30 ICT mỗi ngày. |
| Frankfurter USD/VND | `frankfurter-collection.json` | 14:30 ICT mỗi ngày. |
| VCB | `vcb-collection.json` | 14:30 ICT mỗi ngày. |
| Giá Giacaphe | `giacaphe-price-collection.json` | 14:30 ICT mỗi ngày. Lấy trang mới nhất có giá nội địa và kỳ hạn công bố lại; chạy vùng/archive là luồng riêng. |
| RSS Giacaphe | `giacaphe-news-daily-collection.json` | 14:30 ICT mỗi ngày. Xác nhận quyền nguồn và lịch công bố trước khi bật. |
| Theo dõi độ mới RSS | `giacaphe-news-freshness-monitor.json` | 14:30 ICT mỗi ngày. Chờ 2 phút trước khi kiểm tra RSS để collector có thời gian ghi kết quả. |

File export đều ở trạng thái inactive. Khi import hoặc cập nhật workflow, gán credential Header Auth **CafeFlow Internal Token** cho cả node collector và node `Evaluate Collection Alerts`. Tên header là `X-Internal-Token`. Giá trị lấy từ môi trường đang triển khai và chỉ lưu trong credential n8n.

<a name="ap-dung-lich-1430-sau-khi-lay-code-moi"></a>

## Áp dụng lịch 14:30 sau khi lấy code mới

- Máy mới nhập workflow từ `src/n8n/workflows/` và gắn Header Auth. Các bản xuất để inactive. Bật riêng workflow đã đủ điều kiện.
- Máy đã import workflow cần cập nhật trong n8n vì Docker Compose không tự đồng bộ JSON vào volume. Trên workflow hiện có, ghi lại trạng thái Active, tắt tạm nếu đang bật, đặt Schedule Trigger hằng ngày lúc 14:30 với timezone `Asia/Ho_Chi_Minh`, rồi lưu và bật lại đúng workflow trước đó đã bật. Giữ workflow ID, credential và volume để log cũ vẫn tra được. Kiểm tra chỉ có một bản mỗi workflow đang bật.
- Với **Vietcombank FX Collection** và **Giacaphe Price Collection** đã import từ bản cũ, thêm node `Schedule Trigger` song song với `Manual Trigger`. Chọn `Days`, mỗi 1 ngày lúc 14:30, timezone workflow `Asia/Ho_Chi_Minh`. Nối lịch trực tiếp vào `Trigger Vietcombank FX Collector` hoặc `Trigger Giacaphe Price Collector` tương ứng. Lưu, kiểm tra credential và bật **Active** trên môi trường chạy lịch. Trong **Executions**, mở lượt chạy từ `Daily 14:30 ICT` và lấy `run_id` từ node collector để đối chiếu lịch sử.
- Với **Giacaphe News Freshness Monitor**, lấy thêm node `Wait for RSS Collection` từ bản export cập nhật và nối `Schedule Trigger → Wait for RSS Collection → Check Collector Freshness`. Giữ đường Manual Trigger gọi kiểm tra trực tiếp.
- Nếu chạy theo khung giờ để thu R14, khởi động cùng project Compose khoảng **14:15 ICT**, đợi DB, web và n8n healthy, rồi để n8n tự kích hoạt 14:30. Sau khi tất cả lần chạy đã kết thúc, kể cả monitor nếu bật, lưu execution ID và kết quả rồi chạy lệnh Compose `stop` với cùng bộ file và env đã dùng lúc khởi động. Giữ volume giữa các ngày. Ghi lại kỳ bỏ lỡ hoặc lỗi và lưu các lượt chạy tay riêng.

## Hiển thị mô tả RSS Giacaphe trên trang Tin thị trường

Khi phạm vi hiển thị mô tả RSS của nguồn đã được xác nhận, đặt `CAFEFLOW_GIACAPHE_RSS_DESCRIPTION_ENABLED=1` trong `src/.env` rồi chạy `docker compose up -d --build web`. Staging dùng `STAGING_GIACAPHE_RSS_DESCRIPTION_ENABLED`. Lượt thu RSS kế tiếp sẽ cập nhật phần `description` hoặc `summary` của các bài còn trong feed, tối đa 1.200 ký tự mỗi bài. Mở bài từ danh sách để xem phần **Tóm tắt từ RSS** trong trang chi tiết. Collector bỏ phần lặp tiêu đề và dòng chân bài của feed, giữ các đoạn mô tả có nội dung. Độ dài tùy phần nguồn cung cấp. Collector chỉ đọc feed, mô tả lưu riêng với đầu vào AI và API excerpt. Khi để cờ ở `0`, web ẩn mô tả và collector xóa mô tả của những bài được đồng bộ lại.

### Ý chính từ bài gốc

Node `Build Article Highlights` chạy sau khi thu RSS thành công, kể cả khi chạy tay. Node xét tối đa 3 bài trong feed mỗi lượt, ưu tiên bài mới nhất chưa có ý chính hoặc có phiên bản RSS vừa thay đổi. Nội dung đã biên tập được giữ khi phiên bản RSS giữ nguyên. Backend chọn tối đa ba đoạn văn nguyên vẹn từ bài gốc, ưu tiên đoạn có dữ kiện và giữ thứ tự xuất hiện trong bài. Các bản trích tự động còn bị cắt giữa câu được ưu tiên làm mới khi bài vẫn còn trong feed. Trang danh sách giữ cách hiển thị hiện tại. Khi không có trích đoạn phù hợp hoặc nguồn lỗi, web dùng mô tả RSS nếu có. Bước đánh giá cảnh báo vẫn tiếp tục nếu node này lỗi. Các số `checked`, `saved` và `fetch_failed` xem trong output của node.

Cờ mặc định tắt ở môi trường mới. Khi đã xác nhận quyền hiển thị nguyên đoạn và muốn bật, đặt `CAFEFLOW_GIACAPHE_ARTICLE_HIGHLIGHTS_ENABLED=1` trong `src/.env` và giữ cờ mô tả RSS ở `1` để có phương án dự phòng. Staging/R14 dùng `STAGING_GIACAPHE_ARTICLE_HIGHLIGHTS_ENABLED=1`. Từ `src/`, chạy `docker compose up -d --build web` rồi `docker compose exec -T web python manage.py migrate --check`. Bước này lưu các trích đoạn và mã phiên bản RSS, không lưu HTML hay đưa nội dung vào pipeline AI.

Cập nhật `giacaphe-news-daily-collection.json` trong n8n, giữ workflow ID `cafeflow-giacaphe-news-daily-collection` và gán credential **CafeFlow Internal Token** cho node mới. Với workflow đang hoạt động, có thể mở bản JSON mới trong workflow tạm để sao chép node vào canvas hiện có, nối nhánh true của `Check Collector Result` qua node mới đến `Evaluate Collection Alerts`, rồi cập nhật URL của node cảnh báo theo file JSON. Xóa bản tạm sau khi kiểm tra, bật lại workflow hiện có và giữ lịch 14:30 ICT. Chạy thử `Manual Trigger`, mở output node mới và vào chi tiết một bài để đối chiếu.

### Tự động thu tỷ giá tham chiếu Frankfurter

Workflow `frankfurter-collection.json` chạy lúc **14h30 ICT** mỗi ngày và có Manual Trigger. Django gọi Frankfurter v2 cho cặp USD/VND theo khoảng ngày mặc định của `collect_frankfurter`. Lượt chạy ghi `CollectionRun` và số dòng tạo mới, sửa, giữ nguyên hoặc loại bỏ. Collector giữ cơ chế chống trùng khi chạy lại. Tỷ giá tham chiếu Frankfurter được hiển thị riêng với tỷ giá thương mại Vietcombank.

Sau khi lấy code mới, từ `src/` chạy `docker compose up -d --build web n8n`. Trong n8n, nhập riêng `src/n8n/workflows/frankfurter-collection.json`, gắn credential **CafeFlow Internal Token** cho node `Trigger Frankfurter FX Collector`, chạy tay một lượt rồi bật workflow nếu đạt. Kiểm tra node `Log Success`, trang **Nguồn dữ liệu** và mục **Tỷ giá tham chiếu USD/VND** trên `/market/exchange-rates/`. Bản export để inactive.

## Bàn giao trước khi bật lịch thật

| Người | Phần đã có trên nhánh | Thông tin cần ghi lại |
| --- | --- | --- |
| Hiệp | ICO tháng lịch sử `045809c`/`fba2ee4`, VCB `8ac1505`, giá Giacaphe `4e28902`, RSS Giacaphe `a6b85df`. Có dữ liệu thật ICO/VCB và báo cáo staging RSS. | Cho từng nguồn, ghi URL và trường được phép thu/lưu/hiển thị, căn cứ hoặc xác nhận quyền, giờ công bố theo ICT và cách xử lý ngày nghỉ. Với giá Giacaphe, ghi phạm vi giá nội địa/kỳ hạn công bố lại và đính kèm run thật có kết quả kiểm tra chạy lặp. [R01–R03](theo-doi-nghiem-thu.md) · [Rà soát quyền nguồn tin](ra-soat-quyen-nguon-tin-ai.md) |
| Huy | CF-008D.2 `e50635b`, CF-008D.3 `d7ca47e`, CF-008E–F `7db505f`. | Chốt cùng Hiếu rule theo nguồn, loại dữ liệu, selector, ngưỡng và đơn vị, priority cơ sở, phiên bản policy. Nếu cần nâng priority theo độ nghiêm trọng, ghi thêm ngưỡng nâng mức để Hiếu đối chiếu khả năng cấu hình. [Hợp đồng pipeline](tich-hop-luu-canh-bao.md) |
| Hiếu | Endpoint và workflow CF-003K. | Sau khi có thông tin từng nguồn, đối chiếu hoặc tạo `AlertRule` trên đúng CSDL và cấu hình ID. Gắn credential, áp dụng lịch VCB/giá Giacaphe từ bản export, kiểm tra lần chạy đầu tiên và ghi đủ minh chứng R14. |

## Chạy trên staging

1. Từ `src/`, dùng `n8n/staging.env.example` làm mẫu tạo `n8n/.env.staging`. Chọn `STAGING_PROJECT` riêng và hai cổng loopback chưa dùng. Đặt token và khóa mã hóa riêng cho staging.
2. Chạy `docker compose --env-file n8n/.env.staging -f compose.n8n-staging.yaml up -d --build`. Mở n8n ở cổng staging đã chọn, import các file JSON cần kiểm thử và gắn Header Auth cho các node HTTP. Giữ workflow inactive trong lúc chạy thử thủ công.
3. Dùng API giả lập hoặc fixture để thử luồng thu thành công, khóa bận, lỗi API và timeout. Khi đã có dữ liệu được phép dùng, kiểm một lượt với collector tương ứng và đối chiếu `CollectionRun`. Policy staging có thể dùng rule thử nghiệm với ID của CSDL staging. Bỏ trống policy nếu chỉ kiểm thu thập để nhận `skipped`.

## Endpoint nội bộ và cách xử lý lỗi

- `POST /api/v1/internal/collectors/vcb/` và `POST /api/v1/internal/collectors/giacaphe/` nhận `{}`. Backend chọn URL cấu hình của VCB và trang hiện hành Giacaphe. Luồng ICO và RSS tiếp tục dùng endpoint đã có.
- Collector trả `run_id`, trạng thái, HTTP của nguồn, các số đếm, thời gian và metadata raw phù hợp. Các khóa PostgreSQL là ICO `813001`, VCB `813002`, giá Giacaphe `813003`, RSS `813004`. Lỗi xác thực là `403` hoặc `503` nếu thiếu cấu hình, dữ liệu không hợp lệ là `400`, khóa bận là `409` và lỗi collector là `502`.
- Sau khi collector trả `200` và `status=succeeded`, workflow gọi `POST /api/v1/internal/collection-runs/{id}/alerts/` với `{}`. Endpoint chỉ nhận run đã hoàn thành thành công. Rule được đánh giá theo `finished_at` của run để việc gửi lại tham chiếu cùng mốc thời gian. Dùng endpoint này nếu cần thử lại bước cảnh báo; pipeline sẵn có chống trùng theo rule/evidence.
- Bước cảnh báo trả `200` gồm `run_id`, `stream`, `status=evaluated` hoặc `skipped` và kết quả mỗi rule. Trạng thái rule `not_met`, `unavailable` hoặc `skipped` vẫn được ghi để phân biệt với `created` và `existing`. Rule lỗi làm bước trả `502`. Cấu hình không hợp lệ hoặc lỗi database ở bước cảnh báo trả `503`. Run không có trả `404`, run chưa thành công hoặc không thuộc nguồn hỗ trợ trả `409`.
- Giữ retry GET có giới hạn ở collector. Node n8n dừng khi `POST` timeout hoặc mất phản hồi. Khi xảy ra trường hợp này, đối chiếu `CollectionRun` trước khi chạy lại vì backend có thể đã ghi dữ liệu. ICO dùng cùng chính sách để tránh tạo thêm run sau mất phản hồi. Các node log mã lỗi từ API; thông báo exception gốc nằm ở kênh vận hành.

## Cấu hình policy theo môi trường

Đặt `N8N_ALERT_CONFIG` trong Compose mặc định hoặc `STAGING_N8N_ALERT_CONFIG` trong staging env. Bỏ trống hoặc dùng `{}` để trả `skipped` ở bước cảnh báo mà vẫn thu dữ liệu. Các stream là `ico`, `vcb`, `giacaphe-price`, `giacaphe-news`. Mỗi stream nhận tối đa 25 ID rule khác nhau. Backend kiểm tra rule giá theo nguồn của chuỗi giá và rule chất lượng theo nguồn/loại dữ liệu.

Ví dụ minh họa, thay ID và priority bằng giá trị đã được nhóm xác nhận:

```json
{
  "policy_version": "validated-policy-v1",
  "priority_by_type": {"data_quality_stale": "medium"},
  "rule_ids_by_stream": {"vcb": [12]}
}
```

Tầng cấu hình này ánh xạ **priority cơ sở** theo loại rule. Khi cần escalation theo ngưỡng priority, phối hợp Huy mở rộng cấu hình có version. Cảnh báo ngân sách cần snapshot thu mua nên không nằm trong luồng sau collector.

## Kết quả kiểm chứng CF-003K

n8n 1.106.3 chạy thủ công trong Docker cô lập, dùng HTTP giả lập có kiểm tra Header Auth và body JSON. Các ca sau đều đạt:

| Ca kiểm thử | Kết quả quan sát |
| --- | --- |
| ICO, VCB, giá Giacaphe | Mỗi lần gọi đúng collector, sau đó gọi API cảnh báo theo run ID trả về. Cả ba nhận kết quả đánh giá giả lập có event ID. |
| RSS Giacaphe | Gọi đúng API cảnh báo. Trạng thái `skipped` cho phép workflow kết thúc thành công khi chưa bật rule. |
| Độ mới RSS | Dữ liệu mới đi nhánh thành công. Dữ liệu quá hạn làm workflow báo lỗi. |
| Collector bận hoặc lỗi | VCB HTTP 409, giá Giacaphe HTTP 502. Mỗi ca chỉ gửi một request và dừng trước bước cảnh báo. |
| Phản hồi cảnh báo lỗi | RSS HTTP 503 và ICO HTTP 200 với `status=failed` cùng đi nhánh lỗi, không đến node `Log Success`. |
| Timeout | Bản sao thử nghiệm của VCB giảm timeout xuống 650 ms để tái hiện nhanh. n8n dừng sau đúng một request. File xuất vẫn giữ timeout 60 giây. |

Bộ test backend ở mốc `0dcbe23` đã đạt 400/400 trên PostgreSQL cô lập, gồm ca lưu và dùng lại event theo cùng rule/run. Kiểm thử n8n lần này xác nhận đường đi của workflow với phản hồi giả lập. Minh chứng R14 cần các lần chạy theo lịch trên nguồn thật đã chốt.

## Môi trường chạy R14

**Phương án vận hành:** Dùng một máy nhóm có Docker Compose v2, mạng ổn định, Docker tự khởi động lại sau khi máy reboot và tắt chế độ ngủ trong khung chờ và chạy tác vụ. Dùng máy nhóm luôn bật hoặc khởi động hằng ngày trước giờ lịch theo hướng dẫn ở trên. Dùng project riêng `cafeflow-r14` với volume PostgreSQL và n8n riêng. Giữ timezone `Asia/Ho_Chi_Minh`, 336 giờ lưu execution và cổng chỉ mở trên loopback như Compose staging. Ghi tên máy, người trực và SHA triển khai trong bảng log trước khi bắt đầu. Khi đổi máy, sao lưu DB, volume n8n và giữ nguyên khóa mã hóa để credential cũ vẫn dùng được.

Từ `nhom08-65httt/src`, tạo `n8n/.env.r14` từ `n8n/staging.env.example`. Đặt `STAGING_PROJECT=cafeflow-r14`, chọn hai cổng chưa dùng và tạo mật khẩu, token, khóa riêng. Khi chuẩn bị, để `STAGING_N8N_ALERT_CONFIG` trống. Lệnh bên dưới dùng file Compose staging làm nền, bổ sung tự khởi động lại và healthcheck cho phiên chạy R14:

```sh
docker compose --env-file n8n/.env.r14 -f compose.n8n-staging.yaml -f compose.r14.yaml config --quiet
docker compose --env-file n8n/.env.r14 -f compose.n8n-staging.yaml -f compose.r14.yaml up -d --build --wait --wait-timeout 180
docker compose --env-file n8n/.env.r14 -f compose.n8n-staging.yaml -f compose.r14.yaml ps
```

Nhập các workflow cần nghiệm thu ở trạng thái inactive và gắn credential. Chạy thử bằng fixture hoặc chỉ gọi endpoint kiểm tra độ mới RSS để xác minh kết nối nội bộ. Khi Huy duyệt policy, tạo hoặc đối chiếu `AlertRule` trong DB R14, điền ID thực vào `STAGING_N8N_ALERT_CONFIG` và chạy lại lệnh `up` để web nhận cấu hình. Kiểm tra step cảnh báo trả `evaluated` cho nguồn sẽ bật. Nếu Docker dừng hoặc một mốc theo lịch bị bỏ lỡ, ghi thời gian gián đoạn, mở lại stack và kiểm tra kỳ tiếp theo. Lượt chạy bù thủ công được ghi riêng và không lấp ngày thiếu execution theo lịch.

## Thứ tự bật và policy cần xác nhận

| Thứ tự | Nguồn | Cấu hình chuẩn bị | Điểm xác nhận để bật |
| --- | --- | --- | --- |
| 1 | ICO | Ưu tiên chạy trước. Lịch export 14:30 ICT. Đề xuất rule đầu tiên `data_quality_stale` cho `ico / price / robustas`, priority `medium`, tuổi lớn hơn 3 ngày lịch ICT làm mốc thử để kiểm hai ca sát ngưỡng. | Hiệp xác nhận quyền và lịch công bố, kể cả ngày nghỉ. Huy duyệt ngưỡng theo lịch đó. Chạy thử và kiểm tra ID rule trước lần theo lịch. |
| 2 | VCB | Chuẩn bị bộ chọn `vietcombank / fx / USD / sell`, rule quá hạn theo giây, priority đề xuất `medium`. | Hiệp xác nhận quyền, giờ cập nhật và ngày nghỉ. Huy chốt số giây chờ. Lịch workflow là 14:30 ICT. Đối chiếu giờ hiệu lực FX trong lần chạy. |
| 3 | Giá Giacaphe | Chuẩn bị luồng giá nội địa. Các chuỗi kỳ hạn công bố lại cần xác nhận phạm vi riêng. | Hiệp xác nhận quyền, giờ công bố và minh chứng collector giá thật. Huy chốt selector, ngưỡng và đơn vị. Lịch workflow là 14:30 ICT. Đối chiếu ngày hiệu lực giá trong lần chạy. |
| 4 | RSS Giacaphe | Thu RSS và khởi động monitor lúc 14:30 ICT. Monitor chờ 2 phút trước khi đọc trạng thái. Monitor dùng 36 giờ tính từ lần thu thành công, rule nghiệp vụ dùng tuổi của tin theo thời gian đăng. | Hiệp xác nhận quyền lưu và hiển thị metadata, lịch nguồn. Huy duyệt ngưỡng tính theo thời gian đăng. Bật monitor riêng khi đã kiểm được luồng RSS. |

Cấu hình rule ICO để Huy review hoặc để dùng trên DB thử nghiệm:

```json
{"kind":"price","source_code":"ico","series_code":"robustas","threshold_days":3}
```

Dùng loại `data_quality_stale` và priority `medium`. Với dữ liệu hợp lệ, tuổi 3 ngày vẫn trong ngưỡng, tuổi 4 ngày mới quá hạn. Ngưỡng tính theo ngày lịch nên cần kiểm cả kỳ nghỉ dài trước khi duyệt chạy thật.

Huy duyệt nghiệp vụ theo [đề xuất policy của nhóm](chinh-sach-canh-bao-van-hanh.md). Sau khi duyệt, dùng phiên bản `cafeflow-ops-v1`. Chỉ đưa rule nghiệp vụ đã duyệt vào cấu hình của cửa sổ đo. Ghi phiên bản rule, policy và nguồn được bật. Bắt đầu với một nguồn, kiểm tra execution theo lịch đầu tiên rồi mới mở nguồn tiếp theo đã đủ điều kiện. Kỳ 7 ngày của nguồn bật sau tính từ lần chạy theo lịch hợp lệ đầu tiên của nguồn đó.

## Thu minh chứng R14

1. Sau khi chốt nguồn và policy, bật workflow đã duyệt trên môi trường sẵn sàng trong khung lịch, dùng `Asia/Ho_Chi_Minh`. Giữ volume `n8n-data` và retention hiện có 336 giờ.
2. Ghi ít nhất 7 ngày lịch liên tiếp. Mỗi execution lưu ID, timestamp, chế độ chạy tự động, nguồn, run ID, trạng thái ETL và kết quả rule/event ID. Đối chiếu run qua API CF-003J. Ghi cả lỗi và kỳ nguồn không công bố. Ghi rõ lần nào cảnh báo trả `skipped` để tách khỏi lần đã đánh giá rule. Dùng manual/CLI làm minh chứng kiểm thử, và dùng execution theo lịch để nghiệm thu R14.
3. Khi cập nhật nhánh, kiểm thử bằng `python manage.py test market.tests.test_collection_workflow`. Báo cáo [staging trước CF-003K](testing/N8N-INTEGRATION-REPORT.md) ghi nhận các lần manual trước thay đổi này. Bản ghi đó không thay thế minh chứng lịch hoặc runtime các node mới.

Ghi kết quả mỗi ngày vào hồ sơ nhóm trước khi n8n dọn lịch sử. Một dòng nên có ngày giờ ICT, tên máy và SHA (hoặc tham chiếu phiên chạy), stream, workflow/execution ID, chế độ `scheduled`, `CollectionRun` ID, trạng thái ETL và số dòng, kết quả từng rule hoặc event ID, cùng phiên bản policy/rule. Ghi riêng ngày nghỉ, lỗi, lần chạy bù và lý do `skipped`. Khi đủ 7 ngày liên tiếp cho phạm vi được duyệt, gửi Huy bảng log và đối chiếu ít nhất một execution đầu cuối với API lịch sử thu thập và kết quả rule.

Mẫu ghi một dòng cho mỗi lần chạy theo lịch:

| Ngày giờ ICT | Workflow / execution ID | Nguồn / run ID | Trạng thái ETL | Rule / event ID hoặc lý do bỏ qua |
| --- | --- | --- | --- | --- |
| YYYY-MM-DD HH:mm | Tên workflow / ID | Mã nguồn / ID | Thành công, lỗi hoặc kỳ không công bố | ID và trạng thái |
