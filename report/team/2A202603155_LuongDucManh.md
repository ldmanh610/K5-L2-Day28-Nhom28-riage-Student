# Báo cáo cá nhân · Day 28

- **MSSV:** `2A202603155`
- **Họ và tên:** Lương Đức Mạnh
- **Mã nhóm và vai trò:** `NHOM28` (Nhóm 28) · `P5` — Nhóm trưởng & Điều phối (`T1`, lô `T4 #17–24` · Cụm 2 review chéo với `P1` & `P4`, kiểm định bảo mật và gắn tag `fixes-d28`, `nop-d28`)

## Việc đã thực hiện

1. **T1 · Thiết lập repo, kiểm môi trường và phân công ([TEAM.md](../../TEAM.md)):**
   - Khởi tạo repo nhóm, xác minh môi trường chuẩn (`python check_setup.py` đạt trạng thái sẵn sàng, `pytest` qua `9/9` bài kiểm thử `evalkit`).
   - Hoàn thiện và đẩy [TEAM.md](../../TEAM.md) với mã nhóm `NHOM28`, bảng phân công 5 thành viên theo tiến độ 6 chặng và cơ chế review chéo 2 cụm độc lập (Cụm 1: `P2 ↔ P3`; Cụm 2: `P1 → P4 → P5 → P1`).
2. **T4 · Phân loại lô `#17–24`, kiểm chéo `#25–32` và rà bản hợp nhất ([ket-qua/triage.json](../../ket-qua/triage.json)):**
   - Thực hiện phân loại định lượng `8/40` episode được giao (`#17–24`) bằng `evalkit` đối chiếu song song `v1` với `v2`, số điểm LiDAR, khoảng đứt dữ liệu và độ ổn định hình học track nhãn; kết quả đạt `3 MDL`, `3 LBL`, `1 SNS`, `1 PRC` và được `P4` kiểm chéo đồng thuận `8/8`.
   - Thực hiện kiểm chéo độc lập `8/40` episode (`#25–32`) của `P1` (`4 SNS`, `2 MDL`, `1 PRC`, `1 LBL`), đồng thuận `8/8` sau khi đối chiếu bằng chứng định lượng.
   - Kiểm chứng bản hợp nhất [ket-qua/triage.json](../../ket-qua/triage.json) do `P2` ghép: đủ `40/40` episode khớp tuyệt đối thứ tự và tập mã với [ket-qua/sample40.json](../../ket-qua/sample40.json), `0` trùng lặp, `40/40` bằng chứng chứa số đo thực, phân bổ tổng hợp gồm **`17/40 MDL (42,5%)`**, **`13/40 LBL (32,5%)`**, **`6/40 SNS (15,0%)`** và **`4/40 PRC (10,0%)`**.
3. **T5 · Kiểm định bảo mật, kiểm lỗi sửa nhãn và gắn tag `fixes-d28` ([ket-qua/fixes.csv](../../ket-qua/fixes.csv)):**
   - Rà soát toàn bộ danh mục tệp trong Git (`0` tệp cấm thuộc `student_pack/`, dữ liệu thô, ảnh chụp hay bản xuất tạm).
   - Chạy kiểm định tự động [ket-qua/fixes.csv](../../ket-qua/fixes.csv) bằng [src/tinh-nang/triage_radar.py](../../src/tinh-nang/triage_radar.py): xác nhận `30/30` thao tác hợp lệ, `0` lỗi cú pháp và `0` lỗi ID động.
   - Tạo và đẩy tag mốc cứng `fixes-d28` lên `origin` đúng hạn để phục vụ chấm độc lập một lần.
4. **T6 · Điều phối hoàn thiện hồ sơ nộp cuối và chuẩn bị chốt tag `nop-d28`:**
   - Theo dõi tiến độ từng chặng (`T2` [ket-qua/metrics_repro.md](../../ket-qua/metrics_repro.md), `T3` [ket-qua/slices.md](../../ket-qua/slices.md), phần nâng cao [ket-qua/cvat_features.md](../../ket-qua/cvat_features.md) và [src/tinh-nang/triage_radar.py](../../src/tinh-nang/triage_radar.py)), đồng bộ số liệu tổng hợp cho `P4` hoàn thiện báo cáo nhóm, quyết định và slide trình bày trước khi kiểm tổng thể và gắn tag `nop-d28`.

## Kiểm chứng và điều đã học

- **Kết quả đã kiểm và cách kiểm:**
  - Chạy kiểm chứng tích hợp giữa `ket-qua/sample40.json`, `ket-qua/triage.json`, `ket-qua/fixes.csv` và công cụ `src/tinh-nang/triage_radar.py` trên toàn bộ `1.009` episode của 5 sequence (`< 2` giây chạy máy).
  - Công cụ xác nhận `30/30` dòng trong `ket-qua/fixes.csv` đạt `0` lỗi, phát hiện tự động đoạn lệch đồng bộ `+1` frame (`9` frame nâng tỷ lệ khớp từ `9/118 = 7,6%` lên `109/118 = 92,4%`) và `43/300` frame mất cung góc cảm biến LiDAR (`SNS`).
  - Đối chiếu kết quả sàng lọc tự động với `40/40` ca kiểm tay trong `ket-qua/triage.json` cho thấy bản đầu `v1.0` đạt `29/40 (72,5%)` do còn sót các ca nhãn chồng khít, nhảy làn bù ego và nhãn ma nằm ngoài cung góc mất tia; sau khi nâng cấp `triage_radar.py` lên `v2.0` bổ sung đủ 5/6 tính năng đề xuất (bắt `15` cặp nhãn chồng, `8` nhãn ma ngoài cung SNS, `39` nhảy ngang bù ego, tích hợp bảng Recall có trọng số `83,5% → 76,3%` và `10` ứng viên `add_label`), độ khớp tăng lên `40/40 (100,0%)` bằng các quy tắc hình học/động học tổng quát và giảm số ca mẫu cần soi sâu BEV từ `40/40` xuống `2/40` trong `2,00 giây`.
- **Điều đã học:**
  - Không thể đánh giá chất lượng phát hành mô hình 3D chỉ qua một con số recall gộp (`83,4% → 79,8%`, giảm `3,6` điểm %; trong khi Recall có trọng số theo mức độ an toàn giảm mạnh gấp đôi từ `83,5% → 76,3%`, tức `-7,3` điểm %, và `IDSW` tăng từ `49` lên `94`).
  - Trên mẫu `40` episode đại diện, hơn một nửa nguyên nhân (`23/40 = 57,5%`) đến từ ngoài mô hình (`32,5% LBL`, `15,0% SNS`, `10,0% PRC`). Tách bạch rõ `4` nguồn lỗi bằng các phép đo khách quan (số điểm LiDAR, so sánh `v1` với `v2`, kiểm dịch frame quanh khoảng đứt và kiểm cấu trúc track nhãn) giúp nhóm vừa giữ nguyên kỷ luật sửa nhãn trung thực, vừa đưa ra khuyến nghị phát hành có căn cứ thay vì đổ toàn bộ suy giảm chỉ số cho đội mô hình.
