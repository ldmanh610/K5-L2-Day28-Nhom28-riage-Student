# Triage Radar v3.0 · Công cụ nâng cao Day 28 (+6đ) — Nhóm 28 (`NHOM28`)

Công cụ Python gọn nhẹ ([triage_radar.py](triage_radar.py)) chỉ dùng thư viện chuẩn Python + `numpy` + `evalkit` (không cần cài thêm gói ngoài `requirements.txt`), hiện thực hóa trực tiếp **5/6 tính năng CVAT** đề xuất trong [ket-qua/cvat_features.md](../../ket-qua/cvat_features.md), bổ sung **3 nâng cấp kiểm định định lượng** rút ra từ Day 23–27 (`Fix-Impact Simulator`, `Budget-Aware Top-30 Ranker`, `CUSUM + ±3 frame shift`) và đi kèm bộ kiểm thử tự động ([test_triage_radar.py](test_triage_radar.py)).

## Cách chạy (≤ 5 dòng, chạy từ thư mục gốc repo)

```sh
python src/tinh-nang/triage_radar.py --group NHOM28 --out local/triage_radar_report.html
python src/tinh-nang/triage_radar.py --group NHOM28 --fixes ket-qua/fixes.csv --triage ket-qua/triage.json --out local/triage_radar_report.html
python -m pytest -q tests src/tinh-nang/test_triage_radar.py
```

*(Tùy chọn thử nghiệm tính năng #6: thêm cờ `--allow-add-label` để kiểm định cú pháp lệnh đề xuất `add_label`.)*

## 7 nhóm chức năng đã hiện thực trên `student_pack/`

1. **Quét lệch đồng bộ đa bước (`PRC`, Tính năng #1) & Điểm đổi CUSUM:**
   - Thử dịch frame đa bước `df ∈ {−3..+3}` quanh khoảng đứt dữ liệu và ước lượng độ trễ thời gian thực `Δt` từ `ego.json`: phát hiện tự động `9/9` frame lệch đồng bộ ở `sequence_03` (`f=22–30`, `df=+1`, `Δt = 999–1001 ms`), nâng tỷ lệ khớp từ `9/118 (7,6%)` lên `109/118 (92,4%)`.
   - Bộ phát hiện điểm đổi **CUSUM** trên chuỗi tỷ lệ khớp theo frame, hiệu chỉnh trên `sequence_02` sạch đạt **`0` cờ giả trên baseline** và khoanh vùng `5` đoạn suy giảm trên các sequence lỗi.
2. **Bản đồ mất cung góc cảm biến (`SNS`, Tính năng #2):**
   - Phát hiện tự động `43/300` frame mất cung góc LiDAR kèm **kiểm tra góc phương vị từng hộp** để tách xe trong cung mất tín hiệu (`SNS`) khỏi hộp nhãn ma ngoài cung (`LBL`), đồng thời bắt đổi ID sau chuỗi `≥ 3` frame che khuất `0` điểm.
3. **Kiểm định sức khỏe track nhãn độc lập (`LBL`, Tính năng #3 — không nhìn dự đoán `v2`):**
   - Quét toàn bộ `1763` track nhãn: `178` nhảy kích thước (`> 1,35×`), `104` lật hướng (`> 90°`), `14` bất thường class, **`15` cặp track nhãn chồng khít** (`IoU ≥ 0,70`), **`8` hộp nhãn ma** (`0` điểm `< 35 m` ngoài cung SNS) và **`39` bước nhảy ngang bù ego** (`> 2,5 m` vuông góc hướng xe).
4. **Recall có trọng số an toàn & lát Class 5 (Tính năng #4 & #5):**
   - Xuất song song Recall thường (`83,4% → 79,8%`, `−3,6 đ%`), **Recall trọng số `(1,1,2,2,3)`** (`83,5% [7797/9335] → 76,3% [7118/9335]`, `−7,3 đ%`), kiểm độ nhạy `(1,1,1,2,2)` (`−5,4 đ%`) và **IDSW theo class** (`49 → 94`, liền kề `27 → 51`).
5. **Kiểm định cứng `fixes.csv` & Ứng viên `add_label` (Tính năng #6):**
   - Khớp parser `error_triage.html` (`30/30` dòng, `0` lỗi, hỗ trợ cờ `--allow-add-label`) và tự liệt kê **`10` ứng viên vật thật thiếu nhãn** (`FP ≥ 50` điểm có `v1/v2` đồng thuận).
6. **Mô phỏng tác động Trước / Sau `fixes.csv` (`Fix-Impact Simulator`):**
   - Áp thử `30` thao tác trong RAM lên bản sao `labels` (không sửa dữ liệu gốc), chạy lại `evalkit` trên **cả `v1` và `v2`**: tổng hộp nhãn `6816 → 6766`, Recall `v1` tăng **`83,38% → 83,93% (+0,56 đ%)`**, Recall `v2` tăng **`79,78% → 80,31% (+0,53 đ%)`**, khoảng cách hồi quy `(v2 − v1)` giữ nguyên ổn định **`−3,59 → −3,62 đ%`**, tổng episode lỗi `v2` giảm **`1009 → 984 (−25 episode)`** → chứng minh định lượng sửa nhãn trung thực không thiên vị mô hình.
7. **Xếp hạng ngân sách Top-30 độc lập `v2` (`Budget-Aware Top-30 Ranker`):**
   - Xếp hạng `134` ứng viên bất thường nhãn hoàn toàn độc lập dự đoán `v2` theo số frame cải thiện trên 1 dòng CSV (`frames_per_op`), tối ưu tới **`315` frame tác động trong đúng 30 thao tác**.

## Con số đo hiệu quả trước / sau (chạy trực tiếp trên `student_pack/`)

| Chỉ tiêu đo | Trước (thủ công / v1.0) | Sau (**Triage Radar v3.0**) |
| --- | --- | --- |
| Số ca mẫu `NHOM28` cần soi sâu BEV | `40/40 (100,0%)` thủ công (`7/40` ở v1.0) | **`2/40 (5,0%)`** (`38/40 = 95,0%` tin cậy cao; `709/1009 = 70,3%` toàn tập) |
| Độ khớp sàng lọc tự động với `ket-qua/triage.json` (`40/40`) | `29/40 (72,5%)` (bản v1.0) | **`40/40 (100,0%)`** (quy tắc tổng quát, `0` hardcode ID) |
| Thời gian quét + mô phỏng toàn bộ 5 sequence | ~45 phút kiểm tay | **`~5,2 giây`** (đủ cả 2 lượt chạy `evalkit` trước/sau `fixes.csv`) |
| Kiểm định `ket-qua/fixes.csv` & chứng minh trung thực | Rà tay dễ sót ID động | **`30/30` dòng (`0` lỗi); `v1 +0,56 đ%` vs `v2 +0,53 đ%` (đối xứng)** |
| Kiểm thử tự động (`pytest`) | `9` test gốc `evalkit` | **`14` test xanh (`9` gốc + `5` test riêng `triage_radar.py`, `0` cờ giả CUSUM trên `seq_02`)** |

## Giới hạn (chưa làm được)

- Chạy ở dạng CLI/HTML độc lập đọc CSV/JSON của `student_pack/`, chưa đóng gói thành extension nhúng trực tiếp vào giao diện web CVAT.
- Vai trò là công cụ **sàng lọc, kiểm định và mô phỏng tác động**, không thay thế hoàn toàn bước xác minh bằng mắt trong BEV trên các ca biên.
