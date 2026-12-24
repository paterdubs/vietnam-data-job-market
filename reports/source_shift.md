# Việc làm Data/AI có tăng thật không?

## Trả lời ngắn

**Có dấu hiệu tăng trong cùng một nguồn, nhưng nhỏ hơn nhiều so với con số gộp.**

- Gộp mọi tin: từ 6,3 tin Data/AI trên 10.000 tin (2022) lên 23,6 (2025), tức 3,8 lần. Đến 2026 là 144,5.
- Chỉ xét nhóm nguồn A: từ 6,3 lên 10,9 (2022–2025), tức 1,7 lần.
- Con số 144,5 của 2026 **không so được với 2022**. Nó đến từ nhóm C, nhóm gần như chưa có mặt trong dữ liệu trước 2025.

**Nhóm nguồn là suy đoán.** Bộ dữ liệu không ghi tin lấy từ trang nào. Chúng tôi chia theo cách viết lương: A viết kiểu `10.000.000 - 15.000.000 VND`, B viết kiểu có `VND MONTH`, C là mọi cách còn lại.

## Vì sao phải tách nguồn

Tỷ trọng các nhóm trong tin đã bỏ đăng lại:

| Năm | Số tin | A | B | C |
|---|---:|---:|---:|---:|
| 2022 | 103.948 | 80,7% | 19,1% | 0,3% |
| 2023 | 117.337 | 99,5% | 0,4% | 0,04% |
| 2024 | 141.722 | 99,9% | 0,07% | 0,01% |
| 2025 | 145.278 | 97,7% | 0,06% | 2,3% |
| 2026 | 46.378 | 13,3% | 40,3% | 46,3% |

Trước khi bỏ đăng lại, cơ cấu gần như vậy (ví dụ A năm 2026 là 13,3%). Khoảng tin cậy của từng tỷ trọng nằm trong `reports/results/a_a1_composition.csv`.

## Hai cách tính

Số tin Data/AI trên 10.000 tin. **Khoảng tin cậy 95%** là khoảng dao động hợp lý nếu tình cờ ta gặp một tập công ty hơi khác. Khoảng càng rộng, con số càng kém chắc.

| Năm | Gộp: tin Data/AI / số tin | Gộp: trên 10.000 | Chỉ A: tin Data/AI / số tin | Chỉ A: trên 10.000 |
|---|---:|---:|---:|---:|
| 2022 | 65 / 103.948 | 6,3 (4,5–8,1) | 53 / 83.841 | 6,3 (4,4–8,4) |
| 2023 | 72 / 117.337 | 6,1 (4,4–8,2) | 72 / 116.807 | 6,2 (4,4–8,2) |
| 2024 | 126 / 141.722 | 8,9 (6,8–11,1) | 125 / 141.603 | 8,8 (6,7–11,0) |
| 2025 | 343 / 145.278 | 23,6 (19,5–28,7) | 155 / 141.908 | 10,9 (7,9–14,7) |
| 2026 | 670 / 46.378 | 144,5 (120,6–169,2) | **3** / 6.191 | 4,8 (0,0–11,3) |

Trong nhóm A, mức tăng 2022–2025 là 4,6 (khoảng 0,8–8,9). Khoảng này không chứa 0, nhưng cận dưới khá sát 0. Năm 2023 chưa tăng. Con số 2026 của nhóm A chỉ dựa trên 3 tin, không dùng để kết luận.

## Tách mức tăng gộp thành hai phần

- **Phần do cơ cấu nguồn:** con số gộp đổi vì tỷ trọng các nhóm đổi.
- **Phần trong nguồn:** con số gộp đổi vì tỷ lệ Data/AI bên trong từng nhóm đổi.

<!-- example -->
Ví dụ bịa để minh họa. Có hai nguồn X và Y. Năm đầu, X chiếm 90% số tin và có 1% tin Data, Y chiếm 10% và có 11% tin Data. Con số gộp là 2%. Năm sau, hai nguồn chia đôi, X có 2% và Y có 12%. Con số gộp là 7%, tăng 5 điểm. Trong đó 4 điểm do cơ cấu (Y, nguồn nhiều tin Data, chiếm phần lớn hơn) và 1 điểm do trong nguồn (mỗi nguồn tăng 1 điểm).
<!-- /example -->

Công thức dùng ở đây (Kitagawa) lấy trung bình hai năm làm mốc, nên hai phần cộng lại đúng bằng tổng:

- cơ cấu = tổng theo nhóm của (thay đổi tỷ trọng × tỷ lệ trung bình hai năm);
- trong nguồn = tổng theo nhóm của (thay đổi tỷ lệ × tỷ trọng trung bình hai năm).

Kết quả, tính theo tin trên 10.000 tin:

| Giai đoạn | Tổng mức tăng | Do cơ cấu nguồn | Trong nguồn | Trong đó A / B / C |
|---|---:|---:|---:|---:|
| 2022–2025 | 17,4 (12,7–22,6) | 7,3 (5,6–9,6) | 10,1 (5,7–14,8) | 4,1 / −0,5 / 6,5 |
| 2022–2026 | 138,2 (114,4–163,1) | 82,9 (59,1–124,0) | 55,3 (12,1–79,7) | −0,7 / 0,1 / 55,9 |

**Đừng đọc bảng này như số đo chắc chắn.** Phần "trong nguồn" của C dựa trên mốc 2022 chỉ có 2 tin Data/AI, đều của 1 công ty (trên 303 tin). Đổi mốc so sánh thì cách chia đổi hẳn:

| Cách lấy mốc, giai đoạn 2022–2026 | Cơ cấu | Trong nguồn | Phần chung không tách được |
|---|---:|---:|---:|
| Theo năm đầu | 27,2 | −0,4 | 111,4 |
| Trung bình hai năm (dùng ở trên) | 82,9 | 55,3 | đã chia đôi vào hai phần |
| Theo năm cuối | 138,6 | 111,0 | −111,4 |

Vì vậy với 2026, chúng tôi **không** kết luận bao nhiêu phần là do nguồn. Với 2022–2025 cũng vậy: phần cơ cấu chạy từ 1,4 đến 13,1 tùy mốc. Phần trong nguồn thì dương ở cả ba cách (4,2; 10,1; 15,9).

Điều đứng vững hơn: **trong A và trong B, chưa đủ bằng chứng là tỷ lệ 2026 khác 2022.** B đi từ 5,0 lên 5,3, khoảng của mức thay đổi là −4,7 đến 5,2 (10 tin Data/AI mỗi năm). A có quá ít tin năm 2026. C thì cao: 573,0 năm 2025 (188 / 3.281 tin) và 305,7 năm 2026 (657 / 21.495 tin).

## Thử cách chia khác: gộp A và B

Có lý do để nghi A và B là một nguồn viết lương theo hai kiểu:

- Cấp bậc công việc của A và B dùng cùng một kiểu từ ngữ (8 và 7 cách ghi), còn C có 61 cách ghi.
- Năm 2022, 5.945 trên 8.652 công ty của B cũng có tin ở A, nhưng chỉ có 1 tin trùng hoàn toàn (công ty, tiêu đề, mô tả) giữa hai nhóm.

Đây chỉ là gợi ý. Nếu so theo công ty và tiêu đề, không xét mô tả, thì 3.091 trên 19.328 cặp của B cũng có ở A. Hai trang khác nhau trình bày mô tả khác nhau cũng có thể cho kết quả như vậy.

| Khi gộp A và B | Kết quả | Kết luận |
|---|---|---|
| Thay đổi trong A+B, 2022–2025 | 6,1 lên 10,9; tăng 4,8 (1,3–8,9), 63 và 155 tin Data/AI | Giữ nguyên |
| Thay đổi trong A+B, 2022–2026 | 6,1 còn 5,2; thay đổi −0,9 (−4,1 đến 2,9), 63 và 13 tin | Chưa đủ bằng chứng là có đổi |
| Tách mức tăng 2022–2025 | cơ cấu 6,1, trong nguồn 11,2 (A+B 4,8; C 6,5) | Gần như giữ nguyên |
| Tách mức tăng 2022–2026 | cơ cấu 83,0, trong nguồn 55,2 | Gần như giữ nguyên, vẫn do C |

## Bỏ từng nhóm nguồn thì kết quả nào đổi?

Danh sách kết quả cần kiểm được cố định trong `reports/results/a_a3_plan.json`. So sánh theo năm chỉ đúng khi tính trong A. Các cột khác cho thấy điều gì xảy ra nếu gộp nhầm.

**So sánh 2022 với 2025 (toàn thị trường).** "Gộp" là mọi nhóm; số trong ngoặc là khoảng tin cậy của mức thay đổi.

| Kết quả (đơn vị) | Gộp | Chỉ A | Khi bỏ một nhóm |
|---|---|---|---|
| Trung vị lương danh nghĩa (triệu/tháng) | tăng 11,0 → 11,8 (0,4–1,3) | như gộp | Bỏ B hoặc C: như gộp. Bỏ A: tăng 11,0 → 17,3 (5,7–6,4) |
| Trung vị lương thực (giá 2022) | 11,0 → 10,7 (−0,6 đến 0,1): chưa đủ bằng chứng | như gộp | **Đổi:** bỏ A thì thành tăng 11,0 → 15,7 (4,1–4,7). Bỏ B hoặc C: như gộp |
| Tin người mới, chỉ theo ô kinh nghiệm | giảm 8,3% → 0,6% | gần 0% cả hai năm: chưa đủ bằng chứng | **Đổi:** bỏ B thì thành tăng 0,0% → 0,6% (0,5–0,6 điểm %). Bỏ A hoặc C: vẫn giảm |
| Tin người mới, có đọc nội dung | giảm 20,2% → 15,9% (−6,8 đến −1,3 điểm %) | 14,2% → 15,7% (−1,0 đến 4,6): chưa đủ bằng chứng | **Đổi:** bỏ B thì chưa đủ bằng chứng. Bỏ A hoặc C: vẫn giảm |
| Tin đọc được mức lương | giảm 99,7% → 96,7% (−3,5 đến −2,6) | giảm 99,7% → 97,6% (−2,5 đến −1,7) | Giữ chiều giảm ở mọi cách |

Cỡ mẫu (2022 / 2025): gộp 103.948 / 145.278 tin, riêng lương 103.337 / 140.473; chỉ A 83.841 / 141.908, riêng lương 83.606 / 138.564; bỏ A còn 20.107 / 3.370. Hạn chế: bỏ A thì thực chất là so B của 2022 với C của 2025, không phải xu hướng.

**Thứ hạng, gộp 2022–2025 (toàn thị trường).**

- Lương theo kinh nghiệm: trung vị không giảm khi số năm yêu cầu tăng, từ 9,8 (8,9–10,5; 9.263 tin) lên 17,1 triệu (16,7–17,3; 47.038 tin). **Đổi khi bỏ B:** mức dưới 1 năm là 12,2 (10,0–12,2; 417 tin), cao hơn mức 1 năm là 9,8 (9,5–10,2; 129.439 tin). Hai khoảng chồng nhau một phần, nên chưa chắc là khác thật. Chỉ A: không đủ 30 tin ở mức dưới 1 năm, các mức còn lại vẫn không giảm.
- Năm tỉnh nhiều tin nhất: TP. Hồ Chí Minh 56,0% (55,9–56,2), Hà Nội 26,2% (26,0–26,3), Đồng Nai 2,2% (2,1–2,2), Tây Ninh 2,0% (2,0–2,1), Đà Nẵng 1,9% (1,8–1,9), trên 508.285 tin. Bỏ B, bỏ C hay chỉ A: giữ nguyên. Bỏ A (24.126 tin): Tây Ninh ra, Bắc Ninh vào.

**Data/AI hiện nay (2025–2026, mọi nguồn).**

| Kết quả | Gộp | Khi bỏ một nhóm |
|---|---|---|
| Năm kỹ năng được nhắc nhiều nhất | Python 67,4% (64,2–70,5), SQL 52,1% (48,7–55,4), AI 49,1% (45,8–52,5), Machine Learning 43,4% (40,1–46,8), Power BI 29,5% (26,5–32,7); 847 tin | Bỏ A hoặc B: giữ nguyên. **Bỏ C** (167 tin): Excel 29,9% (23,5–37,3) thay Machine Learning |
| Vị trí nhiều tin nhất | Data Analyst 34,9% (32,1–37,9) và AI/ML Engineer 34,8% (32,0–37,8), rồi Data Engineer, Data Scientist; 1.013 tin | Bỏ A hoặc B: AI/ML lên đầu, nhưng hai vị trí này vốn ngang nhau. Bỏ C: chỉ còn hai vị trí đủ 30 tin, thứ tự như cũ |
| Trung vị lương theo vị trí (triệu/tháng) | AI/ML 24,5 (21,2–30,0; 195 tin), Data Engineer 24,5 (22,4–25,5; 74), Data Analyst 17,3 (15,5–19,2; 184) | Thứ tự giữ nguyên. Bỏ C: chỉ còn AI/ML 17,3 (50 tin) và Data Analyst 15,0 (66 tin) |
| Tỷ lệ tin người mới: Data/AI so với toàn thị trường | Data/AI cao hơn: 29,3% so với 22,8% (chênh 2,2–11,1 điểm %) | **Đổi chiều** khi bỏ A (32,7% so với 46,8%) hoặc bỏ C (12,5% so với 19,2%; 168 tin Data/AI). Bỏ B: vẫn cao hơn |

Khoảng của trung vị lương ở đây và ở `results/notes_data_jobs.md` là hai lần lấy mẫu lại riêng, nên cận có thể lệch nhẹ.\n\nHạn chế: số tin Data/AI hiện nay dựa nhiều vào C. Vị trí chưa đủ 30 tin thì không xếp hạng. Khoảng tin cậy của kỹ năng và vị trí chưa tính việc một công ty đăng nhiều tin, nên có thể hẹp hơn thật.

## Hạn chế chung

- Nhóm nguồn là suy đoán từ cách viết lương. Đoán sai thì cách tách đổi.
- Việc nhận ra tin Data/AI từ tiêu đề có sai sót. Trên tập kiểm tra: precision (báo Data/AI thì đúng) 0,962; recall (tìm được bao nhiêu) 0,915; nhưng recall tính theo trọng số chỉ 0,634. Trong 8 lỗi, 7 lỗi nằm ở mục mà người duyệt đã đổi nhãn sơ bộ ([chi tiết](evaluation.md)). Vì vậy **mức tuyệt đối có thể thấp hơn thật**.
- So sánh giữa các năm và giữa các nguồn giả định tỷ lệ bỏ sót không đổi. Giả định này chưa kiểm được.
- Tin tuyển dụng không phải toàn bộ việc làm. Tỷ lệ tin không nói gì về khả năng được nhận.
- Đây là mô tả: các con số đi cùng việc đổi nguồn, không chứng minh điều gì gây ra điều gì.

## Chạy lại

```bash
uv run python -m analysis.a_source_shift      # cơ cấu nguồn, hai cách tính, tách mức tăng
uv run python -m analysis.a_leave_one_out     # bỏ từng nhóm nguồn
```

Cần kho dữ liệu đã dựng. Khoảng tin cậy của các con số trên 10.000 tin, mức thay đổi và trung vị lương lấy bằng cách lấy mẫu lại theo công ty (bootstrap, hạt giống cố định); của tỷ trọng, kỹ năng, tỉnh, vị trí là khoảng Wilson. Số chi tiết: `reports/results/a_*`.
