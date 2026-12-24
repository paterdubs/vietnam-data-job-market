# VietJobs: cách chia train/test đổi chỉ số bao nhiêu

## Trả lời

Với cùng dữ liệu và phương pháp, chia ngẫu nhiên từng dòng cho chỉ số đẹp hơn chia theo nhóm nội dung:

- **Ridge:** MAE 3,46 so với 4,15 triệu; RMSE 7,11 so với 8,06; R² 0,473 so với 0,339.
- **5 láng giềng:** MAE 3,85 so với 4,41 triệu; RMSE 7,83 so với 8,42; R² 0,361 so với 0,279.

Trong mức chênh 0,69 triệu MAE của Ridge, 0,37 mất đi khi chỉ giữ các bản sao y hệt ở cùng một phía; phần còn lại mất thêm khi giữ cả tin gần giống. Đây là lợi thế do train chứa nội dung của dòng kiểm tra, không phải do mô hình giỏi hơn. Người dùng bộ dữ liệu này nên gom nhóm các tin trùng và gần giống trước khi chia.

## Dữ liệu và cách làm

- 48.092 dòng, trong đó 10.677 dòng trùng theo tiêu đề, mô tả và yêu cầu.
- Đích: trung điểm khoảng lương, triệu VND/tháng. Loại 13.730 dòng không ghi lương, 47 dòng chỉ ghi một đầu, 0 dòng ngược hai đầu, 26 dòng quá 200 triệu. Còn 34.289 dòng (trung vị 13,00), 7.743 dòng lặp lại dòng trước.
- Đặc trưng: TF-IDF tiêu đề, mô tả, yêu cầu (xóa từ chứa chữ số và từ chỉ tiền), kinh nghiệm, ngành. Từ vựng chỉ học trên train.
- 10 lần chia với hạt giống cố định, 20,0% để kiểm tra. Không có cột công ty nên không nhóm theo công ty được.

Bốn cách chia: **(a)** ngẫu nhiên từng dòng; **(b)** bỏ dòng trùng rồi chia ngẫu nhiên; **(c)** bản sao y hệt ở cùng một phía; **(d)** tin giống mô tả hoặc yêu cầu ở cùng một phía.

## Kết quả

Trung bình các lần chia; trong ngoặc là thấp nhất và cao nhất (không phải khoảng tin cậy).

| Chia | Mô hình | RMSE | MAE | R² |
|---|---|---|---|---|
| (a) | Ridge | 7,11 (6,59–7,45) | 3,46 | 0,473 |
| (a) | 5 láng giềng | 7,83 (7,10–8,16) | 3,85 | 0,361 |
| (b) | Ridge | 7,15 (6,72–7,82) | 3,69 | 0,431 |
| (b) | 5 láng giềng | 7,68 (7,32–8,36) | 4,06 | 0,343 |
| (c) | Ridge | 7,50 (6,83–7,96) | 3,84 | 0,403 |
| (c) | 5 láng giềng | 7,94 (7,38–8,51) | 4,14 | 0,328 |
| (d) | Ridge | 8,06 (7,07–8,93) | 4,15 | 0,339 |
| (d) | 5 láng giềng | 8,42 (7,52–9,25) | 4,41 | 0,279 |

Mốc trung vị: MAE 5,49–5,57, RMSE 9,67–10,16 ở cả bốn cách.

| Chia | Dòng kiểm tra | Có bản sao y hệt trong train | Có tin gần giống trong train |
|---|---|---|---|
| (a) | 6.858 | 34,1% | 53,3% |
| (b) | 5.310 | 0,0% | 27,9% |
| (c) | 6.860 | 0,0% | 26,9% |
| (d) | 6.858 | 0,0% | 0,0% |

Cách (b) đổi MAE của Ridge so với (a) +0,23 (từ +0,13 đến +0,37, ghép theo hạt giống): bỏ dòng trùng y hệt chưa đủ, vì tin gần giống vẫn nằm ở hai phía.

## Phép đo trên cùng các dòng

Tập kiểm tra mỗi cách chia có cơ cấu khác nhau, (b) còn bỏ bớt dòng. (a), (c), (d) dùng cùng bộ dòng nên so được từng dòng. Số âm nghĩa là (a) sai ít hơn; trong ngoặc là khoảng 95% lấy bootstrap theo nhóm nội dung.

- MAE (a) trừ (d), n = 27.254 dòng được kiểm tra ở cả hai: Ridge -0,67 (-0,71 đến -0,64); láng giềng -0,55 (-0,61 đến -0,49).
- RMSE (a) trừ (d): Ridge -0,87 (-1,04 đến -0,73); láng giềng -0,48 (-0,78 đến -0,25).
- MAE (a) trừ (c), dòng có bản sao y hệt (n = 10.797): Ridge -0,94 (-1,04 đến -0,86); láng giềng -0,73 (-0,97 đến -0,58).
- MAE (a) trừ (c), dòng không có bản sao y hệt (n = 16.402): Ridge -0,02 (-0,03 đến -0,00); láng giềng -0,02 (-0,05 đến +0,00).

Trong tập kiểm tra của (a), MAE của dòng có bản sao trong train trừ dòng không có (gộp các lần chia: 23.369 và 45.211 lượt): Trung vị +0,06 (-0,21 đến +0,37); Ridge -0,74 (-0,94 đến -0,53); 5 láng giềng -0,47 (-0,67 đến -0,27). Trung vị không nhớ gì: số của nó là khác biệt sẵn có giữa hai nhóm dòng.

Trong 13.632 dòng có bản sao, 365 (2,7%) thuộc nhóm ghi lương không giống nhau.

## Số tiền trong nội dung tin

556 dòng (1,6%) có vẻ ghi sẵn số tiền. Đây là một đường rò rỉ khác. Giữ lại chữ số và từ chỉ tiền (gồm cả số không phải tiền) chỉ đổi MAE và RMSE trung bình từ -0,01 đến +0,00 triệu (Ridge và láng giềng, cách (a) và (d)): trên toàn tập, ảnh hưởng rất nhỏ.

## Vì sao không so trực tiếp với bài báo VietJobs

Bài báo (arXiv 2603.05262, bản HTML đọc ngày 24/12/2026) có RMSE tốt nhất 10,24 và R² 0,23 (Bảng 4): mô hình Llama-SEA-LION-v3-8B-IT tinh chỉnh trên cả hai bộ dữ liệu, chấm trên VietJobs. Không so trực tiếp được, vì:

- Họ dùng mô hình ngôn ngữ lớn; ở đây là mô hình tuyến tính và láng giềng.
- Tập kiểm tra khác nhau. Bài báo ghi chia 80/10/10 (train/dev/test). Phần chúng tôi đọc không thấy nêu cách xử lý tin trùng khi chia; mục hạn chế của bài có nói nội dung tin đôi khi trùng hoặc theo mẫu.
- Cách lọc và định nghĩa lương có thể khác. RMSE và R² nhạy với lương cực lớn: bỏ ngưỡng 200 triệu (34.315 dòng), Ridge có RMSE 9,80 ở (a) và 9,94 ở (d), R² 0,401 và 0,290.
- Chúng tôi không biết tin trùng nằm ở phía nào trong cách chia của họ, nên không kết luận gì về kết quả của họ.

## Giới hạn

- (d) chỉ bắt được mô tả hoặc yêu cầu giống nhau sau khi chuẩn hóa chữ hoa và dấu câu; tin viết lại vẫn có thể nằm ở hai phía.
- Tham số mô hình đặt trước, không tinh chỉnh.

Chạy lại: `uv run python -m analysis.d_vietjobs_benchmark`.
