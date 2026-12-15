# Quyết định — Nhóm 28 (NHOM28)

Release = đủ tốt để dùng tiếp; Hold = chưa đủ bằng chứng, nêu phép đo cần làm; Rework = lỗi đã xác nhận, nêu phần phải làm lại và ai làm.

| Đối tượng (bản mô hình / sequence) | Quyết định | Lý do (kèm số liệu) | Điều kiện / việc cần làm |
| --- | --- | --- | --- |
| Mô hình v2 (toàn cục) | **Hold** | Recall `79,8% (5438/6816)` < v1 `83,4% (5683/6816)`; weighted recall `76,3% (7118/9335)` vs `83,5% (7797/9335)`; IDSW `94` vs `49`; lỗi MDL tập trung Class 5 (`−40,2đ%`) và size xe lớn | Không release. Điều kiện mở lại: weighted recall lát Class 5 `≥20` điểm ≥ v1; IDSW liền kề ≤ 30; rà head/anchor cls nhỏ & cls 3 |
| Bộ nhãn — các track lỗi LBL trong mẫu | **Rework** | 13/40 episode LBL: nhãn ma 0 điểm ngoài cung mất tia (`L1201` f8–12), nhãn trùng (`L1471`/`L1490` chồng `0,03–0,09 m`, `L1339`/`L1350`), nhảy làn (`L1427`), size/yaw phi lý | Áp `fixes.csv` 30 thao tác (đã kiểm 0 lỗi cú pháp); bổ sung thủ công 2 vật thiếu nhãn (`P20128`, `P20027`) trên CVAT vì thiếu op `add_label` |
| `sequence_01` | **Rework (nhãn)** | Lỗi chủ yếu LBL/MDL rải rác; không có đoạn mất cung lớn ngoài f44–49 (SNS cục bộ) | Sau khi áp fixes, đo lại recall lát tương ứng |
| `sequence_02` | **Hold** | Recall v2 `86,3% (931/1079)` vẫn cao nhất nhưng IDSW `0 → 11` và Class 5 suy giảm giống các seq khác | Đánh giá lại sau khi v2 fix MDL Class 5 |
| `sequence_03` | **Rework (quy trình + nhãn)** | Đoạn f22–30 lệch +1 frame: recall `7,6% (9/118)` cả hai bản, dịch `preds[f+1]` → `92,4% (109/118)`; thêm mất cung f38–51 (SNS) | Chuẩn hóa timestamp quanh gap f21; đánh dấu đoạn SNS f38–51; đo lại sau sửa quy trình |
| `sequence_04` | **Rework (dữ liệu + nhãn)** | Mất cung `0–120°` f10–24 (`214/220` hộp = 0 điểm, gồm `L1183` thuộc SNS); nhãn ma `L1201` f8–12 (`0` điểm ngoài cung mất tia, thuộc LBL) | Loại/đánh dấu đoạn mất cung khỏi đánh giá; áp fixes cho nhãn ma và lỗi size/yaw |
| `sequence_05` | **Rework (nhãn)** | Lỗi rải rác + đoạn SNS f44–49; thiếu nhãn `P20027` f10–14 (~1117–4122 điểm) | Áp fixes; bổ sung nhãn thủ công; đánh dấu đoạn SNS |
| Công cụ `fixes.csv` / `error_triage.html` | **Rework (định dạng)** | 6 op hiện có không hỗ trợ thêm hộp mới; nhóm xác nhận 2 ca thiếu nhãn thật không sửa được | Thêm op `add_label` (seq, frame_from, frame_to, class, box/track_ref) vào parser + validator |
