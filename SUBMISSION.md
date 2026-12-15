# Nộp bài · Day 28

## Bước 0 · Tạo repo nhóm

Mỗi nhóm có một repo bài nộp. Phương án dùng template private vì hồ sơ có số liệu theo episode và track cần Key Coach xác nhận trước buổi. Dùng owner và tài khoản coach do lớp công bố. Nếu lớp áp dụng phương án này, chọn **Use this template → Create a new repository → Private**. Owner thuộc tổ chức được lớp chỉ định có thể cấp coach quyền **Read** và thành viên quyền **Write**. Repo private thuộc tài khoản cá nhân chỉ cấp được quyền Write cho collaborator. Kiểm tra coach đọc được repo trước phút 110.

Đặt tên theo mã lớp và tên bài do LMS công bố. Dùng mẫu nhóm tương ứng, với tên viết liền, không dấu.

- Lab chung dùng `K5-<Level>-DAY28-<TenNhom>-<TenBai>`.
- Lab chuyên sâu dùng `K5-<Level>-Track<N>-DAY28-<TenNhom>-<TenBai>`.

Trưởng nhóm sao chép URL HTTPS của repo nhóm. Mỗi thành viên thay `url_https_repo_nhom` bằng URL đó rồi clone.

```sh
git clone url_https_repo_nhom
```

## Hồ sơ nhóm

| Chặng | Tệp phải có | Người giữ |
| --- | --- | --- |
| T1 | [TEAM.md](TEAM.md) ở gốc, điền mã nhóm, thành viên và phân công | Điều phối |
| T2 | `ket-qua/metrics_repro.md` | Trưởng đánh giá |
| T3 | `ket-qua/slices.md` | Trưởng đánh giá |
| T4 | `ket-qua/triage.json`, `ket-qua/sample40.json` | Trưởng phân loại |
| T5 | `ket-qua/fixes.csv` | Trưởng sửa nhãn |
| T6 | `report/team/group_report.md`, `ket-qua/decision.md`, `ket-qua/present.pdf` | Trưởng báo cáo |
| T6 | Một tệp `report/team/<MSSV>_<HoTen>.md` cho mỗi thành viên | Từng thành viên |
| Nâng cao | `ket-qua/cvat_features.md` và mã trong `src/tinh-nang/` | Người thực hiện |

Điền [báo cáo nhóm](report/team/group_report.md) tại chỗ. Mỗi thành viên sao chép [mẫu báo cáo cá nhân](templates/individual_report.md) vào `report/team/`, rồi đặt tên **bản sao** theo MSSV và họ tên viết liền, không dấu. Ví dụ `report/team/2A20260000_NguyenVanAn.md`. Giữ mẫu ở `templates/`.

## Mốc nộp trong buổi

- **Phút 90.** Trưởng phân loại hợp nhất phần việc, kiểm đủ 40 mục, rồi gửi `triage.json` và `sample40.json` qua kênh nội bộ do coach thông báo.
- **Phút 110.** Trưởng nhóm commit `ket-qua/fixes.csv` trên nhánh dùng để nộp, rồi tạo và push tag `fixes-d28`. Coach chấm tệp tại commit này đúng một lần.
- **Phút 135.** Trưởng nhóm commit hồ sơ cuối trên cùng nhánh, tạo và push tag `nop-d28`, rồi push nhánh nộp để hồ sơ cũng hiện trên trang repo.
- **Phút 175–180.** Từng thành viên dành 5 phút làm và gửi exit ticket theo kênh do coach thông báo. Dùng [mẫu exit ticket](templates/exit_ticket.md).

Kiểm `git status --short` trước khi thêm tệp. Chỉ stage các đường dẫn trong bảng. Dùng `git diff --cached --name-only` trước khi commit để so lại danh sách. Giữ `student_pack/`, ảnh chụp, nhãn đầu vào và các bản xuất tạm ngoài Git. Chỉ chia sẻ hồ sơ theo quyền truy cập mà lớp đã xác nhận.

Sau commit phút 110, chạy hai lệnh sau và kiểm tag trên GitHub.

```sh
git tag fixes-d28
git push origin fixes-d28
```

Sau commit cuối, chạy các lệnh sau rồi mở tag `nop-d28` trên GitHub. Kiểm các tệp T1–T6 và quyền đọc của coach.

```sh
git tag nop-d28
git push origin nop-d28
git push origin HEAD
```

## Nộp link lên LMS

Mỗi thành viên đăng nhập bằng tài khoản LMS của mình và nộp URL repo nhóm. Dùng ngày, giờ GMT+7 và mục nộp do Key Coach xác nhận trên LMS. Hai mốc phút 110 và 135 tính từ lúc bắt đầu lab.
