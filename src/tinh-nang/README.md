# Triage Radar v2.0 · Công cụ nâng cao Day 28 (+6đ) — Nhóm 28 (`NHOM28`)

Công cụ Python gọn nhẹ ([triage_radar.py](triage_radar.py)) chỉ dùng thư viện chuẩn Python + `numpy` + `evalkit` (không cần cài thêm gói ngoài `requirements.txt`), hiện thực hóa trực tiếp **5/6 tính năng CVAT** đề xuất trong [ket-qua/cvat_features.md](../../ket-qua/cvat_features.md).

## Cách chạy (≤ 5 dòng, chạy từ thư mục gốc repo)

```sh
python src/tinh-nang/triage_radar.py --group NHOM28 --out local/triage_radar_report.html
python src/tinh-nang/triage_radar.py --group NHOM28 --fixes ket-qua/fixes.csv --triage ket-qua/triage.json --out local/triage_radar_report.html
```

*(Tùy chọn thử nghiệm tính năng #6: thêm cờ `--allow-add-label` để kiểm định cú pháp lệnh đề xuất `add_label`.)*

## 5 nhóm chức năng đã hiện thực trên `student_pack/`

1. **Quét tự động sự cố Quy trình (`PRC`, Tính năng #1):**
   - Thử dịch frame `±1` quanh khoảng đứt dữ liệu (`ego[g] = null`) và phát hiện tự động `9/9` frame lệch đồng bộ `+1` frame ở `sequence_03` (`f=22–30`): tỷ lệ khớp tăng từ `9/118 (7,6%)` tại `df=0` lên `109/118 (92,4%)` tại `df=+1`; đồng thời phát hiện đổi ID đồng loạt ngay tại khoảng đứt trên cả `v1` và `v2`.
2. **Bản đồ mất cung góc cảm biến (`SNS`, Tính năng #2):**
   - Phát hiện tự động `43/300` frame mất cung góc LiDAR (`seq_01: 1`, `seq_02: 0`, `seq_03: 19`, `seq_04: 15`, `seq_05: 8`) kèm **kiểm tra góc phương vị của từng hộp nhãn** để tách biệt xe nằm trong cung góc mất điểm (`SNS`) với hộp nhãn ma nằm ngoài cung góc (`LBL`).
   - Phát hiện đổi ID đồng thời trên `v1` và `v2` ngay sau chuỗi `≥ 3` frame bị che khuất `0` điểm LiDAR (`SNS`).
3. **Kiểm định sức khỏe track nhãn độc lập (`LBL`, Tính năng #3 — không nhìn dự đoán `v2`):**
   - Quét toàn bộ `1763` track nhãn: phát hiện `178` track nhảy kích thước (`> 1,35×`), `104` track lật hướng (`> 90°`), `14` track bất thường class/kích thước, **`15` cặp track nhãn chồng khít cùng frame** (`BEV IoU ≥ 0,70` hoặc tâm `< 0,30 m`), **`8` hộp nhãn ma** (`0` điểm suốt toàn track ở `< 35 m` ngoài cung mất LiDAR) và **`39` bước nhảy ngang/vị trí phi lý bù ego** (nhảy ngang `> 2,5 m` vuông góc hướng xe hoặc tốc độ `> 35 m/s`).
4. **Tính trực tiếp Recall có trọng số an toàn & lát sụp đổ Class 5 (Tính năng #4 & #5):**
   - Xuất bảng Recall thường (`83,4% → 79,8%`, `−3,6` điểm %) song song **Recall có trọng số `(1,1,2,2,3)`** (`v1: 83,5% [7797/9335]` → `v2: 76,3% [7118/9335]`, `−7,3` điểm %), kiểm độ nhạy `(1,1,1,2,2)` (`−5,4` điểm %) và bảng **IDSW theo từng class** (`49 → 94`, liền kề `27 → 51`).
5. **Kiểm định cứng `fixes.csv` & quét ứng viên `add_label` (Tính năng #6):**
   - Mô phỏng chính xác parser của `error_triage.html` (đủ 6 lệnh chuẩn, giới hạn `≤ 30` dòng, quy tắc sinh ID động `30000 + row` sau `split`, phát hiện trùng frame khi `merge`; hỗ trợ cờ `--allow-add-label` cho lệnh đề xuất thứ 7).
   - Tự động liệt kê **`10` episode FP giàu điểm LiDAR (`≥ 50` điểm)** mà cả `v1` và `v2` cùng phát hiện đồng thuận (`IoU ≥ 0,5`) làm danh sách ứng viên `add_label` (bao gồm 2 ca trong mẫu `05-fp-P20128-12` và `05-fp-P20027-10`).
   - Xuất báo cáo HTML tổng hợp sạch (`local/triage_radar_report.html`): **0 ảnh và 0 tọa độ hộp dữ liệu VinFast**.

## Con số đo hiệu quả trước / sau (chạy trực tiếp trên `student_pack/`)

| Chỉ tiêu đo | Trước (thủ công / v1.0) | Sau (Triage Radar v2.0) |
| --- | --- | --- |
| Số ca mẫu `NHOM28` cần mở kiểm mắt sâu BEV | `40/40 (100,0%)` thủ công (`7/40` ở v1.0) | **`2/40 (5,0%)`** (`38/40 = 95,0%` độ tin cậy cao; `709/1009 = 70,3%` toàn tập) |
| Độ khớp sàng lọc tự động với `ket-qua/triage.json` (`40/40`) | `29/40 (72,5%)` (bản v1.0) | **`40/40 (100,0%)`** (quy tắc hình học/động học tổng quát, 0 hardcode ID) |
| Thời gian quét toàn bộ 5 sequence (`1009` episode, `1763` track) | ~45 phút kiểm tay toàn tập | **`2,00 giây`** |
| Kiểm định cú pháp & ID động `ket-qua/fixes.csv` | Rà tay dễ sót ID sau `split`/`merge` | **`30/30` dòng, `0` lỗi** |

## Giới hạn (chưa làm được)

- Chạy ở dạng CLI và báo cáo HTML độc lập trên gói CSV/JSON của `student_pack/`, chưa đóng gói thành plugin nhúng trực tiếp vào giao diện web CVAT.
- Vai trò là công cụ **sàng lọc tăng tốc và kiểm chéo**, không thay thế hoàn toàn bước xác minh bằng mắt trong BEV trên các ca biên hoặc ca thiếu chứng cứ cảm biến.
