# Báo cáo cá nhân · Day 28

- **MSSV:** `2A202603148`
- **Họ và tên:** Đỗ Phương Mạnh
- **Mã nhóm và vai trò:** `NHOM28` (Nhóm 28) · `P1` — Trưởng đánh giá (`T2–T3`), phân loại `T4` (Cụm 2) và xây dựng công cụ nâng cao (`+6đ`)

## Việc đã thực hiện

1. **T2 · Tái lập số liệu (`ket-qua/metrics_repro.md`):**
   - Tái lập chính xác 100% toàn bộ 8 chỉ số công bố của đội mô hình cho cả `v1` và `v2` theo giao thức `BEV IoU ≥ 0,3`, tham lam, không xét class, gộp 5 sequence: Recall `83,4% (5683/6816) → 79,8% (5438/6816)`, Precision `96,8% (5683/5869) → 95,9% (5438/5673)`, IDSW `49 → 94`, Frag `207 → 225`.
   - Thực hiện 5 phép kiểm độ nhạy giao thức (`--iou 0.5`, `--iou 0.7`, `--consecutive-idsw`, khớp `class-aware`, và trung bình đều 5 sequence macro-avg), chứng minh xu hướng suy giảm của v2 là bền vững và làm lộ 2 điểm ẩn: bật `class-aware` kéo chênh recall rộng thêm từ `−3,6` thành `−4,2` điểm % (`58` cặp khớp sai class ở v2 so với `18` ở v1), còn `--consecutive-idsw` cho thấy `43/94 (45,7%)` ca đổi ID của v2 xảy ra sau khi track bị gián đoạn nhưng IDSW liền kề vẫn tăng gần gấp đôi (`27 → 51`).
2. **T3 · Cắt lát & phân tích theo thời gian (`ket-qua/slices.md`):**
   - Cắt lát toàn bộ `6816` hộp nhãn (dùng cùng tập nhãn cho `v1` và `v2`) theo 4 dải khoảng cách BEV, 5 class nhãn, 3 mức mật độ điểm LiDAR (`< 8`, `8–29`, `≥ 30` điểm), vị trí thời gian đầu/giữa/cuối, cửa sổ `±2` frame quanh 12 khoảng đứt dữ liệu và các lát chéo cô lập lỗi `MDL` thuần (`≤ 20 m & ≥ 20 điểm`, ngoài gap).
   - Phát hiện và định lượng đầy đủ 3 bức tranh cốt lõi: (a) **Class 5 (người đi bộ)** sụt `−40,2` điểm % (`84,5% [441/522] → 44,3% [231/522]`), chiếm `210/245 (85,7%)` tổng số TP bị mất của v2 (riêng dải `10–25 m` sụt `−72,6` điểm %); (b) lát **`< 8` điểm LiDAR** thấp đều ở cả hai bản (`8,2% [73/888]` vs `8,0% [71/888]`) do 4 đoạn mất cung góc cảm biến LiDAR (`SNS`); (c) đoạn **`sequence_03` frame `22–30`** ngay sau khoảng đứt `f=21` bị lệch đồng bộ `+1` frame (`PRC`).
3. **Tính Recall có trọng số theo class (`8đ`, bàn giao cho P4 đưa vào `report/team/group_report.md`):**
   - Xây dựng bộ trọng số an toàn theo mức độ nghiêm trọng (`Class 1=1, Class 2=1, Class 3=2, Class 4=2, Class 5=3`, tổng mẫu số trọng số `9335`): Recall có trọng số giảm **`−7,3` điểm %** từ `83,5% (7797/9335)` ở v1 xuống `76,3% (7118/9335)` ở v2 (gấp đôi mức giảm `−3,6` điểm % của recall thường; riêng Class 5 chiếm `630/679 = 92,8%` tổng điểm trọng số bị mất), kèm kiểm độ nhạy với bộ trọng số `1,1,1,2,2` (`−5,4` điểm %) và báo cáo IDSW tách riêng (`49 → 94`).
4. **T4 · Phân loại nguyên nhân gốc (Cụm 2, 8 episode `#25–32` & review chéo `#33–40`):**
   - Phân tích định lượng 8 episode `#25–32` của mẫu `NHOM28` (khớp 100% với `ket-qua/sample40.json`, gồm `4 SNS`, `2 MDL`, `1 PRC`, `1 LBL`; `8/8` có đối chiếu `v1 vs v2`, số điểm LiDAR, khoảng cách, dịch frame và bằng chứng số) gửi P5 (Đức Mạnh) kiểm chéo và P2 (Hưng) hợp nhất vào `ket-qua/triage.json`.
   - Hoàn tất phản biện chéo độc lập đủ `8/8` episode `#33–40` của P4 (Trang) bằng `evalkit` và mật độ điểm BEV: đồng ý `6/8` mã gốc, phát hiện và đề nghị hiệu chỉnh `2/8` ca gán lệch nguyên nhân (1 ca `SNS → PRC` do lệch `+1` frame và 1 ca `PRC → LBL` do hộp nhãn ma `0` điểm) cùng bổ sung số đo đối chiếu `v1` cho 1 ca `PRC`.
5. **Phần nâng cao (`+6đ`) · Công cụ Triage Radar (`src/tinh-nang/triage_radar.py`, `src/tinh-nang/README.md`):**
   - Xây dựng công cụ CLI chạy trực tiếp trên `student_pack/` chỉ bằng thư viện chuẩn Python + `numpy` + `evalkit`, tự động quét lệch frame `PRC`, mất cung góc `SNS`, sàng lọc nguyên nhân sơ bộ cho `1009` episode toàn 5 sequence & mẫu `40`, kiểm sức khỏe `1763` track nhãn độc lập không nhìn `v2`, và kiểm cứng cú pháp + ID động cho `ket-qua/fixes.csv` khớp 100% parser `error_triage.html`.
   - Được P3 (Tài) sử dụng trực tiếp để kiểm định bản chốt `ket-qua/fixes.csv` trước mốc tag `fixes-d28`: xác nhận **`30/30` dòng hợp lệ, `0` lỗi cú pháp và `0` lỗi ID**.

## Kiểm chứng và điều đã học

- **Một kết quả đã kiểm và cách kiểm:** Nhóm nghi ngờ tuyên bố của đội mô hình rằng *"v2 chỉ giảm nhẹ recall do nhãn dữ liệu và ổn định hơn ở xe lớn"*, đồng thời thấy `sequence_03` có Precision thấp bất thường ở cả hai bản (`86,4%` ở v1 và `85,1%` ở v2). Mình đã kiểm chứng bằng hai phép đo độc lập từ `evalkit`:
  1. Cắt recall trên **cùng tập 6816 hộp nhãn** theo từng class và mật độ điểm LiDAR: xe lớn `Class 2` (`91,0%`, `202/222`) và `Class 3` (`80,6%`, `125/155`) không đổi `0,0` điểm %, còn `Class 5` có `≥ 20` điểm LiDAR tụt từ `95,2% (300/315)` ở v1 xuống `35,2% (111/315)` ở v2 (`−60,0` điểm %).
  2. Chạy phép thử dịch chỉ số frame dự đoán `df ∈ {−2, −1, 0, +1, +2}` trên đoạn `sequence_03` `f=22–30` ngay sau khoảng đứt `f=21`: tỷ lệ khớp của cả v1 và v2 tăng vọt từ **`7,6% (9/118)`** tại `df=0` lên **`92,4% (109/118)`** tại `df=+1`.
  3. Chạy công cụ `src/tinh-nang/triage_radar.py` tự kiểm chứng trên `student_pack/`: hoàn tất quét `1009` episode trong `9,97 giây`, tự động sàng lọc độ tin cậy cao `33/40 (82,5%)` episode mẫu (giảm số ca cần kiểm mắt sâu BEV từ `40/40` xuống `7/40`), đạt độ khớp `8/8 (100,0%)` với 8 ca phân loại thủ công `#25–32` và vượt qua kiểm thử tự động bộ kiểm lỗi `fixes.csv` (bao gồm chuỗi `split → ID 30001`).
- **Điều đã học:** Một con số tổng hợp duy nhất như recall gộp giảm `−3,6` điểm % che khuất cùng lúc hai rủi ro ngược chiều nhau: một lỗi hồi quy mô hình cực kỳ nghiêm trọng trên đối tượng dễ tổn thương (`Class 5` mất `−40,2` điểm %, kéo Recall có trọng số an toàn giảm gấp đôi xuống `−7,3` điểm %) và hai nguồn nhiễu ngoài mô hình kéo cả `v1` lẫn `v2` xuống (`43/300` frame mất cung góc cảm biến `SNS` và `9` frame lệch đồng bộ `+1` frame `PRC`). Phải luôn kết hợp đối chiếu song song `v1 vs v2`, cắt lát có tử số/mẫu số và đo trực tiếp tín hiệu LiDAR/dịch frame trước khi kết luận nguyên nhân gốc hay đề xuất sửa nhãn.
