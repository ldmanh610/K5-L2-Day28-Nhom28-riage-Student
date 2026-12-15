# Cắt lát — Nhóm 28 (NHOM28)

Mọi tỉ lệ đều ghi kèm tử số / mẫu số (`a/b`) trên **cùng tập 6816 hộp nhãn** cho v1 và v2 (khớp `BEV IoU ≥ 0,3`, tham lam, không xét class; hộp tính vào tử số khi `lab_match >= 0`). Lát có mẫu số dưới 30 ghi rõ **"ít mẫu"**. Độ lệch `|support.dist − hypot(x, y)| ≤ 0,006 m` và có đủ `6816/6816` dòng `src=label` trong `support.csv`.

## 1. Bảng cắt lát tổng hợp (v1 so với v2)

| Nhóm lát | Lát | Định nghĩa | Recall v1 (a/b) | Recall v2 (a/b) | Chênh lệch (v2 − v1) | Nhận xét |
| --- | --- | --- | ---: | ---: | ---: | --- |
| **Khoảng cách BEV** | Khoảng cách 0–10 m | `hypot(x, y) < 10 m` | 92,3% (492/533) | 91,2% (486/533) | −1,1 điểm % | Cả hai bản đều cao ở rất gần |
| Khoảng cách BEV | Khoảng cách 10–25 m | `10 ≤ hypot(x, y) < 25 m` | 87,7% (1594/1818) | 79,8% (1451/1818) | **−7,9 điểm %** | **Suy giảm mạnh nhất theo khoảng cách** (−143 TP), do Class 5 sụt nặng ở dải này |
| Khoảng cách BEV | Khoảng cách 25–40 m | `25 ≤ hypot(x, y) < 40 m` | 83,7% (1684/2013) | 79,3% (1596/2013) | −4,4 điểm % | Giảm rõ (−88 TP), tiếp tục tập trung ở Class 5 |
| Khoảng cách BEV | Khoảng cách > 40 m | `hypot(x, y) ≥ 40 m` | 78,0% (1913/2452) | 77,7% (1905/2452) | −0,3 điểm % | Gần như không đổi giữa v1 và v2; thấp ở cả hai bản do điểm thưa/xa |
| **Theo class nhãn** | Class 1 (xe con; trung vị 4,42×1,80×1,55 m) | `cls == 1` | 82,8% (3808/4597) | 82,4% (3787/4597) | −0,5 điểm % | Ổn định recall không xét class; nếu xét class thì v2 giảm thêm 61 cặp |
| Theo class nhãn | Class 2 (xe tải nhỏ/van; 5,99×2,36×2,43 m) | `cls == 2` | 91,0% (202/222) | 91,0% (202/222) | +0,0 điểm % | Không đổi giữa v1 và v2 (bác bỏ lập luận "v2 tốt hơn ở xe lớn") |
| Theo class nhãn | Class 3 (xe buýt/tải lớn; 12,00×2,90×3,23 m) | `cls == 3` | 80,6% (125/155) | 80,6% (125/155) | +0,0 điểm % | Không đổi giữa v1 và v2; IDSW đều bằng 0 |
| Theo class nhãn | Class 4 (xe 2 bánh; 2,30×0,80×1,40 m) | `cls == 4` | 83,9% (1107/1320) | 82,8% (1093/1320) | −1,1 điểm % | Giảm nhẹ (−14 TP), nhưng IDSW tăng từ 2 lên 11 |
| Theo class nhãn | **Class 5 (người đi bộ; 0,80×0,80×1,70 m)** | `cls == 5` | **84,5% (441/522)** | **44,3% (231/522)** | **−40,2 điểm %** | **Đổi hoàn toàn kết luận: chiếm 210/245 (85,7%) tổng lượng TP bị mất của v2** |
| **Mật độ điểm LiDAR** | 0 điểm LiDAR | `n_points == 0` (`src=label`) | 7,1% (46/649) | 6,9% (45/649) | −0,2 điểm % | Cực thấp ở cả hai bản (mất cung góc cảm biến SNS hoặc hộp nhãn ma LBL) |
| Mật độ điểm LiDAR | 1–7 điểm LiDAR | `1 ≤ n_points < 8` (`src=label`) | 11,3% (27/239) | 10,9% (26/239) | −0,4 điểm % | Cực thấp ở cả hai bản do thiếu tín hiệu phản xạ LiDAR (SNS) |
| Mật độ điểm LiDAR | **< 8 điểm LiDAR trong hộp** | `n_points < 8` (`src=label`) | **8,2% (73/888)** | **8,0% (71/888)** | **−0,2 điểm %** | **Không do hồi quy v2; chiếm 817/1378 (59,3%) tổng miss của v2 nhưng v1 cũng bỏ sót 815/888** |
| Mật độ điểm LiDAR | 8–29 điểm LiDAR | `8 ≤ n_points ≤ 29` | 92,8% (1637/1764) | 89,3% (1576/1764) | −3,5 điểm % | Đủ điểm để nhận diện; v2 bắt đầu sụt so với v1 (−61 TP) |
| Mật độ điểm LiDAR | ≥ 30 điểm LiDAR | `n_points ≥ 30` | 95,4% (3973/4164) | 91,0% (3791/4164) | −4,4 điểm % | Dồi dào điểm LiDAR nhất nhưng lại có mức sụt tuyệt đối lớn nhất (−182 TP) |
| **Vị trí thời gian** | Đầu sequence (frame 0–19) | `0 ≤ frame ≤ 19` | 88,0% (2427/2758) | 83,8% (2310/2758) | −4,2 điểm % | Suy giảm v1 → v2 mạnh nhất ở đoạn đầu (−117 TP) |
| Vị trí thời gian | Giữa sequence (frame 20–39) | `20 ≤ frame ≤ 39` | 83,2% (1808/2174) | 79,2% (1722/2174) | −4,0 điểm % | Chứa đoạn lệch frame PRC ở `seq_03` f=22–30 và mất cung góc `seq_04` |
| Vị trí thời gian | Cuối sequence (frame 40–59) | `40 ≤ frame ≤ 59` | 76,9% (1448/1884) | 74,6% (1406/1884) | −2,2 điểm % | Thấp ở cả hai bản do mất cung góc LiDAR cuối `seq_01`, `seq_03`, `seq_05` |
| **Khoảng đứt dữ liệu** | Gần khoảng đứt dữ liệu (±2 frame) | `|frame − g| ≤ 2` với `g` có `ego[g] = null` (12 gap ở `seq_02..05`) | 88,5% (1127/1274) | 84,8% (1080/1274) | −3,7 điểm % | Gộp 5 seq che lấp sự cố cục bộ; tách trước/sau và từng seq mới lộ PRC |
| Khoảng đứt dữ liệu | Trước khoảng đứt (`g−2..g−1`) | 2 frame liền trước gap | 93,4% (555/594) | 87,9% (522/594) | −5,6 điểm % | Trước khi đứt recall v1 rất cao |
| Khoảng đứt dữ liệu | Tại và sau khoảng đứt (`g..g+2`) | frame gap và 2 frame ngay sau | 85,5% (703/822) | 83,7% (688/822) | −1,8 điểm % | Giảm mạnh ở cả hai bản so với trước gap (v1 tụt −7,9 điểm % vì `seq_03` f=22–23) |
| Khoảng đứt dữ liệu | Ngoài khoảng đứt (`|frame − g| > 2`) | các frame cách mọi gap > 2 | 82,2% (4556/5542) | 78,6% (4358/5542) | −3,6 điểm % | Bị kéo thấp ở cả hai bản bởi các đoạn mất cung góc LiDAR (SNS) |
| **Lát chéo tự chọn** | **Gần, đủ điểm, ngoài gap (tách MDL thuần)** | `dist ≤ 20 m`, `n_points ≥ 20`, ngoài ±2 frame gap | **97,2% (1219/1254)** | **90,7% (1137/1254)** | **−6,5 điểm %** | **Cô lập lỗi MDL thuần:** điều kiện cảm biến tốt, ngoài gap, v1 gần hoàn hảo nhưng v2 mất 82 TP |
| Lát chéo tự chọn | **Class 5 & ≥ 20 điểm LiDAR** | `cls == 5` và `n_points ≥ 20` | **95,2% (300/315)** | **35,2% (111/315)** | **−60,0 điểm %** | Chứng minh tuyệt đối hồi quy MDL: người đi bộ rất nhiều điểm vẫn bị v2 bỏ sót |
| Lát chéo tự chọn | **Class 5 ở 10–25 m** | `cls == 5` và `10 ≤ dist < 25 m` | **92,0% (161/175)** | **19,4% (34/175)** | **−72,6 điểm %** | Vùng sụp đổ nặng nhất toàn bộ dữ liệu (v2 bỏ sót 4 trên 5 người đi bộ!) |
| Lát chéo tự chọn | Class 5 ở 0–10 m (**ít mẫu**) | `cls == 5` và `dist < 10 m` | 92,9% (13/14) | 92,9% (13/14) | +0,0 điểm % | **Ít mẫu (`n = 14 < 30`)**, không suy rộng; chỉ ghi nhận chưa thấy sụt ở < 10 m |
| Lát chéo tự chọn | Class 5 ở > 40 m | `cls == 5` và `dist ≥ 40 m` | 69,6% (103/148) | 69,6% (103/148) | +0,0 điểm % | Không suy giảm ở > 40 m — chứng tỏ lỗi v2 khu trú rõ rệt ở vùng trung bình 10–40 m |
| Lát chéo tự chọn | **`seq_03` sau gap `f=21` (`f=22–30`)** | `sequence_03`, `22 ≤ frame ≤ 30` | **7,6% (9/118)** | **7,6% (9/118)** | **+0,0 điểm %** | **Đổi kết luận về PRC:** cả v1 & v2 sụp đổ đồng loạt; dịch `preds[f+1]` khớp ngay **92,4% (109/118)** |

*(Lưu ý thêm lát ít mẫu theo từng sequence × class: `seq_01` Class 3 `n=26`, `seq_02` Class 2 `n=4`, `seq_03` Class 2 `n=25`, `seq_04` Class 2 `n=29`, `seq_04` Class 3 `n=21` — tất cả đều có `n < 30` nên chỉ dùng để đối chiếu, không kết luận riêng lẻ; ở các lát này v1 và v2 đều khớp hệt nhau.)*

## 2. Phân tích theo thời gian và khoảng đứt dữ liệu

1. **Sự cố quy trình đồng bộ sau khoảng đứt (`PRC`) — `sequence_03` frame `22–30`:**
   - Ngay sau khoảng đứt `f=21` (`ego.json` là `null`, chênh timestamp `dt = 2000 ms` giữa frame 20 và 21), ở 9 frame liên tiếp `f=22..30`, recall của **cả v1 và v2** rơi thẳng từ `96,2% / 90,6%` (tại `f=21`) xuống **`7,6% (9/118)`** (riêng 2 frame ngay sau gap `f=22..23` chỉ còn `5,1% (3/59)` ở cả hai bản).
   - Phép kiểm chứng dịch frame: so khớp `labels[f]` với `predictions[f+1]` trên đoạn `f=22..30` nâng tỷ lệ khớp từ **`7,6% (9/118)` lên `92,4% (109/118)`** (từ `f=24` đến `f=30` khớp tuyệt đối `100%`!). Điều này giải thích đồng thời vì sao Precision của `sequence_03` thấp bất thường ở cả hai bản (`86,4%` v1 / `85,1%` v2) do dự đoán bị lệch thành FP hàng loạt.
2. **Các đoạn mất cung góc LiDAR theo thời gian (`SNS`) — nhiều track cùng về 0 điểm:**
   - `sequence_01` (`f=44–49`, không có gap): `34` hộp nhãn rơi về `0` điểm trong cung góc phương vị `68°..161°`, kéo recall cả v1/v2 xuống `58%–70%`.
   - `sequence_03` (`f=38–51`): `131` hộp nhãn rơi về `0` điểm trong cung góc `-176°..-66°`, recall cả hai bản chỉ còn `22%–44%`.
   - `sequence_04` (`f=10–24`): `214/220 (97,3%)` hộp nhãn trong cung góc `0°..120°` có đúng `0` điểm LiDAR (so với chỉ `5/319 = 1,6%` ở các góc còn lại), kéo recall cả hai bản xuống `42%–61%`.
   - `sequence_05` (`f=44–49`): `65` hộp nhãn có `0` điểm trong cung góc `68°..179°`, recall cả hai bản tụt xuống `37,5%–43,8%` ở `f=45–47`.
3. **Liên hệ khoảng đứt với IDSW:**
   - Trong `94` ca IDSW của v2 (tăng từ `49` ở v1), chỉ có `10/94` (`10,6%`, so với `7/49` ở v1) xảy ra qua hoặc trong ±2 frame quanh khoảng đứt; phần áp đảo (`51` ca liền kề và `40` ca gián đoạn ngoài khoảng đứt) xảy ra trên các đoạn liên tục, tập trung ở Class 1 (`39 → 66`), Class 4 (`2 → 11`) và Class 5 (`0 → 7`).

## 3. Lát nào suy giảm nhiều nhất từ v1 sang v2 và làm thay đổi kết luận?

- **Lát suy giảm mạnh nhất và làm ĐẢO NGƯỢC hoàn toàn kết luận của đội mô hình là `Class 5` (người đi bộ):** Recall sụt **`−40,2` điểm %** từ `84,5% (441/522)` xuống `44,3% (231/522)`, riêng Class 5 chiếm **`210/245 (85,7%)`** tổng số TP bị mất trên toàn tập 5 sequence.
- Khi cắt sâu hơn vào `Class 5` ở vùng gần–trung bình và giàu điểm LiDAR, mức hồi quy càng rõ nét:
  - `Class 5` ở `10–25 m`: giảm **`−72,6` điểm %** (`92,0% (161/175)` → `19,4% (34/175)`).
  - `Class 5` có `≥ 20` điểm LiDAR: giảm **`−60,0` điểm %** (`95,2% (300/315)` → `35,2% (111/315)`).
  - `Class 5` ở `25–40 m`: giảm **`−44,9` điểm %** (`88,6% (164/185)` → `43,8% (81/185)`).
  - Lát chéo điều kiện sạch toàn tập (`≤ 20 m`, `≥ 20` điểm, ngoài ±2 frame gap): giảm **`−6,5` điểm %** (`97,2% (1219/1254)` → `90,7% (1137/1254)`).
- **Lý do làm thay đổi kết luận:** Đội mô hình kết luận *"recall giảm nhẹ 3,6 điểm % do lỗi nhãn, còn v2 ổn định hơn ở xe lớn"*. Số liệu cắt lát bác bỏ cả hai vế: (1) v1 và v2 đo trên **cùng tập nhãn**, nhưng v1 đạt `95,2%` trên Class 5 đủ điểm trong khi v2 tụt xuống `35,2%` → chắc chắn là **lỗi hồi quy mô hình (MDL)** trên người đi bộ (đối tượng an toàn nhạy cảm nhất), không phải lỗi nhãn; (2) xe lớn Class 2 (`91,0%`, `202/222`) và Class 3 (`80,6%`, `125/155`) không hề cải thiện recall (`+0,0` điểm %), IDSW Class 2 còn tăng từ `8` lên `10`.

## 4. Lát nào có recall thấp ở cả hai bản (khả năng không phải do mô hình)?

1. **Lát `< 8 điểm LiDAR` (`n_points < 8`):** v1 đạt **`8,2% (73/888)`**, v2 đạt **`8,0% (71/888)`** (chênh chỉ `−0,2` điểm %); riêng nhóm `0 điểm LiDAR` chỉ đạt `7,1% (46/649)` ở v1 và `6,9% (45/649)` ở v2. Đây là nguyên nhân chính kéo recall tổng của cả hai bản xuống dưới `85%`, xuất phát từ **mất cung góc cảm biến LiDAR (`SNS`)** ở 4 đoạn thời gian đã chỉ ra (tổng `444` hộp `0` điểm trong cung góc mất điểm) cùng vật ở xa thưa điểm và một phần **hộp nhãn ma `0` điểm (`LBL`)** — cần tách rõ bằng kiểm tra từng episode ở T4.
2. **Đoạn `sequence_03` frame `22–30` ngay sau khoảng đứt `f=21`:** cả v1 và v2 đều chỉ đạt **`7,6% (9/118)`**, nhưng dịch `+1` frame khớp **`92,4% (109/118)`** — hoàn toàn là **lỗi quy trình đồng bộ frame (`PRC`)**, không phải do mô hình.
3. **Lát khoảng cách `> 40 m`:** v1 `78,0% (1913/2452)` vs v2 `77,7% (1905/2452)` (`−0,3` điểm %), thấp đều ở cả hai bản do mật độ tia LiDAR suy giảm theo khoảng cách (`SNS`) và độ che khuất cao.
