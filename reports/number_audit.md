# Kiểm toán số công bố

**Kết quả:** sau ba lần kiểm, không còn số nào trên web, trong báo cáo hay trong tệp công bố bị phát hiện là tính sai. Còn 22 dòng lệch: 14 là số thăm dò ban đầu trong tài liệu thiết kế, 8 là cận khoảng bootstrap và phép đếm phụ thuộc bootstrap. Một phần số chưa được kiểm, lớn nhất là các bảng theo nhóm ngành, cấp bậc và điểm số của mô hình (mục 4).

| Lần kiểm | Khớp | Lệch | Không tính lại | Định nghĩa chưa rõ | Tổng dòng |
|---|---:|---:|---:|---:|---:|
| 1 | 1.801 | 32 | 38 | 11 | 1.882 |
| 2 | 1.841 | 27 | 38 | 11 | 1.917 |
| 3 (hiện nay) | 1.874 | 22 | 38 | 11 | 1.945 |

Mỗi dòng là một số, một ô hoặc một nhóm số; một số công bố ở nhiều nơi được tính là nhiều dòng. [`audit/audit_results.csv`](audit/audit_results.csv) ghi kết quả lần 3.

## 1. Đã tìm ra và đã sửa

Giá trị mới đã được đối chiếu với kết quả tự tính.

| Lần | Phát hiện | Giá trị cũ | Hiện nay |
|---|---|---|---|
| 1 | Trang 1 đặt cạnh nhau hai tỷ lệ "1 năm" khác cách đếm, khác nguồn | mọi ngành 41,5%; Data/AI 14,5% | hai bảng, mỗi bảng một nguồn, đủ hai cách đếm (mục 2) |
| 1 | "Phần lớn “cơn sốt” đi cùng việc đổi nguồn" | phần cơ cấu 41,9%, chưa quá nửa | "Gộp nguồn cho mức tăng lớn hơn nhiều" (3,8 so với 1,7 lần) |
| 1 | Tiêu đề trang Kỹ năng | "so công bằng còn 0" | so công bằng còn 2; hiệu chỉnh thử nhiều kỹ năng còn 0 |
| 1 | Mẫu số trong `market_entry_by_source.csv` và ghi chú thị trường | 965; 137.257; 149.098 | 838; 137.126; 146.642 |
| 1 | Làm tròn hai lần | 13,6%; −1,8 điểm | 13,5%; −1,7 điểm |
| 1 | Câu chữ: recall 0,634 như đo trên toàn bộ tiêu đề; hai khoảng khác nhau cho một trung vị; "9 kỹ năng thông dụng" không liệt kê | | đã ghi rõ cả ba |
| 2 | Trang Nghề, báo cáo người mới: mẫu số "1 năm" gồm tin không được đọc nội dung (lần 1 bỏ sót) | DA 13,8% (8/58); AI/ML 18,5% (10/54); Data/AI 14,5% (22/152) | 18,6% (8/43); 20,9% (9/43); 18,1% (21/116) |
| 2 | Báo cáo người mới nói "web chỉ đếm nội dung", không đúng với trang Nghề | | đã sửa |
| 2 | `source_shift.md` hiện chuỗi `\n\n` thành chữ | | đã sửa |

Lần 2 cũng đính chính hai chỗ kiểm sai của lần 1. Tỷ lệ "1 năm" ở nguồn C là Data/AI 4,4% (4/90) và mọi ngành 4,7% (117/2.491), không phải 3,2% và 2,4%. Trong nguồn A, Data/AI có 60 tin cho 2022–2025; con số 22 chỉ là của 2025–2026.

## 2. Câu chữ ở trang 1 và báo cáo người mới

Mọi số ở hai nơi này khớp, gồm tử số, mẫu số và khoảng. Các câu "đổi cách đếm thì thứ tự cũng đổi", "nguồn nhóm C thấp hơn nhiều ở cả hai nhóm" và "nơi có phần lớn tin Data/AI" (83,4%) đúng với số. Không thấy câu nào sai. Ba chỗ rộng hơn bằng chứng hoặc khó đọc:

- **Trang 1, "xem tiêu đề có ghi thực tập, fresher không".** Lời khuyên dựa vào nguồn A, nơi tính thêm tiêu đề, loại việc đưa Data/AI từ 13 lên 35 trên 60 tin. Ở nguồn C, nơi có phần lớn tin Data/AI hiện nay, việc đó không thêm tin nào (4/90 ở cả hai cách).
- **Trang 1, hai bảng khác cả nguồn lẫn thời kỳ.** Trang ghi rõ cả hai và không nêu nguyên nhân. Người đọc không nên hiểu chênh lệch chỉ do nguồn: ngay trong nguồn C, mọi ngành, tỷ lệ theo nội dung là 65,2% năm 2022 và 2,6% năm 2025.
- **Báo cáo người mới mục 3.** Câu "tỷ lệ tùy nguồn và cách đếm (gồm tiêu đề, loại việc, như trang Nghề)" khó hiểu; nên viết thẳng là con số này tính cả tiêu đề và loại việc. Con số gộp 18,1% cũng đổi nhiều theo năm: 32,1% (18/56) năm 2025, 5,0% (3/60) năm 2026. Điều này không làm câu "đừng trông chờ nhiều" mạnh quá.

Sau lần kiểm 3, câu ở trang 1 và ở báo cáo người mới mục 3 đã được viết lại theo góp ý trên, và tài liệu thiết kế đã ghi rõ số ở mục 4, 7 là số thăm dò. Không số nào đổi.

## 3. Còn lệch

### 3.1. Do cách lấy mẫu lại, không phải lỗi tính

Sai số cho phép được đặt trước: cận của khoảng bootstrap được lệch tối đa 10% bề rộng khoảng công bố, và không nhỏ hơn một mức sàn (1 điểm %, 0,5 triệu, 0,5 tin trên 10.000, 0,05 với lift). Các dòng sau vượt mức đó nên được ghi là lệch:

- **Trung vị ở ô nhỏ:** `C4.*.ci` (năm ô vị trí × kinh nghiệm), `SC.pay.Data Engineer.ci`, `B4.pay.Quảng Ninh.ci`. Lương rơi vào vài mức tròn, nên phân vị 2,5% hoặc 97,5% nằm ngay chỗ nhảy bậc. Giá trị điểm và cỡ mẫu đều khớp.
- **`C2.wider`:** công bố 47 trên 50 dòng có khoảng theo công ty rộng hơn Wilson; tính lại 50 trên 50. Ba dòng khác nhau có hai bề rộng chênh dưới 0,1 điểm. Kết luận "rộng hơn ở hầu hết" vẫn đúng.

### 3.2. Số thăm dò trong tài liệu thiết kế

`docs/SYSTEM_DESIGN.md` mục 4 (bẫy) và mục 7 ghi một số con số ban đầu. Toàn bộ số kiểm soát theo năm khớp. Các số sau khác kết quả cuối; tài liệu nên ghi rõ là số ban đầu hoặc cập nhật.

| Mã | Nội dung | Thiết kế | Tính lại |
|---|---|---:|---:|
| `J2` | Data/AI trên 10.000: gộp 2022; trong A 2022 và 2025 | 6,4; 6,7; 10,2 | 6,3; 6,3; 10,9 |
| `J9` | Tin "1 năm" nhận người chưa có kinh nghiệm | 27,5% | 37,9% |
| `J16` | Tin Data/AI 2022, 2023, 2024 | 71, 66, 125 | 65, 72, 126 |
| `S7.2025`, `S7.change` | Trung vị A 2025 và mức tăng | 12,5; 13,6% | 11,83; 8,0% |
| `S7.*` | Python, SQL, Power BI trong tin Data/AI 2026 | 62%, 48%, 26% | 67,8%, 50,0%, 29,6% |
| `S7.luong`, `S7.tong` | Tin Data/AI có lương / tổng | khoảng 780 / 1.270 | 783 / 1.276 |

## 4. Không tính lại được hoặc định nghĩa chưa đủ rõ

**Chỉ đối chiếu, không tính lại, vì tập kiểm tra chỉ được chấm một lần.** Toàn bộ số đánh giá trên tập kiểm tra (kỹ năng 0,991 và 0,966; vị trí 0,962 và 0,915; lương 0,970; tỉnh 0,960; số có trọng số; phân tích lỗi). Sáu chỉ số chính trên web trùng với `results/eval_test.json`.

**Không tính lại:**

- **Mô hình lương.** Không có dự đoán hay danh sách tin kiểm tra được lưu, nên MAE 6,02, độ phủ 80,5%, bảng kiểm định chéo và lỗi theo nhóm chỉ đối chiếu với `results/model_metrics.json`. Đã tính lại số tin (8.452; 753; 503), số nhóm (4.338; lớn nhất 154) và 1.439 tin gần giống. Huấn luyện lại bằng mã riêng với 5 cách chia theo nhóm: MAE 6,17–6,64, mốc 6,78–7,64, mức giảm **8,9% đến 13,2%**. Số công bố 12,4% nằm trong dải, nhưng ngưỡng 10% cũng nằm trong dải: với cách chia khác, điều kiện đăng lên web có thể không đạt. Điều này khớp với câu "đạt nhưng sát ngưỡng". Việc cách chia gốc có rò rỉ hay không **chưa được kiểm trực tiếp** vì không có danh sách tin của hai phía.
- **Lương mô phỏng** trong `c5_notes.md` và số cách tính lại mà NLP, LLM giữ dấu.
- **VietJobs:** phần 5 láng giềng, cách chia (b) và (c), khoảng ghép cặp, 556 dòng ghi sẵn tiền.
- **Thẻ thành phố không dấu** (13 tin, 8 tin đổi tỉnh), 366 tiêu đề ghi sẵn lương, khoảng của trung bình cắt, ước lượng và số tin tương tự ở trang lương.

**Định nghĩa chưa đủ rõ để người ngoài tính lại:**

- **Nhóm ngành và cấp bậc:** không nơi nào trong tài liệu nêu cách gom. Vì vậy bảng lương theo ngành, người mới theo ngành, cơ cấu ngành và cấp bậc của tin Data/AI, và mức giữ cố định cơ cấu chưa được kiểm. Đây là khoảng trống lớn nhất.
- **J12** (8–10% tin không có tên tỉnh): là tỷ lệ trước khi dò quận, huyện; tỷ lệ còn lại sau bộ đọc tỉnh là 1,3–4,3%.
- **Các quy ước nhỏ phải đoán mới khớp:** "có nội dung yêu cầu" là có ít nhất một chữ hoặc số (một tin chỉ có dấu chấm); tính `AI`, `NoSQL` nghĩa là chỉ tính vào mẫu số, không gợi ý; số dòng lặp VietJobs 7.743 cần chuẩn hóa Unicode trước khi so (so nguyên văn ra 7.731), trong khi 10.677 là so nguyên văn.
- **Bảng độ nhạy, kịch bản `one_per_company_title`:** thứ tự bỏ trùng không được ghi lại. Bỏ trùng trong tập tin "1 năm" ra đúng số công bố (21/113); bỏ trùng trên mọi tin Data/AI trước ra 20/107. Tỷ lệ gần như không đổi.

## 5. Cách làm

- Đọc `data/raw/` bằng DuckDB và viết lại nhóm nguồn, khử trùng, phạm vi từ định nghĩa trong `docs/SYSTEM_DESIGN.md`. Không dùng các bước biến đổi, mã phân tích hay kho dữ liệu của dự án.
- Số phụ thuộc bộ trích xuất (lương đã đọc, vị trí, tỉnh, kinh nghiệm, kỹ năng, cờ người mới) lấy từ các tệp Parquet trong `data/interim/enrich/`.
- Số đếm, tỷ lệ, trung vị phải khớp đến đúng chữ số công bố. Khoảng tin cậy dùng bootstrap theo công ty tự viết, hạt giống khác. p hiệu chỉnh được lệch 0,15.
- Với mỗi bảng trong `data/published/` có giá trị tính lại được, so mọi ô giá trị điểm, rồi ghi thêm 12 ô ngẫu nhiên mỗi bảng (seed 20261225).
- Một số cách hiểu được chọn sau khi thấy lệch ở lần chạy đầu, khi tài liệu cho phép nhiều cách (ví dụ đếm trên tin gốc hay đã khử trùng). Cách hiểu đó ghi ở cột ghi chú hoặc trong mã.

Chạy lại (khoảng 7 phút, không cần kho dữ liệu):

```bash
uv run python reports/audit/run_all.py
```

## 6. Cuộc kiểm này không bao phủ

- **README.** Số trong hai bản README được so với các báo cáo và tệp kết quả, không được tính lại riêng từ dữ liệu gốc.
- **Lỗi của bộ trích xuất.** Cả số công bố lẫn số tính lại đều dùng chung kết quả đọc lương, vị trí, tỉnh, kinh nghiệm và kỹ năng. Đọc sai ở đó thì hai bên sai giống nhau.
- **Nhóm nguồn A, B, C có đúng là nguồn thật không.** Chỉ kiểm rằng quy tắc được áp đúng.
- **Chất lượng nhãn** và kết quả trên tập kiểm tra.
- **Khoảng tin cậy có đúng về mặt thống kê không.** Chỉ kiểm rằng một bootstrap viết riêng ra kết quả tương tự.
- **Ảnh chụp, giao diện đang chạy.** Số trên web được kiểm qua dữ liệu trong `data/published/` và mã trong `app/`, không qua trình duyệt.
