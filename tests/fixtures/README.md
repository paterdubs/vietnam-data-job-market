# Dữ liệu thử (fixture)

Toàn bộ tin ở đây là **tự viết**: công ty hư cấu, số điện thoại giả. Không câu nào lấy từ dữ liệu thật; chỉ các giá trị phân loại ngắn (ngành, kinh nghiệm, cấp bậc, hình thức làm việc) và dạng chuỗi lương được viết giống dữ liệu thật.

| File | Nội dung |
|---|---|
| `tinix.jsonl` | 51 tin, đúng 14 cột của `tinix.parquet` |
| `vietjobs.jsonl` | 13 dòng, đúng 18 cột của `VietJobs.csv` |
| `expected.json` | Đáp án tính tay từ định nghĩa trong `docs/SYSTEM_DESIGN.md` và các quy ước bên dưới |
| `build.py` | `write_fixtures(thư_mục)` ghi ra `tinix.parquet` và `VietJobs.csv` |

```python
from fixtures.build import write_fixtures

postings_path, vietjobs_path = write_fixtures(tmp_path)
```

Đáp án chỉ được sửa khi chứng minh được nó sai so với định nghĩa, không sửa để khớp với code.

## Cấu trúc `expected.json`

- `totals.by_year`, `totals.all_years`: `raw` (số tin gốc), `deduplicated`, `group_a`, `group_b`, `group_c` (đếm trên tin gốc).
- `totals.in_trend_scope`, `totals.in_current_scope`: số tin.
- `totals.data_ai_by_year`: số tin vai trò Data/AI sau khử trùng, gộp mọi nhóm (`all_groups`) và chỉ nhóm A (`group_a`).
- `totals.salary_status_by_group`: số tin **sau khử trùng** theo nhóm nguồn và trạng thái lương.
- `duplicate_groups`: các nhóm trùng, `kept_id` là id được giữ.
- `vietjobs`: `rows`, `distinct_content`, `duplicate_rows = rows - distinct_content`, và các nhóm trùng theo số thứ tự dòng dữ liệu (bắt đầu từ 1).
- `postings`: mỗi phần tử một tin, cùng thứ tự với `tinix.jsonl`.

Tin bị loại vì trùng chỉ có `id`, `year`, `source_group`, `kept: false`, `duplicate_of`, `contains_phone`. Tin được giữ có:

| Trường | Đơn vị và tập giá trị |
|---|---|
| `id`, `year` | số nguyên |
| `source_group` | `A`, `B`, `C` |
| `kept`, `duplicate_of`, `repost_count` | `repost_count` gồm cả chính tin được giữ, tin không trùng là 1 |
| `salary.min`, `salary.max` | số tiền đầy đủ theo đơn vị gốc (đồng hoặc đô la), không chia triệu; `null` nếu không có đầu đó |
| `salary.currency` | `VND`, `USD`, `null` |
| `salary.period` | `month`, `week`, `day`, `hour`, `null` |
| `salary.is_one_sided` | `true` khi chỉ có một đầu |
| `salary.status` | `ok`, `not_disclosed`, `negotiable`, `implausible`, `unparsed` |
| `monthly_million_vnd` | triệu VND/tháng, làm tròn 4 chữ số (so với sai số 0,001); `null` nếu không tính được |
| `salary_note` | luôn `null`; trường dành cho ghi chú khi không quy đổi được |
| `provinces` | danh sách `{province, weight, old_provinces}`; tên tỉnh mới theo bảng 34 tỉnh, hoặc `unknown`; `weight` làm tròn 6 chữ số, tổng mỗi tin bằng 1 |
| `experience.min`, `experience.max` | năm; `null` nghĩa là không giới hạn hoặc không biết |
| `is_entry_level`, `is_tech`, `in_trend_scope`, `in_current_scope` | đúng/sai |
| `role` | `Data Analyst`, `BI`, `Data Engineer`, `Data Scientist`, `AI/ML Engineer`, `Database Administrator`, `Khác` |
| `skills` | tên chuẩn của kỹ năng cứng, không xét thứ tự |
| `contains_phone` | nội dung tin (mô tả, yêu cầu, quyền lợi) có số điện thoại |

## Quy ước do fixture đặt ra

Thiết kế chưa định nghĩa đủ những điểm sau. Bộ phân tích và test phải làm giống, hoặc đổi cả quy ước lẫn đáp án cùng lúc.

### Lương

1. `not_disclosed`: ô trống, `0 VND`, `Đang cập nhật`, `VND MONTH` không có số. `negotiable`: `Thỏa thuận`, `Thương lượng`, `Cạnh tranh`. `unparsed`: không chắc đơn vị hay ý nghĩa, ví dụ `80 - 200`. Ba trạng thái này có mọi trường còn lại là `null` và `is_one_sided = false`.
2. `triệu`, `usd` và chuỗi `... VND` không ghi kỳ trả được hiểu là theo tháng.
3. Một số tiền đơn (`4000 usd`, `10.000.000 VND`) cho `min = max`, không phải lương một đầu.
4. `Trên X`, `Từ X`: chỉ có `min`. `Dưới X`, `Tới X`, `Lên đến X`: chỉ có `max`. `Từ X - Y` có đủ hai đầu.
5. Đầu bằng 0 trong khoảng nghĩa là thiếu: `0 - 3.000.000 VND` chỉ có `max`, `50.000.000 - 0 VND` chỉ có `min`.
6. `implausible` (J8) chỉ xét lương VND theo tháng: `max > 200 triệu`, `max < 1 triệu`, hoặc `min > max`. Đúng 200 triệu và đúng 1 triệu vẫn là `ok`. Giữ nguyên `min`, `max`; `monthly_million_vnd` là `null`. Với lương một đầu chỉ xét đầu đang có.
7. `monthly_million_vnd` chỉ có khi `status = ok`, VND, theo tháng, đủ hai đầu.
8. Lương USD quy đổi bằng tỷ giá cố định `USD_TO_VND = 26.388` đồng trong `config.py`, rồi lấy trung bình nhân của `min` và `max`. Tin 502: `4000 × 26.388` = 105.552.000 đồng = 105,552 triệu. Tin 503: `sqrt(800 × 900)` = 848,5281 đô la; `× 26.388` = 22,391 triệu. Đổi tỷ giá thì tính lại hai tin này.

### Địa điểm

9. `old_provinces` là tên trong bảng 63 tỉnh đọc được từ địa chỉ (hoặc tỉnh cũ chứa quận, huyện đó), kể cả khi tỉnh không sáp nhập. `Thừa Thiên Huế` ghi là `Huế`.
10. Trọng số chia theo số **tỉnh mới** khác nhau, không theo số đoạn trong chuỗi.
11. Tên tỉnh nằm trong tên đường (`Điện Biên Phủ`) không được tính.
12. Quận, huyện có ở nhiều tỉnh (`Huyện Châu Thành`) cho `unknown`.

### Kinh nghiệm và người mới

13. `N năm` cho `(N, N)`; `Không` cho `(0, 0)`; `Dưới N năm`, `Lên đến N năm` cho `(0, N)`; `Trên N năm`, `Hơn N năm` cho `(N, null)`; `A - B năm` cho `(A, B)`; `Yêu cầu ứng viên có kinh nghiệm` cho `(null, null)`.
14. `is_entry_level` đúng khi một trong các điều sau đúng:
    - `experience.min = 0`, hoặc `experience.max < 1`;
    - tiêu đề có từ `thực tập`, `intern`, `fresher` (khớp nguyên từ), hoặc `job_type` là `Thực tập`;
    - kinh nghiệm đúng bằng `1 năm` và mô tả hoặc yêu cầu có câu nhận người chưa có kinh nghiệm (kể cả `fresher`, `sinh viên mới tốt nghiệp`, `không yêu cầu kinh nghiệm`) không bị phủ định.

### Vị trí, ngành, kỹ năng

15. `role` chỉ dựa vào tiêu đề. `Business Analyst` và nhập liệu là `Khác`. Tiêu đề ghép: `BI` đứng trước `Data Analyst`, `Data Engineer` đứng trước `BI`.
16. `is_tech` đúng khi vị trí khác `Khác`, hoặc `job_industry` có `Công nghệ thông tin`, `CNTT`, `IT Phần mềm`, `IT Phần cứng` (không phân biệt hoa thường, kể cả khi nằm trong chuỗi ghép).
17. Kỹ năng chỉ trích từ `job_description` và `requirements` của tin công nghệ; không lấy từ tiêu đề hay quyền lợi. Tin không phải công nghệ có `skills = []`.
18. `SQL Server`, `MySQL`, `PostgreSQL` không tính thêm `SQL`. `C/C++` là `C` và `C++`; `C#` không phải `C`. `Golang` là `Go`. `AI` viết hoa theo nghĩa kỹ thuật là một kỹ năng; chữ `Ai` (người nào) thì không. Ngoại ngữ và kỹ năng mềm không nằm trong `skills`.

### Khử trùng và phạm vi

19. `trim` chỉ cắt khoảng trắng; mô tả được so nguyên văn. Thông tin của nhóm trùng lấy từ tin có `id` nhỏ nhất, kể cả lương.
20. VietJobs: so nguyên văn `job_title`, `description`, `requirements_text` (ô trống coi như chuỗi rỗng), không hạ chữ thường.

## Từng dòng thử gì

### 2022

| id | Bẫy | Vì sao đáp án là vậy |
|---|---|---|
| 205 | J4 | Trùng với 201 sau khi bỏ hoa/thường và khoảng trắng; đứng đầu file nhưng id không nhỏ nhất nên bị loại |
| 201 | J4, J9, J5 | Được giữ, `repost_count` 3, lấy lương của chính nó (12–18, `sqrt(216)` = 14,6969). `1 năm` nhưng nhận người chưa có kinh nghiệm |
| 209 | J4 | Lần lặp thứ ba |
| 210 | J1, J5, J12, J14 | `VND MONTH` là nhóm B, ngoài phạm vi xu hướng. `Thủ Đức` suy ra TP. Hồ Chí Minh. `SQL Server` không tính thêm `SQL`; `Excellent` không phải `Excel` |
| 211 | J9 (âm), J12, J14 | `Không nhận sinh viên mới ra trường` là phủ định. `Quận 1` suy ra TP. Hồ Chí Minh. Không phải tin công nghệ nên có chữ Excel vẫn `skills = []` |
| 212 | J6, J12, J13, J15 | `0 VND` thuộc nhóm A nhưng không phải lương 0. Huyện Châu Thành có ở nhiều tỉnh. Tiêu đề nói rõ không phải Data Analyst. Có số điện thoại |
| 213 | J8, J10 | `max` 300 triệu vượt 200. `BR-VT` về TP. Hồ Chí Minh |
| 214 | J8 (biên), J10 | `max` đúng 1 triệu vẫn `ok`: `sqrt(0,5 × 1)` = 0,7071. `Bac Giang` không dấu về Bắc Ninh |
| 215 | J6, J12, J15 | Lương trống là nhóm C, `not_disclosed`. Không có địa điểm. Kinh nghiệm không nêu số năm. Số `+84` trong yêu cầu |

### 2023

| id | Bẫy | Vì sao đáp án là vậy |
|---|---|---|
| 312 | J4 | `company_name` NULL coi như chuỗi rỗng nên trùng 307; bị loại dù đứng trước trong file |
| 307 | J4, J12 | Được giữ, `repost_count` 2. `Cầu Giấy` suy ra Hà Nội. `0 - 1 năm` có `min = 0` |
| 330 | J4 (âm), J10, J11, J14 | Giống hệt 430 nhưng khác năm nên không trùng. Ba tỉnh, mỗi tỉnh 1/3. `R&D` không phải `R` |
| 331 | J8, J10 | `min > max`. `Điện Biên Phủ` là tên đường, chỉ tính TP. Hồ Chí Minh |
| 332 | J8, J10 | `max` 200 nghìn. `Thừa Thiên Huế` là Huế. `Lên đến 1 Năm` là (0, 1) |
| 333 | J7, J9 (âm), J10, J14 | Khoảng rộng vẫn hợp lệ, `sqrt(250)` = 15,8114. Hải Dương và Hải Phòng gộp một, trọng số 1. `1 năm` không có câu nhận người mới. `C/C++` tách hai; `Go-live` không phải `Go` |
| 334 | J14 | `Golang` là `Go`; `C#` không phải `C`; Excel và Tableau nằm ở quyền lợi nên không tính. Ngành ghép có `IT Phần mềm`. `sqrt(18 × 28)` = 22,4499 |
| 335 | J5, J6, J10 | `VND MONTH` không có số: nhóm B, `not_disclosed`. Quảng Nam về Đà Nẵng |
| 336 | J10, J13 | Giảng viên ngành dữ liệu là `Khác`, ngành giáo dục nên không trích kỹ năng. Kiên Giang về An Giang. `Trên 3 năm` là (3, null) |

### 2024

| id | Bẫy | Vì sao đáp án là vậy |
|---|---|---|
| 430 | J4 (âm), J11 | Cặp khác năm với 330, được giữ |
| 431 | J4 (âm), J11 | Cùng tiêu đề, công ty với 432 nhưng khác mô tả. Bình Dương và Hồ Chí Minh cùng về một tỉnh: một dòng, trọng số 1 |
| 432 | J4 (âm) | Được giữ riêng |
| 433 | J9, J11 | Câu nhận người mới nằm trong mô tả. `HN, HCM` chia đôi |
| 434 | J9 (âm), J10 | `Chưa có kinh nghiệm vui lòng không ứng tuyển` là phủ định đứng sau. Đắk Nông và Bình Thuận cùng về Lâm Đồng |
| 435 | J9, J12, J14 | Tin IT phần cứng nên có xét kỹ năng, nhưng `Ai`, `Go-live`, `R&D`, `hạng C`, `excellent` đều không phải kỹ năng |
| 436 | J10, J13 | GIS và "cơ sở dữ liệu đất đai" không phải nghề Data hay DBA. Long An về Tây Ninh |
| 437 | J8 (biên) | `max` đúng 200 triệu vẫn `ok`: `sqrt(100 × 200)` = 141,4214. `SQL Server`, `MySQL` không tính `SQL` |
| 438 | J3, J6, J11 | `Thỏa thuận` ở nhóm C. `0,5 năm` dưới 1 năm. Hai tỉnh mới, mỗi tỉnh 0,5 |

### 2025

| id | Bẫy | Vì sao đáp án là vậy |
|---|---|---|
| 501 | J2, J11, J14 | Địa chỉ lặp cùng một tỉnh, trọng số 1. `R` đứng riêng là kỹ năng. Data/AI thuộc nhóm A, nằm trong cả hai phạm vi |
| 502 | J1, J2, J5, J14 | USD một số: nhóm C, quy đổi 105,552 triệu. `AI` viết hoa trong yêu cầu là kỹ năng. `Trên 3 Năm` là (3, null) |
| 503 | J5, J9 | Khoảng USD quy đổi 22,391 triệu; thực tập và `Không` kinh nghiệm |
| 504 | J5 | Lương tuần: `ok` nhưng không quy ra tháng |
| 505 | J5, J12 | Lương giờ. `Cầu Giấy, Hà Nội` |
| 506 | J5, J9 (âm), J11 | `Trên 9 triệu` chỉ có `min`. Tiêu đề ghép là `BI`. `1 - 2 năm` thì câu nhận người mới không đổi kết quả |
| 507 | J5, J9 | `Dưới 3 triệu` chỉ có `max`. `1 năm` không có câu nhận người mới, nhưng tiêu đề và hình thức là thực tập |
| 508 | J1, J5 | `0 - 3.000.000 VND` không khớp mẫu nhóm A nên là C, một đầu |
| 509 | J13 | Business Analyst là `Khác` nhưng vẫn là tin công nghệ nhờ ngành |
| 510 | J13 | Nhập liệu không phải nghề Data |
| 511 | J1, J5 | Không có khoảng trắng quanh dấu gạch nên là nhóm C nhưng vẫn đọc được. Tiêu đề ghép là `Data Engineer`. `Mô hình hóa kho dữ liệu` là `Data Warehouse` và `Data Modeling` |
| 512 | J5, J12 | Nhóm B. `Biên Hòa` suy ra Đồng Nai |

### 2026

| id | Bẫy | Vì sao đáp án là vậy |
|---|---|---|
| 601 | J1, J5, J9 | Nhóm B, ngoài phạm vi xu hướng. `Chào đón fresher` nên là người mới. Tiếng Anh không nằm trong `skills` |
| 602 | J5, J14 | `26 - 36 triệu`: `sqrt(936)` = 30,5941 |
| 603 | J5, J9 (âm), J12 | Số thập phân `7.5 - 9 triệu`: `sqrt(67,5)` = 8,2158. `Không chấp nhận` là phủ định |
| 604 | J6, J12 | `Đang cập nhật`; không có địa điểm; `Trên 1 Năm` không phải người mới |
| 605 | J5 | `50.000.000 - 0 VND`: nhóm C, chỉ có `min` |
| 606 | J6, J9 | `Cạnh tranh`; `Fresher` trong tiêu đề |
| 607 | J5, J9 (âm) | `80 - 200` không có đơn vị: `unparsed`. `Internet` không phải `intern` |
| 608 | J1, J2 | Nhóm A nhưng năm 2026: chỉ thuộc phạm vi hiện trạng |
| 609 | J10, J15 | Số điện thoại trong quyền lợi |
| 610 | J5, J10 | `Từ 12 - 15` có đủ hai đầu. Long An về Tây Ninh |
| 611 | J1, J5 | `10.000.000 VND` một số không khớp mẫu nhóm A nên là C |
| 612 | J5, J10 | Nhóm B; Tây Ninh giữ tên |

J1, J2 và J3 còn được thử qua `totals`: cơ cấu nhóm nguồn đổi theo năm, số tin Data/AI gộp khác số trong nhóm A, trạng thái lương khác nhau giữa các nhóm. J16 thể hiện ở việc mỗi năm chỉ có vài tin Data/AI.

### VietJobs (J17)

| Dòng | Kết quả | Vì sao |
|---|---|---|
| 1, 2, 3 | trùng nhau | Cùng tiêu đề, mô tả, yêu cầu; khác địa điểm và lương không tính |
| 4, 5 | trùng nhau | Giống hệt |
| 6 | riêng | Khác yêu cầu so với dòng 1 |
| 7 | riêng | Khác mô tả so với dòng 1 |
| 8 | riêng | Tiêu đề viết hoa, so nguyên văn |
| 9, 10 | trùng nhau | Mô tả đều trống |
| 11, 12, 13 | riêng | Có lương `0.0 triệu`, kinh nghiệm theo tháng, hai thành phố |

13 dòng, 9 nội dung khác nhau, 4 dòng trùng.
