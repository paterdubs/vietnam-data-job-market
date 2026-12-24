# Soi Tin Tuyển Dụng: việc làm Data/AI Việt Nam 2022–2026

[English](README.en.md)

Cho sinh viên và người mới muốn vào nghề Data/AI: học kỹ năng nào tiếp, nhắm vị trí nào, và con số nào về thị trường là tin được. Dữ liệu: 606.878 tin tuyển dụng, còn 554.663 sau khi bỏ tin đăng lại.

**Web:** chưa đưa lên mạng; chạy trên máy bằng hai lệnh ở mục [Chạy trên máy](#chạy-trên-máy). <!-- LIVE_URL -->

## Ba phát hiện

1. **Tin Data/AI tăng 3,8 lần? So trong cùng một nguồn chỉ còn 1,7 lần.** Trên 10.000 tin, từ 2022 đến 2025: gộp mọi nguồn đi từ 6,3 lên 23,6 (n = 103.948 và 145.278 tin). Chỉ nguồn A đi từ 6,3 lên 10,9 (n = 83.841 và 141.908). Mức tăng trong nguồn A là 4,6 (khoảng tin cậy 95%: 0,8–8,9), đầu dưới sát 0. [Chi tiết](reports/source_shift.md)
2. **Chưa đủ bằng chứng là kỹ năng nào đi kèm lương cao hơn.** So thô, 30 trên 40 kỹ năng có chênh lệch lương rõ (28 cao hơn, 2 thấp hơn). So các tin giống nhau (vị trí, kinh nghiệm, nơi làm, năm, nguồn, độ dài danh sách kỹ năng) còn 2. Tính cả việc thử 40 kỹ năng cùng lúc còn 0. Mẫu: 420 tin Data/AI 2025–2026 của 285 công ty. Đây không phải bằng chứng là kỹ năng không liên quan đến lương. [Chi tiết](reports/results/c5_notes.md)
3. **Lương trong tin tăng 8,0%, sức mua gần như đứng yên.** Trung vị đi từ 10,95 lên 11,83 triệu/tháng (2022 đến 2025). Trừ lạm phát, thay đổi là −2,3% (khoảng −6,8% đến +1,1%); một cách đo khác cho +0,8%. Phạm vi: mọi ngành, nguồn A, n = 83.606 và 138.564 tin. [Chi tiết](reports/results/notes_market.md)

<img src="docs/images/lo-trinh.png" width="560" alt="Trang Lộ trình của tôi: đã có Excel và SQL, muốn làm Data Analyst. Gợi ý học Power BI, Tableau rồi Python; số tin đáp ứng đi từ 16 lên 100 trên 244 tin.">

## Máy đọc tin đúng đến đâu

Chấm **một lần** trên tập kiểm tra giữ riêng, sau khi cố định luật và ngưỡng.

| Bài toán (cỡ mẫu) | Chỉ số | Kết quả | Khoảng tin cậy 95% | Ngưỡng | Đạt |
|---|---|---:|---|---:|---|
| Kỹ năng (100 tin) | Precision | 0,991 | 0,981–0,998 | ≥ 0,90 | Đạt |
| Kỹ năng (100 tin) | Recall | 0,966 | 0,950–0,980 | ≥ 0,80 | Đạt |
| Vị trí Data/AI (150 tiêu đề) | Precision | 0,962 | 0,893–0,987 | ≥ 0,90 | Đạt |
| Vị trí Data/AI (150 tiêu đề) | Recall | 0,915 | 0,834–0,958 | ≥ 0,85 | Đạt |
| Lương (100 chuỗi) | Đúng hoàn toàn | 0,970 | 0,915–0,990 | ≥ 0,98 | **Không đạt** |
| Tỉnh (100 địa chỉ) | Đúng hoàn toàn | 0,960 | 0,902–0,984 | ≥ 0,95 | Đạt |

Đọc kèm hai điều:

- Recall vị trí **tính theo trọng số chỉ 0,634**, dưới ngưỡng. 7 trong 8 lỗi vị trí nằm ở các mục mà người duyệt đã đổi nhãn sơ bộ. [Báo cáo đánh giá](reports/evaluation.md) giải thích vì sao con số này chưa chắc.
- Nhãn do một mô hình ngôn ngữ đề xuất, người chỉ xác nhận một phần. Xem [cách tạo nhãn](#nhãn-đánh-giá-được-tạo-thế-nào).

## Trang web

Sáu trang: Lộ trình của tôi, Ước lượng lương, Toàn cảnh, Nghề Data/AI, Kỹ năng, Có tin được không. Giao diện tiếng Việt. Lựa chọn nằm trong URL để chia sẻ được.

<img src="docs/images/xu-huong.png" width="560" alt="Trang Có tin được không: gộp mọi nguồn, tin Data/AI trên 10.000 tin đi từ 6,3 lên 23,6 (3,8 lần); chỉ nguồn A đi từ 6,3 lên 10,9 (1,7 lần).">

<img src="docs/images/luong-thuc.png" width="560" alt="Trang Toàn cảnh: trung vị lương ghi trong tin đi từ 11,0 lên 11,8 triệu/tháng giai đoạn 2022–2025, còn sau khi trừ giá cả là 10,7.">

## Kiến trúc

```mermaid
flowchart LR
    T[Tin tuyển dụng<br/>Hugging Face] --> RAW[data/raw]
    V[VietJobs<br/>đối chứng] --> RAW
    W[World Bank<br/>lạm phát] --> RAW
    RAW --> STG[dbt staging<br/>nhóm nguồn, bỏ đăng lại]
    STG --> ENR[Python<br/>lương, tỉnh, kinh nghiệm,<br/>vị trí, kỹ năng]
    ENR --> MART[dbt marts<br/>mô hình sao]
    MART --> ANA[Phân tích<br/>reports/results]
    MART --> ML[Mô hình lương]
    ANA --> PUB[data/published]
    ML --> PUB
    PUB --> APP[Web Streamlit]
    RAW --> BENCH[Đối chứng VietJobs]
```

| Phần | Công cụ |
|---|---|
| Kho dữ liệu và biến đổi | DuckDB, dbt (test và lineage) |
| Đọc tin tiếng Việt | Python, từ điển YAML và regex; không gọi mô hình ngôn ngữ khi chạy |
| Thống kê và mô hình | Lấy mẫu lại theo công ty, statsmodels, scikit-learn |
| Web | Streamlit, Plotly |
| CI | GitHub Actions: ruff, pytest (độ phủ từ 85%), dbt build trên dữ liệu tự tạo |

## Chạy trên máy

Cần [uv](https://docs.astral.sh/uv/) và Python 3.12. Web đọc dữ liệu tổng hợp đã có trong `data/published/`, nên không phải tải gì thêm ngoài thư viện:

```bash
uv sync
uv run streamlit run app/Home.py --server.port 8502 --server.address localhost
```

Mở <http://localhost:8502>.

Dựng lại từ dữ liệu gốc (tải, biến đổi, kiểm số kiểm soát, huấn luyện, xuất):

```bash
uv run vnjobs all
```

- Tải khoảng 380 MB vào `data/raw/`; kho DuckDB khoảng 150 MB.
- DuckDB được giới hạn 2 GB RAM. Một lần đo khi máy đang bận mất khoảng 21 phút.
- Lệnh này ghi lại một số file trong `reports/results/` và `data/published/`; xem `git status` sau khi chạy.
- Lệnh này không chạy lại các phân tích. Mỗi phân tích là một script trong `analysis/`, ví dụ `uv run python -m analysis.a_source_shift`.

Kiểm tra (test dùng dữ liệu tự tạo; lệnh dbt cần chạy `vnjobs all` trước):

```bash
uv run ruff check .
uv run pytest
uv run dbt build --project-dir dbt --profiles-dir dbt
```

## Nhãn đánh giá được tạo thế nào

Nhãn sơ bộ của cả bốn bài toán do **một mô hình ngôn ngữ** đọc từng mục và đề xuất, không dùng kết quả của bộ trích xuất. Phần người duyệt:

| Tập kiểm tra | Người duyệt làm gì | Nhãn cuối khác nhãn sơ bộ |
|---|---|---:|
| Vị trí, 150 tiêu đề | Chủ dự án chọn khi nhãn sơ bộ còn ẩn, sau đó mới thấy nhãn. Lựa chọn đầu khác nhãn sơ bộ ở 36 mục | 7 |
| Kỹ năng, 100 tin | Chủ dự án xác nhận cả 100 mục, nhãn sơ bộ **hiện sẵn**; thời gian giữa hai lần lưu có trung vị 1 giây | 0 |
| Lương, 100 chuỗi | Không được người duyệt từng mục | không áp dụng |
| Tỉnh, 100 địa chỉ | Không được người duyệt từng mục | không áp dụng |

Vì vậy số về kỹ năng chủ yếu đo **độ khớp với nhãn do mô hình đề xuất**, và có thể nghiêng về nhãn đó. Lương và tỉnh cũng đo độ khớp với nhãn của mô hình. Tập phát triển không được người duyệt. Không có phép đo đồng thuận giữa hai người gán. [Hướng dẫn gán nhãn](docs/LABELING_GUIDE.md)

## Mô hình lương

Trả về một **khoảng** lương từ vị trí, kinh nghiệm, tỉnh và kỹ năng.

- Trên 1.691 tin công nghệ giữ riêng: sai số trung bình (MAE) 6,02 triệu/tháng, mốc đơn giản 6,88. Giảm 12,4% (khoảng 8,6–16,3%).
- Khoảng "80%" phủ 80,5% (khoảng 78,0–83,0%).
- Điều kiện đặt trước để đưa lên web (giảm ít nhất 10%, độ phủ 75–85%): **đạt nhưng sát ngưỡng**. Huấn luyện lại bằng mã viết riêng với 5 cách chia khác cho mức giảm 8,9–13,2%, tức có cách chia không đạt.
- Riêng tin Data/AI (n = 134): **chưa đủ bằng chứng** là tốt hơn mốc (mức giảm −1,2% đến 28,7%).

[Model card](docs/MODEL_CARD.md) có lỗi theo nhóm và nơi không nên dùng.

Một phép đối chứng trên VietJobs: cùng mô hình, chia train/test ngẫu nhiên cho MAE 3,46 triệu, giữ các tin giống nhau ở cùng một phía thì là 4,15. Chia ngẫu nhiên làm mô hình trông tốt hơn. [Chi tiết](reports/vietjobs_benchmark.md)

## Hạn chế

- Tin tuyển dụng không phải toàn bộ việc làm, và không cho biết khả năng được nhận. Lương là mức công bố trong tin.
- Dữ liệu từ một bộ tổng hợp, không ghi tin lấy từ trang nào. "Nhóm nguồn" A, B, C được **đoán** theo cách viết lương.
- Phần lớn tin dồn vào một nhóm: A chiếm 541.677 trên 606.878 tin gốc; C chiếm 845 trên 1.013 tin Data/AI 2025–2026. Không so 2026 với các năm trước.
- Trong 1.013 tin Data/AI đó, chỉ 503 có lương so được.
- Máy đọc tin có sai sót (bảng trên). Số tin Data/AI có thể thấp hơn thật.
- Gợi ý lộ trình là mô phỏng trên tin tuyển dụng, **không phải xác suất trúng tuyển**. Với Data Engineer và Data Scientist, ba kỹ năng đầu không hơn cách "học kỹ năng được nhắc nhiều nhất". Ngưỡng chọn kỹ năng được đặt sau khi đã xem kết quả. [Chi tiết](reports/results/roadmap_notes.md)
- Mọi quan hệ ở đây là "đi kèm", không phải nguyên nhân.

## Nguồn dữ liệu và giấy phép

| Nguồn | Giấy phép | Dùng để |
|---|---|---|
| [tinixai/vietnamese-job-descriptions](https://huggingface.co/datasets/tinixai/vietnamese-job-descriptions) | [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) | Dữ liệu chính |
| [dinhieufam/VietJobs](https://huggingface.co/datasets/dinhieufam/VietJobs) | Trang dataset không ghi; [repo của dự án](https://github.com/VinNLP/VietJobs) ghi MIT | Chỉ đối chứng trên máy; chỉ công bố chỉ số đánh giá |
| [World Bank, FP.CPI.TOTL.ZG](https://data.worldbank.org/indicator/FP.CPI.TOTL.ZG) (số gốc của IMF) | [CC BY 4.0](https://datacatalog.worldbank.org/public-licenses) | Tính lương thực |
| [thanglequoc/vietnamese-provinces-database](https://github.com/thanglequoc/vietnamese-provinces-database) | MIT | Bảng quận, huyện |

- Mã nguồn: [MIT](LICENSE). Giấy phép này không áp dụng cho dữ liệu.
- Dữ liệu trong `data/published/` **chỉ dùng phi thương mại** và phải ghi nguồn. [Điều kiện](data/published/LICENSE.md)
- Repo không chứa nguyên văn tin, tên công ty hay số điện thoại.

## Đọc thêm

- [Muốn xin việc Data Analyst đầu tiên, nên làm gì?](reports/fresher_data_2026.md)
- [Việc làm Data/AI có tăng thật không?](reports/source_shift.md)
- [Tính lại các số đã công bố](reports/number_audit.md): chỗ khớp, chỗ lệch và phần chưa kiểm được
- [Thiết kế hệ thống](docs/SYSTEM_DESIGN.md)
