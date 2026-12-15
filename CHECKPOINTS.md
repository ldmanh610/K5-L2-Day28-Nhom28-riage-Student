# Chặng và điểm tự kiểm · Day 28

Hai mốc cứng: phút 110 (tag `fixes-d28`, nộp `fixes.csv` một lần) và phút 135 (tag `nop-d28`).

| Khi nào | Bằng chứng cần có | Tự kiểm |
| --- | --- | --- |
| Phút 10 · T1 | `TEAM.md` có vai, mã nhóm | `python check_setup.py` in “Sẵn sàng.” |
| Phút 30 · T2 | `metrics_repro.md`: v1 và v2, gộp và theo sequence, tử số / mẫu số | `python -m evalkit --metrics all --v1` và `python -m evalkit --metrics all` |
| Phút 45 · T3 | `slices.md`: ít nhất 4 lát, mỗi ô có a/b | Dùng ví dụ recall theo lát trong mục 5 của guide |
| Phút 90 · T4 | `triage.json` đủ 40 episode, mỗi `evidence` có số; `sample40.json` | `python -m evalkit --sample MA_NHOM`; kiểm “Đã gán 40/40”, “có số 40/40”, rà mục trùng khi nhập |
| Phút 110 · T5 | `fixes.csv` ≤ 30 thao tác | Kiểm bảng từ trên xuống. Sửa mọi dòng báo lỗi trước khi xuất. Nếu tách hoặc gộp track, kiểm lại ID ở các dòng sau rồi tạo và push tag theo [hướng dẫn nộp](SUBMISSION.md#mốc-nộp-trong-buổi) |
| Phút 135 · T6 | `report/team/group_report.md`, báo cáo cá nhân, `decision.md`, `present.pdf` | so danh sách stage với [SUBMISSION.md](SUBMISSION.md), rồi tạo và push tag |
| Phút 135–175 · T7 | Trình bày bằng 5 slide đã nộp | Mỗi nhóm 6′ trình bày và 2′ chất vấn nếu lớp có 5 nhóm |
| Phút 175–180 · T7 | Exit ticket 3 câu mỗi thành viên | Gửi qua kênh coach đã thông báo trước khi hết phút 180 |

`error_triage.html` kiểm định dạng thao tác sửa nhãn và bằng chứng không có số. Coach chấm nguyên nhân gốc, chất lượng bằng chứng và phần nhãn được khôi phục.
