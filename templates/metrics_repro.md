# Tái lập số liệu — Nhóm <tên>

Lệnh đã chạy (dán nguyên văn):

```
python -m evalkit --metrics all --v1
python -m evalkit --metrics all
```

## Gộp 5 sequence

| Chỉ số | Bản | Đội mô hình công bố | Nhóm đo | Chênh lệch | Tử số / mẫu số | Giải thích chênh lệch |
| --- | --- | --- | --- | --- | --- | --- |
| Recall | v1 | 83,4% | | | | |
| Recall | v2 | 79,8% | | | | |
| Precision | v1 | 96,8% | | | | |
| Precision | v2 | 95,9% | | | | |
| IDSW | v1 | 49 | | | | |
| IDSW | v2 | 94 | | | | |
| Frag | v1 | 207 | | | | |
| Frag | v2 | 225 | | | | |

Recall = TP / số hộp nhãn. Precision = TP / số hộp dự đoán. IDSW và Frag là số đếm sự kiện, ghi số đếm và cách đếm vào cột bằng chứng.

## Theo sequence (v1)

| Sequence | Số hộp nhãn | Số hộp dự đoán | TP | Recall | Precision | IDSW | Frag |
| --- | --- | --- | --- | --- | --- | --- | --- |
| sequence_01 | | | | | | | |
| sequence_02 | | | | | | | |
| sequence_03 | | | | | | | |
| sequence_04 | | | | | | | |
| sequence_05 | | | | | | | |

## Theo sequence (v2)

| Sequence | Số hộp nhãn | Số hộp dự đoán | TP | Recall | Precision | IDSW | Frag |
| --- | --- | --- | --- | --- | --- | --- | --- |
| sequence_01 | | | | | | | |
| sequence_02 | | | | | | | |
| sequence_03 | | | | | | | |
| sequence_04 | | | | | | | |
| sequence_05 | | | | | | | |

## Giao thức đã kiểm

- Ngưỡng IoU: …
- Cách khớp: …
- Có xét class không: …
- Cách gộp sequence: …
- Nếu có số không khớp công bố: phép thử nào (đổi `--iou`, `--consecutive-idsw`, …) giải thích được chênh lệch?
