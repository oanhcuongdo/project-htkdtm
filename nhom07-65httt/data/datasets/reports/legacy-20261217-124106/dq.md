# Báo cáo chất lượng dữ liệu: legacy-20261217-124106

Thời điểm tạo: 2026-12-17T12:41:32+00:00

- Bản ghi đưa vào bước rà soát: 3001
- Theo loại cung cấp: EXTERNAL_REFERENCE = 3001
- Ứng viên được duyệt: 0
- Khử trùng tầng 1 (trùng hoàn toàn theo nguồn + mã/URL): 0 bản ghi
- Khử trùng tầng 2 (gần trùng tiêu đề ≥ 0,9): 207 bản ghi, 162 cặp
- Taxonomy: đã nạp (`skills.json`, phiên bản 2026.12.1)
- Bản ghi có `skill_ids` chuẩn: 421

## Trạng thái chất lượng

| Trạng thái | Số bản ghi |
|---|---:|
| needs_review | 3001 |

## Cờ chất lượng

| Cờ | Ý nghĩa | Số bản ghi |
|---|---|---:|
| `inferred_skills_review` | Kỹ năng được suy luận từ văn bản, cần xác nhận | 421 |
| `missing_description` | Thiếu mô tả khóa học | 3001 |
| `missing_level` | Thiếu cấp độ | 3001 |
| `missing_skills` | Không có kỹ năng nào (trực tiếp hoặc suy luận) | 2580 |
| `near_duplicate_review` | Gần trùng tiêu đề (tầng 2), cần người rà soát | 207 |

## Mức độ đầy đủ của trường

| Trường | Có dữ liệu | Tổng số | Tỷ lệ đầy đủ |
|---|---:|---:|---:|
| title | 3001 | 3001 | 100.00% |
| description | 0 | 3001 | 0.00% |
| skills | 421 | 3001 | 14.03% |
| level | 0 | 3001 | 0.00% |
| language | 0 | 3001 | 0.00% |
| price_amount | 0 | 3001 | 0.00% |
| duration_minutes | 2009 | 3001 | 66.94% |
| rating | 1623 | 3001 | 54.08% |
| lecture_count | 2009 | 3001 | 66.94% |
| lessons | 0 | 3001 | 0.00% |
| quiz | 0 | 3001 | 0.00% |

Giá trị thiếu vẫn là null; không tự tạo giá, cấp độ, thời lượng hay mô tả. Kỹ năng suy luận luôn mang cờ rà soát.
