# Báo cáo cá nhân · Day 28

- **MSSV:** `2A202603107`
- **Họ và tên:** Nguyễn Thị Minh Trang
- **Mã nhóm và vai trò:** `NHOM28` (Nhóm 28) · `P4` — Trưởng báo cáo (`T6`), phân loại `T4` (Cụm 2, ep `#33–40`) và hồ sơ nâng cao `cvat_features.md` (+4đ)

## Việc đã thực hiện

1. **Chuẩn bị & môi trường:** Giải nén `student_pack/` vào gốc repo, chạy `python check_setup.py` đạt "Sẵn sàng.", `pytest` 6 passed/3 skipped; tạo `local/triage_p4.py` và `local/review_p4.py` hỗ trợ phân tích episode và kiểm chéo bản triage của nhóm.
2. **T4 · Phân loại nguyên nhân gốc (Cụm 2, 8 episode `#33–40` & review chéo `#17–24` của P5):**
   - Phân tích định lượng 8 episode `#33–40` bằng `evalkit` + `support.csv` + đối chiếu `v1 vs v2` + phép thử dịch frame thủ công: ban đầu `MDL×3, SNS×2, PRC×2, LBL×1`; sau tự kiểm lại bằng lát `seq_03` f22–30 đã sửa `#34` `SNS → PRC` (lệch +1 frame, `pred[f+1]` khớp IoU `0,55–0,90`).
   - Review chéo độc lập đủ `8/8` episode `#17–24` của P5 (Đức Mạnh): đồng ý toàn bộ, đã chuyển bảng xác nhận cho P2 (Hưng) hợp nhất.
   - Chốt bản cuối sau phản biện của P1 (Đỗ Mạnh): chấp nhận `#34 SNS→PRC`, `#35 PRC→LBL` (hộp nhãn ma `0` điểm trong khi cùng vùng có `99–2767` điểm) và hiệu chỉnh evidence `#33`; bản cuối `MDL×3, PRC×2, LBL×2, SNS×1` đã được Hưng merge vào `ket-qua/triage.json` (`40/40`, `0` trùng, `40/40` evidence có số).
3. **T6 · Hồ sơ nâng cao (+4đ) `ket-qua/cvat_features.md`:** 6 tính năng CVAT gắn vấn đề thật kèm số đo (phát hiện lệch frame PRC, bản đồ 0-điểm SNS, nhãn ma/trùng/thiếu LBL, cắt lát Class×dist×điểm, weighted recall, op `add_label` còn thiếu) + mục "Tính năng đã làm" ghi Triage Radar của P1 với lệnh chạy và số đo `40/40 → 7/40`.
4. **T6 · Báo cáo & trình bày:** Viết `report/team/group_report.md` (đủ 6 mục, bảng phân loại `MDL 17/LBL 13/SNS 6/PRC 4`, căn cứ `fixes.csv` 30 thao tác + 2 ca thiếu nhãn, bảng Recall có trọng số `83,5%→76,3%`), `ket-qua/decision.md` (v2 **Hold**, nhãn/quy trình **Rework** kèm điều kiện), xuất `ket-qua/present.pdf` 6 slide vector không ảnh dữ liệu (`local/tinh_pdf_d28.py`), viết `local/kich_ban_6_phut.md` (6′ + 6 câu Q&A, không commit).

## Kiểm chứng và điều đã học

- **Một kết quả đã kiểm và cách kiểm:** Nghi ngờ ban đầu gán `03-miss-L1259-22` là `SNS` vì xe xa dần `51→66,5 m` và điểm LiDAR về `0`; mình kiểm chứng lại bằng phép thử dịch chỉ số frame trên `student_pack/` — `preds[f+1]` khớp `IoU 0,55–0,90` trong khi `preds[f]` chỉ `0,05–0,45` suốt `f22–30`, trùng đoạn lệch `+1` frame đã chứng minh trong `slices.md` → đổi sang `PRC`. Tương tự ca `04-miss-L1201-8`: kiểm `support.csv` toàn `seq_04` f8–12 thấy cùng dist `15–29 m` có track tới `2767` điểm trong khi `L1201` = `0` điểm → hộp nhãn ma, đổi `PRC → LBL` theo review của P1.
- **Điều đã học:** Một episode miss có thể có nhiều giả thuyết cùng khớp (xa + ít điểm vs lệch frame); phải thử phép đo phân biệt trực tiếp — dịch frame cho PRC, so sánh support cùng khoảng cách/cung góc cho SNS/LBL, và đối chiếu v1 cho MDL — thay vì gán theo ấn tượng đầu tiên. Review chéo hai chiều (mình kiểm `#17–24` của P5, P1 kiểm `#33–40` của mình) đã bắt được `2/16` ca gán lệch, cho thấy giá trị của bước phản biện trước khi merge `triage.json`.
