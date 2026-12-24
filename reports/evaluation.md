# Đánh giá bốn bộ trích xuất trên tập kiểm tra

Đánh giá chạy ngày 2026-12-24 với bộ trích xuất ở commit `9fe9044ef3a1227b383012588c6d1bb4cbb83512`. Tập kiểm tra được chấm một lần, sau khi mọi định nghĩa, trọng số, seed và định dạng kết quả đã cố định. Sau lần chạy này không sửa luật, nhãn hay ngưỡng nào.

## Kết quả so với ngưỡng

| Bài toán | Chỉ số | Tập kiểm tra | Khoảng tin cậy 95% | Ngưỡng | Kết luận |
|---|---|---:|---|---:|---|
| Kỹ năng | Precision | 0,991 | 0,981 – 0,998 | ≥ 0,900 | Đạt |
| Kỹ năng | Recall | 0,966 | 0,950 – 0,980 | ≥ 0,800 | Đạt |
| Vị trí (nhóm Data/AI) | Precision | 0,962 | 0,893 – 0,987 | ≥ 0,900 | Đạt |
| Vị trí (nhóm Data/AI) | Recall | 0,915 | 0,834 – 0,958 | ≥ 0,850 | Đạt |
| Lương | Đúng hoàn toàn | 0,970 | 0,915 – 0,990 | ≥ 0,980 | **Không đạt** |
| Tỉnh | Đúng hoàn toàn | 0,960 | 0,902 – 0,984 | ≥ 0,950 | Đạt |

- **Precision**: trong những gì bộ trích xuất đưa ra, bao nhiêu phần là đúng.
- **Recall**: trong những gì nhãn nói là có, bộ trích xuất tìm được bao nhiêu phần.
- **F1**: một con số gộp precision và recall (trung bình điều hòa).
- **Khoảng tin cậy**: mẫu nhỏ nên con số có thể lệch; khoảng này cho biết mức lệch hợp lý do việc lấy mẫu. Nó không bao gồm sai sót của nhãn.

Các kết luận "Đạt" dựa trên giá trị đo được. Ở vị trí và tỉnh, cận dưới của khoảng tin cậy thấp hơn ngưỡng. Lương thiếu đúng ngưỡng một chuỗi (đúng 97 trên 100), và khoảng tin cậy của nó chứa ngưỡng.

Kết quả theo **trọng số** ở dưới khác đáng kể với vị trí: recall chỉ còn 0,634, thấp hơn ngưỡng 0,850. Cần đọc mục "Vị trí" trước khi trích dẫn số ở bảng trên.

## Nhãn được tạo thế nào

Nhãn sơ bộ của cả bốn bài toán do một mô hình ngôn ngữ đề xuất, theo [hướng dẫn gán nhãn](../docs/LABELING_GUIDE.md).

| Tập kiểm tra | Cách duyệt | Số mục nhãn cuối khác nhãn sơ bộ |
|---|---|---:|
| Vị trí, 150 tiêu đề | Chủ dự án tự chọn trước khi thấy nhãn sơ bộ (150 mục đều như vậy) | 7 (4,7%) |
| Kỹ năng, 100 tin | Chủ dự án xác nhận; nhãn sơ bộ hiện sẵn khi duyệt | 0 (0,0%) |
| Lương, 100 chuỗi | Không được người duyệt từng mục | không áp dụng |
| Tỉnh, 100 địa chỉ | Không được người duyệt từng mục | không áp dụng |

- Ở vị trí, lựa chọn đầu tiên (khi chưa thấy nhãn sơ bộ) khác nhãn sơ bộ ở 36 mục; nhãn lưu cuối cùng khác ở 7 mục.
- Trung vị khoảng cách giữa hai lần lưu liên tiếp, tính từ `reviewed_at`, là 1 giây với kỹ năng và 2 giây với vị trí. Mỗi mục chỉ giữ thời điểm lưu cuối.
- Vì vậy con số về kỹ năng chủ yếu đo **độ khớp giữa bộ trích xuất và nhãn do mô hình ngôn ngữ đề xuất rồi được chủ dự án xác nhận**. Lương và tỉnh đo độ khớp với nhãn do mô hình đề xuất.

## Tập phát triển và tập kiểm tra

Tập phát triển là tập đã dùng để chỉnh luật, nên số của nó cao hơn là điều dễ hiểu và không dùng để đánh giá. Hai tập không chung tin, tiêu đề, công ty (tập kỹ năng), chuỗi lương hay địa chỉ.

| Chỉ số | Phát triển | Kiểm tra |
|---|---:|---:|
| Kỹ năng, precision | 0,993 | 0,991 |
| Kỹ năng, recall | 0,977 | 0,966 |
| Kỹ năng, F1 | 0,985 | 0,979 |
| Vị trí Data/AI, precision | 1,000 | 0,962 |
| Vị trí Data/AI, recall | 1,000 | 0,915 |
| Lương, đúng hoàn toàn | 1,000 | 0,970 |
| Tỉnh, đúng hoàn toàn | 0,990 | 0,960 |

## Số có trọng số

Mẫu lấy dày ở các tầng hiếm. Số có trọng số nhân mỗi mục với `số đơn vị của tầng / số mẫu của tầng` (`plan.json`) để quy về tổng thể. Đơn vị của tổng thể là **giá trị khác nhau**, không phải số tin: tiêu đề khác nhau, chuỗi lương khác nhau, địa chỉ khác nhau, và với kỹ năng là tin công nghệ có nội dung khác nhau. Xem mục 2 của hướng dẫn gán nhãn. Số có trọng số không kèm khoảng tin cậy.

| Chỉ số | Không trọng số | Có trọng số |
|---|---:|---:|
| Kỹ năng, precision | 0,991 | 0,992 |
| Kỹ năng, recall | 0,966 | 0,973 |
| Kỹ năng, F1 | 0,979 | 0,982 |
| Vị trí Data/AI, precision | 0,962 | 0,978 |
| Vị trí Data/AI, recall | 0,915 | 0,634 |
| Lương, đúng hoàn toàn | 0,970 | 0,997 |
| Tỉnh, đúng hoàn toàn | 0,960 | 0,985 |

## Kỹ năng

Chấm trên tập tên kỹ năng của mỗi tin, đọc từ mô tả và yêu cầu, không lấy tiêu đề. Có 149 tên chuẩn. Khoảng tin cậy lấy bằng bootstrap theo tin (10.000 lần).

- Đúng 569, thừa 5, thiếu 20. F1 là 0,979 (khoảng 0,969 – 0,987). 81 trên 100 tin đúng trọn bộ.
- Trung bình theo kỹ năng (macro), tính trên 16 kỹ năng xuất hiện ở ít nhất 10 tin: precision 0,986, recall 0,982, F1 0,984.
- Các kỹ năng ít mẫu có recall thấp hơn hẳn, ví dụ Statistics tìm được 4 trên 7, Data Modeling 6 trên 9, AI Agents 3 trên 5. Số mẫu dưới 30 nên chưa đủ để kết luận cho riêng từng kỹ năng. Bảng đầy đủ: `reports/results/eval_test_skills.csv`.

| Nhóm tiêu đề | Số tin | Precision | Recall | F1 |
|---|---:|---:|---:|---:|
| Data/AI | 55 | 0,991 | 0,961 | 0,976 |
| CNTT khác | 45 | 0,991 | 0,974 | 0,983 |

**Phần không đo được:** nhãn có 87 lượt kỹ năng ngoài danh sách (`extra_skills`) ở 32 tin, bằng 12,9% tổng số lượt kỹ năng được gán. Bộ trích xuất không nhận các kỹ năng này, nên recall ở trên chỉ nói về 149 tên chuẩn.

## Vị trí

Số chính chỉ tính một dự đoán Data/AI là đúng khi đúng cả vị trí cụ thể. Khoảng tin cậy của precision và recall là Wilson, của F1 là bootstrap.

| Cách tính | Precision | Recall | F1 (khoảng tin cậy) |
|---|---:|---:|---|
| Đúng vị trí cụ thể (số chính) | 0,962 | 0,915 | 0,938 (0,889 – 0,977) |
| Chỉ cần đúng là Data/AI hay không | 0,987 | 0,939 | 0,963 (0,929 – 0,988) |

Đúng 142 trên 150 tiêu đề (0,947; khoảng 0,898 – 0,973; có trọng số 0,998, vì phần lớn tổng thể là tiêu đề không thuộc Data/AI).

| Vị trí | Số nhãn | Số dự đoán | Đúng | Precision | Recall |
|---|---:|---:|---:|---:|---:|
| Data Analyst | 21 | 17 | 17 | 1,000 | 0,810 |
| BI | 13 | 12 | 11 | 0,917 | 0,846 |
| Data Engineer | 14 | 14 | 14 | 1,000 | 1,000 |
| Data Scientist | 8 | 8 | 8 | 1,000 | 1,000 |
| AI/ML Engineer | 17 | 18 | 16 | 0,889 | 0,941 |
| Database Administrator | 9 | 9 | 9 | 1,000 | 1,000 |
| Khác | 68 | 72 | 67 | 0,931 | 0,985 |

Mỗi vị trí có dưới 30 mẫu (trừ Khác), nên khoảng tin cậy rất rộng; xem `reports/results/eval_test.json`.

Ma trận nhầm lẫn (hàng là nhãn, cột là dự đoán):

| Nhãn \ Dự đoán | DA | BI | DE | DS | AI/ML | DBA | Khác |
|---|---:|---:|---:|---:|---:|---:|---:|
| Data Analyst | 17 | 1 | 0 | 0 | 1 | 0 | 2 |
| BI | 0 | 11 | 0 | 0 | 0 | 0 | 2 |
| Data Engineer | 0 | 0 | 14 | 0 | 0 | 0 | 0 |
| Data Scientist | 0 | 0 | 0 | 8 | 0 | 0 | 0 |
| AI/ML Engineer | 0 | 0 | 0 | 0 | 16 | 0 | 1 |
| Database Administrator | 0 | 0 | 0 | 0 | 0 | 9 | 0 |
| Khác | 0 | 0 | 0 | 0 | 1 | 0 | 67 |

**Đọc số này thận trọng.**

- 7 trong 8 lỗi nằm ở đúng 7 mục mà nhãn cuối khác nhãn sơ bộ. Theo cách đọc mục 5 của hướng dẫn, nhãn cuối của 7 mục này có vẻ không khớp hướng dẫn. Nhận định này được đưa ra sau khi đã thấy kết quả nên không trung lập. Nhãn được giữ nguyên và mọi con số ở trên tính theo nhãn đó.
- Recall có trọng số 0,634 bị chi phối bởi bốn mục bỏ sót thuộc các tầng rất đông (mỗi mục đại diện cho hơn một trăm tiêu đề). Ba trong bốn mục đó thuộc nhóm nhãn nghi vấn nói trên. Vài mục quyết định cả con số, nên đây là dấu hiệu chưa chắc chắn hơn là một ước lượng ổn định.

## Lương

Đúng nghĩa là khớp mọi trường: `min`, `max`, `currency`, `period`, `is_one_sided`, `status`. Đúng 97 trên 100; chỉ xét riêng `status` cũng đúng 97.

Hai trong ba lỗi là hai khác biệt đã biết trước khi mở tập kiểm tra: bộ đọc trả `unparsed` cho chuỗi vừa có ký hiệu đô la vừa có chữ viết tắt của "triệu", và cho chuỗi chỉ ghi bậc số ở đầu sau. Hướng dẫn coi cả hai là đọc được.

## Tỉnh

Đúng nghĩa là đúng tập tỉnh sau sáp nhập. Đúng 96 trên 100. Tính cả tỉnh cũ cũng đúng 96 (0,960).

## Phân tích 20 lỗi

Tổng số lỗi: 25 lượt kỹ năng, 8 tiêu đề, 3 chuỗi lương, 4 địa chỉ. 20 lỗi dưới đây được chọn luân phiên giữa bốn bài toán theo một thứ tự giả ngẫu nhiên cố định trong mã. Phân loại nguyên nhân là đọc thủ công; số lượng theo loại của toàn bộ lỗi ở `reports/results/eval_test_error_categories.csv`.

### Kỹ năng (toàn bộ: thiếu 20, thừa 5)

| Loại nguyên nhân | Số lỗi (toàn bộ) |
|---|---:|
| Thiếu: cách diễn đạt hoặc tên khác chưa có trong danh mục | 10 |
| Thiếu: luật ngữ cảnh quá chặt (từ đứng trần, tên ngắn trong danh sách, viết hoa khác thường) | 6 |
| Thiếu: tên kỹ năng bị gõ sai | 4 |
| Thừa: lấy từ đoạn giới thiệu công ty | 2 |
| Thừa: tên nhóm làm việc bị hiểu là kỹ năng | 1 |
| Thừa: khớp vào một phần của thuật ngữ mang nghĩa ngược lại | 1 |
| Thừa: trang hồ sơ cá nhân bị tính là dùng công cụ | 1 |

| id | Bài | Mô tả lỗi |
|---|---|---|
| 49970 | Thiếu OpenAI API | Tin diễn đạt việc gọi API của hãng theo trật tự từ mà danh mục không có. |
| 50591 | Thiếu Data Modeling | Tin dùng cụm tiếng Việt ngắn hơn cụm trong danh mục. |
| 166066 | Thiếu AWS | Tin gọi dịch vụ đám mây bằng tên hãng kèm chữ "cloud" tiếng Anh, không dùng tên viết tắt. |
| 181221 | Thiếu Power BI | Tên công cụ bị gõ sai một chữ. |
| 604029 | Thiếu Statistics | Chỉ nêu tên môn bằng một từ tiếng Việt đứng trong danh sách; luật đòi cụm cụ thể hơn để tránh nghĩa cộng sổ. |
| 294236 | Thừa AI | Chữ AI nằm chủ yếu trong phần giới thiệu công ty, công việc đăng tuyển thuộc ngành thiết kế. |
| 604935 | Thừa Git | Tên dịch vụ lưu mã chỉ xuất hiện như nơi để hồ sơ dự án. Đây là ca ranh giới, nhãn cũng có thể tranh luận. |

### Vị trí (toàn bộ 8)

| id | Nhãn cuối → dự đoán | Mô tả lỗi |
|---|---|---|
| 8990 | BI → Khác | Tiêu đề là chức danh phân tích nghiệp vụ; hướng dẫn xếp loại này vào Khác. Nghi nhãn sai. |
| 8997 | BI → Khác | Cùng kiểu với mục trên. Nghi nhãn sai. |
| 378136 | Data Analyst → BI | Tiêu đề ghép chức danh phân tích dữ liệu với một chức danh công cụ đầy đủ trong ngoặc; hướng dẫn xếp BI. Nghi nhãn sai. |
| 388787 | Khác → AI/ML Engineer | Tiêu đề là chức danh kỹ sư AI kèm mô tả công việc kỹ thuật. Nghi nhãn sai. |
| 440917 | Data Analyst → Khác | Tiêu đề là công việc thu thập, xử lý dữ liệu; hướng dẫn xếp Khác. Nghi nhãn sai. |
| 572336 | Data Analyst → Khác | Tiêu đề chỉ ghi nhân viên dữ liệu, không nói phân tích. Nghi nhãn sai. |

Trong hai lỗi còn lại, một mục cũng thuộc nhóm nghi nhãn sai, và một là lỗi rõ của luật: chức danh kiến trúc sư giải pháp cho mảng AI bị coi là nghề khác.

### Lương (toàn bộ 3)

| id | Mô tả lỗi |
|---|---|
| 43531 | Khoảng tiền ghi đơn vị triệu ở cả hai đầu nhưng có thêm ký hiệu đô la ở đầu chuỗi; bộ đọc từ chối vì đơn vị mâu thuẫn. |
| 50690 | Bậc số chỉ viết ở đầu sau; bộ đọc từ chối vì đầu trước thiếu đơn vị. |
| 45019 | Cách nói thương lượng kèm thêm vài chữ, không nằm trong danh sách cụm đã biết. |

### Tỉnh (toàn bộ 4)

| id | Mô tả lỗi |
|---|---|
| 44992 | Nhiều địa điểm viết liền không có dấu tách, bộ đọc bỏ mất tỉnh. Nhãn cũng nghi có một tỉnh thừa, do một tên phường bị đọc thành tên tỉnh. |
| 148318 | Địa chỉ chỉ có tên huyện, không kèm chữ "huyện"; bộ đọc trả `unknown`. |
| 524986 | Địa chỉ viết tắt tên quận; bộ đọc không biết cách viết tắt này. |
| 593954 | Một chuỗi gộp nhiều chi nhánh, mỗi chi nhánh liệt kê nhiều tỉnh phụ trách; bộ đọc chỉ lấy được một phần. |

## Giới hạn

- Mẫu nhỏ: 100 đến 150 mục mỗi bài. Một mục lỗi đổi kết quả lương và tỉnh đúng một điểm phần trăm.
- Nhãn sơ bộ do mô hình ngôn ngữ đề xuất. Phần được người xác nhận chỉ có kỹ năng và vị trí của tập kiểm tra, và kết quả duyệt nêu ở trên. Không có phép đo đồng thuận giữa hai người gán.
- Nhãn kỹ năng được duyệt khi nhãn sơ bộ hiện sẵn, nên có thể nghiêng về nhãn đó.
- Khoảng tin cậy chỉ phản ánh sai số lấy mẫu, không phản ánh sai nhãn.
- Kỹ năng ngoài danh sách không được đo.
- Phân loại nguyên nhân lỗi là đánh giá thủ công của một lượt đọc.
- Tập kiểm tra đã được dùng. Nếu sau này sửa luật dựa trên báo cáo này hay trên tập kiểm tra, con số chấm lại **không còn là đánh giá trên dữ liệu mới** và phải ghi rõ như vậy.

## Chạy lại

```bash
uv run python -m vnjobs.evaluate.metrics                             # tập phát triển (mặc định)
uv run python -m vnjobs.evaluate.metrics --split test --overwrite    # chạy lại đúng phép đo này
```

Cần `data/raw/tinix.parquet`. Lệnh cho tập kiểm tra từ chối ghi đè nếu không có `--overwrite`. Kết quả máy đọc được: `reports/results/eval_test.json`, `eval_dev.json` (kèm commit, ngày, seed `20261224`, mã băm các file nhãn) và hai file `*_skills.csv`.
