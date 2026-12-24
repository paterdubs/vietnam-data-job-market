# Hướng dẫn gán nhãn

Tài liệu này định nghĩa nhãn đúng cho bốn bài toán: kỹ năng, vị trí, lương, tỉnh. Người duyệt nhãn đọc tài liệu này trước khi bắt đầu. Mọi ví dụ ở đây là tự viết.

## 1. Nhãn được tạo thế nào

- Nhãn sơ bộ do **một mô hình ngôn ngữ đọc từng tin, từng tiêu đề, từng chuỗi và đề xuất**. Không dùng từ điển kỹ năng, biểu thức chính quy hay kết quả của bộ trích xuất để sinh nhãn. File nhãn ghi `labeler: "llm_draft"`.
- `reviewed: false` nghĩa là chưa có người duyệt mục đó. Đừng coi nhãn như vậy là nhãn do người gán.
- Việc duyệt của chủ dự án áp dụng cho **tập kiểm tra về kỹ năng và vị trí**, từng mục một. Tập phát triển, nhãn lương và nhãn tỉnh không được người duyệt từng mục.
- Khoảng 15% mẫu của mỗi bài được chính mô hình đó đọc và quyết định lại mà không mở nhãn cũ. Ngoài ra, mô hình đó đọc lại toàn bộ tiêu đề của hai tập để áp thứ tự ưu tiên ở mục 5, đọc lại toàn bộ nhãn tập phát triển theo các quy ước bổ sung sau, và đọc thêm 25 tin kỹ năng của tập kiểm tra để tìm kỹ năng sót. Tất cả là kiểm tra tính nhất quán của một mô hình, không phải đồng thuận giữa hai người gán độc lập.

## 2. Mẫu được chọn thế nào

| Bài toán | Đơn vị lấy mẫu | Mỗi tập | Phân tầng |
|---|---|---:|---|
| Kỹ năng | tin công nghệ có nội dung | 100 tin | loại tiêu đề (gợi ý Data/AI, hoặc chỉ ngành CNTT) × năm × nhóm nguồn |
| Vị trí | tiêu đề khác nhau | 150 | họ tiêu đề (6 họ Data/AI, gần giống Data, CNTT, khác) × năm × nhóm nguồn |
| Lương | chuỗi lương khác nhau | 100 | dạng viết × nhóm nguồn × khuôn chuỗi |
| Tỉnh | địa chỉ khác nhau | 100 | dạng địa chỉ × năm × nhóm nguồn |

- Seed cố định, mã chọn mẫu ở `src/vnjobs/evaluate/sample.py`. Thứ tự chọn dựa trên băm của `id` nên không phụ thuộc thứ tự dòng.
- Ô nhỏ được gộp thành tầng `rest` trong cùng loại.
- **Tỷ lệ lấy mẫu không đều.** Tầng hiếm (ví dụ DBA, địa chỉ không dấu, khuôn lương lạ) được lấy dày hơn nhiều so với tỷ trọng thật. Vì vậy tỷ lệ đúng tính thẳng trên mẫu **không phải** tỷ lệ đúng trên toàn bộ dữ liệu. `data/labels/<tập>/plan.json` ghi tầng của từng mẫu, số đơn vị của mỗi tầng (`population`) và số mẫu (`sampled`) để quy đổi bằng trọng số `population / sampled`.
- Trọng số của lương và tỉnh quy về **giá trị khác nhau**, không phải số tin. Trọng số của vị trí quy về tiêu đề khác nhau.
- Họ tiêu đề và dạng địa chỉ chỉ dùng để chọn mẫu, không quyết định nhãn.
- Tập phát triển và tập kiểm tra không chung `id`, nội dung mô tả, tiêu đề chuẩn hóa (hai tập tin tuyển dụng), công ty (tập kỹ năng), chuỗi lương hay địa chỉ.

## 3. Định dạng file

JSONL, UTF-8, mỗi dòng một mẫu, trong `data/labels/dev/` và `data/labels/test/`. File chỉ chứa `id` và nhãn, không chứa nội dung tin. Nội dung được đọc từ `data/raw/` khi cần, số điện thoại và email được che.

| File | Trường |
|---|---|
| `skills.jsonl` | `id`, `skills`, `extra_skills`, `labeler`, `reviewed` |
| `roles.jsonl` | `id`, `role`, `labeler`, `reviewed` |
| `salary.jsonl` | `id`, `min`, `max`, `currency`, `period`, `is_one_sided`, `status`, `labeler`, `reviewed` |
| `provinces.jsonl` | `id`, `provinces` (danh sách `{province, old_provinces}`), `labeler`, `reviewed` |
| `roles.reviewed.jsonl`, `skills.reviewed.jsonl` | kết quả duyệt: `id`, `decision` (`accepted`, `edited`, `skipped`), nhãn, `reviewed_at`; vị trí có thêm `blind`, `first_choice` |

- Duyệt bằng `tools/label_app.py`. File nhãn sơ bộ không bị sửa, nên đếm được số nhãn sơ bộ mà người duyệt đã đổi. Mục `skipped` chưa được tính là đã duyệt.
- Với vị trí, app mặc định giấu nhãn sơ bộ cho tới khi người duyệt chọn (`blind: true`). Với kỹ năng, người duyệt thấy nhãn sơ bộ ngay từ đầu, nên kết quả có thể nghiêng về nhãn đó.

## 4. Kỹ năng

### Nguyên tắc

Gán mọi **kỹ năng cứng** thuộc 10 nhóm bên dưới mà **phần mô tả hoặc yêu cầu** nói người làm việc này cần biết hoặc sẽ dùng. Không lấy từ tiêu đề, quyền lợi, hay đoạn giới thiệu công ty. Ghi tên chuẩn, mỗi kỹ năng một lần.

| Trường hợp | Xử lý |
|---|---|
| "Ưu tiên", "là lợi thế", "nice to have" | Tính |
| "Một trong các: A, B, C", "như A, B, C", "A hoặc B" | Tính tất cả |
| "Không cần biết X", "không yêu cầu X" | Không tính |
| Giới thiệu công ty: "chúng tôi dẫn đầu về AI" | Không tính |
| Bán hàng, tư vấn giải pháp, yêu cầu am hiểu sản phẩm công nghệ có tên | Tính sản phẩm đó |
| Chỉ kể tên hãng, không nêu sản phẩm hay kỹ năng | Không tính |
| Viết sai chính tả hoặc viết tắt nhưng rõ nghĩa | Tính theo tên chuẩn |
| Thư viện, framework, công cụ tự động hóa thuộc 10 nhóm nhưng ngoài danh sách | `extra_skills` |
| Thư viện quản lý trạng thái, được nêu làm ví dụ cho một kỹ thuật | `extra_skills` (tên kiến trúc như MVVM thì không tính) |
| Ngành học: "tốt nghiệp ngành Thống kê, Khoa học dữ liệu" | Không tính |
| Nhắc chung chung: "công cụ BI", "cloud", "cơ sở dữ liệu", "big data" | Không tính |
| Chứng chỉ nêu tên nhà cung cấp ("chứng chỉ AWS") | Tính nhà cung cấp đó |
| Tin đăng nhiều vị trí | Gán kỹ năng của mọi vị trí trong tin |
| Danh sách "Kỹ năng yêu cầu: …" ở cuối yêu cầu | Tính |

### Viết nhiều cách, một tên chuẩn

| Trong tin | Nhãn |
|---|---|
| `SQL Server`, `MSSQL`, `Microsoft SQL` | `SQL Server` (không thêm `SQL`) |
| `MySQL`, `PostgreSQL`, `Postgres` | tên hệ quản trị (không thêm `SQL`) |
| `PL/SQL`, `T-SQL`, "viết truy vấn SQL" | `SQL` |
| `C/C++` | `C` và `C++` (`C#` không phải `C`) |
| `Golang` | `Go` |
| `Spring Boot`, `Spring MVC`, `Spring Security` | `Spring` |
| `ASP.NET`, `.NET Core` | `.NET` |
| `ReactJS`, `React Native` | `React` |
| `GitHub`, `GitLab` dùng để quản lý mã | `Git` |
| `GitLab CI`, `Azure DevOps` pipeline | `CI/CD` |
| `Unix`, `CentOS`, `Ubuntu` | `Linux` |
| `RESTful API`, "API REST" | `REST API` ("API" đứng một mình thì không tính) |
| Dịch vụ của nhà cung cấp cloud: `S3`, `EC2`, `Lambda`, `Athena`, `Azure SQL Database`, `Cloud SQL` | `AWS`, `Azure` hoặc `GCP` (trừ `BigQuery`, `Redshift` có tên riêng trong danh sách) |
| `DWH`, `datamart` | `Data Warehouse` |
| `ELT` | `ETL` |
| Chữ "NoSQL" | `NoSQL`, kể cả khi tên hệ cụ thể cũng được gán |
| "AI Agent", "multi-agent" | `AI Agents` và `AI` |
| "Mô hình hóa dữ liệu", "dimensional modeling" | `Data Modeling` |
| "Xác suất thống kê", "phân tích thống kê", "A/B testing" | `Statistics` (chỉ "thống kê số liệu" theo nghĩa cộng sổ thì không) |
| "Trí tuệ nhân tạo", `AI` viết hoa theo nghĩa kỹ thuật | `AI` |
| "Xử lý ảnh", nhận diện vật thể bằng mô hình | `Computer Vision` |
| `ML`, "học máy" | `Machine Learning`; `DL`, "học sâu" → `Deep Learning` |
| `GenAI` | `Generative AI`; `LLMOps` → `MLOps` |
| "Word, Excel, PowerPoint" | `Excel` ("tin học văn phòng" đứng một mình thì không tính) |

### Ca khó

| Ví dụ tự viết | Đúng | Sai và vì sao |
|---|---|---|
| "Excellent communication" | không có gì | `Excel` |
| "Phòng R&D, bằng lái hạng C, kế hoạch Go-live" | không có gì | `R`, `C`, `Go` |
| "Ai cũng có thể ứng tuyển" | không có gì | `AI` ("Ai" là đại từ) |
| "Dùng công cụ AI để viết nội dung" (tin công nghệ) | `AI` | bỏ qua |
| "Thành thạo ChatGPT" | `extra_skills: ["ChatGPT"]` | `LLM` (tin không viết) |
| "Thiết kế bằng Photoshop, AutoCAD" | không có gì | công cụ ngoài 10 nhóm |

### Ngoài phạm vi

Không gán, kể cả vào `extra_skills`: phần mềm đồ họa, dựng phim, CAD; CMS và sàn thương mại điện tử; ERP, CRM; Office ngoài Excel (riêng Microsoft Access là cơ sở dữ liệu, ghi `extra_skills`); thiết bị mạng, bảo mật, Windows Server; IDE; công cụ tài liệu và vẽ sơ đồ (Confluence, Visio); tên thuật toán và kiến trúc (CNN, XML, JSON); khái niệm (OOP, design pattern, Agile); hệ điều hành di động; kỹ năng mềm; ngoại ngữ.

### Danh sách tên chuẩn

Danh sách được lập từ thiết kế, kiến thức chung và tập phát triển. Kỹ năng **thuộc 10 nhóm** nhưng chưa có trong danh sách được ghi vào `extra_skills` theo tên như trong tin.

| Nhóm | Tên chuẩn |
|---|---|
| Ngôn ngữ | Python, SQL, R, Java, JavaScript, TypeScript, C, C++, C#, Go, Scala, PHP, Ruby, Rust, Kotlin, Swift, Dart, VBA, Shell, PowerShell, MATLAB, SAS, HTML, CSS, DAX, Objective-C, Solidity |
| BI | Power BI, Tableau, Looker, Looker Studio, Qlik, Metabase, Superset, SSRS, SSAS, Power Query, Google Analytics, SPSS |
| Bảng tính | Excel, Google Sheets |
| Database | SQL Server, MySQL, PostgreSQL, Oracle, MongoDB, Redis, Elasticsearch, Cassandra, SQLite, MariaDB, DynamoDB, NoSQL, Neo4j, Vector Database, HBase, IBM DB2, Firebase |
| Cloud | AWS, Azure, GCP, BigQuery, Redshift, Snowflake, Databricks |
| Pipeline | ETL, Airflow, dbt, SSIS, Informatica, Talend, NiFi, Kafka, CDC, Data Warehouse, Data Lake, Data Modeling |
| Big data | Spark, Hadoop, Hive, Flink, Trino, Iceberg, Delta Lake |
| ML | Machine Learning, Deep Learning, AI, NLP, Computer Vision, Statistics, TensorFlow, PyTorch, Keras, scikit-learn, Pandas, NumPy, OpenCV, XGBoost, LightGBM, YOLO, MLOps, MLflow, OCR, Recommender Systems, Time Series |
| LLM | LLM, Generative AI, RAG, Prompt Engineering, LangChain, LangGraph, Fine-tuning, AI Agents, Hugging Face, OpenAI API |
| Công cụ phát triển | Git, Docker, Kubernetes, Linux, CI/CD, Jenkins, Terraform, Ansible, REST API, Microservices, Node.js, React, Angular, Vue.js, .NET, Spring, Django, FastAPI, Flask, Laravel, Jira, Figma, Postman, Selenium, RabbitMQ, Nginx, Grafana, Prometheus, gRPC, Flutter, Next.js, jQuery, Bootstrap, Unity |

## 5. Vị trí

Chỉ dựa vào **tiêu đề**. Mỗi tiêu đề một nhãn.

| Nhãn | Tiêu đề nói người làm việc này là | Ví dụ đúng | Không tính |
|---|---|---|---|
| `Database Administrator` | DBA, quản trị cơ sở dữ liệu | "Chuyên viên quản trị CSDL" | "Quản trị dữ liệu" (quản lý dữ liệu nói chung) |
| `Data Engineer` | kỹ sư dữ liệu, ETL, data warehouse, data architect | "Kỹ sư dữ liệu (ETL)" | "Test engineer cho data platform" |
| `Data Scientist` | data scientist, data science, khoa học dữ liệu | "Thực tập Data Science" | "Giảng viên khoa học dữ liệu" |
| `AI/ML Engineer` | xây dựng, nghiên cứu, triển khai hệ thống AI/ML | "Lập trình viên AI", "Triển khai AI" | "Nhân viên dựng video bằng AI" |
| `BI` | Business Intelligence; chức danh Power BI, Tableau | "Power BI Developer" | "Kế toán biết Power BI" |
| `Data Analyst` | phân tích dữ liệu, data analytics, "X analytics" | "Chuyên viên phân tích dữ liệu khách hàng" | "Phân tích tài chính", "Business Analyst" |
| `Khác` | còn lại | "Nhân viên nhập liệu", "Telesales data có sẵn" | |

**Tiêu đề ghép nhiều nghề Data/AI**, lấy nghề đứng trước trong thứ tự:

`Database Administrator` > `Data Engineer` > `Data Scientist` > `AI/ML Engineer` > `BI` > `Data Analyst`

| Cặp | Kết quả | Lý do |
|---|---|---|
| DBA và bất kỳ | DBA | Tên nghề rất cụ thể, hiếm khi nhắc nếu không làm thật |
| "Data Engineer / BI" | Data Engineer | Phần hạ tầng dữ liệu là phần chuyên sâu hơn |
| "Data Scientist / Data Engineer" | Data Engineer | Cùng quy tắc trên |
| "Data Scientist / Machine Learning" | Data Scientist | "Machine learning" thường mô tả việc của data scientist |
| "Data Analyst / BI Developer" | BI | BI là chức danh hẹp hơn Data Analyst |

Các trường hợp khác:

- Chức danh AI chung ("Chuyên viên …", "Kỹ sư …", kiến trúc sư giải pháp cho mảng AI) không kèm lĩnh vực khác là `AI/ML Engineer`.
- Cụm chữ giống nghề Data nhưng thuộc ngành khác, hoặc chỉ là tên phòng ban, bằng cấp hay phần mềm, không quyết định vị trí.
- Tên công cụ trong ngoặc hoặc là yêu cầu không đổi vị trí: "Data Analyst (Tableau)" là `Data Analyst`, còn "(Power BI Specialist)" là một chức danh đầy đủ nên tính; "Nhân viên kế hoạch (khá Power BI)" là `Khác`.
- Công cụ nằm trong một chức danh đầy đủ ("Data Analyst / Power BI Developer") được tính là chức danh, khi đó áp dụng thứ tự ở trên.
- Ghép với nghề ngoài Data ("Business Analyst kiêm BI", "Nhập liệu và Data Analyst") lấy nghề Data.
- Công việc nhập, phân loại, thống kê, xử lý dữ liệu hành chính là `Khác`, trừ khi tiêu đề ghi rõ Data Analyst hoặc phân tích dữ liệu.
- Phủ định ("không phải Data Analyst"), giảng dạy, bán hàng là `Khác`.
- Thực tập, fresher, trưởng nhóm, quản lý không đổi vị trí.

## 6. Lương

`min`, `max` là số tiền đầy đủ theo đơn vị gốc (đồng hoặc đô la): "15 triệu" là `15000000`, "300 nghìn" là `300000`. `is_one_sided` là `true` khi chỉ có một đầu.

| `status` | Khi nào |
|---|---|
| `ok` | Đọc được số tiền, đơn vị và kỳ trả |
| `not_disclosed` | Trống, `0 VND`, "Đang cập nhật", `VND MONTH` không có số, hoặc chữ né tránh không phải "thỏa thuận" ("Thực tập", "Không giới hạn", "You'll love it") |
| `negotiable` | "Thỏa thuận", "Thương lượng", "Cạnh tranh", "Negotiable" và các cách viết của chúng |
| `implausible` | Chỉ với VND theo tháng: `max` trên 200 triệu, `max` dưới 1 triệu, hoặc `min > max`. Vẫn giữ `min`, `max` |
| `unparsed` | Có số nhưng không chắc đơn vị hay ý nghĩa: "80 - 200", "500" |

Với ba trạng thái `not_disclosed`, `negotiable`, `unparsed`: các trường còn lại là `null`, `is_one_sided = false`.

| Chuỗi | Cách đọc |
|---|---|
| "triệu", "tr", "usd", "… VND" không ghi kỳ | theo tháng |
| "/tuần", "/ngày", "/giờ" | `week`, `day`, `hour`; không xét ngưỡng vô lý |
| Một số ("18 triệu") | `min = max` |
| "Từ X", "Trên X" | chỉ `min` |
| "Tới X", "Dưới X", "Lên đến X", "Upto X" | chỉ `max` |
| "Từ X - Y" | đủ hai đầu |
| `0 - 5.000.000 VND` | đầu bằng 0 nghĩa là thiếu: chỉ `max` |
| "12,000,000 - 15,000,000" (số đầy đủ từ 1 triệu, không ghi đơn vị) | `VND`, `month`, `ok` |
| Phụ cấp, thưởng đi kèm ("+ thưởng") | bỏ qua phần đó |
| Đơn vị hay bậc số chỉ viết ở đầu sau ("10-12.000.000") | áp cho cả hai đầu |
| Có "tr" hoặc "triệu" kèm ký hiệu `$` | `VND` |

## 7. Tỉnh

Nhãn là danh sách tỉnh **sau sáp nhập** (34 tỉnh, Nghị quyết 202/2025/QH15), mỗi tỉnh kèm `old_provinces`: tên trong 63 tỉnh cũ đọc được từ địa chỉ, kể cả khi tỉnh không sáp nhập. Bảng quy đổi ở `PROVINCE_MERGERS` trong `sample.py`. `Thừa Thiên Huế` ghi là `Huế`. Địa chỉ viết tên mới thì `old_provinces` là đúng tên được viết.

| Trường hợp | Xử lý |
|---|---|
| Nhiều địa điểm | Liệt kê mọi tỉnh khác nhau; hai tỉnh cũ cùng về một tỉnh mới gộp một mục |
| Chỉ có quận, huyện, thị xã, thành phố thuộc tỉnh | Suy ra tỉnh nếu tên chỉ có ở một tỉnh ("Quận 7", "q12", "Thủ Đức") |
| Tên quận, huyện có ở nhiều tỉnh ("Huyện Châu Thành") | `unknown`, trừ khi phần còn lại của địa chỉ làm rõ |
| Chỉ có phường, xã, đường, khu đô thị, khu công nghiệp | `unknown` |
| Tên tỉnh nằm trong tên đường ("Đường Điện Biên Phủ") | Không tính |
| Tên thành phố lặp ở đầu hoặc cuối chuỗi ("Ha Noi … Ha Noi") | Tính là địa điểm, kể cả khi khác địa chỉ chi tiết |
| Địa chỉ nước ngoài | Chỉ tính tỉnh Việt Nam có trong chuỗi |
| Không đọc được gì | một mục `{"province": "unknown", "old_provinces": []}` |
