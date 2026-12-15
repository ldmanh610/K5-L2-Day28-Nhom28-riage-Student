#!/usr/bin/env python3
"""Kiểm Python, numpy, evalkit và gói student_pack của Day 28."""

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent


def read_js_data(path: Path, assignment: str):
    text = path.read_text(encoding="utf-8")
    _, marker, data = text.partition(assignment)
    data = data.rstrip()
    if not marker or not data.endswith(";"):
        raise ValueError(f"{path.name}: thiếu dữ liệu cho trình duyệt")
    return json.loads(data[:-1])


def check_pack(pack: Path):
    from evalkit import SEQS, load_seq
    from evalkit.episodes import SAMPLE_N
    from evalkit.core import pack_files

    files = pack_files(pack)
    report = json.loads((pack / "model_report.json").read_text(encoding="utf-8"))
    if not all(report["versions"][v]["pooled"]["n_gt"] > 0 for v in ("v1", "v2")):
        raise ValueError("model_report.json: thiếu số liệu v1 hoặc v2")
    triage = read_js_data(pack / "triage_data.js", "window.D28 = ")
    if triage["report"] != report or set(triage["seqs"]) != set(SEQS):
        raise ValueError("triage_data.js: thẻ báo cáo hoặc danh sách sequence chưa đồng bộ")
    if sum(len(data["episodes"]) for data in triage["seqs"].values()) < SAMPLE_N:
        raise ValueError(f"triage_data.js: gói cần ít nhất {SAMPLE_N} episode")
    for seq in SEQS:
        try:
            v2 = load_seq(seq, pack)
            v1 = load_seq(seq, pack, v1=True)
            bev = read_js_data(pack / seq / "bev_points.js", f'window.D28_PTS["{seq}"] = ')
            n = v2["n_frames"]
            if not n or len(v2["ego"]) != n or len(bev["frames"]) != n or triage["seqs"][seq]["n_frames"] != n:
                raise ValueError("số frame trong dữ liệu, ego, BEV và giao diện chưa đồng bộ")
            if not len(v2["labels"]["id"]) or not v2["support"]:
                raise ValueError("thiếu dòng nhãn hoặc số điểm LiDAR")
            for table in (v2["labels"], v2["preds"], v1["preds"]):
                if ((table["frame"] < 0) | (table["frame"] >= n)).any():
                    raise ValueError("CSV có frame ngoài phạm vi")
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise ValueError(f"{seq}: {exc}") from exc
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pack", type=Path, default=ROOT / "student_pack",
                        help="thư mục student_pack (mặc định nằm cạnh error_triage.html)")
    args = parser.parse_args()
    if sys.version_info < (3, 10):
        parser.exit(1, "Cần Python 3.10 trở lên.\n")
    try:
        check_pack(args.pack)
    except ImportError as exc:
        parser.exit(1, f"Không nạp được evalkit hoặc numpy: {exc}. Chạy python -m pip install -r requirements.txt.\n")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(1, f"Gói chưa sẵn sàng: {exc}. Kiểm tra thư mục giải nén và báo coach nếu cần.\n")
    print("Sẵn sàng.")


if __name__ == "__main__":
    main()
