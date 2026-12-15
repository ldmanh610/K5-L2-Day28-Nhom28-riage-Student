# Báo cáo gửi đội mô hình — Nhóm <tên>

Một trang. Chỉ ghi số tổng hợp; không dán ảnh, nhãn hay số liệu từng hộp của dữ liệu VinFast.

## Kết luận ngắn (2 câu)

…

## Suy giảm recall và phân loại nguyên nhân

Recall gộp v1 = … (TP / số hộp nhãn), v2 = … (TP / số hộp nhãn). Chênh lệch = … điểm phần trăm.

| Nguyên nhân | Số episode trong mẫu v2 | Số đã phân loại dùng làm mẫu số |
| --- | --- | --- |
| MDL | | |
| LBL | | |
| SNS | | |
| PRC | | |

Nếu ước lượng phần chênh lệch recall theo nguyên nhân, ghi cách so cùng hộp và frame giữa hai bản, cách xử lý mẫu ưu tiên loại lỗi và giả định còn lại. Ghi “chưa đủ chứng cứ để quy phần chênh lệch” khi dữ liệu chỉ hỗ trợ mô tả mẫu v2.

## Căn cứ sửa nhãn

Ghi số thứ tự thao tác trong `fixes.csv`, lý do và phép đo LiDAR đã kiểm. Ghi phần chất lượng nhãn khôi phục khi coach trả kết quả.

## Phát hiện

| # | Nguyên nhân gốc | Bằng chứng (số) | Khuyến nghị | Ưu tiên |
| --- | --- | --- | --- | --- |
| 1 | | | | |
| 2 | | | | |
| 3 | | | | |

## Recall có trọng số theo class

Ghi trọng số dương của từng class nhãn và lý do chọn. Dùng cùng bộ trọng số cho v1 và v2.

| Phiên bản | Tổng trọng số hộp nhãn đã khớp | Tổng trọng số mọi hộp nhãn | Recall có trọng số |
| --- | --- | --- | --- |
| v1 | | | |
| v2 | | | |

So với recall thường, mức chênh lệch v1 → v2 thay đổi thế nào? Báo IDSW riêng theo số lần đổi ID.

## Quyết định: Release / Hold / Rework — điều kiện: …

Chi tiết trong `ket-qua/decision.md`.
