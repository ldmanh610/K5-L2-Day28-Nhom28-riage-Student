# Báo cáo cá nhân · Day 28

- **MSSV:** `2A202603087`
- **Họ và tên:** Phạm Hữu Hưng
- **Mã nhóm và vai trò:** `NHOM28` (Nhóm 28) · `P2` — Trưởng phân loại (`T4`, mẫu `40` episode · Cụm 1, review chéo 1–1 với `P3`)

## Việc đã thực hiện

1. **T1 & T4 · Lấy mẫu cố định và chia 5 lô phân loại ([ket-qua/sample40.json](../../ket-qua/sample40.json)):**
   - Chạy `python -m evalkit --sample NHOM28 --out ket-qua/sample40.json` tạo mẫu cố định **40/1009 episode** (`cls 5, fp 3, id 13, miss 13, size 4, yaw 2`) khớp tuyệt đối với `error_triage.html` cho mã nhóm `NHOM28`, chia đều thành 5 lô × 8 episode cho 5 thành viên theo cấu trúc 2 cụm review chéo độc lập.
2. **T4 · Phân loại định lượng lô `#1–8` và kiểm chéo 1–1 lô `#9–16` (Cụm 1):**
   - Viết bộ phân tích định lượng bằng `evalkit` đối chiếu đồng thời `v1 vs v2`, số điểm LiDAR theo frame (`support.csv`), khoảng cách BEV, khoảng đứt dữ liệu (`ego.json`), hướng chuyển động đã bù ego và phát hiện track nhãn chồng khít (`d < 0,2 m`, `IoU > 0,9`).
   - Hoàn thành lô `#1–8` (`6 MDL`, `2 LBL`) và kiểm chéo toàn bộ lô `#9–16` (`5 LBL`, `3 MDL`), tất cả đều có đối chiếu `v1 vs v2` và số đo cụ thể.
3. **T4 · Hợp nhất, kiểm cứng 40/40 và bàn giao ([ket-qua/triage.json](../../ket-qua/triage.json)):**
   - Hợp nhất đủ 5 lô (`#1–8` P2, `#9–16` P3, `#17–24` P5, `#25–32` P1, `#33–40` P4 đã cập nhật theo phản biện chéo Cụm 2) vào `ket-qua/triage.json`.
   - Chạy kiểm cứng tự động: đủ **40/40 episode** khớp 100% `ket-qua/sample40.json`, `0` trùng lặp, `40/40` mã hợp lệ thuộc `{MDL, LBL, SNS, PRC}`, `40/40` bằng chứng chứa số đo thực từ `student_pack/`, không gán hàng loạt theo loại lỗi.
   - Phân bố tổng hợp trên mẫu 40 episode: **`MDL: 17/40 (42,5%)`**, **`LBL: 13/40 (32,5%)`**, **`SNS: 6/40 (15,0%)`**, **`PRC: 4/40 (10,0%)`** (chia theo loại: `id` gồm `6 MDL / 5 LBL / 1 SNS / 1 PRC`; `miss` gồm `5 SNS / 5 MDL / 2 PRC / 1 LBL`; `cls` gồm `4 LBL / 1 MDL`; `size` gồm `3 MDL / 1 LBL`; `fp` gồm `2 LBL / 1 PRC`; `yaw` gồm `2 MDL`).
   - Xuất bảng tổng hợp `13/40` ca `LBL` chuyển sang `P3` (Trưởng sửa nhãn) và bảng phân bố nguyên nhân gửi `P4` (Trưởng báo cáo).

## Kiểm chứng và điều đã học

- **Kết quả đã kiểm và cách kiểm:**
  - Chạy kiểm chứng chéo toàn bộ `ket-qua/triage.json` (`40/40`) với công cụ `src/tinh-nang/triage_radar.py` và đối chiếu trực tiếp `v1 vs v2` trên từng episode: các ca hồi quy thuần `v2` (`17/40`) đều có `v1` nhận diện/bám chuẩn (`0` lỗi ở cùng frame dù vật có hàng chục đến hàng nghìn điểm LiDAR), trong khi các ca `LBL` (`13/40`), `SNS` (`6/40`) và `PRC` (`4/40`) đều xuất hiện đồng thời trên cả `v1` lẫn `v2`.
  - Đặc biệt, đối chiếu từng frame trên nhóm lỗi `size` (`4` episode trong mẫu) tách rõ hai nguyên nhân trái ngược nhau dù cùng báo lệch kích thước `> 1,3×`: `3/4` ca trên xe lớn `Class 3` là `MDL` (`v1` khớp `IoU 0,78–0,96` với `0` lỗi size, còn `v2` tự co ngắn chiều dài còn `~7,3–8,2 m` dù có hàng trăm đến hàng nghìn điểm LiDAR), trong khi `1/4` ca trên xe con `Class 1` là `LBL` (nhãn tự phình to từ `4,48 m` lên `5,00–6,07 m` khiến cả `v1` và `v2` cùng báo lỗi giống hệt nhau).
- **Điều đã học:**
  - Không thể phân loại nguyên nhân gốc chỉ bằng tên loại episode (`miss`, `fp`, `id`, `cls`, `size`, `yaw`) hay một chỉ số recall tổng hợp (`83,4% → 79,8%`, giảm `3,6` điểm %). Trong cùng loại `id` (`13` episode mẫu), lỗi rải đều cả 4 nguyên nhân (`6 MDL`, `5 LBL`, `1 SNS`, `1 PRC`). Việc đối chiếu song song `v1 vs v2`, kiểm tra điểm LiDAR theo cung góc, kiểm dịch `+1` frame quanh khoảng đứt và kiểm track nhãn chồng khít là điều kiện bắt buộc để không quy nhầm lỗi nhãn/cảm biến/quy trình thành lỗi mô hình và ngược lại.
