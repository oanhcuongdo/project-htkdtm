-- CF-005: Chọn 20 quan sát hiện hành mới nhất cho đối chiếu thủ công.
-- Tệp bảng đối chiếu lưu tại nhom08-65httt/docs/testing/doi-chieu-20-mau-gia-fx.xlsx:
-- hiện gồm 17 dòng ICO từ PDF và 3 dòng VCB từ biên bản nội bộ cũ (chưa đủ minh chứng raw trực tiếp), 0 dòng Giacaphe.
-- Chỉ đọc. Trả nguồn, ngày/giờ hiệu lực, giá, đơn vị, raw_document hash/byte-count.
-- Nếu nguồn chưa được nạp thì số trả về có thể dưới 20; không bù bằng dữ liệu giả.

WITH candidates AS (
    SELECT s.code AS source,
           'price'::text AS data_type,
           series.code AS item_code,
           series.name AS item_name,
           (o.effective_date::timestamp AT TIME ZONE 'Asia/Ho_Chi_Minh') AS effective_at,
           o.value AS value,
           series.currency AS currency_code,
           series.unit AS unit,
           o.id AS observation_id,
           r.id AS run_id,
           r.source_url AS source_url,
           d.id AS raw_document_id,
           d.content_hash AS raw_sha256,
           octet_length(d.payload) AS raw_bytes
    FROM dw_price_observation AS o
    JOIN dw_price_series AS series ON series.id = o.series_id
    JOIN market_source AS s ON s.id = series.source_id
    JOIN raw_collection_run AS r ON r.id = o.run_id
    LEFT JOIN raw_document AS d ON d.id = r.raw_document_id
    WHERE s.code IN ('ico', 'giacaphe')
      AND o.is_current = TRUE
      AND o.value > 0

    UNION ALL

    SELECT s.code AS source,
           'fx'::text AS data_type,
           fx.currency_code || ':' || fx.rate_type AS item_code,
           fx.currency_name || ' — ' || fx.rate_type AS item_name,
           fx.effective_at AS effective_at,
           fx.value AS value,
           fx.currency_code AS currency_code,
           'VND/' || fx.currency_code AS unit,
           fx.id AS observation_id,
           r.id AS run_id,
           r.source_url AS source_url,
           d.id AS raw_document_id,
           d.content_hash AS raw_sha256,
           octet_length(d.payload) AS raw_bytes
    FROM dw_fx_observation AS fx
    JOIN market_source AS s ON s.id = fx.source_id
    JOIN raw_collection_run AS r ON r.id = fx.run_id
    LEFT JOIN raw_document AS d ON d.id = r.raw_document_id
    WHERE s.code = 'vietcombank'
      AND fx.currency_code = 'USD'
      AND fx.is_current = TRUE
      AND fx.value > 0
), ranked AS (
    SELECT ROW_NUMBER() OVER (
               ORDER BY effective_at DESC, source, data_type, item_code, observation_id DESC
           ) AS sample_rank,
           COUNT(*) OVER () AS eligible_count,
           candidates.*
    FROM candidates
)
SELECT sample_rank,
       eligible_count,
       source,
       data_type,
       item_code,
       item_name,
       effective_at,
       value,
       currency_code,
       unit,
       observation_id,
       run_id,
       source_url,
       raw_document_id,
       raw_sha256,
       raw_bytes
FROM ranked
WHERE sample_rank <= 20
ORDER BY sample_rank;

-- =============================================================================
-- CF-005B: đối chiếu đúng 20 mẫu trong docs/testing/doi-chieu-20-mau-gia-fx.xlsx.
-- Trả một revision mới nhất cho từng khóa mẫu, giá trị kỳ vọng, trạng thái khớp,
-- cùng run/source_url/raw_document/hash để lưu minh chứng. Không thay bằng mẫu giả.
-- =============================================================================
WITH expected (
    sample_id, source_code, data_type, item_code,
    effective_date, effective_at, expected_value, expected_unit
) AS (
    VALUES
    ('S01','ico','price','i-cip',DATE '2026-11-26',NULL::timestamptz,240.02::numeric,'usd_cent_per_lb'),
    ('S02','ico','price','colombian-milds',DATE '2026-11-26',NULL::timestamptz,336.67::numeric,'usd_cent_per_lb'),
    ('S03','ico','price','other-milds',DATE '2026-11-26',NULL::timestamptz,316.24::numeric,'usd_cent_per_lb'),
    ('S04','ico','price','brazilian-naturals',DATE '2026-11-26',NULL::timestamptz,274.71::numeric,'usd_cent_per_lb'),
    ('S05','ico','price','robustas',DATE '2026-11-26',NULL::timestamptz,140.27::numeric,'usd_cent_per_lb'),
    ('S06','ico','price','i-cip',DATE '2026-11-27',NULL::timestamptz,245.62::numeric,'usd_cent_per_lb'),
    ('S07','ico','price','colombian-milds',DATE '2026-11-27',NULL::timestamptz,342.55::numeric,'usd_cent_per_lb'),
    ('S08','ico','price','other-milds',DATE '2026-11-27',NULL::timestamptz,322.79::numeric,'usd_cent_per_lb'),
    ('S09','ico','price','brazilian-naturals',DATE '2026-11-27',NULL::timestamptz,281.05::numeric,'usd_cent_per_lb'),
    ('S10','ico','price','robustas',DATE '2026-11-27',NULL::timestamptz,144.61::numeric,'usd_cent_per_lb'),
    ('S11','ico','price','i-cip',DATE '2026-11-30',NULL::timestamptz,241.74::numeric,'usd_cent_per_lb'),
    ('S12','ico','price','colombian-milds',DATE '2026-11-30',NULL::timestamptz,335.92::numeric,'usd_cent_per_lb'),
    ('S13','ico','price','other-milds',DATE '2026-11-30',NULL::timestamptz,316.13::numeric,'usd_cent_per_lb'),
    ('S14','ico','price','brazilian-naturals',DATE '2026-11-30',NULL::timestamptz,274.57::numeric,'usd_cent_per_lb'),
    ('S15','ico','price','robustas',DATE '2026-11-30',NULL::timestamptz,145.35::numeric,'usd_cent_per_lb'),
    ('S16','ico','price','i-cip',DATE '2026-12-10',NULL::timestamptz,242.55::numeric,'usd_cent_per_lb'),
    ('S17','ico','price','robustas',DATE '2026-12-10',NULL::timestamptz,135.76::numeric,'usd_cent_per_lb'),
    ('S18','vietcombank','fx','cash_buy',NULL::date,TIMESTAMPTZ '2026-11-28 00:58:28+07',25620::numeric,'VND/USD'),
    ('S19','vietcombank','fx','transfer_buy',NULL::date,TIMESTAMPTZ '2026-11-28 00:58:28+07',25650::numeric,'VND/USD'),
    ('S20','vietcombank','fx','sell',NULL::date,TIMESTAMPTZ '2026-11-28 00:58:28+07',26030::numeric,'VND/USD')
), actual AS (
    SELECT s.code AS source_code,
           'price'::text AS data_type,
           series.code AS item_code,
           o.effective_date,
           NULL::timestamptz AS effective_at,
           o.value,
           series.unit,
           o.is_current,
           o.revision,
           o.id AS observation_id,
           r.id AS run_id,
           r.source_url,
           d.id AS raw_document_id,
           d.content_hash AS raw_sha256,
           octet_length(d.payload) AS raw_bytes
    FROM dw_price_observation AS o
    JOIN dw_price_series AS series ON series.id = o.series_id
    JOIN market_source AS s ON s.id = series.source_id
    JOIN raw_collection_run AS r ON r.id = o.run_id
    LEFT JOIN raw_document AS d ON d.id = r.raw_document_id
    WHERE s.code = 'ico'

    UNION ALL

    SELECT s.code AS source_code,
           'fx'::text AS data_type,
           fx.rate_type AS item_code,
           NULL::date AS effective_date,
           fx.effective_at,
           fx.value,
           'VND/' || fx.currency_code AS unit,
           fx.is_current,
           fx.revision,
           fx.id AS observation_id,
           r.id AS run_id,
           r.source_url,
           d.id AS raw_document_id,
           d.content_hash AS raw_sha256,
           octet_length(d.payload) AS raw_bytes
    FROM dw_fx_observation AS fx
    JOIN market_source AS s ON s.id = fx.source_id
    JOIN raw_collection_run AS r ON r.id = fx.run_id
    LEFT JOIN raw_document AS d ON d.id = r.raw_document_id
    WHERE s.code = 'vietcombank'
      AND fx.currency_code = 'USD'
)
SELECT e.sample_id,
       e.source_code,
       e.data_type,
       e.item_code,
       CASE
           WHEN e.effective_date IS NOT NULL THEN e.effective_date::text
           ELSE to_char(e.effective_at AT TIME ZONE 'Asia/Ho_Chi_Minh', 'YYYY-MM-DD HH24:MI:SS') || ' ICT'
       END AS expected_effective_at,
       e.expected_value,
       e.expected_unit,
       a.observation_id,
       a.run_id,
       CASE
           WHEN a.effective_date IS NOT NULL THEN a.effective_date::text
           WHEN a.effective_at IS NOT NULL THEN to_char(a.effective_at AT TIME ZONE 'Asia/Ho_Chi_Minh', 'YYYY-MM-DD HH24:MI:SS') || ' ICT'
           ELSE NULL
       END AS system_effective_at,
       a.value AS system_value,
       a.unit AS system_unit,
       a.is_current,
       a.revision,
       a.source_url,
       a.raw_document_id,
       a.raw_sha256,
       a.raw_bytes,
       CASE
           WHEN a.observation_id IS NULL THEN 'NOT_FOUND'
           WHEN NOT a.is_current THEN 'NOT_CURRENT'
           WHEN a.value <> e.expected_value OR a.unit <> e.expected_unit THEN 'MISMATCH'
           ELSE 'MATCH_CURRENT'
       END AS reconciliation_status
FROM expected AS e
LEFT JOIN LATERAL (
    SELECT candidate.*
    FROM actual AS candidate
    WHERE candidate.source_code = e.source_code
      AND candidate.data_type = e.data_type
      AND candidate.item_code = e.item_code
      AND candidate.effective_date IS NOT DISTINCT FROM e.effective_date
      AND candidate.effective_at IS NOT DISTINCT FROM e.effective_at
    ORDER BY candidate.is_current DESC, candidate.revision DESC, candidate.observation_id DESC
    LIMIT 1
) AS a ON TRUE
ORDER BY e.sample_id;
