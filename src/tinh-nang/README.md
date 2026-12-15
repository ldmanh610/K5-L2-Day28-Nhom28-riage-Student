# Triage Radar v4.0 · Nền tảng Kiểm định, Sàng lọc & MLOps Gate Day 28 (+6đ) — Nhóm 28 (`NHOM28`)

Công cụ Python gọn nhẹ ([triage_radar.py](triage_radar.py)) chỉ dùng thư viện chuẩn Python + `numpy` + `evalkit` (không cần cài thêm gói ngoài `requirements.txt`), hiện thực hóa **5/6 tính năng CVAT** đề xuất trong [ket-qua/cvat_features.md](../../ket-qua/cvat_features.md), đồng thời tích hợp trọn bộ kiến trúc **MLOps & Data-Centric Audit v4.0** tổng hợp từ hành trình 28 ngày lab (Day 06, 09, 10, 16–20, 23–28) kèm bộ kiểm thử tự động ([test_triage_radar.py](test_triage_radar.py)).

## Cách chạy (≤ 5 dòng, chạy từ thư mục gốc repo)

```sh
python src/tinh-nang/triage_radar.py --group NHOM28 --fixes ket-qua/fixes.csv --triage ket-qua/triage.json --stress-test --out local/triage_radar_report.html
python -m pytest -q tests src/tinh-nang/test_triage_radar.py
```

*(Tùy chọn: thêm `--allow-add-label` để kiểm định cú pháp lệnh đề xuất `add_label` của Tính năng #6.)*

## Các tầng chức năng v1.0 → v4.0 đã chạy thật trên `student_pack/`

1. **Sàng lọc 5/6 tính năng CVAT (v1.0–v2.0):**
   - PRC đa bước `±3` frame (`9/9` frame `seq_03` f22–30, `Δt = 999–1001 ms`, `7,6% → 92,4%`); SNS bản đồ `43/300` frame có kiểm góc phương vị từng hộp; LBL độc lập `v2` (`15` cặp nhãn chồng `IoU ≥ 0,70`, `8` nhãn ma ngoài cung SNS, `39` nhảy ngang bù ego `> 2,5 m`, `178` size, `104` yaw, `14` cls); Recall trọng số `(1,1,2,2,3)` (`83,5% → 76,3%`, `−7,3 đ%`) + IDSW theo class (`49 → 94`, liền kề `27 → 51`); kiểm định `fixes.csv` (`30/30`, `0` lỗi) + `10` ứng viên `add_label`.
2. **Định lượng tác động & tối ưu ngân sách (v3.0 — học từ Day 24, 25, 27):**
   - **Fix-Impact Simulator:** áp thử `30` dòng `fixes.csv` trong RAM lên `v1` & `v2`: Recall `v1 +0,56 đ%` vs `v2 +0,53 đ%` (đối xứng), khoảng cách `v2 − v1` ổn định `−3,59 → −3,62 đ%`, giảm `25` episode lỗi `v2` (`1009 → 984`).
   - **CUSUM Changepoint:** chuẩn hóa trên `sequence_02` đạt **`0` cờ giả**, khoanh `5` đoạn suy giảm.
   - **Budget-Aware Top-30 Ranker:** xếp hạng `134` ứng viên bất thường nhãn độc lập `v2`, đạt **`315` frame tác động / `30` thao tác**.
3. **MLOps Release-Gate, Active Learning, IAA & Stress-Test (v4.0 — học từ Day 06, 09, 10, 12, 16–20, 23, 26):**
   - **Release-Gate & Privacy Manifest (`local/release_manifest.json`):** tự đánh giá 5 cổng cứng từ `decision.md` → chốt **`HOLD (2/5 cổng đạt)`** (trượt G1 Class 5, G2 IDSW liền kề `51 > 30`, G3 Weighted Recall; đạt G4 `fixes.csv` `0` lỗi & G5 **`0` rò rỉ bảo mật**), sinh manifest **SHA-256 cho `18` tệp hồ sơ**.
   - **Closed-Loop Active Learning Queue (`local/active_learning_queue.json`):** khai thác tự động **`363` ca MDL giàu điểm** cho vòng huấn luyện `v3` (`96` ca **P0 Class 5 VRU**, `25` ca **P1 Class 3 co kích thước**, `73` ca **P1 Class 4 VRU**, `169` ca P2 xe con/tải).
   - **Team IAA & Disagreement Audit:** tính **Cohen's κ** và ma trận nhầm lẫn `4×4` (Radar v4.0 vs `ket-qua/triage.json`: **`40/40 = 100,0%`**, **`κ = 1,0000`**, `0` bất đồng).
   - **Synthetic Stress-Test (`--stress-test`):** tự cấy `5` kịch bản lỗi tổng hợp (`+2` frame shift `Δt=+2000 ms`, mất cung `90°`, nhãn chồng `IoU ~ 0,96`, nhãn ma ngoài cung, nhảy ngang `3,6 m`) → **`5/5` kịch bản PASS**.

## Con số đo hiệu quả trước / sau (chạy trực tiếp trên `student_pack/`)

| Chỉ tiêu đo | Trước (thủ công / v1.0) | Sau (**Triage Radar v4.0**) |
| --- | --- | --- |
| Số ca mẫu `NHOM28` cần soi sâu BEV | `40/40 (100,0%)` thủ công (`7/40` ở v1.0) | **`2/40 (5,0%)`** (`38/40 = 95,0%` tin cậy cao; `709/1009 = 70,3%` toàn tập) |
| IAA với `ket-qua/triage.json` (`40/40`) | `29/40 (72,5%)` (v1.0) | **`40/40 (100,0%)` · Cohen's κ = `1,0000`** (`0` hardcode ID) |
| Thời gian quét + mô phỏng + Gate + Stress-Test | ~45 phút kiểm tay | **`~4 giây`** |
| Chứng minh sửa nhãn trung thực (`fixes.csv`) | Rà tay dễ sót ID động | **`30/30` (`0` lỗi); `v1 +0,56 đ%` vs `v2 +0,53 đ%` (đối xứng)** |
| Phán quyết cổng phát hành & Khai thác mẫu retrain | Đọc tay & chọn mẫu thủ công | **Release-Gate `HOLD (2/5)` · SHA-256 `18` tệp · `363` ca Active Learning** |
| Kiểm thử tự động (`pytest`) | `9` test gốc `evalkit` | **`18/18` test xanh (`9` gốc + `9` test v4.0 & Stress-Test `5/5`)** |

## Giới hạn (chưa làm được)

- Chạy ở dạng CLI/HTML độc lập đọc CSV/JSON của `student_pack/`, chưa đóng gói thành extension nhúng trực tiếp vào giao diện web CVAT.
- Vai trò là nền tảng **sàng lọc, kiểm định, mô phỏng và cổng phát hành tự động**, vẫn kết hợp bước xác minh mắt trong BEV trên các ca biên.
