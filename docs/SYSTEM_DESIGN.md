# Thiết kế hệ thống: Thị trường việc làm Data/AI Việt Nam 2022–2026

Đây là file gốc của dự án. Khi file khác mâu thuẫn với file này, file này đúng.

## 1. Bài toán

**Người dùng:** sinh viên và người mới muốn vào nghề Data/AI tại Việt Nam.

**Quyết định cần hỗ trợ:** nên học kỹ năng nào tiếp theo, nhắm vị trí nào, và đề nghị mức lương bao nhiêu.

Bốn câu hỏi chính:

1. Nhu cầu tuyển Data/AI có thật sự tăng không, hay chỉ do cách thu thập dữ liệu thay đổi?
2. Mỗi vị trí cần kỹ năng gì? Tin nào thật sự nhận người chưa có kinh nghiệm?
3. Với cùng kinh nghiệm, địa điểm và vị trí, kỹ năng nào đi kèm mức lương cao hơn?
4. Với những gì tôi đã biết, học thêm một kỹ năng nào sẽ mở ra nhiều tin tuyển dụng nhất?

### Sản phẩm bàn giao

| Sản phẩm | Chứng minh kỹ năng |
|---|---|
| Web "Soi Tin Tuyển Dụng": 6 trang, có công cụ chọn lộ trình và ước lượng lương | Sản phẩm dữ liệu dùng được |
| Kho dữ liệu dbt trên 606.878 tin, có test, lineage và tài liệu | Analytics engineering |
| Bộ chuẩn hóa tiếng Việt: lương, địa điểm, kinh nghiệm, vị trí, kỹ năng | Xử lý văn bản, có đo precision và recall |
| Nghiên cứu "Xu hướng giả do đổi nguồn dữ liệu" | Tư duy phản biện, thống kê |
| Mô hình lương có khoảng dự đoán và model card | ML đúng cách |
| Báo cáo "Fresher Data 2026 nên học gì" | Kể chuyện bằng dữ liệu |
| README tiếng Việt và tiếng Anh, CI, trang tài liệu dbt | Chuẩn kỹ thuật |

**Không làm:** cào web, gọi LLM trong sản phẩm, đăng nhập, API riêng, Airflow, dự báo tương lai, chấm điểm hay xếp hạng công ty.

## 2. Kiến trúc

```mermaid
flowchart LR
    T[Hugging Face: 606.878 tin<br/>2022–2026] --> RAW[data/raw]
    V[VietJobs: 48.092 tin<br/>đối chứng] --> RAW
    W[World Bank: lạm phát] --> RAW
    RAW --> STG[dbt staging<br/>nhóm nguồn, khử trùng]
    STG --> ENR[Python enrich<br/>lương, địa điểm, kinh nghiệm,<br/>vị trí, kỹ năng]
    G[Tập nhãn đã duyệt] -->|đo precision, recall| ENR
    ENR --> MART[dbt marts<br/>mô hình sao]
    MART --> QA[Test dữ liệu và số kiểm soát]
    MART --> ANA[Phân tích và thống kê]
    MART --> ML[Mô hình lương]
    ANA --> PUB[data/published]
    ML --> PUB
    PUB --> APP[Streamlit Community Cloud]
    MART --> DOC[Tài liệu dbt trên GitHub Pages]
```

| Thành phần | Chọn | Lý do |
|---|---|---|
| Kho dữ liệu | DuckDB, một file trên máy | Đọc thẳng Parquet 300 MB, không cần máy chủ |
| Biến đổi | dbt-core với dbt-duckdb | Test, lineage và tài liệu có sẵn |
| Xử lý văn bản | Python, từ điển YAML và regex | Giải thích được từng kết quả, chạy lại ra cùng số, không tốn phí |
| Thống kê | statsmodels, scipy | Hồi quy và khoảng tin cậy |
| ML | scikit-learn | Đủ cho dữ liệu bảng và văn bản; nhẹ khi đưa lên web |
| Web | Streamlit, Plotly | Miễn phí |
| CI/CD | GitHub Actions, GitHub Pages | Miễn phí cho repo công khai |

**Chi phí: 0đ.** App ngủ sau 12 giờ không có người xem, nên cần có video demo.

### Vì sao phân tích văn bản theo giá trị khác nhau

606.878 tin chỉ có 5.095 chuỗi lương và 161 chuỗi kinh nghiệm khác nhau. Hệ thống phân tích mỗi chuỗi một lần rồi nối lại, nhanh hơn nhiều và cho phép soát tay những chuỗi phổ biến nhất. Kỹ năng chỉ được trích trong nhóm tin công nghệ, khoảng 11 nghìn tin.

## 3. Cấu trúc thư mục

```text
02-vn-data-jobs/
├── README.md, README.en.md, LICENSE, pyproject.toml, uv.lock
├── docs/                  # SYSTEM_DESIGN, MODEL_CARD, LABELING_GUIDE
├── src/vnjobs/
│   ├── cli.py, config.py, ingest.py, enrich.py, export.py
│   ├── normalize/         # salary.py, location.py, experience.py
│   ├── skills/            # taxonomy.yaml, extract.py
│   ├── roles/             # rules.yaml, classify.py
│   ├── evaluate/          # sample.py, metrics.py
│   ├── salary_model/      # features.py, train.py, predict.py
│   └── roadmap.py         # gợi ý kỹ năng tiếp theo
├── dbt/                   # models/staging, models/marts, seeds, tests
├── analysis/              # SQL và script cho từng câu hỏi
├── data/
│   ├── raw/, interim/, work/, warehouse.duckdb     # không commit
│   ├── labels/            # nhãn: chỉ có id và nhãn, không có nội dung tin
│   └── published/         # dữ liệu tổng hợp cho web
├── app/                   # Streamlit
├── tools/label_app.py     # công cụ duyệt nhãn, chạy trên máy
├── reports/               # báo cáo, results/, number_audit.md
└── tests/                 # fixtures/ là dữ liệu tự tạo
```

**Lệnh chính:** `uv run vnjobs <ingest|build|check|train|export|all>`. `build` chạy lần lượt dbt staging, enrich, dbt marts.

**Khóa file DuckDB:** một file DuckDB chỉ cho một tiến trình ghi. Đường dẫn kho lấy từ biến `VNJOBS_DB`, mặc định `data/warehouse.duckdb`. Khi làm việc song song, mỗi việc dùng một file riêng trong `data/work/`.

## 4. Dữ liệu

> Số trong mục này (trừ số kiểm soát) đo ở giai đoạn thăm dò, trước khi có bộ đọc và phân tích đầy đủ. Số cuối nằm trong `reports/results/`; các chỗ khác nhau được liệt kê ở `reports/number_audit.md`.

| Nguồn | Nội dung | Giấy phép | Dùng để |
|---|---|---|---|
| [tinixai/vietnamese-job-descriptions](https://huggingface.co/datasets/tinixai/vietnamese-job-descriptions) | 606.878 tin, 14 cột, 2022–2026 | CC BY-NC 4.0 | Dữ liệu chính |
| [dinhieufam/VietJobs](https://huggingface.co/datasets/dinhieufam/VietJobs) | 48.092 tin TopCV năm 2025 | **Thẻ dataset không ghi.** Repo GitHub ghi MIT cho dự án | Chỉ đối chứng trên máy |
| [World Bank FP.CPI.TOTL.ZG](https://api.worldbank.org/v2/country/VNM/indicator/FP.CPI.TOTL.ZG?format=json) | Lạm phát Việt Nam theo năm | CC BY 4.0 (số gốc của IMF) | Tính lương thực |

Quy tắc công bố:

- Không commit hay hiển thị nguyên văn tin tuyển dụng, tên công ty, số điện thoại.
- `data/published/` chỉ có số tổng hợp, hoặc dòng đã bỏ nội dung và tên công ty.
- Không công bố dữ liệu hay mô hình học từ VietJobs. Chỉ công bố chỉ số đánh giá.
- Ghi nguồn và điều kiện phi thương mại trong README và trên web.

### Số kiểm soát

Tính bằng DuckDB trên file gốc ngày 23/12/2026. `vnjobs check` phải ra đúng các số này.

| Năm | Số tin gốc | Sau khử trùng | Nhóm A | Nhóm B | Nhóm C |
|---|---:|---:|---:|---:|---:|
| 2022 | 111.033 | 103.948 | 90.362 | 20.338 | 333 |
| 2023 | 129.674 | 117.337 | 129.138 | 483 | 53 |
| 2024 | 159.049 | 141.722 | 158.930 | 104 | 15 |
| 2025 | 160.386 | 145.278 | 157.010 | 90 | 3.286 |
| 2026 | 46.736 | 46.378 | 6.237 | 18.929 | 21.570 |
| **Tổng** | **606.878** | **554.663** | 541.677 | 39.944 | 25.257 |

Nhóm A, B, C đếm trên tin gốc. VietJobs: 48.092 dòng, trong đó 10.677 dòng trùng theo (`job_title`, `description`, `requirements_text`).

SHA-256: `tinix.parquet` là `4d5e11b5…f834`, `VietJobs.csv` là `85862b06…d477`. Mã đầy đủ đặt trong `config.py`. Khác mã thì cảnh báo; khác số kiểm soát thì dừng.

**Khử trùng:** hai tin là một nếu cùng `year`, `lower(trim(company_name))`, `lower(trim(job_title))` và `md5(job_description)`, NULL coi như chuỗi rỗng. Giữ `id` nhỏ nhất và lưu số lần lặp.

**Nhóm nguồn (`source_group`)** được suy ra từ cách viết lương, vì bộ dữ liệu không ghi nguồn:

| Nhóm | Dấu hiệu ở cột `salary` |
|---|---|
| A | `^\d{1,3}(\.\d{3})+ - \d{1,3}(\.\d{3})+ VND$`, hoặc đúng `0 VND` |
| B | Chứa `VND MONTH` |
| C | Còn lại |

### Bẫy đã kiểm chứng

| # | Bẫy | Bằng chứng | Cách xử lý bắt buộc |
|---|---|---|---|
| J1 | **Nguồn thu thập đổi theo năm** | Nhóm A chiếm 81–99,9% giai đoạn 2022–2025, còn 13% năm 2026 | So sánh theo năm chỉ dùng nhóm A, 2022–2025. Năm 2026 chỉ mô tả hiện trạng |
| J2 | Xu hướng Data/AI bị thổi phồng | Trên 10.000 tin: tính gộp là 6,4 (2022) → 144 (2026). Trong nhóm A, sau khử trùng, là 6,7 → 10,2 (2025) | Luôn báo cả hai cách tính ở trang phương pháp |
| J3 | Tỷ lệ công khai lương phụ thuộc nguồn | Nhóm A 98,6%, B 98,8%, C 58,4% | Không kết luận "ngày càng ít công khai lương" |
| J4 | Tin đăng lại nhiều lần | 52.215 dòng trùng trong cùng năm | Khử trùng trước mọi phép đếm |
| J5 | Cùng một ý, nhiều cách viết lương | `10.000.000 - 15.000.000 VND`, `10000000 - 15000000 VND MONTH`, `26 - 36 triệu`, `4000 usd`, `1000 - 4000 nghìn/tuần`, `Trên 9 triệu` | Bộ phân tích trả về min, max, đơn vị, kỳ trả và lý do khi không đọc được |
| J6 | `0 VND`, "Đang cập nhật", "Thỏa thuận" không phải lương bằng 0 | 7.491 tin `0 VND`; 7.067 tin "Đang cập nhật" | Lương NULL kèm `salary_status` |
| J7 | Khoảng lương rộng | Phân vị 95 của max/min là 3,3 lần | Dùng trung điểm trên thang log; luôn hiện khoảng, không hiện một con số |
| J8 | Lương vô lý | Trong nhóm A: 413 tin có max trên 200 triệu, 153 tin dưới 1 triệu, 3 tin min > max | Gắn cờ, loại khỏi thống kê lương, báo số lượng |
| J9 | **"1 năm" chưa chắc là cần kinh nghiệm** | 27,5% tin ghi "1 năm" có câu nhận người chưa có kinh nghiệm trong phần yêu cầu | Biến `is_entry_level` kết hợp cột kinh nghiệm, tiêu đề và nội dung |
| J10 | Sáp nhập 63 còn 34 tỉnh giữa kỳ (Nghị quyết 202/2025/QH15) | Địa chỉ lẫn tên cũ và mới | Quy về 34 tỉnh mới; giữ tên tỉnh cũ khi có |
| J11 | Cách ghi nhiều địa điểm đổi theo năm | Dấu gạch đứng xuất hiện ở 0% tin năm 2022, 82% tin năm 2024 | Tin nhiều tỉnh chia trọng số 1/n; không so số địa điểm theo năm |
| J12 | Khoảng 8–10% tin mỗi năm giai đoạn 2022–2025 không có tên tỉnh, kể cả viết tắt và không dấu; năm 2026 dưới 1% | "Quận 1", "Thủ Đức" | Dò thêm theo quận, huyện không trùng tên; còn lại là `unknown` |
| J13 | Tiêu đề có từ khóa nhưng không phải nghề Data | "...Không Phải Data Analyst", "Chuyên viên quản lý đất đai / GIS", "Giảng viên ngành Khoa học dữ liệu" | Luật loại trừ, đo precision trên tập nhãn |
| J14 | Tên kỹ năng ngắn dễ bắt nhầm | `R`, `Go`, `C`, `AI`, `Excel` trong "excellent" | Luật theo ngữ cảnh và ví dụ sai cho từng kỹ năng |
| J15 | Tin có số điện thoại người tuyển | Khoảng 1,5% tin | Không công bố nội dung; che số khi gán nhãn |
| J16 | Ít tin Data/AI trước 2025 | 71, 66 và 125 tin thô ở các năm 2022, 2023, 2024 | Kèm khoảng tin cậy; không chia nhỏ theo năm × kỹ năng |
| J17 | VietJobs trùng lặp nhiều | 22% dòng trùng | Chia train/test theo nhóm nội dung, không chia ngẫu nhiên |

## 5. Định nghĩa chỉ số

| Chỉ số | Công thức |
|---|---|
| Phạm vi xu hướng (`in_trend_scope`) | Sau khử trùng, nhóm A, 2022–2025 |
| Phạm vi hiện trạng (`in_current_scope`) | Sau khử trùng, mọi nhóm, 2025–2026 |
| Tin công nghệ (`is_tech`) | Ngành là CNTT, hoặc vị trí thuộc nhóm Data/AI |
| Lương tháng | Trung điểm hình học `sqrt(min × max)`, đơn vị triệu VND/tháng |
| Lương "từ X" hoặc "đến X" | Lưu một đầu và cờ `is_one_sided`; không đưa vào mô hình |
| USD | Quy đổi bằng một tỷ giá cố định, ghi nguồn và ngày trong `config.py` |
| Lương theo giờ, ngày, tuần | Không quy ra tháng, loại khỏi thống kê lương tháng |
| Lương thực | Lương danh nghĩa chia chỉ số giá, gốc 2022 |
| Người mới (`is_entry_level`) | Thực tập, fresher, dưới 1 năm, không yêu cầu, hoặc "1 năm" nhưng nội dung nhận người chưa có kinh nghiệm |
| Tỷ lệ kỹ năng | Tin có kỹ năng / tin của vị trí đó có nội dung yêu cầu |

**Vị trí:** Data Analyst, BI, Data Engineer, Data Scientist, AI/ML Engineer, Database Administrator, Khác. Mỗi tin một vị trí; tiêu đề ghép thì theo thứ tự ưu tiên trong `rules.yaml`.

**Kỹ năng:** khoảng 120 kỹ năng cứng trong 10 nhóm (ngôn ngữ, BI, bảng tính, database, cloud, pipeline, big data, ML, LLM, công cụ phát triển). Mỗi kỹ năng có tên chuẩn, tên khác, ví dụ đúng và ví dụ sai. Kỹ năng mềm và ngoại ngữ tách riêng.

## 6. Mô hình dữ liệu

| Bảng | Mỗi dòng là | Ghi chú |
|---|---|---|
| `stg_postings` | 1 tin sau khử trùng | Có `source_group`, `repost_count`; không chứa nội dung dài |
| `stg_tech_text` | 1 tin công nghệ | Nội dung để trích kỹ năng, chỉ ở máy |
| `fact_postings` | 1 tin | Năm, nhóm nguồn, vị trí, kinh nghiệm, lương, các cờ phạm vi |
| `bridge_posting_skill` | tin × kỹ năng | Kèm phần tìm thấy: mô tả hay yêu cầu |
| `bridge_posting_province` | tin × tỉnh | Có `weight`, tổng mỗi tin bằng 1 |
| `dim_role`, `dim_skill`, `dim_province`, `dim_year` | 1 đối tượng | `dim_year` có chỉ số giá |
| `mart_trend`, `mart_role_skill`, `mart_salary` | tổng hợp | Có cỡ mẫu `n` ở mọi dòng |

Test dbt bắt buộc: khóa duy nhất, không NULL, khóa ngoại, giá trị cho phép, tổng trọng số tỉnh bằng 1, lương min ≤ max, và số kiểm soát.

## 7. Phân tích

> Số trong mục này (trừ số kiểm soát) đo ở giai đoạn thăm dò, trước khi có bộ đọc và phân tích đầy đủ. Số cuối nằm trong `reports/results/`; các chỗ khác nhau được liệt kê ở `reports/number_audit.md`.

**A. Dữ liệu có đáng tin không?**
- A1. Cơ cấu nhóm nguồn theo năm.
- A2. Xu hướng Data/AI: gộp so với trong nhóm A. Tách phần tăng do cơ cấu nguồn và phần tăng trong nguồn.
- A3. Kết quả nào ở phần B và C đổi chiều khi bỏ từng nhóm nguồn?

**B. Toàn thị trường, 2022–2025, nhóm A**
- B1. Lương danh nghĩa và lương thực theo năm.
- B2. Lương theo kinh nghiệm và nhóm ngành.
- B3. Cơ hội cho người mới: tỷ lệ theo cột kinh nghiệm so với tỷ lệ sau khi đọc nội dung (J9).
- B4. Phân bố theo 34 tỉnh.

**C. Data/AI, 2025–2026, mọi nguồn**
- C1. Cơ cấu vị trí, cấp bậc, địa điểm.
- C2. Kỹ năng theo vị trí, kèm khoảng tin cậy 95%.
- C3. Kỹ năng hay đi cùng nhau (lift, chỉ xét cặp có từ 30 tin).
- C4. Lương theo vị trí và kinh nghiệm; chỉ báo ô có từ 30 tin.
- C5. Kỹ năng đi kèm lương cao hơn: hồi quy log lương theo kỹ năng, kiểm soát kinh nghiệm, vị trí, vùng, nhóm nguồn. Khoảng tin cậy bootstrap theo công ty, hiệu chỉnh so sánh nhiều lần bằng Benjamini–Hochberg.
- C6. Người mới nên học gì: tin dành cho người mới so với toàn bộ tin.

**Tín hiệu ban đầu, để định hướng, chưa phải kết luận:**
- Trung vị lương trong nhóm A tăng từ 11,0 lên 12,5 triệu (2022–2025), khoảng 13,6%. Giá tiêu dùng tăng khoảng 10,5%, nên lương thực gần như đứng yên.
- Trong tin Data/AI năm 2026 có khoảng 62% nhắc Python, 48% SQL, 26% Power BI, 19% Excel. Đây là số thô, tính trên tiêu đề chưa lọc.
- Khoảng 780 trong 1.270 tin Data/AI có lương đọc được, nên kết luận về lương phải thận trọng.

## 8. Đánh giá chất lượng

### 8.1 Trích xuất và phân loại

| Bài toán | Tập phát triển | Tập kiểm tra | Ngưỡng |
|---|---:|---:|---|
| Kỹ năng | 100 tin | 100 tin | Precision ≥ 0,90; recall ≥ 0,80 |
| Vị trí | 150 tiêu đề | 150 tiêu đề | Precision nhóm Data/AI ≥ 0,90; recall ≥ 0,85 |
| Lương | 100 chuỗi | 100 chuỗi | Đúng hoàn toàn ≥ 98% |
| Tỉnh | 100 địa chỉ | 100 địa chỉ | Đúng hoàn toàn ≥ 95% |

- Mẫu lấy phân tầng theo năm và nhóm nguồn. Tập vị trí có cả tiêu đề gần giống Data để đo recall.
- Nhãn được tạo khi chưa xem kết quả của bộ trích xuất, theo `docs/LABELING_GUIDE.md`. Tập kiểm tra về kỹ năng và vị trí được chủ dự án duyệt từng mục.
- README mô tả đúng cách tạo nhãn.
- Chỉ sửa luật dựa trên tập phát triển. Tập kiểm tra dùng một lần ở cuối. Không đạt ngưỡng thì công bố số thật và phân tích lỗi.

### 8.2 Mô hình lương

- **Đầu vào:** vị trí, kinh nghiệm, tỉnh, kỹ năng, ngành, tiêu đề. Không dùng tên công ty.
- **Mốc so sánh:** trung vị chung; trung vị theo vị trí × kinh nghiệm.
- **Mô hình:** Ridge trên TF-IDF và đặc trưng bảng; HistGradientBoosting hồi quy phân vị.
- **Chia dữ liệu:** theo nhóm nội dung và công ty, để tin gần giống nhau không nằm ở cả hai bên.
- **Chỉ số:** MAE (triệu VND), tỷ lệ sai dưới 25%, độ phủ của khoảng 80%.
- **Điều kiện đưa lên web:** MAE thấp hơn mốc tốt nhất ít nhất 10% trên tin công nghệ, và độ phủ thật trong khoảng 75–85%. Không đạt thì trang này chỉ hiện phân vị thực tế theo nhóm.
- **Đối chứng với bài báo VietJobs** (arXiv 2603.05262, RMSE tốt nhất 10,24 và R² 0,23): chạy cùng phương pháp trên bộ đó, so chia ngẫu nhiên với chia theo nhóm để đo rò rỉ. Tập kiểm tra khác nhau, nên không được viết "vượt bài báo".

Thử nhanh ngày 23/12/2026 trên VietJobs, chia theo nhóm: trung vị cho MAE 5,67; TF-IDF với Ridge cho MAE 4,08 triệu. Hướng này khả thi.

### 8.3 Gợi ý lộ trình

- Một tin được coi là "phù hợp" khi người dùng có ít nhất 60% kỹ năng cứng mà tin nhắc tới. Chỉ xét tin có từ 3 kỹ năng.
- Kỹ năng nên học tiếp là kỹ năng làm tăng nhiều nhất số tin phù hợp, nếu mức tăng đạt ít nhất 5% số tin được xét. Nhỏ hơn thì con số chỉ do vài tin quyết định, nên xếp theo tiến bộ về ngưỡng: mỗi tin chưa phù hợp có nhắc kỹ năng đóng góp 1 chia cho số kỹ năng còn thiếu.
- Kiểm tra độ nhạy ở ngưỡng 50% và 70%. Giao diện ghi rõ đây là mô phỏng trên tin tuyển dụng, không phải xác suất trúng tuyển.

## 9. Web demo

| Trang | Người dùng làm được gì |
|---|---|
| 1. Toàn cảnh | Xem lương danh nghĩa và lương thực, cơ hội cho người mới |
| 2. Nghề Data/AI | So sánh các vị trí |
| 3. Kỹ năng | Xem kỹ năng theo vị trí, kỹ năng đi cùng nhau, mức lương đi kèm |
| 4. Lộ trình của tôi | Tick kỹ năng đã có, chọn vị trí, nhận 3 kỹ năng nên học tiếp |
| 5. Ước lượng lương | Nhập hồ sơ, nhận khoảng lương và cỡ mẫu tương tự |
| 6. Có tin được không? | Xem xu hướng giả, cách tính, độ chính xác, hạn chế |

- Trang mở đầu là trang 4, vì đó là thứ người lạ muốn thử ngay.
- Tiêu đề biểu đồ nêu kết luận và có cỡ mẫu.
- Lựa chọn của người dùng nằm trong URL để chia sẻ được.
- Dùng tốt ở 375 px; điều khiển được bằng bàn phím; tương phản đạt WCAG AA.
- Trang mở xong dưới 3 giây khi app đang thức; bộ nhớ dưới 500 MB.

## 10. Kiểm thử và CI

- Unit test với độ phủ `src/vnjobs` từ 85%.
- Test theo ví dụ: ít nhất 60 chuỗi lương, 60 địa chỉ, và mỗi kỹ năng có ví dụ đúng và sai.
- `dbt build` trên bộ fixture tự tạo, chứa đủ J1–J17.
- Streamlit `AppTest` cho mọi trang.
- CI gồm ruff, pytest, dbt build và kiểm tra không có nội dung tin trong `data/`. CI không tải dữ liệu thật. Test bị bỏ qua thì CI báo lỗi.
- Sau khi repo công khai, tài liệu dbt được đưa lên GitHub Pages.

## 11. Rủi ro

| Rủi ro | Mức | Cách giảm |
|---|---|---|
| Nhóm nguồn là suy đoán, không phải thông tin chính thức | Cao | Nói rõ là suy đoán; kiểm tra chéo bằng dấu hiệu thứ hai (`job_position`); phân tích A3 |
| Ít tin Data/AI có lương | Cao | Báo cỡ mẫu, ẩn ô dưới 30 tin, dùng khoảng |
| Không biết `year` là năm đăng hay năm thu thập | Trung bình | Thẻ dataset ghi "năm đăng tin"; đối chiếu năm xuất hiện trong nội dung |
| Tin tuyển dụng không đại diện mọi việc làm | Trung bình | Nêu trong hạn chế; không suy rộng |
| Hiểu nhầm quan hệ thành nhân quả ("học X tăng lương Y%") | Cao | Chỉ viết "đi kèm"; ghi yếu tố chưa kiểm soát |
| Dataset gốc bị gỡ hoặc thay đổi | Thấp | Ghi SHA-256, giữ bản gốc trên máy; web không phụ thuộc nguồn |
| Hết RAM hoặc ổ đĩa | Trung bình | DuckDB giới hạn 2 GB; dọn `data/work/` sau mỗi việc |

## 12. Tiêu chí hoàn thành

- [x] Từ bản clone mới, `uv sync` rồi `uv run vnjobs all` chạy xong và đạt mọi số kiểm soát.
- [x] CI xanh: ruff, pytest (độ phủ từ 85%), dbt build trên fixture.
- [x] Bảng đánh giá trên tập kiểm tra được công bố, kèm phân tích lỗi.
- [x] Nghiên cứu xu hướng giả có số tách phần do nguồn và phần trong nguồn.
- [x] Model card có mốc so sánh, độ phủ, hạn chế và nơi không nên dùng.
- [ ] Web 6 trang mở được bằng link công khai, trên máy tính và điện thoại.
- [x] Mọi số công bố đã được đối chiếu; chỗ lệch hoặc không tính lại được ghi rõ trong `reports/number_audit.md`.
- [x] Báo cáo cho người mới, tối đa 2 trang, có 3–5 khuyến nghị.
- [ ] README hai ngôn ngữ; tài liệu dbt công khai; có bản phát hành v1.0.
- [x] Không có nội dung tin, tên công ty hay số điện thoại trong repo.
- [ ] Chủ dự án giải thích được thiết kế và kết quả, và có video 2–3 phút.
