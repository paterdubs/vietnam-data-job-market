# Dữ liệu công bố

Thư mục này do `uv run vnjobs export` tạo ra; đừng sửa tay. Đây là toàn bộ dữ liệu trang web đọc.
Không có nội dung tin, tiêu đề, tên công ty, địa chỉ hay thông tin liên hệ.

- Tiền là triệu VND/tháng, danh nghĩa, trừ cột ghi lương thực. USD đổi theo một tỷ giá: 26.388 đồng/USD.
- Xu hướng chỉ tính 2022-2025, nhóm nguồn A. Hiện trạng Data/AI là 2025-2026, mọi nhóm nguồn.
- Nhóm nguồn A, B, C là suy đoán từ cách viết lương.
- Số trong các bảng lấy nguyên từ `reports/results/`, không tính lại.
- Điều kiện sử dụng: xem [LICENSE.md](LICENSE.md). Mô tả dạng máy đọc được: `manifest.json`.
- Tệp `.joblib` là pickle của Python: chỉ nạp tệp do chính dự án này tạo.

## Các tệp

| Tệp | Trang web | Số dòng |
|---|---|---:|
| `market_salary_year.csv` | 1 | 12 |
| `market_salary_change.csv` | 1 | 3 |
| `market_price_index.csv` | 1 | 4 |
| `market_salary_experience.csv` | 1 | 16 |
| `market_entry_share.csv` | 1 | 15 |
| `market_entry_change.csv` | 1 | 12 |
| `market_entry_by_source.csv` | 1 | 5 |
| `market_entry_one_year.csv` | 1 | 8 |
| `market_entry_salary.csv` | 1 | 4 |
| `market_province_share.csv` | 1 | 355 |
| `market_province_change.csv` | 1 | 21 |
| `market_province_salary.csv` | 1 | 33 |
| `roles_structure.csv` | 2 | 70 |
| `roles_totals.csv` | 2, 3 | 1 |
| `roles_salary.csv` | 2, 5 | 22 |
| `roles_salary_contrast.csv` | 2 | 4 |
| `roles_salary_disclosure.csv` | 2 | 13 |
| `roles_entry.csv` | 2 | 5 |
| `roles_entry_one_year.csv` | 2 | 3 |
| `skills_by_role.csv` | 3, 2 | 325 |
| `skills_contrast.csv` | 3, 2 | 195 |
| `skills_pairs.csv` | 3 | 381 |
| `skills_pairs_by_role.csv` | 3 | 276 |
| `skills_premium.csv` | 3 | 42 |
| `skills_premium_stability.csv` | 3 | 42 |
| `skills_entry.csv` | 3 | 195 |
| `roadmap_stability.csv` | 4 | 25 |
| `model_errors.csv` | 5, 6 | 46 |
| `trust_source_mix.csv` | 6 | 30 |
| `trust_rates.csv` | 6 | 25 |
| `trust_changes.csv` | 6 | 10 |
| `trust_decomposition.csv` | 6 | 74 |
| `trust_trend_by_source.csv` | 6 | 25 |
| `trust_entry_gap.csv` | 6 | 4 |
| `trust_orderings.csv` | 6 | 94 |
| `accuracy_errors.csv` | 6 | 14 |
| `roadmap_postings.parquet` | 4 | 1013 |
| `skill_catalog.csv` | 3, 4 | 149 |
| `skills_premium_summary.json` | 3 |  |
| `model_metrics.json` | 5, 6 |  |
| `accuracy.json` | 6 |  |
| `salary_model.joblib` | 5 |  |
| `salary_model.json` | 5 |  |

Trang: 1 Toàn cảnh, 2 Nghề Data/AI, 3 Kỹ năng, 4 Lộ trình của tôi, 5 Ước lượng lương, 6 Có tin được không.

## market_salary_year.csv

Mỗi dòng là một cách đo lương × một năm. Thời kỳ: 2022-2025, nhóm nguồn A.
Nguồn: `reports/results/b_b1_salary_year.csv`.

| Cột | Ý nghĩa |
|---|---|
| `measure` | cách đo |
| `year` | năm |
| `n` | cỡ mẫu (mẫu số) của dòng |
| `nominal` | lương danh nghĩa, triệu VND/tháng |
| `nominal_low` | cận dưới khoảng 95% (danh nghĩa) |
| `nominal_high` | cận trên khoảng 95% (danh nghĩa) |
| `real` | lương thực theo giá 2022, triệu VND/tháng |
| `real_low` | cận dưới khoảng 95% (lương thực) |
| `real_high` | cận trên khoảng 95% (lương thực) |

## market_salary_change.csv

Mỗi dòng là một cách đo lương, thay đổi 2025 so với 2022. Thời kỳ: 2022-2025, nhóm nguồn A.
Nguồn: `reports/results/b_b1_changes.csv`.

| Cột | Ý nghĩa |
|---|---|
| `measure` | cách đo |
| `value_2022` | giá trị năm 2022 |
| `value_2025` | giá trị năm 2025 |
| `n_2022` | cỡ mẫu 2022 |
| `n_2025` | cỡ mẫu 2025 |
| `nominal_change_pct` | thay đổi danh nghĩa, % |
| `nominal_low` | cận dưới khoảng 95% (danh nghĩa) |
| `nominal_high` | cận trên khoảng 95% (danh nghĩa) |
| `real_change_pct` | thay đổi lương thực, % |
| `real_low` | cận dưới khoảng 95% (lương thực) |
| `real_high` | cận trên khoảng 95% (lương thực) |
| `real_reading` | kết luận về lương thực |

## market_price_index.csv

Mỗi dòng là một năm. Thời kỳ: 2022-2025.
Nguồn: `reports/results/b_b1_price_index.csv`.

| Cột | Ý nghĩa |
|---|---|
| `year` | năm |
| `inflation_rate_pct` | lạm phát cả năm, % (World Bank) |
| `price_index` | chỉ số giá, 2022 = 100 |

## market_salary_experience.csv

Mỗi dòng là một nhóm kinh nghiệm × một năm. Thời kỳ: 2022-2025, nhóm nguồn A.
Nguồn: `reports/results/b_b2_salary_groups.csv`.

| Cột | Ý nghĩa |
|---|---|
| `group` | nhóm của dòng (vị trí; với bảng kinh nghiệm là nhóm số năm) |
| `year` | năm |
| `n` | cỡ mẫu (mẫu số) của dòng |
| `p25` | phân vị 25, triệu VND/tháng |
| `median` | trung vị lương, triệu VND/tháng |
| `p75` | phân vị 75, triệu VND/tháng |
| `ci_low` | cận dưới khoảng tin cậy 95% (lấy mẫu lại theo công ty) |
| `ci_high` | cận trên khoảng tin cậy 95% (lấy mẫu lại theo công ty) |

## market_entry_share.csv

Mỗi dòng là một cách xác định người mới × một thời kỳ. Thời kỳ: 2022-2025, nhóm nguồn A.
Nguồn: `reports/results/b_b3_entry_year.csv`.

| Cột | Ý nghĩa |
|---|---|
| `measure` | cách đo |
| `period` | năm hoặc khoảng năm |
| `count` | số tin thỏa điều kiện (tin nhiều tỉnh tính theo trọng số) |
| `n` | cỡ mẫu (mẫu số) của dòng |
| `share` | tỷ lệ (0-1) |
| `ci_low` | cận dưới khoảng tin cậy 95% (lấy mẫu lại theo công ty) |
| `ci_high` | cận trên khoảng tin cậy 95% (lấy mẫu lại theo công ty) |

## market_entry_change.csv

Mỗi dòng là một kịch bản đếm × một cách xác định người mới. Thời kỳ: 2022-2025, nhóm nguồn A.
Nguồn: `reports/results/b_b3_entry_changes.csv`.

| Cột | Ý nghĩa |
|---|---|
| `scenario` | kịch bản đếm hoặc bỏ nhóm nguồn |
| `measure` | cách đo |
| `value_2022` | giá trị năm 2022 |
| `value_2025` | giá trị năm 2025 |
| `difference` | chênh lệch (đơn vị như cột được so; với tỷ lệ là 0-1) |
| `ci_low` | cận dưới khoảng tin cậy 95% (lấy mẫu lại theo công ty) |
| `ci_high` | cận trên khoảng tin cậy 95% (lấy mẫu lại theo công ty) |
| `n_2022` | cỡ mẫu 2022 |
| `n_2025` | cỡ mẫu 2025 |
| `verdict` | kết luận |

## market_entry_by_source.csv

Mỗi dòng là một nhóm nguồn (gồm tỷ lệ tin ghi '1 năm' nhưng nhận người mới). Thời kỳ: 2022-2025; dòng cuối gồm mọi năm.
Nguồn: `reports/results/b_b3_entry_by_source.csv`.

| Cột | Ý nghĩa |
|---|---|
| `source_group` | nhóm nguồn suy đoán A, B, C (all: gộp; AB: A và B) |
| `n` | cỡ mẫu (mẫu số) của dòng |
| `experience_field_share` | tỷ lệ người mới theo riêng ô kinh nghiệm (0-1) |
| `full_share` | tỷ lệ người mới sau khi đọc cả tiêu đề và nội dung (0-1) |
| `n_one_year` | số tin ghi '1 năm' đã đọc nội dung (mẫu số của one_year_open_share) |
| `one_year_open` | số tin ghi '1 năm' nhưng nhận người mới |
| `one_year_open_share` | tỷ lệ tin ghi '1 năm' nhưng nhận người mới (0-1) |

## market_entry_one_year.csv

Mỗi dòng là một phạm vi × một nhóm nguồn × một cách đếm: tin ghi đúng '1 năm' mà nhận người mới. Thời kỳ: 2022-2025 (nhóm nguồn A); 2025-2026 (nhóm nguồn C).
Nguồn: `reports/results/c_entry_one_year_by_source.csv`.

| Cột | Ý nghĩa |
|---|---|
| `scope` | all: mọi ngành; data_ai: chỉ tin Data/AI |
| `source_group` | nhóm nguồn suy đoán A, B, C (all: gộp; AB: A và B) |
| `period` | năm hoặc khoảng năm |
| `counting` | cách đếm người mới: text: chỉ câu trong nội dung; all_signals: thêm tiêu đề và loại việc |
| `count` | số tin thỏa điều kiện (tin nhiều tỉnh tính theo trọng số) |
| `n` | cỡ mẫu (mẫu số) của dòng |
| `share` | tỷ lệ (0-1) |
| `wilson_low` | cận dưới khoảng Wilson 95% |
| `wilson_high` | cận trên khoảng Wilson 95% |
| `company_low` | cận dưới khoảng 95% lấy mẫu lại theo công ty |
| `company_high` | cận trên khoảng 95% lấy mẫu lại theo công ty |

## market_entry_salary.csv

Mỗi dòng là một năm: lương tin cho người mới so với tin khác, mọi ngành. Thời kỳ: 2022-2025, nhóm nguồn A.
Nguồn: `reports/results/b_b3_entry_salary.csv`.

| Cột | Ý nghĩa |
|---|---|
| `year` | năm |
| `n_entry` | số tin cho người mới |
| `median_entry` | trung vị lương tin cho người mới, triệu VND/tháng |
| `n_other` | số tin khác |
| `median_other` | trung vị lương tin khác, triệu VND/tháng |
| `difference` | chênh lệch (đơn vị như cột được so; với tỷ lệ là 0-1) |
| `ci_low` | cận dưới khoảng tin cậy 95% (lấy mẫu lại theo công ty) |
| `ci_high` | cận trên khoảng tin cậy 95% (lấy mẫu lại theo công ty) |
| `verdict` | kết luận |
| `trimmed_mean_difference` | chênh theo trung bình cắt, triệu VND/tháng |
| `trimmed_low` | cận dưới khoảng 95% của chênh trung bình cắt |
| `trimmed_high` | cận trên khoảng 95% của chênh trung bình cắt |

## market_province_share.csv

Mỗi dòng là một mẫu số × một thời kỳ × một tỉnh. Thời kỳ: 2022-2025, nhóm nguồn A.
Nguồn: `reports/results/b_b4_province_shares.csv`.

| Cột | Ý nghĩa |
|---|---|
| `denominator` | all_postings: mọi tin; known_place: chỉ tin đọc được tỉnh |
| `period` | năm hoặc khoảng năm |
| `province` | tỉnh sau sáp nhập (34 tỉnh); unknown: không rõ |
| `count` | số tin thỏa điều kiện (tin nhiều tỉnh tính theo trọng số) |
| `n` | cỡ mẫu (mẫu số) của dòng |
| `share` | tỷ lệ (0-1) |
| `ci_low` | cận dưới khoảng tin cậy 95% (lấy mẫu lại theo công ty) |
| `ci_high` | cận trên khoảng tin cậy 95% (lấy mẫu lại theo công ty) |

## market_province_change.csv

Mỗi dòng là một kịch bản đếm × một mẫu số × một tỉnh. Thời kỳ: 2022-2025, nhóm nguồn A.
Nguồn: `reports/results/b_b4_province_changes.csv`.

| Cột | Ý nghĩa |
|---|---|
| `scenario` | kịch bản đếm hoặc bỏ nhóm nguồn |
| `denominator` | all_postings: mọi tin; known_place: chỉ tin đọc được tỉnh |
| `province` | tỉnh sau sáp nhập (34 tỉnh); unknown: không rõ |
| `value_2022` | giá trị năm 2022 |
| `value_2025` | giá trị năm 2025 |
| `difference` | chênh lệch (đơn vị như cột được so; với tỷ lệ là 0-1) |
| `ci_low` | cận dưới khoảng tin cậy 95% (lấy mẫu lại theo công ty) |
| `ci_high` | cận trên khoảng tin cậy 95% (lấy mẫu lại theo công ty) |
| `n_2022` | cỡ mẫu 2022 |
| `n_2025` | cỡ mẫu 2025 |
| `verdict` | kết luận |

## market_province_salary.csv

Mỗi dòng là một thời kỳ × một tỉnh. Thời kỳ: 2022-2025, nhóm nguồn A.
Nguồn: `reports/results/b_b4_province_salary.csv`.

| Cột | Ý nghĩa |
|---|---|
| `period` | năm hoặc khoảng năm |
| `province` | tỉnh sau sáp nhập (34 tỉnh); unknown: không rõ |
| `n` | cỡ mẫu (mẫu số) của dòng |
| `p25` | phân vị 25, triệu VND/tháng |
| `median` | trung vị lương, triệu VND/tháng |
| `p75` | phân vị 75, triệu VND/tháng |
| `ci_low` | cận dưới khoảng tin cậy 95% (lấy mẫu lại theo công ty) |
| `ci_high` | cận trên khoảng tin cậy 95% (lấy mẫu lại theo công ty) |

## roles_structure.csv

Mỗi dòng là một nhóm vị trí × một chiều × một giá trị. Thời kỳ: 2025-2026, mọi nhóm nguồn.
Nguồn: `reports/results/c_structure_shares.csv`.

| Cột | Ý nghĩa |
|---|---|
| `group` | nhóm của dòng (vị trí; với bảng kinh nghiệm là nhóm số năm) |
| `dimension` | chiều được chia |
| `item` | giá trị được xếp hạng hoặc đếm |
| `count` | số tin thỏa điều kiện (tin nhiều tỉnh tính theo trọng số) |
| `n` | cỡ mẫu (mẫu số) của dòng |
| `share` | tỷ lệ (0-1) |
| `wilson_low` | cận dưới khoảng Wilson 95% |
| `wilson_high` | cận trên khoảng Wilson 95% |
| `company_low` | cận dưới khoảng 95% lấy mẫu lại theo công ty |
| `company_high` | cận trên khoảng 95% lấy mẫu lại theo công ty |

## roles_totals.csv

Mỗi dòng là tổng số tin Data/AI (một dòng). Thời kỳ: 2025-2026, mọi nhóm nguồn.
Nguồn: `reports/results/c_structure_scenarios.csv`.

| Cột | Ý nghĩa |
|---|---|
| `n` | cỡ mẫu (mẫu số) của dòng |
| `n_companies` | số công ty |
| `n_with_requirements` | số tin có nội dung yêu cầu |
| `n_with_salary` | số tin có lương so được |
| `n_entry_level` | số tin nhận người mới |
| `largest_company_share` | phần tin của công ty đăng nhiều nhất (0-1) |
| `top10_company_share` | phần tin của 10 công ty đăng nhiều nhất (0-1) |

## roles_salary.csv

Mỗi dòng là một ô lương theo cách chia ghi ở cột breakdown. Thời kỳ: 2025-2026, mọi nhóm nguồn.
Nguồn: `reports/results/c_salary_cells.csv`.

| Cột | Ý nghĩa |
|---|---|
| `breakdown` | cách chia nhóm của dòng |
| `role` | vị trí Data/AI (trống nếu dòng không chia theo vị trí) |
| `experience_band` | nhóm số năm kinh nghiệm yêu cầu |
| `source_group` | nhóm nguồn suy đoán A, B, C (all: gộp; AB: A và B) |
| `n` | cỡ mẫu (mẫu số) của dòng |
| `n_companies` | số công ty |
| `p25` | phân vị 25, triệu VND/tháng |
| `median` | trung vị lương, triệu VND/tháng |
| `p75` | phân vị 75, triệu VND/tháng |
| `ci_low` | cận dưới khoảng tin cậy 95% (lấy mẫu lại theo công ty) |
| `ci_high` | cận trên khoảng tin cậy 95% (lấy mẫu lại theo công ty) |

## roles_salary_contrast.csv

Mỗi dòng là một cặp so sánh lương. Thời kỳ: 2025-2026, mọi nhóm nguồn.
Nguồn: `reports/results/c_salary_contrast.csv`.

| Cột | Ý nghĩa |
|---|---|
| `breakdown` | cách chia nhóm của dòng |
| `item_a` | nhóm thứ nhất |
| `item_b` | nhóm thứ hai |
| `median_a` | trung vị lương nhóm thứ nhất, triệu VND/tháng |
| `n_a` | cỡ mẫu của nhóm a (hoặc số tin có kỹ năng a) |
| `median_b` | trung vị lương nhóm thứ hai, triệu VND/tháng |
| `n_b` | cỡ mẫu của nhóm b (hoặc số tin có kỹ năng b) |
| `difference` | chênh lệch (đơn vị như cột được so; với tỷ lệ là 0-1) |
| `ci_low` | cận dưới khoảng tin cậy 95% (lấy mẫu lại theo công ty) |
| `ci_high` | cận trên khoảng tin cậy 95% (lấy mẫu lại theo công ty) |
| `verdict` | kết luận |

## roles_salary_disclosure.csv

Mỗi dòng là tỷ lệ tin có lương so được, theo cách chia ghi ở cột breakdown. Thời kỳ: 2025-2026, mọi nhóm nguồn.
Nguồn: `reports/results/c_salary_disclosure.csv`.

| Cột | Ý nghĩa |
|---|---|
| `breakdown` | cách chia nhóm của dòng |
| `role` | vị trí Data/AI (trống nếu dòng không chia theo vị trí) |
| `source_group` | nhóm nguồn suy đoán A, B, C (all: gộp; AB: A và B) |
| `count` | số tin thỏa điều kiện (tin nhiều tỉnh tính theo trọng số) |
| `n` | cỡ mẫu (mẫu số) của dòng |
| `share` | tỷ lệ (0-1) |
| `wilson_low` | cận dưới khoảng Wilson 95% |
| `wilson_high` | cận trên khoảng Wilson 95% |
| `company_low` | cận dưới khoảng 95% lấy mẫu lại theo công ty |
| `company_high` | cận trên khoảng 95% lấy mẫu lại theo công ty |
| `readable_count` | số tin đọc được lương |
| `readable_share` | tỷ lệ tin đọc được lương (0-1) |

## roles_entry.csv

Mỗi dòng là một nhóm vị trí. Thời kỳ: 2025-2026, mọi nhóm nguồn.
Nguồn: `reports/results/c_entry_by_role.csv`.

| Cột | Ý nghĩa |
|---|---|
| `group` | nhóm của dòng (vị trí; với bảng kinh nghiệm là nhóm số năm) |
| `count` | số tin thỏa điều kiện (tin nhiều tỉnh tính theo trọng số) |
| `n` | cỡ mẫu (mẫu số) của dòng |
| `share` | tỷ lệ (0-1) |
| `wilson_low` | cận dưới khoảng Wilson 95% |
| `wilson_high` | cận trên khoảng Wilson 95% |
| `company_low` | cận dưới khoảng 95% lấy mẫu lại theo công ty |
| `company_high` | cận trên khoảng 95% lấy mẫu lại theo công ty |
| `role_share_of_entry` | phần của vị trí trong tin Data/AI cho người mới (0-1) |
| `role_share_of_all` | phần của vị trí trong mọi tin Data/AI (0-1) |

## roles_entry_one_year.csv

Mỗi dòng là một nhóm vị trí: tin ghi đúng '1 năm' nhưng nhận người mới (tính mọi tín hiệu). Thời kỳ: 2025-2026, mọi nhóm nguồn.
Nguồn: `reports/results/c_entry_one_year.csv`.

| Cột | Ý nghĩa |
|---|---|
| `group` | nhóm của dòng (vị trí; với bảng kinh nghiệm là nhóm số năm) |
| `count` | số tin thỏa điều kiện (tin nhiều tỉnh tính theo trọng số) |
| `n` | cỡ mẫu (mẫu số) của dòng |
| `share` | tỷ lệ (0-1) |
| `wilson_low` | cận dưới khoảng Wilson 95% |
| `wilson_high` | cận trên khoảng Wilson 95% |
| `company_low` | cận dưới khoảng 95% lấy mẫu lại theo công ty |
| `company_high` | cận trên khoảng 95% lấy mẫu lại theo công ty |

## skills_by_role.csv

Mỗi dòng là một nhóm vị trí × một kỹ năng. Thời kỳ: 2025-2026, mọi nhóm nguồn.
Nguồn: `reports/results/c_skills_by_role.csv`.

| Cột | Ý nghĩa |
|---|---|
| `group` | nhóm của dòng (vị trí; với bảng kinh nghiệm là nhóm số năm) |
| `skill` | tên chuẩn của kỹ năng |
| `skill_group` | nhóm kỹ năng |
| `is_generic` | kỹ năng quá rộng, không dùng để gợi ý học |
| `rank` | thứ hạng |
| `count` | số tin thỏa điều kiện (tin nhiều tỉnh tính theo trọng số) |
| `n` | cỡ mẫu (mẫu số) của dòng |
| `share` | tỷ lệ (0-1) |
| `wilson_low` | cận dưới khoảng Wilson 95% |
| `wilson_high` | cận trên khoảng Wilson 95% |
| `company_low` | cận dưới khoảng 95% lấy mẫu lại theo công ty |
| `company_high` | cận trên khoảng 95% lấy mẫu lại theo công ty |
| `wider_interval` | khoảng rộng hơn trong hai cách tính |

## skills_contrast.csv

Mỗi dòng là một cặp vị trí × một kỹ năng. Thời kỳ: 2025-2026, mọi nhóm nguồn.
Nguồn: `reports/results/c_skills_contrast.csv`.

| Cột | Ý nghĩa |
|---|---|
| `role_a` | vị trí thứ nhất |
| `role_b` | vị trí thứ hai |
| `skill` | tên chuẩn của kỹ năng |
| `is_generic` | kỹ năng quá rộng, không dùng để gợi ý học |
| `share_a` | tỷ lệ tin có kỹ năng ở vị trí a (0-1) |
| `n_a` | cỡ mẫu của nhóm a (hoặc số tin có kỹ năng a) |
| `share_b` | tỷ lệ tin có kỹ năng ở vị trí b (0-1) |
| `n_b` | cỡ mẫu của nhóm b (hoặc số tin có kỹ năng b) |
| `difference` | chênh lệch (đơn vị như cột được so; với tỷ lệ là 0-1) |
| `ci_low` | cận dưới khoảng tin cậy 95% (lấy mẫu lại theo công ty) |
| `ci_high` | cận trên khoảng tin cậy 95% (lấy mẫu lại theo công ty) |
| `mentions` | số tin của hai nhóm nhắc kỹ năng |
| `verdict` | kết luận |

## skills_pairs.csv

Mỗi dòng là một cặp kỹ năng, mọi vị trí. Thời kỳ: 2025-2026, mọi nhóm nguồn.
Nguồn: `reports/results/c_pairs_all.csv`.

| Cột | Ý nghĩa |
|---|---|
| `skill_a` | kỹ năng thứ nhất |
| `skill_b` | kỹ năng thứ hai |
| `shared` | số tin nhắc cả hai kỹ năng |
| `n_a` | cỡ mẫu của nhóm a (hoặc số tin có kỹ năng a) |
| `n_b` | cỡ mẫu của nhóm b (hoặc số tin có kỹ năng b) |
| `n` | cỡ mẫu (mẫu số) của dòng |
| `lift` | số lần đi cùng so với ngẫu nhiên (1 là ngẫu nhiên) |
| `ci_low` | cận dưới khoảng tin cậy 95% (lấy mẫu lại theo công ty) |
| `ci_high` | cận trên khoảng tin cậy 95% (lấy mẫu lại theo công ty) |
| `role_lift` | lift khi đã tính đến vị trí |
| `role_ci_low` | cận dưới khoảng 95% của role_lift |
| `role_ci_high` | cận trên khoảng 95% của role_lift |
| `verdict` | kết luận |

## skills_pairs_by_role.csv

Mỗi dòng là một vị trí × một cặp kỹ năng. Thời kỳ: 2025-2026, mọi nhóm nguồn.
Nguồn: `reports/results/c_pairs_by_role.csv`.

| Cột | Ý nghĩa |
|---|---|
| `role` | vị trí Data/AI (trống nếu dòng không chia theo vị trí) |
| `skill_a` | kỹ năng thứ nhất |
| `skill_b` | kỹ năng thứ hai |
| `shared` | số tin nhắc cả hai kỹ năng |
| `n_a` | cỡ mẫu của nhóm a (hoặc số tin có kỹ năng a) |
| `n_b` | cỡ mẫu của nhóm b (hoặc số tin có kỹ năng b) |
| `n` | cỡ mẫu (mẫu số) của dòng |
| `lift` | số lần đi cùng so với ngẫu nhiên (1 là ngẫu nhiên) |
| `ci_low` | cận dưới khoảng tin cậy 95% (lấy mẫu lại theo công ty) |
| `ci_high` | cận trên khoảng tin cậy 95% (lấy mẫu lại theo công ty) |

## skills_premium.csv

Mỗi dòng là một kỹ năng: chênh lương đi kèm. Thời kỳ: Tin Data/AI 2025-2026 có lương so được và có nội dung yêu cầu.
Nguồn: `reports/results/c5_skills.csv`.

| Cột | Ý nghĩa |
|---|---|
| `skill` | tên chuẩn của kỹ năng |
| `is_generic` | kỹ năng quá rộng, không dùng để gợi ý học |
| `n_with` | số tin có kỹ năng |
| `n_without` | số tin không có kỹ năng |
| `companies_with` | số công ty có tin nhắc kỹ năng |
| `raw_difference` | chênh lương chưa kiểm soát yếu tố nào (0-1) |
| `raw_ci_low` | cận dưới khoảng 95%, chưa kiểm soát |
| `raw_ci_high` | cận trên khoảng 95%, chưa kiểm soát |
| `role_only_difference` | chênh lương khi chỉ giữ vị trí như nhau (0-1) |
| `difference` | chênh lệch (đơn vị như cột được so; với tỷ lệ là 0-1) |
| `ci_low` | cận dưới khoảng tin cậy 95% (lấy mẫu lại theo công ty) |
| `ci_high` | cận trên khoảng tin cậy 95% (lấy mẫu lại theo công ty) |
| `p_adjusted` | p sau hiệu chỉnh Benjamini-Hochberg |
| `reading` | kết luận |

## skills_premium_stability.csv

Mỗi dòng là một kỹ năng: kết quả giữ dấu qua bao nhiêu cách tính. Thời kỳ: Như skills_premium.csv.
Nguồn: `reports/results/c5_stability.csv`.

| Cột | Ý nghĩa |
|---|---|
| `skill` | tên chuẩn của kỹ năng |
| `scenarios` | số cách tính được thử |
| `same_sign` | số cách tính giữ nguyên dấu |
| `same_sign_excluding_zero` | số cách tính giữ dấu và khoảng không chứa 0 |

## skills_entry.csv

Mỗi dòng là một nhóm vị trí × một kỹ năng: tin cho người mới so với mọi tin. Thời kỳ: 2025-2026, mọi nhóm nguồn.
Nguồn: `reports/results/c_entry_skills.csv`.

| Cột | Ý nghĩa |
|---|---|
| `group` | nhóm của dòng (vị trí; với bảng kinh nghiệm là nhóm số năm) |
| `skill` | tên chuẩn của kỹ năng |
| `is_generic` | kỹ năng quá rộng, không dùng để gợi ý học |
| `rank_entry` | thứ hạng trong tin cho người mới |
| `count_entry` | số tin người mới có kỹ năng |
| `n_entry` | số tin cho người mới |
| `share_entry` | tỷ lệ kỹ năng trong tin cho người mới (0-1) |
| `entry_company_low` | cận dưới khoảng 95% của share_entry (theo công ty) |
| `entry_company_high` | cận trên khoảng 95% của share_entry (theo công ty) |
| `count_all` | số tin có kỹ năng, mọi tin |
| `n_all` | cỡ mẫu mọi tin |
| `share_all` | tỷ lệ kỹ năng trong mọi tin (0-1) |
| `difference` | chênh lệch (đơn vị như cột được so; với tỷ lệ là 0-1) |
| `ci_low` | cận dưới khoảng tin cậy 95% (lấy mẫu lại theo công ty) |
| `ci_high` | cận trên khoảng tin cậy 95% (lấy mẫu lại theo công ty) |
| `verdict` | kết luận |

## roadmap_stability.csv

Mỗi dòng là một vị trí × một hồ sơ mẫu. Thời kỳ: 2025-2026, mọi nhóm nguồn.
Nguồn: `reports/results/roadmap_stability.csv`.

| Cột | Ý nghĩa |
|---|---|
| `role` | vị trí Data/AI (trống nếu dòng không chia theo vị trí) |
| `profile` | hồ sơ kỹ năng mẫu đã có |
| `n_postings` | số tin được xét |
| `replicates` | số lần lấy mẫu lại |
| `skill_1` | kỹ năng được gợi ý đầu tiên |
| `share_same_first` | tỷ lệ lần lấy mẫu lại giữ nguyên kỹ năng đầu tiên (0-1) |
| `share_same_set` | tỷ lệ lần lấy mẫu lại giữ nguyên cả ba kỹ năng (0-1) |

## model_errors.csv

Mỗi dòng là một nhóm tin × một mô hình. Thời kỳ: Tập kiểm tra của mô hình lương.
Nguồn: `reports/results/model_errors.csv`.

| Cột | Ý nghĩa |
|---|---|
| `dimension` | chiều được chia |
| `value` | giá trị của dòng; với model_errors.csv là tên nhóm tin |
| `model` | form: mô hình trên web; role_experience_median: mốc trung vị |
| `n` | cỡ mẫu (mẫu số) của dòng |
| `mae` | sai số tuyệt đối trung bình, triệu VND/tháng |
| `mae_ci_low` | cận dưới khoảng 95% của MAE |
| `mae_ci_high` | cận trên khoảng 95% của MAE |
| `within_25pct` | tỷ lệ dự đoán sai dưới 25% (0-1) |
| `coverage` | tỷ lệ lương thật nằm trong khoảng 80% dự đoán (0-1) |
| `median_salary` | trung vị lương thật của nhóm, triệu VND/tháng |
| `mean_error` | sai lệch trung bình (dự đoán trừ thực tế), triệu VND/tháng |
| `conclusive` | đủ tin để kết luận |

## trust_source_mix.csv

Mỗi dòng là một cách đếm × một năm × một nhóm nguồn. Thời kỳ: 2022-2026.
Nguồn: `reports/results/a_a1_composition.csv`.

| Cột | Ý nghĩa |
|---|---|
| `basis` | raw: tin gốc; deduplicated: đã bỏ tin đăng lại |
| `year` | năm |
| `source_group` | nhóm nguồn suy đoán A, B, C (all: gộp; AB: A và B) |
| `n` | cỡ mẫu (mẫu số) của dòng |
| `n_year` | số tin của cả năm |
| `share` | tỷ lệ (0-1) |
| `ci_low` | cận dưới khoảng tin cậy 95% (lấy mẫu lại theo công ty) |
| `ci_high` | cận trên khoảng tin cậy 95% (lấy mẫu lại theo công ty) |

## trust_rates.csv

Mỗi dòng là một năm × một nhóm nguồn: số tin Data/AI trên 10.000 tin. Thời kỳ: 2022-2026.
Nguồn: `reports/results/a_a2_rates.csv`.

| Cột | Ý nghĩa |
|---|---|
| `year` | năm |
| `source_group` | nhóm nguồn suy đoán A, B, C (all: gộp; AB: A và B) |
| `n` | cỡ mẫu (mẫu số) của dòng |
| `data_ai` | số tin Data/AI |
| `data_ai_companies` | số công ty có tin Data/AI |
| `per_10k` | tin Data/AI trên 10.000 tin (hoặc phần đóng góp, cùng đơn vị) |
| `ci_low` | cận dưới khoảng tin cậy 95% (lấy mẫu lại theo công ty) |
| `ci_high` | cận trên khoảng tin cậy 95% (lấy mẫu lại theo công ty) |
| `reportable` | đủ tin để báo |
| `few_data_ai` | ít tin Data/AI |

## trust_changes.csv

Mỗi dòng là một nhóm nguồn × một cặp năm. Thời kỳ: So hai năm ghi ở start_year và end_year.
Nguồn: `reports/results/a_a2_changes.csv`.

| Cột | Ý nghĩa |
|---|---|
| `source_group` | nhóm nguồn suy đoán A, B, C (all: gộp; AB: A và B) |
| `start_year` | năm đầu |
| `end_year` | năm cuối |
| `start_per_10k` | tin Data/AI trên 10.000 tin, năm đầu |
| `end_per_10k` | tin Data/AI trên 10.000 tin, năm cuối |
| `change_per_10k` | mức đổi của tin Data/AI trên 10.000 tin |
| `ci_low` | cận dưới khoảng tin cậy 95% (lấy mẫu lại theo công ty) |
| `ci_high` | cận trên khoảng tin cậy 95% (lấy mẫu lại theo công ty) |
| `ratio` | năm cuối chia năm đầu |
| `start_n` | số tin năm đầu |
| `end_n` | số tin năm cuối |
| `start_data_ai` | số tin Data/AI năm đầu |
| `end_data_ai` | số tin Data/AI năm cuối |

## trust_decomposition.csv

Mỗi dòng là một thành phần của mức tăng số tin Data/AI. Thời kỳ: So hai năm ghi ở start_year và end_year.
Nguồn: `reports/results/a_a2_decomposition.csv`.

| Cột | Ý nghĩa |
|---|---|
| `grouping` | abc: ba nhóm nguồn; ab_merged: gộp A và B |
| `start_year` | năm đầu |
| `end_year` | năm cuối |
| `method` | cách tách mức tăng |
| `component` | thành phần: total, composition (cơ cấu nguồn), within (trong nguồn), interaction |
| `source_group` | nhóm nguồn suy đoán A, B, C (all: gộp; AB: A và B) |
| `per_10k` | tin Data/AI trên 10.000 tin (hoặc phần đóng góp, cùng đơn vị) |
| `ci_low` | cận dưới khoảng tin cậy 95% (lấy mẫu lại theo công ty) |
| `ci_high` | cận trên khoảng tin cậy 95% (lấy mẫu lại theo công ty) |
| `share_of_total` | phần trong tổng mức tăng |

## trust_trend_by_source.csv

Mỗi dòng là một kết quả × một kịch bản bỏ nhóm nguồn. Thời kỳ: 2022 so với 2025.
Nguồn: `reports/results/a_a3_trend.csv`.

| Cột | Ý nghĩa |
|---|---|
| `result` | kết quả được kiểm tra |
| `scenario` | kịch bản đếm hoặc bỏ nhóm nguồn |
| `value_2022` | giá trị năm 2022 |
| `value_2025` | giá trị năm 2025 |
| `difference` | chênh lệch (đơn vị như cột được so; với tỷ lệ là 0-1) |
| `ci_low` | cận dưới khoảng tin cậy 95% (lấy mẫu lại theo công ty) |
| `ci_high` | cận trên khoảng tin cậy 95% (lấy mẫu lại theo công ty) |
| `n_2022` | cỡ mẫu 2022 |
| `n_2025` | cỡ mẫu 2025 |
| `verdict` | kết luận |

## trust_entry_gap.csv

Mỗi dòng là một kịch bản: tỷ lệ tin người mới, Data/AI so với mọi tin. Thời kỳ: 2025-2026, mọi nhóm nguồn.
Nguồn: `reports/results/a_a3_entry_gap.csv`.

| Cột | Ý nghĩa |
|---|---|
| `scenario` | kịch bản đếm hoặc bỏ nhóm nguồn |
| `data_ai_share` | tỷ lệ người mới trong tin Data/AI (0-1) |
| `all_share` | tỷ lệ người mới trong mọi tin (0-1) |
| `difference` | chênh lệch (đơn vị như cột được so; với tỷ lệ là 0-1) |
| `ci_low` | cận dưới khoảng tin cậy 95% (lấy mẫu lại theo công ty) |
| `ci_high` | cận trên khoảng tin cậy 95% (lấy mẫu lại theo công ty) |
| `n_data_ai` | số tin Data/AI |
| `n_all` | cỡ mẫu mọi tin |
| `verdict` | kết luận |

## trust_orderings.csv

Mỗi dòng là một vị trí trong một bảng xếp hạng × một kịch bản bỏ nhóm nguồn. Thời kỳ: Xu hướng: 2022-2025; hiện trạng: 2025-2026.
Nguồn: `reports/results/a_a3_orderings.csv`.

| Cột | Ý nghĩa |
|---|---|
| `part` | trend: xu hướng; current: hiện trạng |
| `result` | kết quả được kiểm tra |
| `scenario` | kịch bản đếm hoặc bỏ nhóm nguồn |
| `rank` | thứ hạng |
| `item` | giá trị được xếp hạng hoặc đếm |
| `value` | giá trị của dòng; với model_errors.csv là tên nhóm tin |
| `ci_low` | cận dưới khoảng tin cậy 95% (lấy mẫu lại theo công ty) |
| `ci_high` | cận trên khoảng tin cậy 95% (lấy mẫu lại theo công ty) |
| `n` | cỡ mẫu (mẫu số) của dòng |
| `verdict` | kết luận |

## accuracy_errors.csv

Mỗi dòng là một loại lỗi của một bộ trích xuất. Thời kỳ: Tập kiểm tra.
Nguồn: `reports/results/eval_test_error_categories.csv`.

| Cột | Ý nghĩa |
|---|---|
| `task` | bộ trích xuất |
| `kind` | fn: bỏ sót; fp: bắt thừa; wrong: đọc sai |
| `category` | loại lỗi |
| `errors` | số lỗi |
| `analysed` | số lỗi đã xem từng cái |

## roadmap_postings.parquet

Mỗi dòng là một tin Data/AI 2025-2026. Thời kỳ: 2025-2026, mọi nhóm nguồn.
Nguồn: `mart fact_postings, bridge_posting_skill`.

| Cột | Ý nghĩa |
|---|---|
| `posting_no` | số thứ tự đã xáo trộn, không phải mã tin của bộ dữ liệu gốc |
| `role` | vị trí Data/AI (trống nếu dòng không chia theo vị trí) |
| `is_entry_level` | tin nhận người chưa có kinh nghiệm |
| `skills` | danh sách kỹ năng tin nhắc tới |

## skill_catalog.csv

Mỗi dòng là một kỹ năng trong danh mục. Thời kỳ: 2025-2026, mọi nhóm nguồn.
Nguồn: `mart dim_skill`.

| Cột | Ý nghĩa |
|---|---|
| `skill` | tên chuẩn của kỹ năng |
| `skill_group` | nhóm kỹ năng |
| `is_generic` | kỹ năng quá rộng, không dùng để gợi ý học |

## skills_premium_summary.json

Cỡ mẫu và số kỹ năng còn ý nghĩa của phân tích lương theo kỹ năng.
Nguồn: `reports/results/c5_summary.json`.
Khóa: `postings_data_ai`, `postings_comparable_salary`, `postings_in_sample`, `companies_in_sample`, `raw_interval_excludes_zero`, `controlled_interval_excludes_zero`, `significant_after_adjustment`.

## model_metrics.json

Chỉ số của mô hình lương trên tập kiểm tra và điều kiện đưa lên web (web_gate).
Nguồn: `reports/results/model_metrics.json`.
Khóa: `seed`, `scikit_learn`, `data`, `best_baseline`, `test`, `web_gate`.

## accuracy.json

Độ chính xác của bốn bộ trích xuất trên tập kiểm tra và cách duyệt nhãn.
Nguồn: `reports/results/eval_test.json`.
Khóa: `split`, `date`, `verdicts`, `tasks`, `review`, `error_counts`.

## salary_model.joblib

Mô hình lương bản biểu mẫu (pickle; nạp bằng predict.load_model).
Nguồn: `vnjobs train`.

## salary_model.json

Định dạng và phiên bản scikit-learn của mô hình.
Nguồn: `vnjobs train`.
