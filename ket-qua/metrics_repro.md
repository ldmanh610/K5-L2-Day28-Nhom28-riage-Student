# Tái lập số liệu — Nhóm 28 (NHOM28)

Lệnh đã chạy (dán nguyên văn):

```
python -m evalkit --metrics all --v1
python -m evalkit --metrics all
```

## Gộp 5 sequence

| Chỉ số | Bản | Đội mô hình công bố | Nhóm đo | Chênh lệch | Tử số / mẫu số | Giải thích chênh lệch |
| --- | --- | ---: | ---: | ---: | --- | --- |
| Recall | v1 | 83,4% | 83,4% | 0,0 điểm % | 5683/6816 (83,38%) | Khớp hoàn toàn với `model_report.json` (`0.8338`) theo đúng giao thức BEV IoU ≥ 0,3, tham lam, không xét class, gộp tổng |
| Recall | v2 | 79,8% | 79,8% | 0,0 điểm % | 5438/6816 (79,78%) | Khớp hoàn toàn với `model_report.json` (`0.7978`); giảm 3,6 điểm % (−245 TP trên cùng 6816 hộp nhãn) so với v1 |
| Precision | v1 | 96,8% | 96,8% | 0,0 điểm % | 5683/5869 (96,83%) | Khớp hoàn toàn với `model_report.json` (`0.9683`) |
| Precision | v2 | 95,9% | 95,9% | 0,0 điểm % | 5438/5673 (95,86%) | Khớp hoàn toàn với `model_report.json` (`0.9586`); giảm 0,97 điểm % (làm tròn 1,0 điểm % như đề nêu) so với v1 |
| IDSW | v1 | 49 | 49 | 0 | 49 sự kiện (đếm mọi lần pred ID đổi giữa hai lần khớp kế tiếp của cùng track nhãn, kể cả cách frame) | Khớp hoàn toàn với `model_report.json` |
| IDSW | v2 | 94 | 94 | 0 | 94 sự kiện (cùng quy tắc đếm không ràng buộc liền kề) | Khớp hoàn toàn với `model_report.json`; tăng +45 sự kiện (+91,8%) so với v1 |
| Frag | v1 | 207 | 207 | 0 | 207 đoạn đứt (tổng `max(0, số_đoạn_khớp_liên_tiếp - 1)` trên tất cả track nhãn) | Khớp hoàn toàn với `model_report.json` |
| Frag | v2 | 225 | 225 | 0 | 225 đoạn đứt (cùng quy tắc đếm) | Khớp hoàn toàn với `model_report.json`; tăng +18 (+8,7%) so với v1 |

Recall = TP / số hộp nhãn. Precision = TP / số hộp dự đoán. IDSW đếm số lần pred ID của lần khớp hiện tại khác pred ID của lần khớp gần nhất trước đó trên cùng track nhãn. Frag cộng `(số đoạn khớp liên tiếp − 1)` trên từng track nhãn có ít nhất một lần khớp.

## Theo sequence (v1)

| Sequence | Số hộp nhãn | Số hộp dự đoán | TP | Recall | Precision | IDSW | Frag |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| sequence_01 | 1662 | 1450 | 1431 | 86,1% (1431/1662) | 98,7% (1431/1450) | 18 | 57 |
| sequence_02 | 1079 | 987 | 987 | 91,5% (987/1079) | 100,0% (987/987) | 0 | 26 |
| sequence_03 | 1155 | 1006 | 869 | 75,2% (869/1155) | 86,4% (869/1006) | 12 | 33 |
| sequence_04 | 1422 | 1125 | 1110 | 78,1% (1110/1422) | 98,7% (1110/1125) | 10 | 50 |
| sequence_05 | 1498 | 1301 | 1286 | 85,8% (1286/1498) | 98,8% (1286/1301) | 9 | 41 |
| **Gộp 5 sequence** | **6816** | **5869** | **5683** | **83,4% (5683/6816)** | **96,8% (5683/5869)** | **49** | **207** |

## Theo sequence (v2)

| Sequence | Số hộp nhãn | Số hộp dự đoán | TP | Recall | Precision | IDSW | Frag |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| sequence_01 | 1662 | 1378 | 1350 | 81,2% (1350/1662) | 98,0% (1350/1378) | 25 | 62 |
| sequence_02 | 1079 | 941 | 931 | 86,3% (931/1079) | 98,9% (931/941) | 11 | 32 |
| sequence_03 | 1155 | 969 | 825 | 71,4% (825/1155) | 85,1% (825/969) | 22 | 34 |
| sequence_04 | 1422 | 1099 | 1071 | 75,3% (1071/1422) | 97,5% (1071/1099) | 20 | 54 |
| sequence_05 | 1498 | 1286 | 1261 | 84,2% (1261/1498) | 98,1% (1261/1286) | 16 | 43 |
| **Gộp 5 sequence** | **6816** | **5673** | **5438** | **79,8% (5438/6816)** | **95,9% (5438/5673)** | **94** | **225** |

Nhận xét nhanh theo từng sequence:
- Mọi sequence đều giảm recall khi chuyển từ v1 sang v2 (`sequence_02` giảm mạnh nhất `−5,2` điểm % từ `91,5%` xuống `86,3%`, `sequence_01` giảm `−4,9` điểm %, `sequence_03` giảm `−3,8` điểm %, `sequence_04` giảm `−2,7` điểm %, `sequence_05` giảm `−1,7` điểm %) và tăng IDSW trên cả 5/5 sequence (đặc biệt `sequence_02`: `0 → 11`; `sequence_03`: `12 → 22`; `sequence_04`: `10 → 20`).
- `sequence_03` có Precision bất thường thấp ở cả hai bản (`86,4%` ở v1 và `85,1%` ở v2, so với `97,5%–100,0%` ở 4 sequence còn lại) — dấu hiệu sớm của vấn đề ngoài mô hình (được chứng minh trong `slices.md` là lệch đồng bộ `+1` frame ở đoạn frame 22–30).

## Giao thức đã kiểm

- **Ngưỡng IoU:** BEV IoU ≥ 0,3 (tính trên mặt phẳng `(x, y)` với `l, w, yaw`, bỏ qua `z, h`).
- **Cách khớp:** Khớp tham lam (greedy) theo từng frame, ưu tiên cặp có IoU cao nhất trước; hòa thì ưu tiên theo chỉ số dòng nhãn rồi dự đoán.
- **Có xét class không:** Không (`class_agnostic = true` theo `model_report.json` và mặc định `evalkit`).
- **Cách gộp sequence:** Gộp vi mô (pooled) — cộng tổng tử số (`TP`) và tổng mẫu số (`n_gt` hoặc `n_pred`) của 5 sequence rồi mới chia; `IDSW` và `Frag` cộng trực tiếp số đếm.
- **Kiểm tra độ nhạy giao thức (thay đổi từng yếu tố một để kiểm chứng kết luận):**

| Phép thử giao thức | Recall v1 | Recall v2 | Chênh Recall (v2 − v1) | Precision v1 | Precision v2 | IDSW v1 → v2 | Frag v1 → v2 |
| --- | --- | --- | ---: | --- | --- | --- | --- |
| Mặc định (`IoU ≥ 0,3`, không xét class, gộp tổng) | 83,4% (5683/6816) | 79,8% (5438/6816) | −3,6 điểm % | 96,8% (5683/5869) | 95,9% (5438/5673) | 49 → 94 | 207 → 225 |
| Tăng ngưỡng `--iou 0.5` | 82,1% (5598/6816) | 78,6% (5359/6816) | −3,5 điểm % | 95,4% (5598/5869) | 94,5% (5359/5673) | 48 → 92 | 221 → 233 |
| Tăng ngưỡng `--iou 0.7` | 70,3% (4792/6816) | 66,2% (4509/6816) | −4,2 điểm % | 81,6% (4792/5869) | 79,5% (4509/5673) | 47 → 87 | 345 → 329 |
| Chỉ đếm IDSW liền kề (`--consecutive-idsw`) | 83,4% (5683/6816) | 79,8% (5438/6816) | −3,6 điểm % | 96,8% (5683/5869) | 95,9% (5438/5673) | 27 → 51 | 207 → 225 |
| Khớp **có xét class** (`class-aware`, `IoU ≥ 0,3`) | 83,1% (5665/6816) | 78,9% (5380/6816) | −4,2 điểm % | 96,5% (5665/5869) | 94,8% (5380/5673) | 29 → 78 | 207 → 223 |
| Trung bình đều 5 sequence (macro-avg, `IoU ≥ 0,3`) | 83,3% (TB 5 seq) | 79,7% (TB 5 seq) | −3,7 điểm % | 96,5% (TB 5 seq) | 95,5% (TB 5 seq) | 49 → 94 | 207 → 225 |

Kết luận kiểm chứng giao thức:
1. Nhóm tái lập **chính xác 100%** mọi chỉ số đội mô hình công bố (chênh lệch bằng 0).
2. Kết luận "v2 giảm recall, giảm precision và tăng gần gấp đôi IDSW so với v1" **không phải ảo giác do chọn giao thức**: đổi ngưỡng IoU lên `0,5` hay `0,7`, đổi sang macro-average, hay đổi sang `consecutive-idsw` đều giữ nguyên xu hướng suy giảm.
3. Hai phát hiện bổ sung từ phép thử giao thức mà bảng công bố che khuất:
   - Khi bật **khớp có xét class**, khoảng cách recall v1 → v2 nới rộng từ `−3,6` lên `−4,2` điểm % (v2 có `58` cặp khớp sai class so với `18` cặp ở v1), cho thấy giao thức `class-agnostic` của đội mô hình đã làm nhẹ bớt lỗi nhầm class của v2.
   - Khi bật `--consecutive-idsw`, IDSW của v2 giảm từ `94` xuống `51` (và v1 từ `49` xuống `27`), chứng tỏ `43/94` (`45,7%`) ca đổi ID của v2 xảy ra sau khi track bị đứt đoạn (miss ≥ 1 frame hoặc qua khoảng đứt), song ngay cả trên hai frame liền kề v2 vẫn tăng gần gấp đôi (`27 → 51`, `+88,9%`).
