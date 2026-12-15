# Cách chấm · Day 28 (100 điểm)

| Hạng mục | Điểm | Tiêu chí chính | Bằng chứng |
| --- | ---: | --- | --- |
| Tái lập số liệu | 12 | Số của nhóm khớp hoặc giải thích được chênh lệch với số công bố; v1 và v2; tử số và mẫu số | `metrics_repro.md` |
| Cắt lát và phân tích theo thời gian | 15 | Các lát có tử số và mẫu số; chỉ ra lát làm thay đổi kết luận; phân tích theo vị trí trong sequence và khoảng đứt dữ liệu | `slices.md` |
| Phân loại nguyên nhân gốc | 30 | Độ chính xác có trọng số theo episode so với nguyên nhân đúng (coach tính) và chất lượng bằng chứng (coach đọc) | `triage.json`, `sample40.json` |
| Sửa nhãn trung thực và mức cải thiện | 15 | Mức cải thiện chất lượng nhãn so với mốc tham chiếu có thể đạt trong 30 thao tác. Coach xác nhận thang điểm trước buổi và đọc căn cứ sửa. | `fixes.csv`, giải thích trong `report/team/group_report.md` |
| Recall có trọng số theo class | 8 | Nêu lý do chọn trọng số, dùng cùng bộ trọng số cho v1 và v2, ghi đúng tử số và mẫu số có trọng số, rồi so với recall thường. Báo IDSW riêng. | `report/team/group_report.md` |
| Báo cáo và quyết định | 12 | Mỗi phát hiện có nguyên nhân, bằng chứng, khuyến nghị; nêu giới hạn khi quy phần suy giảm recall cho từng nguyên nhân; quyết định nhất quán với bằng chứng và có điều kiện | `report/team/group_report.md`, `decision.md` |
| Trình bày và exit ticket | 8 | Mạch lạc, trích số liệu, trả lời chất vấn có căn cứ; 3 câu exit ticket | `present.pdf`, exit ticket |
| **Tổng** | **100** | | |

Bị trừ điểm trong hạng mục tương ứng: tin vào một chỉ số duy nhất; bằng chứng không có số; gán nguyên nhân hàng loạt theo loại lỗi (ví dụ mọi `id` đều là MDL). Nếu chưa đủ chứng cứ, chọn mã tạm và ghi số đo, giả thuyết còn lại cùng phép đo phân biệt trong `evidence`. Coach đánh giá lập luận ở phần bằng chứng. Bộ chấm tự động vẫn so mã đã chọn với mã tham chiếu ở phần độ đúng.

## Phần nâng cao (điểm cộng, tối đa +10, ngoài 100 điểm)

| Phần | Điểm cộng | Yêu cầu | Bằng chứng |
| --- | ---: | --- | --- |
| A. Danh sách tính năng CVAT | +4 | Ít nhất 5 tính năng; mỗi tính năng có vấn đề cụ thể (seq, track hoặc episode, kèm số), hành vi mong muốn, mức ưu tiên và lý do, cách đo trước/sau | `ket-qua/cvat_features.md` |
| B. Tính năng đã làm và trình diễn | +6 | Làm thật ít nhất 1 tính năng trong A, chạy trên dữ liệu đã giao, demo ≤ 2′, hướng dẫn chạy ≤ 5 dòng, một con số đo hiệu quả | mã trong `src/tinh-nang/`, 1 slide thêm |

Không làm phần nâng cao thì không bị trừ điểm. Việc điểm cộng có làm tổng vượt 100 hay không do coach quyết định trước buổi và thông báo cho lớp.
