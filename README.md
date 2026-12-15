<h1 align="center">Day 28 · Phân loại lỗi mô hình 3D theo nguyên nhân gốc</h1>

<p align="center">
  <img alt="5 sequence × 60 frame" src="https://img.shields.io/badge/D%E1%BB%AF_li%E1%BB%87u-5_sequence_%C3%97_60_frame-2e548a?style=flat-square">
  <img alt="Mẫu 40 episode" src="https://img.shields.io/badge/M%E1%BA%ABu-40_episode-b54708?style=flat-square">
  <img alt="Tối đa 30 thao tác sửa nhãn" src="https://img.shields.io/badge/S%E1%BB%ADa_nh%C3%A3n-%E2%89%A430_thao_t%C3%A1c-8a2e2e?style=flat-square">
  <img alt="Buổi 180 phút" src="https://img.shields.io/badge/Bu%E1%BB%95i-180_ph%C3%BAt-2f8f5b?style=flat-square">
  <img alt="Rubric 100 điểm" src="https://img.shields.io/badge/Rubric-100_%C4%91i%E1%BB%83m-667085?style=flat-square">
</p>

<h3 align="center">Đội mô hình báo recall v2 giảm so với v1.<br><em>Bao nhiêu là lỗi mô hình, bao nhiêu là lỗi nhãn, cảm biến hay quy trình?</em></h3>

<p align="center"><b>Bài nhóm · K5 L2–L3 · 4–5 người</b></p>

---

## Bài này làm gì

Đội mô hình phát hành detector + tracker 3D bản v2 và công bố thẻ báo cáo: recall gộp 5 sequence giảm từ 83,4% (v1) xuống 79,8% (v2), IDSW tăng từ 49 lên 94. Nhóm là đội đánh giá độc lập. Nhóm tái lập số liệu, cắt lát, rồi gán nguyên nhân gốc cho một mẫu 40 episode lỗi:

| Mã | Nguyên nhân gốc | Ví dụ dấu hiệu |
| --- | --- | --- |
| **MDL** | Mô hình | Hộp nhãn có đủ điểm LiDAR, gần xe, nhưng v2 bỏ sót hoặc đổi ID |
| **LBL** | Nhãn | Kích thước nhãn nhảy giữa các frame, hướng lật 180°, class sai, hộp nhãn không có điểm nào |
| **SNS** | Cảm biến | Rất ít điểm LiDAR trong hộp, vật ở xa hoặc bị che |
| **PRC** | Quy trình | Lỗi dồn quanh khoảng đứt dữ liệu, lệch frame giữa nhãn và dữ liệu |

Không có nhãn chuẩn trong gói. Kết luận “chưa đủ chứng cứ” kèm phép đo tiếp theo là hợp lệ.

Sau buổi này, bạn làm được:

- Tái lập một chỉ số đã công bố và giải thích chênh lệch bằng giao thức đo.
- Dùng episode thay cho từng frame lỗi làm đơn vị phân tích.
- Tách lỗi mô hình khỏi lỗi nhãn, cảm biến và quy trình bằng bằng chứng có số.
- Sửa nhãn theo bằng chứng, không sửa cho khớp mô hình.

<p align="center"><img src="docs/images/quy-trinh-triage.svg" alt="Sáu bước của buổi lab, từ thẻ báo cáo đến quyết định, kèm tệp nộp ở mỗi bước" width="760"></p>

Các ảnh minh họa dùng PandaSet. Gói VinFast chỉ dùng trong buổi lab theo quy định của lớp. Xem [hướng dẫn bằng hình](#hướng-dẫn-bằng-hình--thử-nhìn-trước-khi-mở-lời-giải) bên dưới.

## Bắt đầu ở đây

| Bạn muốn làm gì? | Mở gì trước? | Bạn làm ra gì? |
| --- | --- | --- |
| Hiểu bài và lịch buổi | Sau khi clone, mở `docs/lab-day28.html` bằng trình duyệt | Biết sáu chặng và mốc nộp |
| Phân loại episode, sửa nhãn | Sau khi giải nén gói, mở `error_triage.html` bằng trình duyệt | `triage.json`, `fixes.csv` |
| Đo lại chỉ số | `python -m evalkit --help` | `metrics_repro.md`, `slices.md` |
| Theo dõi mốc giờ | [CHECKPOINTS.md](CHECKPOINTS.md) | Tệp trong `ket-qua/` đúng mốc |
| Chia vai trong nhóm | [TEAM.md](TEAM.md) | `TEAM.md` |
| Biết cách chấm | [RUBRIC.md](RUBRIC.md) | — |
| Giữ đúng quy định dữ liệu | [RULES.md](RULES.md) | Không commit dữ liệu |
| Tạo repo và nộp bài | [Bước 0 và quy định nộp](SUBMISSION.md#bước-0--tạo-repo-nhóm) | Tag `fixes-d28`, `nop-d28` |

## Hướng dẫn bằng hình · Thử nhìn trước khi mở lời giải

Ba hình dưới đây đi theo thứ tự làm việc: nhận ra loại episode, mở episode trong công cụ, rồi đọc hình dạng lỗi trên bản đồ nhiệt. Hình A là ảnh chụp CVAT thật trên dữ liệu công khai PandaSet, với sáu lỗi được cấy vào bản v2. Hình B và C là ảnh chụp thật `error_triage.html` của lab, chạy trên một gói minh họa dựng từ cùng cảnh PandaSet, với lỗi được cấy có chủ đích. Không hình nào dùng dữ liệu VinFast.

### A · Sáu loại episode lỗi

![Ảnh chụp CVAT 3D nhìn từ trên xuống một cảnh đường phố PandaSet. Bên trái là toàn cảnh với sáu vòng số vàng. Bên phải là sáu ô phóng to: miss, fp, id (hai frame liền nhau), cls (hai thẻ thuộc tính), yaw và size.](docs/images/cvat/sau-loai-loi-pandaset.png)

Hộp xanh lá là **nhãn**, hộp đỏ là **dự đoán v2**, chấm trắng là điểm LiDAR, vạch đỏ ngắn chỉ hướng đầu xe. Sơ đồ cách gộp frame thành episode nằm ở [sau-loai-episode.svg](docs/images/sau-loai-episode.svg). Nguồn và giấy phép dữ liệu ghi ở [docs/images/cvat/NGUON-ANH.md](docs/images/cvat/NGUON-ANH.md).

`miss` là hộp nhãn không khớp với dự đoán nào. `fp` là hộp dự đoán không khớp với nhãn nào. Một frame có thể có cả hai loại hoặc chỉ có một loại. Với các hộp đã khớp, kiểm tiếp lỗi đổi ID, lệch class, lệch hướng và lệch kích thước (`id`, `cls`, `yaw`, `size`). Các frame lỗi cùng track, cùng loại được gộp thành một episode nếu khoảng trống giữa chúng không quá 2 frame.

**Thử nhìn:** Track L7 có lỗi `miss` ở frame 20, 21 và 24. Đó là mấy episode? Nếu frame cuối là 25 thì sao?

<details>
<summary>Mở lời giải · Gộp episode</summary>

Frame 20, 21, 24 là **một** episode: giữa 21 và 24 trống 2 frame (22, 23), vẫn trong ngưỡng. Với 20, 21, 25 thì khoảng trống là 3 frame, nên tách thành **hai** episode. Kiểm bằng `python -m evalkit --episodes sequence_0N`.

</details>

### B · Mở một episode trong `error_triage.html`

![Ảnh chụp thẻ 3 của error_triage.html với mã nhóm NHOM14, đang mở episode 04-miss-L6611-34 ở frame 38. Tám vòng số vàng: mã nhóm, các thẻ, cột Gán của danh sách mẫu 40, trình xem BEV, đồ thị số điểm, ô nguyên nhân gốc, nút xuất nhập, ô bằng chứng.](docs/images/cvat/giao-dien-error-triage-that.png)

| Số | Làm gì |
| --- | --- |
| 1 | Nhập mã nhóm, bấm **Lấy mẫu 40 episode**. Mẫu cố định theo mã. |
| 2 | Thẻ 1 xem số đội mô hình công bố, thẻ 2 xem bản đồ nhiệt, thẻ 3 phân loại, thẻ 4 sửa nhãn. |
| 3 | Bấm một dòng trong danh sách để mở episode. Cột **Gán** hiện mã đã chọn. |
| 4 | Trình xem BEV: điểm LiDAR, nhãn (xanh), v2 (cam). Kéo thanh frame để xem trước và sau episode. |
| 5 | Đồ thị số điểm trong hộp theo frame. Thưa dần hay mất đột ngột? |
| 6 | Chọn một mã nguyên nhân gốc: MDL, LBL, SNS hoặc PRC. |
| 7 | Xuất `triage.json` thường xuyên. Xuất `sample40.json` để nộp. |
| 8 | Ghi bằng chứng có ít nhất một con số. Nếu là lỗi nhãn, đẩy track sang bảng sửa nhãn ở thẻ 4. |

**Thử nhìn:** Một episode `miss` kéo dài 3 frame. Đồ thị ở vòng 5 cho thấy hộp nhãn luôn có hơn 40 điểm, xe cách 12 m, nhãn không đổi kích thước. Nghiêng về mã nào, và cần thêm số nào trước khi gán?

<details>
<summary>Mở lời giải · Bằng chứng trước, mã sau</summary>

Nghiêng về **MDL**: vật gần, đủ điểm, nhãn ổn định mà v2 vẫn bỏ sót. Trước khi gán, xem v1 có bỏ sót ở cùng frame không (`python -m evalkit --episodes sequence_0N --v1`), và frame đó có nằm sát khoảng đứt dữ liệu không. Nếu sát khoảng đứt thì PRC vẫn còn khả năng.

</details>

### C · Hình dạng lỗi trên bản đồ nhiệt (thẻ 2)

![Bốn ảnh chụp bản đồ nhiệt ở thẻ 2 của error_triage.html, mỗi ảnh một hình dạng: PRC nhiều track lỗi cùng lúc ngay sau khoảng đứt, LBL lỗi fp, size, cls kéo dài suốt cả track, MDL bỏ sót bật tắt trên xe gần nhiều điểm cùng một cột đổi ID, SNS bỏ sót thành đoạn dài khi điểm LiDAR thưa ở xa.](docs/images/cvat/hinh-dang-nguyen-nhan-that.png)

Mỗi dòng là một track (L = nhãn, P = dự đoán), mỗi ô là một frame, màu ô là loại episode. Hình dạng chỉ cho bạn **giả thuyết** đầu tiên. Mã cuối cùng phải dựa trên số đo của chính episode đó.

**Thử nhìn:** Ở ô trên bên trái, lỗi của nhiều track dồn ngay sau vạch đỏ. Số đo nào sẽ **bác bỏ** giả thuyết PRC?

<details>
<summary>Mở lời giải · Kiểm giả thuyết PRC</summary>

Đếm số track lỗi trong 2 frame quanh khoảng đứt và so với các frame khác của cùng sequence. Nếu hai tỉ lệ gần bằng nhau, khoảng đứt không giải thích được lỗi, nên quay lại xét MDL hoặc SNS cho từng track. Chiều ngược lại cũng cần kiểm: nếu v1 cũng lỗi đúng các frame đó, nguyên nhân nhiều khả năng nằm ở dữ liệu hoặc quy trình chứ không ở v2.

</details>

## Chuẩn bị

1. Tạo và clone repo nhóm theo [Bước 0](SUBMISSION.md#bước-0--tạo-repo-nhóm). Dùng phương án bảo mật và quyền đọc do Key Coach xác nhận.
2. Cài Python **3.10 trở lên**. Mở terminal trong repo đã clone rồi cài phụ thuộc. Nếu dùng `py -3.11` trên Windows hoặc `python3` trên macOS/Linux, dùng lệnh đó thay cho `python` ở các bước sau.

   ```sh
   python -m pip install -r requirements.txt
   ```

3. Đầu buổi coach phát tệp nén `student_pack`. Giải nén để `student_pack/` nằm ngay trong thư mục gốc repo, cạnh `error_triage.html` (thư mục này đã nằm trong `.gitignore`). Rồi kiểm:

   ```sh
   python check_setup.py
   ```

4. Mở `docs/lab-day28.html` để đọc bài. Mở `error_triage.html` từ thư mục repo và nhập mã nhóm đã ghi trong `TEAM.md`.

## Lịch 180 phút

```mermaid
gantt
  dateFormat mm
  axisFormat %M′
  T1 Nhóm, vai trò            :t1, 00, 10m
  T2 Tái lập số liệu          :t2, after t1, 20m
  T3 Cắt lát, thời gian       :t3, after t2, 15m
  T4 Phân loại 40 episode     :crit, t4, after t3, 45m
  T5 Sửa nhãn (nộp một lần)   :crit, t5, after t4, 20m
  T6 Báo cáo, quyết định      :t6, after t5, 25m
  Trình bày, chất vấn         :t7, after t6, 40m
  Exit ticket                :t8, after t7, 5m
```

| Phút | Chặng | Sản phẩm |
| --- | --- | --- |
| 0–10 | T1 Nhóm, vai trò, mã nhóm | `TEAM.md` |
| 10–30 | T2 Tái lập số liệu v1 và v2 | `metrics_repro.md` |
| 30–45 | T3 Cắt lát và phân tích theo thời gian | `slices.md` |
| 45–90 | T4 Phân loại nguyên nhân gốc cho mẫu 40 episode | `triage.json`, `sample40.json` |
| 90–110 | T5 Sửa nhãn có bằng chứng, tối đa 30 thao tác | `fixes.csv` (nộp một lần, tag `fixes-d28`) |
| 110–135 | T6 Báo cáo một trang, quyết định Release / Hold / Rework | `report/team/group_report.md` và báo cáo cá nhân, `decision.md`, `present.pdf` |
| 135–175 | Trình bày 6′ và chất vấn 2′ mỗi nhóm nếu lớp có 5 nhóm | Trình bày bằng `present.pdf` |
| 175–180 | Từng thành viên làm và gửi exit ticket | 3 câu trả lời cá nhân |

## Công cụ

| Công cụ | Dùng để | Giới hạn |
| --- | --- | --- |
| `python -m evalkit --metrics all [--v1] [--iou 0.5] [--consecutive-idsw]` | Recall, precision, IDSW, Frag gộp hoặc theo sequence | Không giới hạn |
| `python -m evalkit --episodes sequence_0N [--json]` | Liệt kê episode lỗi và bằng chứng của từng episode | Không giới hạn |
| `python -m evalkit --sample MA_NHOM` | Ghi `ket-qua/sample40.json` | Mẫu cố định theo mã nhóm |
| `error_triage.html` | Thẻ báo cáo, bản đồ nhiệt episode, mẫu 40 episode, trình xem BEV, gán nguyên nhân, bảng sửa nhãn | Mẫu 40 episode; 30 thao tác sửa |
| `templates/` | Mẫu hồ sơ theo từng chặng | Xem [đường dẫn từng tệp nộp](SUBMISSION.md#hồ-sơ-nhóm). Sao chép mẫu báo cáo cá nhân vào `report/team/` |

Ghi chú của `error_triage.html` lưu trong trình duyệt (localStorage) theo mã nhóm. Xuất `triage.json` thường xuyên. Trưởng phân loại nhập từng phần vào bản nhóm và xem cảnh báo trùng trước khi xuất bản cuối.

## Giao thức đo của đội mô hình

| Mục | Giá trị |
| --- | --- |
| Khớp | BEV IoU ≥ 0,3, tham lam (cặp IoU cao nhất trước), không xét class |
| Gộp | Cộng tử số và mẫu số của 5 sequence rồi mới chia |
| Dữ liệu | 5 sequence × 60 frame LiDAR, nhãn 3D có track ID, dự đoán v1 và v2 có điểm tin cậy |
| Hệ tọa độ LiDAR | x sang trái, y ngược chiều xe chạy, z lên |

## Bản đồ repo

```
error_triage.html     công cụ phân loại (một tệp, mở bằng trình duyệt)
evalkit/              đọc gói, IoU BEV, khớp, chỉ số, episode, mẫu 40
docs/lab-day28.html   bài lab đầy đủ (mục 1–11)
templates/            khuôn tệp chuyên môn
report/team/          báo cáo nhóm và báo cáo của từng thành viên
TEAM.md               mã nhóm, thành viên và phân công
ket-qua/              kết quả từng chặng
tests/                bộ kiểm thử evalkit
check_setup.py        kiểm máy và gói dữ liệu
student_pack/         gói coach phát (không commit)
```

Nếu muốn chạy bộ kiểm thử, cài thêm pytest trong cùng môi trường Python rồi chạy từ gốc repo.

```sh
python -m pip install pytest
python -m pytest -q tests
```

## Góp ý bài lab

[Góp ý bài lab](https://docs.google.com/forms/d/e/1FAIpQLSd8Mh7YkGEn-hnaePgbli4KqJ8-rkzCrFOIjr3YyCcrDs1UHA/viewform)
