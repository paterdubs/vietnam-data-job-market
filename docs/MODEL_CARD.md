# Model card: ước lượng khoảng lương

Mọi số trong tài liệu này lấy từ `reports/results/model_metrics.json`, `model_sensitivity.json`, `model_cv.csv` và `model_errors.csv`. Tiền là triệu VND/tháng, danh nghĩa. Chạy lại bằng `uv run vnjobs train`.

## Kết luận

Điều kiện đưa lên web, đặt trước khi xem kết quả: trên tập kiểm tra của tin công nghệ, **bản biểu mẫu** phải có MAE thấp hơn mốc tốt nhất ít nhất 10%, và khoảng 80% phải phủ thật trong khoảng 75–85%.

| Điều kiện | Đo được | Đạt |
|---|---:|---|
| MAE thấp hơn mốc tốt nhất | 12,4% (khoảng tin cậy 95%: 8,6% – 16,3%) | có |
| Độ phủ của khoảng 80% | 80,5% (khoảng tin cậy 95%: 78,0% – 83,0%) | có |

Kết luận: **ĐẠT**, nhưng sát ngưỡng. Khoảng tin cậy của mức giảm MAE có phần nằm dưới 10%. Với riêng tin Data/AI, chưa đủ bằng chứng là mô hình hơn mốc (xem bên dưới).

## Mục đích

- Cho người đang tìm hiểu nghề một **khoảng** lương mà tin tuyển dụng có hồ sơ tương tự thường ghi.
- Đầu ra: thấp, giữa, cao (phân vị khoảng 10, 50, 90), kèm số tin cùng vị trí, nhóm kinh nghiệm và tỉnh trong dữ liệu.
- "Lương" ở đây là khoảng nhà tuyển dụng **công bố**, lấy trung điểm hình học. Đây không phải lương thực nhận.

## Dữ liệu

- 8.452 tin công nghệ có lương so được (tính theo tháng, đủ hai đầu, không bị gắn cờ vô lý), sau khử trùng. Trong đó 753 tin Data/AI, 503 tin Data/AI thuộc 2025–2026.
- Tin không ghi lương không có trong tập. Tỷ lệ công khai lương phụ thuộc nguồn: nhóm C chỉ khoảng 58% công khai lương. Vì vậy kết quả không nói gì về các tin còn lại.
- Bộ đọc lương đúng 97/100 trên tập kiểm tra của nó, **dưới ngưỡng 98%** đã đặt. Xem `reports/evaluation.md`.
- Mỗi phiên bản được thử học thêm từ 20.000 tin ngoài công nghệ (lấy mẫu với hạt giống cố định), và chỉ nhận nếu kiểm định chéo cho thấy có ích.
- 366 tiêu đề (4,3%) có vẻ ghi sẵn lương. Trước khi đưa vào TF-IDF, mọi cụm chứa chữ số và các từ chỉ tiền đều bị xóa khỏi tiêu đề.

## Hai phiên bản

| | Bản biểu mẫu (đưa lên web) | Bản đầy đủ (chỉ để tham khảo) |
|---|---|---|
| Đầu vào | vị trí, nhóm kinh nghiệm, tỉnh, kỹ năng | thêm ngành, cấp bậc, tiêu đề |
| Mô hình được chọn | HistGradientBoosting phân vị | Ridge, `alpha=10`, có biến năm, học thêm tin ngoài công nghệ |

Không phiên bản nào dùng tên công ty, `company_key` hay nhóm nguồn làm đặc trưng. Người dùng web không nhập năm: bản biểu mẫu được chấm đúng như khi dùng. File mô hình chỉ chứa bản biểu mẫu, **không chứa từ vựng nào lấy từ tiêu đề**; nó chứa danh sách vị trí, tỉnh, kỹ năng và số đếm tin theo vị trí × kinh nghiệm × tỉnh.

## Cách chia và cách chọn

- **Nhóm:** hai tin chung công ty hoặc chung nội dung mô tả thì cùng một nhóm (tính bắc cầu). Có 4.338 nhóm, nhóm lớn nhất 154 tin. Một nhóm chỉ nằm ở một phía.
- **Tin gần giống:** cùng tiêu đề chuẩn hóa và cùng lương ở nhóm khác. Có 1.439 tin như vậy. Gộp chúng vào nhóm sẽ nối gần một phần năm dữ liệu thành một khối, nên thay vào đó chúng bị bỏ khỏi phía huấn luyện khi bản sao của chúng nằm ở phía được chấm.
- **Tập kiểm tra:** 1.691 tin (khoảng 20%), hạt giống 20261224. Phần còn lại có 6.761 tin, còn 6.223 tin sau khi bỏ tin liên quan tới tập kiểm tra. Số công ty, nội dung và cặp tiêu đề–lương chung giữa hai phía đều bằng 0, và có test kiểm tra.
- **Chọn mô hình:** kiểm định chéo 5 phần theo nhóm, chỉ trên phần huấn luyện. TF-IDF, trung vị mốc và mọi bước khớp chỉ học trên phần train của từng fold. Đích học là log lương; lỗi báo theo triệu VND.
- **Quy tắc đặt trước:** Ridge được giữ trừ khi boosting giảm MAE ít nhất 2%; cách xử lý năm và dữ liệu thêm chỉ được nhận khi giảm MAE ít nhất 1% so với mặc định.
- **Khoảng 80%:** được hiệu chỉnh conformal bằng dự đoán ngoài mẫu của kiểm định chéo, không dùng tập kiểm tra.
- **Số lần chấm tập kiểm tra:** mô hình chỉ được chọn một lần, trước khi chấm. Lệnh train đã chạy hai lần với cùng mã để kiểm tra tái lập, nên tập kiểm tra được chấm hai lần với mọi chỉ số giống hệt (chỉ dung lượng file mô hình lệch vài byte). Một lần chạy sau đó, khi kiểm tra cả quy trình, chấm lại lần nữa và cho vài chỉ số lệch 0,0001, nên chỉ coi kết quả là lặp lại được đến ba chữ số thập phân. Không có gì được chỉnh giữa các lần.

## Mốc so sánh

1. Trung vị chung của phần train.
2. Trung vị theo vị trí × kinh nghiệm; ô dưới 20 tin thì lùi về trung vị theo kinh nghiệm, rồi trung vị chung.

## Kết quả kiểm định chéo (phần huấn luyện)

MAE của các phương án chính; bảng đầy đủ ở `model_cv.csv`.

| Phương án | Bản biểu mẫu | Bản đầy đủ |
|---|---:|---:|
| Ridge, `alpha=1` | 6,58 | 5,69 |
| Ridge, `alpha=3` | 6,54 | 5,53 |
| Ridge, `alpha=10` | 6,50 | 5,50 |
| Boosting, 15 lá | 6,21 (chọn) | 5,41 |
| Boosting, 31 lá | 6,26 | 5,44 |

- Bản biểu mẫu: thêm tin ngoài công nghệ cho 6,20, không đủ mức 1% nên không nhận. Đưa lương về cùng mặt bằng giá cho 6,25; thêm năm làm biến cho 6,85.
- Bản đầy đủ: boosting tốt hơn Ridge chưa tới 2% nên giữ Ridge. Ridge có biến năm và học thêm tin ngoài công nghệ cho 5,42 (chọn).
- Phân vị của boosting trước khi hiệu chỉnh phủ 77,0% ở bản biểu mẫu.

## Kết quả trên tập kiểm tra

Khoảng tin cậy 95% lấy bằng bootstrap theo nhóm (2.000 lần).

| Mô hình hoặc mốc | MAE | Khoảng tin cậy 95% | Sai dưới 25% | Độ phủ | Độ rộng trung vị của khoảng |
|---|---:|---|---:|---:|---:|
| Bản biểu mẫu | 6,02 | 5,43 – 6,65 | 49,3% | 80,5% | 17,0 |
| Bản đầy đủ | 4,99 | 4,44 – 5,59 | 57,0% | 81,9% | 14,4 |
| Mốc: vị trí × kinh nghiệm | 6,88 | 6,11 – 7,70 | 43,0% | | |
| Mốc: trung vị chung | 7,58 | 6,79 – 8,44 | 38,4% | | |

**Khoảng rất rộng:** một nửa số khoảng của bản biểu mẫu rộng từ 17,0 triệu trở lên. Vị trí, kinh nghiệm, tỉnh và kỹ năng chỉ giải thích được một phần nhỏ của chênh lệch lương.

## Người dùng thật: tin gần đây và tin Data/AI

| Tập con của tập kiểm tra | n | MAE biểu mẫu | MAE mốc tốt nhất | Giảm MAE (khoảng 95%) | Độ phủ (khoảng 95%) |
|---|---:|---:|---:|---|---|
| 2025–2026 | 868 | 7,34 | 8,66 | 15,3% (10,2% – 20,3%) | 76,5% (72,6% – 80,4%) |
| Data/AI | 134 | 6,97 | 8,29 | 15,9% (-1,2% – 28,7%) | 79,1% (71,3% – 86,6%) |
| Data/AI, 2025–2026 | 95 | 7,80 | 9,68 | 19,5% (-0,2% – 33,0%) | 78,9% (68,9% – 88,7%) |

Ở tin Data/AI, khoảng tin cậy của mức giảm MAE chứa 0: **chưa đủ bằng chứng** là bản biểu mẫu tốt hơn mốc. Cỡ mẫu nhỏ.

## Lỗi theo nhóm (bản biểu mẫu)

"Lệch" là trung bình của dự đoán trừ lương trong tin; số âm nghĩa là đoán thấp.

| Nhóm | n | MAE | Độ phủ | Lệch |
|---|---:|---:|---:|---:|
| Data Analyst | 58 | 5,43 | 84,5% | 0,0 |
| AI/ML Engineer | 40 | 9,79 | 67,5% | 0,0 |
| Data Engineer | 15 | 5,44 | dưới 30 tin | |
| Data Scientist | 11 | 10,10 | dưới 30 tin | |
| BI | 6 | 4,55 | dưới 30 tin | |
| Database Administrator | 4 | 2,05 | dưới 30 tin | |
| Khác (công nghệ) | 1.557 | 5,94 | 80,7% | -1,8 |
| Không yêu cầu hoặc dưới 1 năm | 218 | 6,17 | 76,1% | -0,3 |
| 1 năm | 312 | 4,32 | 83,3% | -0,5 |
| 2 năm | 286 | 6,31 | 75,9% | -1,7 |
| 3–4 năm | 701 | 5,77 | 82,0% | -2,2 |
| 5 năm trở lên | 172 | 9,55 | 82,6% | -3,6 |
| Nhóm nguồn A | 968 | 4,78 | 83,7% | 0,5 |
| Nhóm nguồn B | 190 | 3,63 | 91,1% | -1,1 |
| Nhóm nguồn C | 533 | 9,13 | 71,1% | -5,9 |

**Nhóm nguồn có liên quan rất rõ tới lỗi.** Tin nhóm C (chiếm đa số tin có lương 2025–2026 trong tập) ghi lương cao hơn và bị đoán thấp; độ phủ ở nhóm C thấp hơn 75%. Người dùng web không biết nhóm nguồn nên mô hình không dùng nó. Với tin 2026, bản biểu mẫu đoán thấp trung bình 5,7 triệu.

## Độ nhạy

Bỏ các tin có đầu dưới dưới 1 triệu (4 tin) và các tin có đầu trên gấp từ 20 lần đầu dưới (13 tin), huấn luyện và chấm lại: MAE bản biểu mẫu 6,05, mốc tốt nhất 6,87, giảm 11,9%, độ phủ 80,3%. Kết luận không đổi. Phân tích này không dùng để chọn lại mô hình.

## Hạn chế

- Chỉ học từ tin **có ghi lương**, và là lương công bố. Tin không ghi lương có thể khác.
- Nguồn thu thập đổi theo năm, nên không so lương theo năm bằng mô hình này. Nhóm nguồn là suy đoán từ cách viết lương.
- Kỹ năng được trích tự động từ nội dung tin. Người dùng web tự chọn kỹ năng, thường theo cách khác với tin tuyển dụng.
- Phần lớn dữ liệu là tin công nghệ không thuộc Data/AI. Các vị trí Data/AI có rất ít tin.
- Quan hệ học được là **đi kèm**, không phải nhân quả: thêm một kỹ năng vào biểu mẫu làm ước lượng đổi không có nghĩa học kỹ năng đó sẽ đổi lương.
- Tập kiểm tra cùng nguồn và cùng giai đoạn với tập huấn luyện; chưa đo trên tin mới hơn.
- Bỏ trống một trường được hiểu là "không có thông tin đó"; trường hợp này ít gặp trong dữ liệu huấn luyện nên ước lượng kém tin cậy hơn. Độ chính xác của hồ sơ thiếu trường chưa được đo riêng.

## Nơi không nên dùng

- Định giá lương cho một người hay một đề nghị cụ thể, hoặc làm căn cứ duy nhất khi thương lượng.
- Quyết định tuyển dụng, trả lương, xếp hạng ứng viên hay công ty.
- Suy ra lương thực nhận, lương thưởng, hay lương của thị trường ngoài tin tuyển dụng trực tuyến.
- Vị trí ngoài công nghệ, hoặc hồ sơ có rất ít tin tương tự (dưới 30).

## File mô hình

- Nằm ở `data/interim/salary_model/`, không commit. Là file pickle: chỉ nạp file do chính máy này tạo ra.
- Khi nạp, phiên bản scikit-learn phải trùng phiên bản lúc lưu (1.10.0 cho kết quả ở đây); khác thì chạy lại `vnjobs train`.
- Dung lượng 0,35 MB.
