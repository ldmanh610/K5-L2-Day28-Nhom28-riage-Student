# Báo cáo gửi đội mô hình — Nhóm 28 (NHOM28)

Một trang. Chỉ ghi số tổng hợp; không dán ảnh, nhãn hay số liệu từng hộp của dữ liệu VinFast.

## Kết luận ngắn (2 câu)

Tái lập chính xác số công bố: recall gộp giảm `83,4% (5683/6816)` → `79,8% (5438/6816)` (−3,6 điểm %, −245 TP), IDSW tăng `49 → 94`. Phân tích mẫu 40 episode cho thấy `42,5%` lỗi thuộc MDL — trong đó hồi quy Class 5 (người đi bộ) là phát hiện nghiêm trọng nhất: recall `84,5% → 44,3%` và chiếm `85,7%` tổng TP mất.

## Suy giảm recall và phân loại nguyên nhân

Recall gộp v1 = `83,4%` (5683/6816 hộp nhãn), v2 = `79,8%` (5438/6816). Chênh lệch = `−3,6` điểm phần trăm (`−245` TP). IDSW `49 → 94` (+91,8%), Frag `207 → 225`.

| Nguyên nhân | Số episode trong mẫu v2 | Số đã phân loại dùng làm mẫu số |
| --- | --- | --- |
| MDL | 17/40 (42,5%) | 40/40 |
| LBL | 13/40 (32,5%) | 40/40 |
| SNS | 6/40 (15,0%) | 40/40 |
| PRC | 4/40 (10,0%) | 40/40 |

Quy phần suy giảm recall cho từng nguyên nhân: **chưa đủ chứng cứ để quy phần chính xác**, vì mẫu 40 là mẫu phân tầng theo mã nhóm chứ không phải census toàn bộ `1378` hộp FN của v2. Bằng chứng mạnh nhất hiện có: trên cùng tập hộp nhãn, Class 5 mất `210/245 (85,7%)` tổng TP suy giảm (`slices.md`), và lát sạch `≤20 m & ≥20 điểm & ngoài gap` vẫn cho v2 thua v1 `−6,5 điểm %` (`97,2% (1219/1254)` → `90,7% (1137/1254)`) — tức phần lớn suy giảm là MDL thật, không phải nhãn/cảm biến/quy trình. Phần còn lại (LBL/SNS/PRC) ảnh hưởng chủ yếu các đoạn cụ thể đã chỉ ra (mất cung góc, khoảng đứt) chứ không giải thích được sụt Class 5 ở mọi điều kiện đủ điểm.

## Căn cứ sửa nhãn

`ket-qua/fixes.csv` gồm **30/30 thao tác** (đúng giới hạn, đã kiểm cú pháp & ID động khớp parser `error_triage.html`, `0` lỗi): **`delete_label` ×10** (dòng `#1–9` nhãn ma `0` điểm LiDAR ở khoảng gần gồm `#4` `seq_04-L1201` f8–12 `0` điểm trong khi cùng cung góc có `99–175` điểm, và dòng `#19` `seq_01-L1350` f39–43 xóa track chồng khít `L1339` cách `0,04–0,18 m`), **`set_size` ×6** (dòng `#10–15` chuẩn hóa kích thước xe con bị phình phi lý `> 5,0 m` về trung vị ổn định của chính track, gồm `#12` `seq_04-L1351`), **`set_class` ×3** (dòng `#16–18` sửa class sai so với kích thước vật lý sedan), **`merge` ×1** (dòng `#20` gộp cặp track đứt đoạn `seq_01` `L1225+L1233`), **`split` ×1** (dòng `#21` tách track nhảy đối tượng `seq_04-L1330` tại f28) và **`set_yaw` ×9** (dòng `#22–30` sửa góc hướng lật `~180°` ngược vector vận tốc trên `seq_01-L1244` f23–27 và `seq_04-L1378` f45–48). Nhóm còn ghi nhận **2 ca thiếu nhãn trên vật thật** (`05-fp-P20128-12` f12,14,15 ~1023 điểm; `05-fp-P20027-10` f10–14 ~1117–4122 điểm) nhưng `fixes.csv` chưa có op `add_label` → khuyến nghị đội gán nhãn bổ sung thủ công trên CVAT.

## Phát hiện

| # | Nguyên nhân gốc | Bằng chứng (số) | Khuyến nghị | Ưu tiên |
| --- | --- | --- | --- | --- |
| 1 | MDL — hồi quy Class 5 | Recall `84,5% (441/522)` → `44,3% (231/522)`; `10–25 m` sụt `−72,6đ%` (`92,0%→19,4%`); `≥20 điểm` vẫn sụt `−60,0đ%` | Rà lại head/anchor cho đối tượng nhỏ VRU trước khi release v2 | Rất cao |
| 2 | MDL — kích thước xe lớn | Nhãn `l≈12,0 m` ổn định nhưng v2 co còn `7,3–7,7 m` (IoU `0,51–0,63`) trên `seq_02-L1140`, `seq_03-L1363` | Kiểm tra nhánh ước lượng kích thước của v2 cho cls 3 | Cao |
| 3 | PRC — lệch frame sau gap | `seq_03` f22–30 recall `7,6% (9/118)` cả hai bản; dịch `preds[f+1]` khớp `92,4% (109/118)`; và đổi ID đồng loạt ngay tại gap `seq_03` f4→f5 (`dt=13500 ms`) | Chuẩn hóa bù ego/timestamp quanh khoảng đứt dữ liệu | Cao |
| 4 | SNS — mất cung góc | `43/300` frame 0-điểm theo đợt: `seq_01` f44–49, `seq_03` f38–51, `seq_04` f10–24 (`97,3%` hộp cung `0–120°` = 0 điểm), `seq_05` f44–49 | Giám sát coverage LiDAR; đánh dấu đoạn mất cung trong pipeline | Cao |
| 5 | LBL — nhãn ma/trùng/thiếu | `L1201` 0 điểm/4 m suốt 5 frame; `L1471`/`L1490` chồng `0,03–0,09 m`; `P20027`/`P20128` vật thật thiếu nhãn (1023–4122 điểm) | Dọn nhãn ma, gộp trùng; bổ sung `add_label` vào `fixes.csv` | Trung bình |

## Recall có trọng số theo class

Trọng số dương theo mức nghiêm trọng an toàn: Class 1 = 1 (xe con, n=4597), Class 2 = 1 (van/tải nhỏ, n=222), Class 3 = 2 (buýt/tải lớn, n=155), Class 4 = 2 (xe 2 bánh VRU, n=1320), Class 5 = 3 (người đi bộ VRU, n=522); tổng mẫu số trọng số = 9335. Cùng bộ trọng số cho v1 và v2.

| Phiên bản | Tổng trọng số hộp nhãn đã khớp | Tổng trọng số mọi hộp nhãn | Recall có trọng số |
| --- | --- | --- | --- |
| v1 | 7797 | 9335 | 83,5% |
| v2 | 7118 | 9335 | 76,3% |

So với recall thường, mức chênh lệch v1 → v2 **tăng gấp đôi**: `−3,6` → `−7,3` điểm %; riêng Class 5 chiếm `630/679 (92,8%)` tổng mất trọng số. Kiểm độ nhạy với bộ tối giản `(1,1,1,2,2)`: `83,5% (7231/8658)` → `78,1% (6762/8658)` (−5,4 điểm %) — kết luận không đổi. IDSW báo riêng: `49 → 94` (+91,8%; Class 1 `39→66`, Class 4 `2→11`, Class 5 `0→7`); liền kề `27 → 51` (+88,9%).

## Quyết định: Hold (mô hình v2) & Rework (nhãn và quy trình) — điều kiện mở lại

- **Mô hình v2: Hold** — recall/precision/IDSW đều suy giảm có bằng chứng; chưa release. Điều kiện mở lại: weighted recall trên lát Class 5 `≥20` điểm ≥ mức v1, và IDSW liền kề ≤ 30.
- **Nhãn sequence (theo `fixes.csv` + phân loại):** Rework — áp 30 thao tác sửa có bằng chứng LiDAR; các đoạn mất cung SNS và lệch frame PRC cần xử lý ở tầng dữ liệu/quy trình trước khi đánh giá lại.
- **Quy trình:** Rework — chuẩn hóa timestamp/ego quanh khoảng đứt; bổ sung op `add_label` cho `fixes.csv`.

Chi tiết trong `ket-qua/decision.md`.
