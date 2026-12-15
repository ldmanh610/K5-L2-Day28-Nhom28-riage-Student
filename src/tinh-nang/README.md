# Triage Radar · Công cụ nâng cao Day 28 (+6đ) — Nhóm 28 (`NHOM28`)

Công cụ Python gọn nhẹ (`src/tinh-nang/triage_radar.py`) chỉ dùng thư viện chuẩn Python + `numpy` + `evalkit` (không cần cài thêm gói ngoài `requirements.txt`), hiện thực hóa các tính năng CVAT đề xuất trong `ket-qua/cvat_features.md`.

## Cách chạy (≤ 5 dòng, chạy từ thư mục gốc repo)

```sh
python src/tinh-nang/triage_radar.py --group NHOM28 --out local/triage_radar_report.html
```

Nếu đã có `ket-qua/fixes.csv` và `ket-qua/triage.json`, bổ sung kiểm định tự động:

```sh
python src/tinh-nang/triage_radar.py --group NHOM28 --fixes ket-qua/fixes.csv --triage ket-qua/triage.json --out local/triage_radar_report.html
```

## Chức năng đã làm được trên `student_pack/`

1. **Quét tự động sự cố Quy trình (`PRC`) và Cảm biến (`SNS`) ở mức sequence:**
   - Phát hiện tự động đoạn lệch đồng bộ `+1` frame ở `sequence_03` (`9` frame `f=22–30`): tỷ lệ khớp tăng từ `9/118 (7,6%)` tại `df=0` lên `109/118 (92,4%)` tại `df=+1`.
   - Phát hiện tự động `43/300` frame có mất cung góc LiDAR (`SNS`: `seq_01: 1`, `seq_02: 0`, `seq_03: 19`, `seq_04: 15`, `seq_05: 8`).
2. **Sàng lọc nguyên nhân gốc sơ bộ (`MDL`/`LBL`/`SNS`/`PRC`) kèm đối chiếu `v1 vs v2`:**
   - Chạy trên toàn bộ `1009` episode của 5 sequence và riêng mẫu `40` episode `NHOM28` trong `~10 giây`, tự động sinh câu bằng chứng nháp có số đo.
3. **Kiểm định sức khỏe track nhãn độc lập (`Track Health Audit`, không dùng dự đoán v2):**
   - Quét toàn bộ `1763` track nhãn từ `labels.csv` + `support.csv`, đánh dấu `178` track nhảy kích thước (`> 1,35×`), `104` track lật hướng (`> 90°`) và `14` track bất thường class/kích thước.
4. **Kiểm định cú pháp và theo dõi ID động cho `fixes.csv`:**
   - Mô phỏng chính xác parser của `error_triage.html` (đủ 6 thao tác `delete_label`, `set_size`, `set_yaw`, `set_class`, `merge`, `split`, giới hạn `≤ 30` dòng, quy tắc sinh ID mới `30000 + row` sau `split`, phát hiện trùng frame khi `merge`).
5. **Xuất báo cáo HTML thống kê sạch (`local/triage_radar_report.html`):**
   - Chỉ gồm bảng số liệu tổng hợp và thanh tỉ trọng CSS, **0 ảnh và 0 tọa độ hộp dữ liệu VinFast**.

## Con số đo hiệu quả trước / sau (chạy kiểm lại trực tiếp trên `student_pack/`)

- **Khối lượng episode cần mở kiểm mắt sâu trong BEV (mẫu 40 `NHOM28`):** giảm từ **`40/40 (100,0%)`** trước khi có công cụ xuống còn **`7/40 (17,5%)`** ca biên cần người duyệt sâu (công cụ sàng lọc độ tin cậy cao `33/40 = 82,5%` trên mẫu 40 và `659/1009 = 65,3%` trên toàn bộ `1009` episode chỉ trong `9,97 giây`).
- **Độ khớp tự kiểm chứng với 8/8 ca phân loại thủ công chi tiết của P1 (`#25–32`):** đạt **`8/8 (100,0%)`**.

## Giới hạn (chưa làm được)

- Chạy ở dạng CLI/báo cáo HTML độc lập đọc tệp CSV/JSON xuất từ `student_pack/`, chưa đóng gói thành extension gắn trực tiếp vào giao diện web CVAT.
- Chỉ đóng vai trò **sàng lọc hỗ trợ**, không thay thế bước kiểm tra bằng mắt trong trình xem BEV đối với các ca biên (`7/40` ca độ tin cậy thấp hoặc che khuất một phần tại rìa cung góc mất điểm).
