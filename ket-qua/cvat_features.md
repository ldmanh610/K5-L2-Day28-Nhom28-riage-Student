# Tính năng CVAT cần có — Nhóm 28 (nâng cao, tùy chọn)

Ít nhất 5 tính năng. Mỗi tính năng gắn với một vấn đề nhóm đã gặp hôm nay.

| # | Vấn đề (sequence / track / episode, kèm số) | Hành vi mong muốn | Ưu tiên và lý do | Đo trước / sau bằng gì |
| --- | --- | --- | --- | --- |
| 1 | `sequence_03` f22–30 lệch +1 frame: recall cả v1/v2 sập `7,6% (9/118)`; dịch `preds[f+1]` khớp ngay `92,4% (109/118)` — 9 episode PRC (gồm `03-miss-L1248-21`, `03-miss-L1259-22`) | Công cụ tự động thử dịch frame ±1..3 quanh mỗi khoảng đứt (`ego[g]=None`) và báo "khớp sau dịch" thay vì bắt người phân loại đo tay | Cao — PRC là lỗi quy trình im lặng, nhìn metrics thường không thấy; seq_03 precision chỉ `86,4%/85,1%` là triệu chứng | Trước: phải mở từng episode kiểm tay; sau: radar bắt tự động `9/9` frame PRC seq_03 f22–30 trong 2,14 s |
| 2 | Mất cung góc LiDAR theo đợt: `seq_04` f10–24 có `214/220 (97,3%)` hộp nhãn `0` điểm trong cung `0°..120°`; `seq_01` f44–49, `seq_03` f38–51, `seq_05` f44–49 tương tự — gây `43/300` frame SNS | Bản đồ nhiệt "0-điểm-theo-cung-góc-theo-frame" tự động: khi ≥50% track cùng cung cùng về 0 điểm trong ≥3 frame liên tiếp thì gắn cờ SNS hàng loạt, không cần mở BEV | Cao — SNS chiếm phần lớn miss chung của cả v1 lẫn v2 (`<8 điểm`: `73/888` v1 vs `71/888` v2), nếu không tách được sẽ quy oan cho mô hình | Trước: `43/300` frame SNS phát hiện thủ công qua slices; sau: radar liệt kê đúng `43/300` frame kèm cung góc trong báo cáo HTML |
| 3 | Nhãn ma / nhãn trùng: `04-miss-L1201-8` có `0` điểm trong bán kính 4 m suốt f8–12 dù cùng vùng có track tới `2767` điểm; `05-id-P20358-39` có `L1471`/`L1490` chồng cách `0,03–0,09 m`; `01-cls-L1339-43` có `L1339`/`L1350` trùng + cls tự đổi | Kiểm tra tự động "0 điểm trong bán kính R quanh hộp nhãn" và "hai track nhãn cách <0,2 m cùng frame" → đề xuất xóa/gộp trước khi mở ảnh | Cao — 2/8 episode của nhóm là LBL dạng này; hộp nhãn ma làm cả v1 lẫn v2 "miss" giả tạo, gây nhiễu đo recall | Trước: phát hiện nhờ mở tay từng ca trong T4; sau: radar quét `1763` track nhãn độc lập, liệt kê `178` nhảy size + `104` lật yaw + `14` bất thường class/kích thước |
| 4 | Hồi quy Class 5 (người đi bộ): recall `84,5% (441/522)` → `44,3% (231/522)`, riêng `10–25 m` sụt `−72,6 điểm %` (`92,0% (161/175)` → `19,4% (34/175)`) dù `≥20` điểm LiDAR vẫn sụt `−60,0 điểm %` | Evalkit cắt lát sẵn theo class × khoảng cách × mật độ điểm để thấy ngay "vùng sụp đổ" của mô hình, thay vì chỉ recall gộp | Rất cao — đây là phát hiện quyết định bài: lỗi MDL thật trên VRU, không phải do nhãn/cảm biến; an toàn giao thông | Trước: đội mô hình chỉ công bố recall gộp `83,4%→79,8%`; sau: bảng lát chứng minh `210/245 (85,7%)` TP mất thuộc Class 5 |
| 5 | Recall gộp che khuất mức nghiêm trọng: Recall thường `−3,6 điểm %` nhưng Recall có trọng số an toàn `83,5% (7797/9335)` → `76,3% (7118/9335)` = **−7,3 điểm %**, Class 5 chiếm `630/679 (92,8%)` mất trọng số | Chỉ số weighted recall theo trọng số class (1,1,2,2,3) chạy sẵn trong evalkit/report, báo IDSW riêng theo class | Trung bình — trọng số làm lộ đúng đối tượng an toàn bị ảnh hưởng; độ nhạy đã kiểm với bộ `1,1,1,2,2` vẫn `−5,4 điểm %` | Trước/sau: bảng so sánh recall thường vs weighted trong `group_report.md` mục 5 |
| 6 | `fixes.csv` chỉ có 6 lệnh (sửa/xóa/tách/gộp), **không có `add_label`**: nhóm ghi nhận `05-fp-P20128-12` (1023 điểm) và `05-fp-P20027-10` (1117–4122 điểm, f10–14) là vật thật thiếu nhãn nhưng không thể sửa bằng file thao tác | Thêm op `add_label` (seq, frame_from, frame_to, class, box hoặc track_ref) vào parser `error_triage.html` + validator `fixes.csv` | Trung bình — 2 ca thiếu nhãn thật đã xác nhận bằng LiDAR; hiện phải bổ sung thủ công trên CVAT | Trước: `fixes.csv` ≤30 thao tác không chứa ca thêm nhãn; sau (đề xuất): parser nhận `add_label`, radar kiểm cú pháp op mới |

## Tính năng đã làm (nếu có)

- Tên tính năng: **Triage Radar** (`src/tinh-nang/triage_radar.py`, +6đ của P1)
- Cách chạy (tối đa 5 dòng):

```
python src/tinh-nang/triage_radar.py --group NHOM28 --out local/triage_radar_report.html
python src/tinh-nang/triage_radar.py --group NHOM28 --fixes ket-qua/fixes.csv --triage ket-qua/triage.json --out local/triage_radar_report.html
```

- Một con số cho thấy tác dụng: giảm số episode mẫu `NHOM28` phải mở kiểm mắt sâu trong BEV từ **40/40 (100,0%) xuống 7/40 (17,5%)** — tức `33/40 (82,5%)` episode được sàng lọc độ tin cậy cao; trên toàn bộ `659/1009 (65,3%)` episode của 5 sequence chỉ trong **9,97 giây**; khớp `8/8 (100,0%)` với 8 ca kiểm tay `#25–32`; bắt tự động `9/9` frame PRC `seq_03` f22–30 và `43/300` frame SNS.
- Video demo ≤ 2 phút: chạy 1 lệnh trên terminal (~10 s), mở `local/triage_radar_report.html` chỉ rõ đoạn PRC `9/118 → 109/118` sau dịch frame, bảng kiểm `fixes.csv` 0 lỗi, và tỉ lệ giảm tải `40/40 → 7/40`.
