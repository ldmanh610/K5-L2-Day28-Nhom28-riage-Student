"""Dòng lệnh evalkit.

  python -m evalkit --metrics all                 # chỉ số v2 gộp 5 sequence
  python -m evalkit --metrics sequence_01 --v1    # chỉ số v1 của một sequence
  python -m evalkit --metrics all --iou 0.5       # đổi ngưỡng IoU
  python -m evalkit --episodes sequence_01        # liệt kê episode lỗi (v2)
  python -m evalkit --sample MA_NHOM              # mẫu 40 episode -> ket-qua/sample40.json
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import sys
from pathlib import Path

from .core import SEQS, count_seq, load_seq, match_all, summarize
from .episodes import build_episodes, sample


def _seqs(arg):
    if arg in (None, "all"):
        return SEQS
    s = arg if arg.startswith("sequence_") else f"sequence_{int(arg):02d}"
    if s not in SEQS:
        sys.exit(f"Không có sequence {arg}. Chọn một trong {', '.join(SEQS)} hoặc all.")
    return [s]


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m evalkit", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--metrics", metavar="SEQ|all", help="tính recall, precision, IDSW, Frag")
    g.add_argument("--episodes", metavar="SEQ|all", help="liệt kê episode lỗi")
    g.add_argument("--sample", metavar="MA_NHOM", help="lấy mẫu 40 episode theo mã nhóm")
    ap.add_argument("--v1", action="store_true", help="dùng predictions_v1.csv thay cho v2")
    ap.add_argument("--iou", type=float, default=0.3, help="ngưỡng BEV IoU (mặc định 0.3)")
    ap.add_argument("--consecutive-idsw", action="store_true",
                    help="chỉ đếm ID switch khi lần khớp trước ở frame liền kề")
    ap.add_argument("--pack", help="đường dẫn student_pack/ (mặc định tự tìm, hoặc biến D28_PACK)")
    ap.add_argument("--out", default="ket-qua/sample40.json", help="tệp ghi mẫu (với --sample)")
    ap.add_argument("--json", action="store_true", help="in kết quả dạng JSON")
    a = ap.parse_args(argv)
    if a.sample is not None and not re.fullmatch(r"[A-Za-z0-9_-]{2,24}", a.sample.strip()):
        ap.error("Mã nhóm cần 2–24 chữ không dấu, số, dấu - hoặc _")

    if a.metrics:
        items, rows = [], []
        for s in _seqs(a.metrics):
            seq = load_seq(s, a.pack, a.v1)
            M = match_all(seq, a.iou)
            items.append((seq, M))
            rows.append((s, count_seq(seq, M, a.consecutive_idsw)))
        tot = summarize(items, a.consecutive_idsw)
        if a.json:
            print(json.dumps({"version": "v1" if a.v1 else "v2", "iou": a.iou,
                              "per_seq": dict(rows), "pooled": tot}, indent=2))
            return
        print(f"Phiên bản {'v1' if a.v1 else 'v2'}, BEV IoU >= {a.iou}")
        print(f"{'sequence':<13}{'GT':>7}{'Pred':>7}{'TP':>7}{'Recall':>9}{'Prec':>9}{'IDSW':>6}{'Frag':>6}")
        for s, c in rows + ([("GỘP", tot)] if len(rows) > 1 else []):
            rc = c["tp"] / c["n_gt"] if c["n_gt"] else float("nan")
            pr = c["tp"] / c["n_pred"] if c["n_pred"] else float("nan")
            print(f"{s:<13}{c['n_gt']:>7}{c['n_pred']:>7}{c['tp']:>7}{rc:>9.1%}{pr:>9.1%}{c['idsw']:>6}{c['frag']:>6}")
        return

    seqs = _seqs(a.episodes) if a.episodes else SEQS
    eps = []
    for s in seqs:
        seq = load_seq(s, a.pack, a.v1)
        eps += build_episodes(seq, match_all(seq, a.iou))

    if a.episodes:
        if a.json:
            print(json.dumps(eps, indent=1, ensure_ascii=False))
            return
        cnt = collections.Counter(e["type"] for e in eps)
        print(f"{len(eps)} episode: " + ", ".join(f"{t} {cnt[t]}" for t in ("miss", "fp", "id", "cls", "yaw", "size")))
        print(f"{'episode':<24}{'frame':>9}{'n':>4}{'cls':>4}{'điểm':>7}{'xa(m)':>7}{'gap':>5}{'score':>7}")
        for e in eps:
            pts = "-" if e["pts_med"] is None else f"{e['pts_med']:.0f}"
            d = "-" if e["dist"] is None else f"{e['dist']:.1f}"
            sc = "-" if e["score"] is None else f"{e['score']:.2f}"
            print(f"{e['ep']:<24}{e['f0']:>4}-{e['f1']:<4}{e['n_frames']:>4}{e['cls']:>4}{pts:>7}{d:>7}"
                  f"{'có' if e['near_gap'] else '':>5}{sc:>7}")
        return

    picked = sample(eps, a.sample)
    out = {"group_code": a.sample.strip().upper(), "version": "v1" if a.v1 else "v2", "iou": a.iou,
           "n_episodes_total": len(eps), "sample": [e["ep"] for e in picked]}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    cnt = collections.Counter(e["type"] for e in picked)
    print(f"Đã ghi {a.out}: {len(picked)} episode ({', '.join(f'{k} {v}' for k, v in sorted(cnt.items()))}) "
          f"trên tổng {len(eps)}.")
    print("Mẫu này phải trùng với mẫu error_triage.html hiện cho cùng mã nhóm.")


if __name__ == "__main__":
    main()
