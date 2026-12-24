# Kỹ năng nào đi kèm lương cao hơn? (Data/AI, 2025–2026)

## Trả lời ngắn

**Chưa đủ bằng chứng cho kỹ năng nào.** Xét 40 kỹ năng, khi giữ như nhau vị trí, nhóm kinh nghiệm, nơi làm, năm, nhóm nguồn và độ dài danh sách kỹ năng, **0 kỹ năng** còn ý nghĩa sau khi hiệu chỉnh việc so sánh nhiều lần (p hiệu chỉnh nhỏ nhất là 0,416). Đây không phải là bằng chứng rằng kỹ năng không liên quan đến lương: mẫu chỉ có 420 tin và các khoảng tin cậy rộng.

Không kiểm soát gì thì 30 trên 40 kỹ năng có khoảng không chứa 0. Có kiểm soát thì còn 2: **NLP** và **LLM**. Hai kỹ năng này đáng theo dõi, chưa đáng kết luận.

## Mẫu và cách tính

- Tin Data/AI hiện trạng: 1013 tin; 503 tin có lương so được; 420 tin trong số đó có nội dung yêu cầu (285 công ty). Chỉ dùng 420 tin này, vì tin thiếu yêu cầu thì không biết có đòi kỹ năng hay không.
- Kỹ năng được xét: có ít nhất 30 tin có và 30 tin không. `AI`, `NoSQL` quá chung nên để riêng.
- Mỗi lần một kỹ năng, hồi quy log lương. Chênh lệch là `exp(b) − 1`. Khoảng 95% và p lấy từ việc lấy mẫu lại công ty; hiệu chỉnh Benjamini–Hochberg.

## Bảng chính

Gồm 10 kỹ năng có chênh sau kiểm soát cao nhất và 6 kỹ năng hay gặp. Đủ 40 kỹ năng ở `c5_skills.csv`.

| Kỹ năng | n có / n không | Không kiểm soát | Có kiểm soát | Khoảng 95% | p hiệu chỉnh | Đọc là |
|---|---:|---:|---:|---:|---:|---|
| NLP | 69 / 351 | 58,8% | 32,2% | 7,7% đến 59,3% | 0,416 | chưa đủ bằng chứng |
| LLM | 86 / 334 | 52,1% | 22,0% | 2,0% đến 46,5% | 0,550 | chưa đủ bằng chứng |
| Kafka | 36 / 384 | 55,3% | 20,5% | -7,2% đến 37,2% | 0,550 | chưa đủ bằng chứng |
| Prompt Engineering | 30 / 390 | 62,9% | 19,0% | -2,4% đến 44,6% | 0,550 | chưa đủ bằng chứng |
| Oracle | 30 / 390 | 33,8% | 18,2% | -0,0% đến 40,9% | 0,550 | chưa đủ bằng chứng |
| MySQL | 48 / 372 | 43,6% | 18,1% | -6,1% đến 38,2% | 0,550 | chưa đủ bằng chứng |
| Fine-tuning | 48 / 372 | 61,7% | 17,9% | -8,8% đến 45,9% | 0,550 | chưa đủ bằng chứng |
| Git | 46 / 374 | 48,4% | 17,7% | -6,9% đến 41,2% | 0,550 | chưa đủ bằng chứng |
| PostgreSQL | 48 / 372 | 49,3% | 14,0% | -8,1% đến 31,7% | 0,583 | chưa đủ bằng chứng |
| Docker | 60 / 360 | 60,7% | 14,0% | -6,8% đến 35,9% | 0,550 | chưa đủ bằng chứng |
| Machine Learning | 147 / 273 | 27,9% | 5,2% | -12,2% đến 28,1% | 0,813 | chưa đủ bằng chứng |
| Python | 271 / 149 | 33,1% | -0,0% | -12,7% đến 15,2% | 0,994 | chưa đủ bằng chứng |
| SQL | 202 / 218 | 8,5% | -2,0% | -17,2% đến 14,3% | 0,939 | chưa đủ bằng chứng |
| AWS | 67 / 353 | 36,2% | -7,4% | -21,9% đến 11,2% | 0,767 | chưa đủ bằng chứng |
| Power BI | 118 / 302 | -16,5% | -7,5% | -19,3% đến 4,6% | 0,550 | chưa đủ bằng chứng |
| Excel | 106 / 314 | -27,7% | -8,3% | -22,3% đến 6,4% | 0,550 | chưa đủ bằng chứng |

## Vì sao bản không kiểm soát khác xa

- **Đi theo nghề AI/ML.** Chỉ giữ vị trí như nhau, chênh của Deep Learning giảm từ 20,2% còn 3,8%, Computer Vision từ 22,2% còn 8,5%, scikit-learn từ 24,6% còn 8,0%.
- **Nghề không giải thích hết.** Python: 33,1% khi không kiểm soát, 22,6% khi giữ vị trí, -0,0% khi giữ thêm các yếu tố còn lại.
- **Tin liệt kê dài.** Tin có 12 kỹ năng đi kèm lương cao hơn tin có 4 kỹ năng 10,7% (khoảng 2,0% đến 20,1%).

## Mọi kỹ năng cùng lúc

Cũng 0 kỹ năng còn ý nghĩa. Bản này kém ổn định: VIF của PyTorch là 9,9, TensorFlow 9,3, và 4 kỹ năng có VIF trên 5. Vì vậy chỉ dùng để tham khảo (`c5_joint.csv`).

## Độ vững

- **NLP** giữ dấu dương ở cả 8 cách tính lại, khoảng không chứa 0 ở 6; không còn khi chỉ xét 2026 hoặc chỉ xét AI/ML Engineer.
- **LLM** giữ dấu ở cả 8, khoảng không chứa 0 ở 5; bỏ nhóm A, chỉ 2026 hoặc chỉ AI/ML Engineer thì chưa đủ bằng chứng.
- **Python, SQL** đổi dấu tùy cách tính: coi như không có chiều.
- Trong riêng Data Analyst (155 tin), Python đi kèm 18,7% (khoảng 1,1% đến 41,0%). Đây là 1 trong 5 kỹ năng xét được, chưa hiệu chỉnh.
- Trong riêng AI/ML Engineer (162 tin), không khoảng nào của 15 kỹ năng tách khỏi 0.
- Thêm tin thiếu yêu cầu (503 tin) thì 6 khoảng không chứa 0, nhưng ở đó kỹ năng của tin bị ghi thiếu.

Chi tiết: `c5_sensitivity.csv`, `c5_stability.csv`.

## Kiểm tra bằng lương mô phỏng

Dùng đúng tin, công ty và kỹ năng thật; chỉ lương là giả, nên biết trước đáp án (`c5_simulation.json`).

| Kiểm tra | Số lần | Kết quả | Mong đợi |
|---|---:|---|---|
| Có hiệu ứng biết trước: khoảng bootstrap chứa đúng đáp án | 1000 | 93,7% | 95% |
| Không hiệu ứng: tỷ lệ phát hiện sai sau hiệu chỉnh, p bootstrap | 300 | 5,0% (khoảng 3,1% đến 8,1%) | 5% |
| Như trên, p từ sai số chuẩn theo cụm | 500 | 12,2% (khoảng 9,6% đến 15,4%) | 5% |
| PyTorch chỉ đi theo nghề AI/ML: không kiểm soát báo khác 0 | 500 | 97,8% | gần 100% |
| Như trên, có kiểm soát | 500 | 6,2% | 5% |
| Lương chỉ đi theo TensorFlow, hỏi PyTorch: từng kỹ năng một | 500 | 39,8% | 5% |
| Như trên, mọi kỹ năng cùng lúc | 500 | 10,0% | 5% |

- Khoảng phủ hơi thấp hơn 95%, nên khoảng thật nên đọc rộng hơn một chút.
- Ước lượng từng kỹ năng một **không tách được hai kỹ năng hay đi cùng nhau**.
- Bốn dòng cuối kiểm định bằng p theo cụm, chưa hiệu chỉnh.

- **Đổi so với kế hoạch:** ban đầu định dùng p từ sai số chuẩn theo cụm. Mô phỏng cho thấy cách này phát hiện sai quá nhiều, nên chuyển sang p bootstrap. Cả hai cách đều cho 0 kỹ năng.

## Chưa kiểm soát

- Cấp bậc thật, quy mô và loại công ty, số năm kinh nghiệm thực tế.
- Tin không ghi lương: nhóm nguồn C ghi lương ít hơn hẳn nhóm A, nên 420 tin này không đại diện mọi tin.
- Nhóm kinh nghiệm có thể nằm giữa kỹ năng và lương; giữ nó như nhau có thể làm mờ một phần liên hệ.
- Lương là khoảng công bố trong tin, không phải lương thực nhận. Kết quả chỉ nói điều gì đi cùng nhau, không nói học kỹ năng thì lương thay đổi ra sao.
