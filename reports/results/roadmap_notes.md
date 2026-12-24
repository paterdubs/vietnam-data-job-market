# Ghi chú: gợi ý kỹ năng nên học tiếp

**Đây là mô phỏng trên tin tuyển dụng Data/AI 2025–2026, không phải xác suất trúng tuyển, cũng không có nghĩa học một kỹ năng sẽ có việc.** Một tin "phù hợp" khi người dùng có ít nhất 60% kỹ năng cứng mà tin nhắc tới; chỉ xét tin nhắc từ 3 kỹ năng.

## Cách gợi ý

- Ba kỹ năng là một **lộ trình nối tiếp**: kỹ năng 2 được chọn khi đã có kỹ năng 1. Số tin tăng thêm cộng dồn theo đúng thứ tự đó, không phải ba lựa chọn độc lập.
- Mỗi bước chọn kỹ năng làm nhiều tin bắt đầu phù hợp nhất. Nếu hòa, kể cả khi mọi kỹ năng đều cho 0 tin, chọn theo **tiến bộ về ngưỡng** (mỗi tin chưa phù hợp có nhắc kỹ năng đóng góp 1 chia cho số kỹ năng còn thiếu), rồi số tin nhắc tới, rồi tên. Bước được chọn khi chưa mở thêm tin nào là "bước đệm".
- AI và NoSQL quá rộng nên **không tính**, kể cả trong mẫu số: không thể "học AI" như một việc cụ thể. Nếu tính chúng, số tin Data Analyst xét được đổi từ 244 thành 248, và kỹ năng đầu tiên giữ nguyên ở 16/25 trường hợp.
- Dưới 30 tin xét được thì không gợi ý: BI có 20 tin, Database Administrator có 14 tin.

## Kết luận vững

- **Data Analyst** (244 tin xét được trên 354): kỹ năng đầu tiên ổn định khi lấy mẫu lại theo công ty (1.000 lần), giữ nguyên từ 84,3% đến 100,0% số lần tùy hồ sơ. Qua các kịch bản độ nhạy, nó giữ nguyên ở 33/40 trường hợp.
- Người chưa biết gì và muốn làm Data Analyst: SQL đứng đầu ở mọi kịch bản. Người đã có Excel và SQL: Power BI đứng đầu, trừ khi bỏ nhóm nguồn C.

## Kết luận không vững

- **Data Engineer**: kỹ năng đầu tiên có hồ sơ chỉ giữ nguyên 25,9% số lần lấy mẫu lại; **Data Scientist** thấp nhất 55,1%; **AI/ML Engineer** thấp nhất 46,5%. Ở ba vị trí này nên coi gợi ý là một trong vài lựa chọn gần ngang nhau.
- **Cả ba kỹ năng cùng lúc** kém ổn định hơn kỹ năng đầu tiên. Đổi ngưỡng sang 50% giữ nguyên bộ ba ở 6/25 trường hợp, sang 70% ở 9/25.
- **Nguồn dữ liệu**: bỏ nhóm C, số tin Data Analyst xét được còn 39, tức gợi ý chủ yếu phản ánh nhóm C. Tính chung, kỹ năng đầu tiên chỉ giữ nguyên ở 9/15 trường hợp còn đủ tin. Chỉ lấy 2026: 17/25.
- Đổi số kỹ năng tối thiểu thành 2 hoặc 4: kỹ năng đầu tiên giữ nguyên ở 19/25 và 19/25.

## So với cách đơn giản: gợi ý kỹ năng phổ biến nhất chưa có

Trên 25 trường hợp (5 hồ sơ, 5 nhóm vị trí), hai cách cho cùng kỹ năng đầu tiên 13 lần và cùng bộ ba 4 lần. Sau ba bước, lộ trình có nhiều tin phù hợp hơn ở 16 trường hợp, bằng ở 7, kém ở 2.

Với Data Analyst, khác biệt chủ yếu ở người mới bắt đầu (53 so với 21 tin). Người đã có Excel và SQL, hoặc Python và SQL, nhận kết quả bằng nhau (100 tin): khi đó kỹ năng phổ biến là đủ.

Lộ trình chọn từng bước nên không phải lúc nào cũng là bộ ba tốt nhất: cộng qua 25 trường hợp, lộ trình đạt 1.004 lượt tin phù hợp, thử mọi bộ ba đạt 1.032. Lệch lớn nhất là người chưa biết gì khi xét mọi vị trí (31 so với 54 tin).

## Hạn chế

- Kỹ năng do bộ trích tự động đọc ra: trên tập kiểm tra, precision 0,991 và recall 0,966. Kỹ năng ngoài danh mục không được đếm; kỹ năng mềm và ngoại ngữ không tính.
- Tin viết "Power BI hoặc Tableau" bị tính như cần cả hai, nên công cụ thay thế nhau có thể được gợi ý dù một cái đã đủ.
- Tin không nói kỹ năng nào là bắt buộc, cần giỏi đến đâu; mọi kỹ năng được nhắc có trọng số bằng nhau.

Số lấy từ `roadmap_summary.json`, `roadmap_sensitivity.csv`, `roadmap_stability.csv`, `roadmap_baseline.csv`.
