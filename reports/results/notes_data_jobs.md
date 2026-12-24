# Ghi chú phát hiện: nghề Data/AI, 2025–2026

Phạm vi: tin Data/AI sau khử trùng, mọi nhóm nguồn, 2025–2026. Có 1.013 tin; 847 tin có nội dung yêu cầu; 503 tin có lương so được (ghi đủ hai đầu, theo tháng). Đây là mô tả hiện trạng. Khác biệt giữa 2025 và 2026 đi cùng việc đổi nguồn dữ liệu, nên **không đọc là xu hướng**.

Cách đọc: **n** là mẫu số. **Khoảng** là khoảng tin cậy 95%. Với tỷ lệ có hai loại: Wilson (coi mỗi tin là độc lập) và khoảng theo công ty (lấy mẫu lại cả công ty, vì một công ty đăng nhiều tin giống nhau). Ô dưới 30 tin không được báo. Lương là triệu VND/tháng, danh nghĩa.

## Năm điều đáng biết nhất nếu bạn muốn làm Data Analyst

### 1. Bộ ba được nhắc nhiều nhất: SQL, Power BI, Excel

**Kết luận.** Trong tin Data Analyst, SQL xuất hiện ở 66,0%, Power BI 58,8%, Excel 54,4%. Sau đó là Python 43,9% và Tableau 39,8%.

- Số: n = 294 tin; khoảng theo công ty: SQL 59,9–71,9%, Power BI 52,5–65,6%, Excel 48,3–60,4%. Bỏ từng nhóm nguồn hay tách từng năm, ba kỹ năng này vẫn đứng đầu, nhưng thứ tự giữa chúng có đổi.
- Hạn chế: Đây là kỹ năng được nhắc trong tin, không phải mức thành thạo cần có, cũng không phải khả năng được nhận. Kỹ năng ngoài danh mục không được đếm.
- Nguồn: `c_skills_by_role.csv`

### 2. Data Analyst khác hai nghề kỹ thuật ở công cụ báo cáo

**Kết luận.** Excel, Power BI, Tableau phân biệt Data Analyst với AI/ML Engineer và Data Engineer. Trong ba nghề này, Machine Learning và PyTorch nghiêng hẳn về AI/ML Engineer; ETL, Spark, Data Warehouse nghiêng về Data Engineer.

- Số: tỷ lệ theo thứ tự Data Analyst / AI/ML Engineer / Data Engineer (n = 294 / 296 / 130): Excel 54,4% / 2,0% / 3,1%; Power BI 58,8% / 2,0% / 24,6%; Machine Learning 14,3% / 70,6% / 24,6%; PyTorch 1,4% / 57,1% / 0,8%; ETL 10,9% / 1,7% / 69,2%; Spark 3,1% / 3,4% / 56,9%; Python 43,9% / 84,8% / 80,0%. Khoảng của từng mức chênh ở bảng C2.
- Hạn chế: Tên vị trí đọc từ tiêu đề. Trên tập kiểm tra, precision 0,962 và recall 0,915, nhưng recall có trọng số chỉ 0,634 (7/8 lỗi nằm ở mục người duyệt đã đổi nhãn sơ bộ).
- Nguồn: `c_skills_contrast.csv`, `c_skills_by_role.csv`

### 3. Khoảng ba trong mười tin Data Analyst mở cho người mới, và con số này đổi mạnh theo nguồn

**Kết luận.** 28,8% tin Data Analyst nhận người mới. Trong các tin đó, Excel, SQL và Power BI cũng đứng đầu.

- Số: 102/354 tin, khoảng theo công ty 23,9–34,2%. Tin người mới có nội dung yêu cầu (n = 50): Excel 64,0%, SQL 58,0%, Power BI 54,0%. So với mọi tin Data Analyst, chênh của cả ba chưa đủ bằng chứng.
- Hạn chế: Tỷ lệ người mới là 12,1% trong tin 2025 (n = 116) và 37,0% trong tin 2026 (n = 238). Hai năm lấy từ nguồn khác nhau, nên không kết luận cơ hội đã tăng.
- Nguồn: `c_entry_by_role.csv`, `c_entry_skills.csv`

### 4. Công cụ đi theo cụm: Power BI đi cùng SQL và Tableau

**Kết luận.** Ngay trong riêng tin Data Analyst, tin nhắc Power BI cũng hay nhắc SQL và Tableau hơn mức ngẫu nhiên.

- Số: lift Power BI – SQL 1,21 (khoảng 1,13–1,31, 138 tin chung); Power BI – Tableau 1,66 (khoảng 1,49–1,85, 114 tin chung); n = 294. Lift bằng 1 là không hơn ngẫu nhiên.
- Hạn chế: Tin liệt kê nhiều kỹ năng làm lift của mọi cặp cao lên. Đi cùng nhau trong tin không có nghĩa phải học cả hai: một tin có thể ghi 'Power BI hoặc Tableau' và số đếm này không phân biệt được.
- Nguồn: `c_pairs_by_role.csv`

### 5. Lương: trung vị khoảng 17 triệu, nhưng chỉ khoảng một nửa số tin ghi lương

**Kết luận.** Trung vị lương tin Data Analyst là 17,3 triệu; riêng tin cho người mới là 12,4 triệu.

- Số: mọi tin: n = 184, nửa giữa 12,2–24,5, khoảng của trung vị 15,5–19,0. Người mới: n = 48, nửa giữa 9,7–25,0, khoảng 11,5–15,7.
- Hạn chế: Chỉ 52,0% tin Data Analyst có lương so được (184/354): nhóm nguồn A 88,4% (n = 69), nhóm C 42,1% (n = 280). Bỏ nhóm C, trung vị mọi tin Data Analyst còn 15,0 triệu (n = 66). Số này mô tả tin có ghi lương, không phải mức bạn sẽ được trả.
- Nguồn: `c_salary_cells.csv`, `c_salary_disclosure.csv`

## C1. Cơ cấu tin Data/AI

### Vị trí

| Vị trí | Số tin | Tỷ lệ | Wilson | Theo công ty |
|---|---|---|---|---|
| Data Analyst | 354 | 34,9% | 32,1–37,9% | 31,6–38,6% |
| AI/ML Engineer | 353 | 34,8% | 32,0–37,8% | 31,1–38,8% |
| Data Engineer | 163 | 16,1% | 14,0–18,5% | 13,8–18,4% |
| Data Scientist | 99 | 9,8% | 8,1–11,8% | 6,6–13,2% |
| Các mục dưới 30 tin | 44 | 4,3% | 3,3–5,8% | 3,0–5,7% |

**Kết luận.** Data Analyst và AI/ML Engineer nhiều tin nhất và xấp xỉ nhau. BI và Database Administrator dưới 30 tin mỗi vị trí.

- Số: n = 1.013. Bỏ nhóm A: AI/ML Engineer 35,6%, Data Analyst 33,3%. Bỏ nhóm C (n = 168): Data Analyst 44,0%, AI/ML Engineer 31,0%.
- Hạn chế: Thứ tự giữa hai vị trí đầu **không vững**. 1.013 tin đến từ 614 đơn vị đăng (tính theo công ty, hoặc theo từng tin khi thiếu tên); 10 đơn vị lớn nhất chiếm 16,5%. Đếm mỗi cặp công ty – tiêu đề một lần còn 947 tin, cơ cấu gần như cũ.
- Nguồn: `c_structure_shares.csv`, `c_structure_scenarios.csv`

### Cấp bậc, kinh nghiệm, ngành

| Cấp bậc | Số tin | Tỷ lệ | Wilson | Theo công ty |
|---|---|---|---|---|
| Nhân viên | 841 | 83,0% | 80,6–85,2% | 79,3–86,5% |
| Trưởng nhóm hoặc giám sát | 87 | 8,6% | 7,0–10,5% | 5,7–11,8% |
| Thực tập hoặc mới đi làm | 45 | 4,4% | 3,3–5,9% | 3,0–6,1% |
| Các mục dưới 30 tin | 40 | 3,9% | 2,9–5,3% | 2,4–6,0% |

| Kinh nghiệm yêu cầu | Số tin | Tỷ lệ | Wilson | Theo công ty |
|---|---|---|---|---|
| 3-4 năm | 297 | 29,3% | 26,6–32,2% | 25,8–32,7% |
| Không yêu cầu hoặc dưới 1 năm | 272 | 26,9% | 24,2–29,7% | 23,1–30,8% |
| 2 năm | 180 | 17,8% | 15,5–20,2% | 14,9–20,9% |
| 1 năm | 152 | 15,0% | 12,9–17,3% | 12,6–17,7% |
| 5 năm trở lên | 94 | 9,3% | 7,6–11,2% | 7,0–11,7% |
| Các mục dưới 30 tin | 18 | 1,8% | 1,1–2,8% | 1,0–2,7% |

| Nhóm ngành | Số tin | Tỷ lệ | Wilson | Theo công ty |
|---|---|---|---|---|
| Công nghệ thông tin | 642 | 63,4% | 60,4–66,3% | 59,5–66,8% |
| Kinh doanh và chăm sóc khách hàng | 140 | 13,8% | 11,8–16,1% | 11,3–16,7% |
| Sản xuất và kỹ thuật | 87 | 8,6% | 7,0–10,5% | 6,4–11,1% |
| Marketing, truyền thông và thiết kế | 49 | 4,8% | 3,7–6,3% | 3,5–6,3% |
| Khác hoặc chưa xác định | 40 | 3,9% | 2,9–5,3% | 2,7–5,4% |
| Các mục dưới 30 tin | 55 | 5,4% | 4,2–7,0% | 3,8–7,3% |

**Kết luận.** Phần lớn tin ghi cấp 'Nhân viên'. Tin Data Analyst trải ra nhiều ngành hơn tin AI/ML Engineer.

- Số: Data Analyst (n = 354): Kinh doanh và chăm sóc khách hàng 33,1% (khoảng theo công ty 27,0–39,1%), Công nghệ thông tin 31,4% (26,2–36,3%). AI/ML Engineer (n = 353): Công nghệ thông tin 85,6% (81,3–89,5%).
- Hạn chế: Chênh về ngành giữ ở các kịch bản đủ tin. Cấp bậc và nhóm ngành là luật từ khóa **chưa đo độ chính xác**. Ngành lấy theo mục đầu tiên tin liệt kê. Cấp 'Nhân viên' gộp cả junior và senior.
- Nguồn: `c_structure_shares.csv`

### Địa điểm

| Phạm vi | n | Hà Nội (khoảng theo công ty) | TP. Hồ Chí Minh |
|---|---|---|---|
| Mọi tin | 1.013 | 56,2% (50,6–62,0%) | 38,4% (33,2–44,1%) |
| Bỏ nhóm A | 855 | 60,5% (54,4–66,6%) | 35,6% (29,8–41,8%) |
| Bỏ nhóm B | 1.003 | 56,2% (50,5–62,0%) | 38,4% (33,2–44,0%) |
| Bỏ nhóm C | 168 | 34,8% (20,0–48,6%) | 52,4% (40,7–65,9%) |
| Chỉ 2025 | 343 | 52,0% (45,4–58,7%) | 39,9% (33,9–46,9%) |
| Chỉ 2026 | 670 | 58,4% (50,8–65,6%) | 37,6% (30,7–45,4%) |

**Kết luận.** Tin Data/AI tập trung ở Hà Nội và TP. Hồ Chí Minh. Việc Hà Nội đứng trước **không vững**: bỏ nhóm C thì TP. Hồ Chí Minh đứng trước.

- Số: Hà Nội 56,2% (Wilson 53,2–59,3%), TP. Hồ Chí Minh 38,4% (Wilson 35,4–41,4%), n = 1.013. Tin nhiều tỉnh chia đều trọng số.
- Hạn chế: Một nguồn viết thẻ thành phố không dấu quanh địa chỉ. Xóa thẻ rồi đọc lại: 13 tin có thẻ, 8 tin đổi tỉnh (riêng 2026: 8/670), tỷ lệ Hà Nội từ 56,2% còn 55,8%. Kết luận không đổi.
- Nguồn: `c_structure_shares.csv`, `c_structure_city_tags.csv`

## C2. Kỹ năng theo vị trí

Mẫu số là tin của vị trí đó có nội dung yêu cầu. BI và Database Administrator không đủ 30 tin. `AI` và `NoSQL` là kỹ năng chung chung, để riêng và không xếp hạng cùng kỹ năng cụ thể.

### Tất cả Data/AI (n = 847)

| Kỹ năng | Số tin | Tỷ lệ | Wilson | Theo công ty |
|---|---|---|---|---|
| Python | 571 | 67,4% | 64,2–70,5% | 64,1–70,9% |
| SQL | 441 | 52,1% | 48,7–55,4% | 47,4–56,6% |
| Machine Learning | 368 | 43,4% | 40,1–46,8% | 38,9–47,9% |
| Power BI | 250 | 29,5% | 26,5–32,7% | 25,5–33,0% |
| Deep Learning | 200 | 23,6% | 20,9–26,6% | 20,2–26,9% |
| PyTorch | 190 | 22,4% | 19,8–25,4% | 18,6–26,7% |

### Data Analyst (n = 294)

| Kỹ năng | Số tin | Tỷ lệ | Wilson | Theo công ty |
|---|---|---|---|---|
| SQL | 194 | 66,0% | 60,4–71,2% | 59,9–71,9% |
| Power BI | 173 | 58,8% | 53,1–64,3% | 52,5–65,6% |
| Excel | 160 | 54,4% | 48,7–60,0% | 48,3–60,4% |
| Python | 129 | 43,9% | 38,3–49,6% | 37,9–50,4% |
| Tableau | 117 | 39,8% | 34,4–45,5% | 33,3–46,3% |
| Statistics | 61 | 20,7% | 16,5–25,7% | 16,3–25,6% |
| Data Warehouse | 60 | 20,4% | 16,2–25,4% | 15,0–25,6% |

### AI/ML Engineer (n = 296)

| Kỹ năng | Số tin | Tỷ lệ | Wilson | Theo công ty |
|---|---|---|---|---|
| Python | 251 | 84,8% | 80,3–88,4% | 79,7–89,7% |
| Machine Learning | 209 | 70,6% | 65,2–75,5% | 63,1–78,2% |
| PyTorch | 169 | 57,1% | 51,4–62,6% | 49,8–64,3% |
| TensorFlow | 163 | 55,1% | 49,4–60,6% | 47,4–62,0% |
| Deep Learning | 161 | 54,4% | 48,7–60,0% | 47,1–61,7% |
| LLM | 138 | 46,6% | 41,0–52,3% | 38,6–54,4% |
| NLP | 126 | 42,6% | 37,1–48,3% | 34,0–50,7% |

### Data Engineer (n = 130)

| Kỹ năng | Số tin | Tỷ lệ | Wilson | Theo công ty |
|---|---|---|---|---|
| SQL | 113 | 86,9% | 80,1–91,7% | 80,0–92,9% |
| Python | 104 | 80,0% | 72,3–86,0% | 71,9–87,2% |
| ETL | 90 | 69,2% | 60,8–76,5% | 60,3–78,3% |
| Data Warehouse | 78 | 60,0% | 51,4–68,0% | 50,0–69,8% |
| Spark | 74 | 56,9% | 48,3–65,1% | 47,1–66,1% |
| AWS | 58 | 44,6% | 36,3–53,2% | 35,3–54,0% |
| Data Modeling | 54 | 41,5% | 33,4–50,1% | 32,6–51,3% |

### Data Scientist (n = 86)

| Kỹ năng | Số tin | Tỷ lệ | Wilson | Theo công ty |
|---|---|---|---|---|
| Machine Learning | 82 | 95,3% | 88,6–98,2% | 87,9–100,0% |
| Python | 76 | 88,4% | 79,9–93,6% | 80,6–97,0% |
| SQL | 61 | 70,9% | 60,6–79,5% | 56,7–83,6% |
| Statistics | 54 | 62,8% | 52,2–72,3% | 48,3–74,8% |
| R | 38 | 44,2% | 34,2–54,7% | 24,6–60,0% |

### Hai kỹ năng chung chung

| Vị trí | n | AI | NoSQL |
|---|---|---|---|
| Tất cả Data/AI | 847 | 49,1% (44,8–53,2%) | 8,3% (5,7–11,2%) |
| Data Analyst | 294 | 13,9% (9,5–18,4%) | 2,0% (0,4–3,9%) |
| AI/ML Engineer | 296 | 95,3% (92,6–97,7%) | 7,4% (4,1–11,1%) |
| Data Engineer | 130 | 28,5% (19,4–38,4%) | 24,6% (17,2–33,1%) |
| Data Scientist | 86 | 60,5% (46,7–74,5%) | 9,3% (0,0–25,0%) |

**Kết luận.** Mỗi nghề có bộ kỹ năng riêng. Bảng gộp mọi vị trí phản ánh cơ cấu vị trí hơn là yêu cầu của một nghề, không nên dùng để chọn cái học.

- Số: trong 50 dòng thuộc top 10 của năm nhóm, khoảng theo công ty rộng hơn Wilson ở 47 dòng. Khi trích dẫn, dùng khoảng theo công ty.
- Hạn chế: Bộ trích kỹ năng trên tập kiểm tra: precision 0,991, recall 0,966. Top của bảng gộp **không vững**: bỏ nhóm C (n = 167) thì Excel (29,9%) vào top năm thay Machine Learning. Nội dung có thể chứa phần giới thiệu công ty, nhất là với `AI`.
- Nguồn: `c_skills_by_role.csv`

### So sánh Data Analyst với hai nghề kỹ thuật

| So sánh | Kỹ năng | Vị trí đầu | Vị trí sau | Chênh (điểm %) | Khoảng theo công ty |
|---|---|---|---|---|---|
| Data Analyst − AI/ML Engineer | Power BI | 58,8% | 2,0% | 56,8 | 50,2 đến 63,5 |
| Data Analyst − AI/ML Engineer | Excel | 54,4% | 2,0% | 52,4 | 46,1 đến 58,7 |
| Data Analyst − AI/ML Engineer | SQL | 66,0% | 13,9% | 52,1 | 44,5 đến 59,8 |
| Data Analyst − AI/ML Engineer | Tableau | 39,8% | 1,7% | 38,1 | 31,5 đến 45,1 |
| Data Analyst − AI/ML Engineer | Machine Learning | 14,3% | 70,6% | -56,3 | -65,0 đến -47,8 |
| Data Analyst − AI/ML Engineer | PyTorch | 1,4% | 57,1% | -55,7 | -63,2 đến -48,1 |
| Data Analyst − AI/ML Engineer | TensorFlow | 1,4% | 55,1% | -53,7 | -60,9 đến -45,9 |
| Data Analyst − AI/ML Engineer | Python | 43,9% | 84,8% | -40,9 | -49,2 đến -32,6 |
| Data Analyst − Data Engineer | Excel | 54,4% | 3,1% | 51,3 | 43,9 đến 57,8 |
| Data Analyst − Data Engineer | Power BI | 58,8% | 24,6% | 34,2 | 24,0 đến 44,2 |
| Data Analyst − Data Engineer | Tableau | 39,8% | 10,0% | 29,8 | 21,0 đến 37,8 |
| Data Analyst − Data Engineer | ETL | 10,9% | 69,2% | -58,3 | -67,2 đến -49,1 |
| Data Analyst − Data Engineer | Spark | 3,1% | 56,9% | -53,9 | -63,1 đến -44,0 |
| Data Analyst − Data Engineer | Data Warehouse | 20,4% | 60,0% | -39,6 | -50,7 đến -28,5 |
| Data Analyst − Data Engineer | AWS | 5,4% | 44,6% | -39,2 | -48,8 đến -29,8 |
| Data Analyst − Data Engineer | Python | 43,9% | 80,0% | -36,1 | -44,8 đến -25,8 |
| Data Analyst − Data Engineer | SQL | 66,0% | 86,9% | -20,9 | -29,6 đến -11,7 |

**Kết luận.** Các chênh lệch trong bảng đều giữ chiều khi bỏ từng nhóm nguồn, tách từng năm và khử trùng theo công ty – tiêu đề.

- Số: giữ chiều ở mọi kịch bản đủ tin. n: Data Analyst 294, AI/ML Engineer 296, Data Engineer 130.
- Hạn chế: Bỏ nhóm C thì Data Engineer không đủ 30 tin, và chênh Tableau, PyTorch, TensorFlow so với AI/ML Engineer không đủ tin, nên chưa được kiểm ở kịch bản đó. Nhiều khoảng được tính cùng lúc và chưa hiệu chỉnh; chỉ nên tin các chênh lệch lớn.
- Nguồn: `c_skills_contrast.csv`

## C3. Kỹ năng đi cùng nhau

Chỉ xét cặp kỹ năng cụ thể có từ 30 tin chung. **Lift** = số tin chung thật chia cho số tin chung nếu hai kỹ năng không liên quan. **Lift theo vị trí** so với mức kỳ vọng khi đã biết mỗi vị trí hay nhắc gì; gần 1 nghĩa là cặp đó chỉ đi cùng vì thuộc cùng nghề.

Trong 381 cặp đủ tin chung: 229 cặp đi cùng cả khi tính đến vị trí, 98 cặp có thể chỉ do cùng nghề, 38 cặp chưa đủ bằng chứng, 16 cặp ít đi cùng hơn ngẫu nhiên. n = 847 tin.

| Cặp | Tin chung | Lift | Lift theo vị trí | Đọc là |
|---|---|---|---|---|
| NumPy – Pandas | 61 | 11,11 (8,87–14,72) | 8,18 (4,90–12,21) | đi cùng cả khi tính đến vị trí |
| AWS – Azure | 116 | 4,31 (3,74–5,02) | 2,78 (2,37–3,24) | đi cùng cả khi tính đến vị trí |
| PyTorch – TensorFlow | 180 | 4,27 (3,62–5,14) | 1,86 (1,63–2,14) | đi cùng cả khi tính đến vị trí |
| Power BI – Tableau | 157 | 3,15 (2,80–3,59) | 1,84 (1,64–2,04) | đi cùng cả khi tính đến vị trí |
| Hadoop – Spark | 74 | 6,20 (5,17–7,87) | 2,06 (1,71–2,47) | đi cùng cả khi tính đến vị trí |
| Power BI – SQL | 206 | 1,58 (1,46–1,74) | 1,20 (1,13–1,28) | đi cùng cả khi tính đến vị trí |
| Python – SQL | 326 | 1,10 (1,05–1,15) | 1,20 (1,15–1,25) | đi cùng cả khi tính đến vị trí |
| Excel – Power BI | 118 | 2,18 (1,94–2,48) | 1,15 (1,06–1,26) | đi cùng cả khi tính đến vị trí |
| LLM – PyTorch | 79 | 2,32 (1,91–2,72) | 0,98 (0,83–1,10) | có thể chỉ do cùng nghề |
| Deep Learning – LLM | 78 | 2,17 (1,79–2,58) | 1,00 (0,86–1,14) | có thể chỉ do cùng nghề |
| Excel – Tableau | 75 | 2,05 (1,74–2,43) | 1,08 (0,95–1,23) | có thể chỉ do cùng nghề |
| Excel – SQL | 123 | 1,29 (1,15–1,44) | 1,03 (0,94–1,11) | có thể chỉ do cùng nghề |

**Kết luận.** Một số cặp đi cùng cả trong từng nghề (PyTorch – TensorFlow, AWS – Azure, Power BI – Tableau). Một số cặp chỉ trông như đi cùng vì cùng thuộc một nghề: LLM – PyTorch, Excel – SQL.

- Số: ví dụ LLM – PyTorch: lift 2,32 khi gộp, còn 0,98 (khoảng 0,83–1,10) khi tính đến vị trí, 79 tin chung, n = 847.
- Hạn chế: Tin liệt kê dài làm nhiều cặp có lift trên 1. Lift theo vị trí chỉ tách được ảnh hưởng của tên vị trí, không tách được ngành, cấp bậc hay công ty. Cặp dưới 30 tin chung không được xét. Deep Learning – LLM không vững: chỉ xét 2025 thì lại đi cùng cả khi tính đến vị trí.
- Nguồn: `c_pairs_all.csv`

### Trong riêng từng vị trí

| Vị trí | Cặp | Tin chung | n | Lift | Khoảng |
|---|---|---|---|---|---|
| Data Analyst | Power BI – Tableau | 114 | 294 | 1,66 | 1,49–1,85 |
| Data Analyst | Python – SQL | 118 | 294 | 1,39 | 1,27–1,53 |
| Data Analyst | Power BI – SQL | 138 | 294 | 1,21 | 1,13–1,31 |
| Data Analyst | Excel – Power BI | 108 | 294 | 1,15 | 1,05–1,26 |
| AI/ML Engineer | PyTorch – TensorFlow | 159 | 296 | 1,71 | 1,53–1,95 |
| AI/ML Engineer | Deep Learning – PyTorch | 127 | 296 | 1,38 | 1,26–1,53 |
| AI/ML Engineer | AWS – Azure | 46 | 296 | 5,05 | 3,86–6,86 |
| Data Engineer | Hadoop – Spark | 46 | 130 | 1,65 | 1,42–1,97 |
| Data Engineer | Data Warehouse – ETL | 69 | 130 | 1,28 | 1,16–1,45 |

**Kết luận.** Các cặp trong bảng đi cùng nhau hơn mức ngẫu nhiên ngay trong một nghề.

- Số, n và khoảng: ở bảng ngay trên.
- Hạn chế: Lift trong một nghề bị chặn trên khi một kỹ năng gần như tin nào cũng có, nên không so độ lớn giữa các cặp. Chỉ xét 2025 thì Excel – Power BI trong Data Analyst chưa đủ bằng chứng.
- Nguồn: `c_pairs_by_role.csv`

## C4. Lương

Lương của một tin là trung điểm (trung bình nhân) của khoảng ghi trong tin. Chỉ báo ô có từ 30 tin.

| Nhóm | n | Tứ phân vị dưới | Trung vị | Tứ phân vị trên | Khoảng của trung vị |
|---|---|---|---|---|---|
| Mọi tin Data/AI | 503 | 13,4 | 21,2 | 34,6 | 19,4–24,5 |
| Data Analyst | 184 | 12,2 | 17,3 | 24,5 | 15,5–19,0 |
| AI/ML Engineer | 195 | 15,0 | 24,5 | 38,7 | 21,2–30,0 |
| Data Engineer | 74 | 17,3 | 24,5 | 36,9 | 22,4–26,5 |

Khoảng của trung vị ở đây và ở `../source_shift.md` là hai lần lấy mẫu lại riêng, nên cận có thể lệch nhẹ.

**Kết luận.** Trung vị của AI/ML Engineer và Data Engineer cao hơn Data Analyst. Giữa AI/ML Engineer và Data Engineer chưa đủ bằng chứng là khác nhau.

- Số: chênh AI/ML Engineer − Data Analyst 7,2 triệu (khoảng 3,9–12,7); Data Engineer − Data Analyst 7,2 triệu (khoảng 4,6–9,5).
- Hạn chế: Chênh AI/ML Engineer − Data Analyst **không vững**: bỏ nhóm C, hoặc chỉ xét 2025, thì chưa đủ bằng chứng. Chênh Data Engineer − Data Analyst giữ chiều ở các kịch bản đủ tin (không kiểm được khi bỏ nhóm C). Chưa kiểm soát kinh nghiệm, ngành hay địa điểm. BI, Data Scientist, Database Administrator không đủ 30 tin có lương.
- Nguồn: `c_salary_cells.csv`, `c_salary_contrast.csv`

### Vị trí × kinh nghiệm

| Vị trí, kinh nghiệm | n | Tứ phân vị dưới | Trung vị | Tứ phân vị trên | Khoảng của trung vị |
|---|---|---|---|---|---|
| AI/ML Engineer, Không yêu cầu hoặc dưới 1 năm | 47 | 10,1 | 17,3 | 32,5 | 12,2–30,0 |
| AI/ML Engineer, 2 năm | 42 | 24,5 | 34,6 | 39,7 | 24,5–38,7 |
| AI/ML Engineer, 3-4 năm | 58 | 17,3 | 24,5 | 44,1 | 21,2–38,7 |
| Data Analyst, Không yêu cầu hoặc dưới 1 năm | 40 | 11,3 | 13,0 | 25,6 | 12,2–21,5 |
| Data Analyst, 1 năm | 35 | 11,5 | 13,4 | 18,1 | 12,2–17,3 |
| Data Analyst, 2 năm | 32 | 12,7 | 17,7 | 22,9 | 14,7–21,2 |
| Data Analyst, 3-4 năm | 58 | 13,6 | 18,8 | 24,5 | 16,2–21,2 |
| Data Engineer, 3-4 năm | 32 | 21,2 | 24,5 | 38,7 | 21,2–38,7 |

**Kết luận.** Chỉ 8 ô đủ 30 tin, thuộc 3 vị trí. Ở Data Analyst, trung vị các mức kinh nghiệm không giảm khi số năm tăng.

- Số, n và khoảng: ở bảng ngay trên.
- Hạn chế: Khoảng của các mức liền kề chồng nhau, nên chưa chắc từng bậc khác nhau. Ở AI/ML Engineer, mức 2 năm có trung vị cao hơn mức 3-4 năm; khoảng rộng, không nên đọc thành quy luật.
- Nguồn: `c_salary_cells.csv`

### Ai có ghi lương

| Nhóm | n | Có lương so được | Tỷ lệ | Khoảng theo công ty |
|---|---|---|---|---|
| Mọi tin Data/AI | 1.013 | 503 | 49,7% | 44,2–55,2% |
| Data Analyst | 354 | 184 | 52,0% | 45,2–58,4% |
| AI/ML Engineer | 353 | 195 | 55,2% | 48,4–62,2% |
| Data Engineer | 163 | 74 | 45,4% | 36,1–56,0% |
| Data Scientist | 99 | 29 | 29,3% | 17,2–44,1% |
| Nhóm nguồn A | 158 | 145 | 91,8% | 86,7–96,2% |
| Nhóm nguồn C | 845 | 348 | 41,2% | 35,7–46,9% |

**Kết luận.** Khoảng một nửa tin Data/AI có lương so được, và tỷ lệ này khác nhau nhiều theo nguồn và vị trí. Mọi số lương chỉ đại diện tin có ghi lương.

- Số: trung vị nhóm C 24,5 triệu (n = 348), nhóm A 17,3 triệu (n = 145), chênh 7,2 triệu (khoảng 5,1–11,1).
- Hạn chế: Nhóm nguồn là suy đoán từ cách viết lương. Khác biệt giữa hai nhóm có thể đến từ loại công việc được đăng, không riêng cách ghi lương. Phần lớn tin thuộc nhóm C.
- Nguồn: `c_salary_disclosure.csv`, `c_salary_cells.csv`

## C6. Người mới nên học gì

### Vì sao một tin được coi là mở cho người mới

| Dấu hiệu | Số tin có | Tỷ lệ | Wilson | Chỉ có dấu hiệu này |
|---|---|---|---|---|
| Ô kinh nghiệm (không yêu cầu hoặc dưới 1 năm) | 271 | 91,2% | 87,5–94,0% | 181 |
| Tiêu đề (thực tập, fresher) | 109 | 36,7% | 31,4–42,3% | 7 |
| Hình thức thực tập | 33 | 11,1% | 8,0–15,2% | 1 |
| Nội dung nhận người chưa có kinh nghiệm | 10 | 3,4% | 1,8–6,1% | 5 |

**Kết luận.** 29,3% tin Data/AI mở cho người mới, chủ yếu nhận ra từ ô kinh nghiệm. Riêng 2025, tiêu đề và ô kinh nghiệm góp gần ngang nhau.

- Số: 297/1.013 tin, khoảng theo công ty 25,8–32,9%. Một tin có thể có nhiều dấu hiệu.
- Hạn chế: Tỷ lệ đổi theo nguồn: 2025 14,9% (n = 343), 2026 36,7% (n = 670), bỏ nhóm C 12,5% (n = 168). Thành phần cũng đổi: tiêu đề chiếm 64,7% tin người mới 2025 (n = 51) và 30,9% năm 2026 (n = 246). Ô kinh nghiệm chiếm 62,7% tin người mới 2025. Nội dung chỉ được đọc khi tin ghi đúng 1 năm.
- Nguồn: `c_entry_components.csv`, `c_entry_by_role.csv`

### Tỷ lệ theo vị trí

| Vị trí | n | Tin người mới | Tỷ lệ | Khoảng theo công ty |
|---|---|---|---|---|
| Tất cả Data/AI | 1.013 | 297 | 29,3% | 25,8–32,9% |
| Data Analyst | 354 | 102 | 28,8% | 23,9–34,2% |
| AI/ML Engineer | 353 | 117 | 33,1% | 27,6–39,2% |
| Data Engineer | 163 | 44 | 27,0% | 19,8–34,2% |
| Data Scientist | 99 | 28 | 28,3% | 18,3–41,3% |

**Kết luận.** Chưa thấy vị trí nào rõ ràng mở cho người mới hơn: các khoảng chồng nhau nhiều.

- Số, n và khoảng: ở bảng ngay trên.
- Hạn chế: So sánh bằng mắt các khoảng, không phải phép kiểm chênh lệch.
- Nguồn: `c_entry_by_role.csv`

### Kỹ năng: tin người mới so với mọi tin Data/AI

**Tất cả Data/AI** (tin người mới n = 154, mọi tin n = 847)

| Kỹ năng | Tin người mới | Mọi tin | Chênh (điểm %) | Khoảng | Đọc là |
|---|---|---|---|---|---|
| Python | 66,2% | 67,4% | -1,2 | -8,9 đến 6,7 | chưa đủ bằng chứng |
| Machine Learning | 46,1% | 43,4% | 2,7 | -5,0 đến 10,2 | chưa đủ bằng chứng |
| SQL | 39,6% | 52,1% | -12,5 | -20,3 đến -5,1 | giảm |
| Power BI | 27,3% | 29,5% | -2,2 | -8,2 đến 3,8 | chưa đủ bằng chứng |
| Deep Learning | 26,0% | 23,6% | 2,4 | -4,3 đến 8,6 | chưa đủ bằng chứng |
| Excel | 23,4% | 21,6% | 1,8 | -4,7 đến 8,3 | chưa đủ bằng chứng |
| Data Warehouse | 6,5% | 18,7% | -12,2 | -16,1 đến -7,9 | giảm |
| ETL | 5,8% | 16,4% | -10,6 | -14,8 đến -6,4 | giảm |
| Data Modeling | 3,9% | 12,9% | -9,0 | -12,9 đến -4,9 | giảm |
| Google Sheets | 9,1% | 4,0% | 5,1 | 1,1 đến 9,4 | tăng |

**Data Analyst** (tin người mới n = 50, mọi tin n = 294)

| Kỹ năng | Tin người mới | Mọi tin | Chênh (điểm %) | Khoảng | Đọc là |
|---|---|---|---|---|---|
| Excel | 64,0% | 54,4% | 9,6 | -3,2 đến 22,2 | chưa đủ bằng chứng |
| SQL | 58,0% | 66,0% | -8,0 | -21,3 đến 4,3 | chưa đủ bằng chứng |
| Power BI | 54,0% | 58,8% | -4,8 | -18,4 đến 9,5 | chưa đủ bằng chứng |
| Tableau | 34,0% | 39,8% | -5,8 | -19,2 đến 8,2 | chưa đủ bằng chứng |
| Python | 32,0% | 43,9% | -11,9 | -25,0 đến 2,9 | chưa đủ bằng chứng |
| Data Warehouse | 8,0% | 20,4% | -12,4 | -20,0 đến -4,2 | giảm |
| ETL | 2,0% | 10,9% | -8,9 | -14,1 đến -3,7 | giảm |
| Data Modeling | 4,0% | 12,6% | -8,6 | -14,6 đến -2,7 | giảm |

**AI/ML Engineer** (tin người mới n = 70, mọi tin n = 296)

| Kỹ năng | Tin người mới | Mọi tin | Chênh (điểm %) | Khoảng | Đọc là |
|---|---|---|---|---|---|
| Python | 85,7% | 84,8% | 0,9 | -7,6 đến 8,5 | chưa đủ bằng chứng |
| Machine Learning | 71,4% | 70,6% | 0,8 | -10,2 đến 11,4 | chưa đủ bằng chứng |
| Deep Learning | 51,4% | 54,4% | -3,0 | -14,6 đến 7,0 | chưa đủ bằng chứng |
| TensorFlow | 47,1% | 55,1% | -7,9 | -19,1 đến 2,5 | chưa đủ bằng chứng |
| PyTorch | 41,4% | 57,1% | -15,7 | -27,2 đến -6,0 | giảm |
| LLM | 32,9% | 46,6% | -13,8 | -24,1 đến -3,2 | giảm |
| Fine-tuning | 8,6% | 23,6% | -15,1 | -23,3 đến -7,2 | giảm |
| RAG | 12,9% | 24,7% | -11,8 | -18,9 đến -3,9 | giảm |
| Docker | 24,3% | 36,8% | -12,5 | -23,7 đến -1,5 | giảm |

**Kết luận.** Với người mới, nền tảng được nhắc nhiều vẫn là Python, Machine Learning, SQL (gộp mọi vị trí). Các kỹ năng hạ tầng dữ liệu như Data Warehouse, ETL, Data Modeling ít được nhắc hơn so với mọi tin.

- Số: SQL chênh -12,5 điểm % (khoảng -20,3 đến -5,1), Data Warehouse -12,2 điểm % (khoảng -16,1 đến -7,9); n người mới 154.
- Hạn chế: Ít được nhắc không có nghĩa là không cần học. Chỉ xét 2025 thì chênh Data Warehouse chưa đủ bằng chứng; bỏ nhóm C thì không đủ tin để kiểm. Trong riêng Data Analyst và AI/ML Engineer, chênh lệch SQL chưa đủ bằng chứng, nên một phần chênh của bảng gộp đến từ cơ cấu vị trí. Data Engineer và Data Scientist không đủ 30 tin người mới có nội dung yêu cầu.
- Nguồn: `c_entry_skills.csv`

**Kết luận.** Ở AI/ML Engineer, tin người mới nhắc PyTorch, LLM, Fine-tuning, RAG, Docker ít hơn mọi tin của nghề.

- Số: PyTorch 41,4% so với 57,1%; LLM 32,9% so với 46,6%; n = 70 so với 296.
- Hạn chế: Mẫu người mới nhỏ, khoảng rộng. Chỉ xét 2026 thì PyTorch và Docker chưa đủ bằng chứng. Không kiểm được riêng 2025 hay khi bỏ nhóm C.
- Nguồn: `c_entry_skills.csv`

### Lương của tin người mới

| Nhóm | n | Tứ phân vị dưới | Trung vị | Tứ phân vị trên | Khoảng của trung vị |
|---|---|---|---|---|---|
| Mọi tin người mới | 138 | 8,4 | 13,0 | 30,0 | 12,2–22,4 |
| Data Analyst, người mới | 48 | 9,7 | 12,4 | 25,0 | 11,5–15,7 |
| AI/ML Engineer, người mới | 56 | 6,4 | 12,9 | 30,0 | 10,0–22,4 |

**Kết luận.** Khoảng lương trong tin người mới rất rộng.

- Số, n và khoảng: ở bảng ngay trên.
- Hạn chế: Chỉ gồm tin có ghi lương. Trung vị chung của tin người mới không vững theo năm: chỉ 2026 là 20,0 triệu (n = 109); riêng Data Analyst người mới năm 2026 là 13,0 triệu (n = 39). Một số tin được coi là mở cho người mới vẫn ghi mức cao, nên nửa trên của khoảng không nên hiểu là lương khởi điểm thường gặp.
- Nguồn: `c_salary_cells.csv`

## Kết luận không vững, đừng trích riêng

- Thứ tự Data Analyst và AI/ML Engineer về số tin.
- Hà Nội nhiều tin hơn TP. Hồ Chí Minh (đổi khi bỏ nhóm C).
- Top kỹ năng của bảng gộp mọi vị trí (đổi theo cơ cấu vị trí).
- Lương AI/ML Engineer cao hơn Data Analyst (không còn khi bỏ nhóm C hoặc chỉ xét 2025).
- Mọi khác biệt giữa 2025 và 2026, nhất là tỷ lệ tin người mới.

## Hạn chế chung

- Tin tuyển dụng không phải toàn bộ việc làm, và đây không phải khả năng được nhận.
- Phần lớn tin thuộc nhóm nguồn C. Nhóm nguồn là suy đoán từ cách viết lương.
- Khử trùng chỉ bỏ tin trùng cả công ty, tiêu đề, mô tả trong cùng năm; cùng một việc đăng ở hai nguồn có thể còn đếm hai lần.
- Các con số là mô tả sự đi kèm, không cho biết điều gì gây ra điều gì.

## Chạy lại

```bash
uv run python -m analysis.c_structure
uv run python -m analysis.c_skills
uv run python -m analysis.c_pairs
uv run python -m analysis.c_salary
uv run python -m analysis.c_entry
```
