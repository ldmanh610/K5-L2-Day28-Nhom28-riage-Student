# Báo cáo cá nhân · Day 28

- **MSSV:** 2A202603038
- **Họ và tên:** Nguyễn Thành Tài
- **Mã nhóm và vai trò:** `NHOM28` — `P3` (Trưởng sửa nhãn T5 · Cụm 1, review chéo 1–1 với `P2`)

## Việc đã thực hiện

- **Chặng T4 (Phân loại nguyên nhân gốc — Lô `#9–16` và review chéo Cụm 1):**
  - Tự phân tích định lượng 8 episode `#9–16` trong mẫu cố định `40` episode của mã nhóm `NHOM28` bằng `evalkit` (đối chiếu đồng thời `v1` và `v2`, số điểm LiDAR theo frame từ `support.csv`, khoảng cách, khoảng đứt dữ liệu, bước nhảy vị trí đã bù ego và kích thước cụm điểm LiDAR BEV). Kết quả 8 episode gồm **5 ca `LBL`** (nhãn tráo quỹ đạo, trùng lặp chồng khít và phình kích thước) và **3 ca `MDL`** (bản v2 bỏ sót/đổi ID trên vật gần, nhiều điểm trong khi v1 bám liền mạch), gửi `P2` (Trưởng phân loại) để review chéo và hợp nhất vào `ket-qua/triage.json`.
- **Chặng T5 (Sửa nhãn trung thực có bằng chứng LiDAR — [ket-qua/fixes.csv](../../ket-qua/fixes.csv)):**
  - Quét toàn bộ 5 sequence (`6816` hộp nhãn) tìm các lỗi nhãn có bằng chứng LiDAR/hình học rõ ràng, loại trừ hoàn toàn các đoạn lỗi do cảm biến mất cung góc (`SNS`) và đoạn lệch đồng bộ frame (`PRC`).
  - Tuyển chọn đúng **30/30 thao tác** ưu tiên lệnh có đòn bẩy cao trên mỗi thao tác: `9` lệnh `delete_label` xóa 9 track hộp ma (`45` hộp `0` điểm ngoài vùng mất cung góc), `6` lệnh `set_size` khôi phục kích thước cho 6 track bị phình `1,30–1,45×` (`26` frame), `3` lệnh `set_class` sửa 3 track xe con bị gán nhầm class xe tải (`19` frame), `1` lệnh `delete_label` xóa track trùng lặp (`5` frame), `1` lệnh `merge` gộp track tách đôi (`4` frame), `1` lệnh `split` tách track nhảy ngang sang xe khác (`18` frame), và `9` lệnh `set_yaw` sửa góc `yaw` lật ngược `180°` theo vector chuyển động đã bù ego (`9` frame).
  - Tổng hợp bảng căn cứ LiDAR gửi `P4` (Trưởng báo cáo) đưa vào `report/team/group_report.md`.

## Kiểm chứng và điều đã học

- **Kết quả đã kiểm và cách kiểm:**
  - Đã viết bộ kiểm thử giả lập lại nguyên vẹn luật kiểm lỗi từng dòng `checkFixRows`/`fixErrors` của [error_triage.html](../../error_triage.html) (bao gồm kiểm tra định dạng header `op,seq,track,a1,a2,a3,a4`, giới hạn `≤ 30` dòng, phạm vi frame `0–59`, tồn tại track nhãn và cập nhật trạng thái track sau `delete_label`, `merge`, `split`). Kết quả kiểm chứng: **`30/30` dòng hợp lệ, `0` lỗi cú pháp hoặc gãy track ID**.
  - Kiểm chứng chéo bằng cụm điểm LiDAR BEV cho thấy trên các track bị phình kích thước (ví dụ độ phủ cụm điểm chỉ `3,7–4,5 m × 1,5–1,8 m` nhưng hộp nhãn phình tới `5,1–6,4 m × 2,3–2,6 m`), việc khôi phục theo các frame đầu không lỗi của chính track đó vừa khớp cụm điểm LiDAR vừa bảo đảm trung thực, không sao chép theo dự đoán `v2`.
- **Điều đã học:**
  - Cùng một biểu hiện bên ngoài như `0` điểm LiDAR hoặc `IDSW` có thể xuất phát từ những nguyên nhân hoàn toàn khác nhau: hộp `0` điểm trong vùng cảm biến hoạt động bình thường là hộp ma (`LBL`), nhưng hộp `0` điểm tập trung theo cung góc phương vị ở nhiều track cùng lúc là mất tín hiệu cảm biến (`SNS`), còn hộp `0` điểm ngay sau khoảng đứt lại có thể là lệch đồng bộ frame (`PRC`). Nếu sửa nhãn mù quáng theo lỗi của mô hình mà không đối chiếu điểm LiDAR, `v1` và quỹ đạo bù ego, ta sẽ phá hỏng nhãn đúng và làm sai lệch đánh giá mô hình.
