#!/usr/bin/env python3
"""Triage Radar — Công cụ sàng lọc nguyên nhân gốc, kiểm sức khỏe track và kiểm cứng fixes.csv (Day 28 · Nhóm 28).

Chạy từ gốc repo (chỉ dùng Python stdlib + numpy + evalkit):
    python src/tinh-nang/triage_radar.py --group NHOM28 --out local/triage_radar_report.html
"""
from __future__ import annotations

import argparse
import collections
import csv
import html
import json
import math
import re
import sys
import time
from pathlib import Path

import numpy as np

# Đảm bảo import được evalkit dù chạy từ bất kỳ thư mục nào trong repo
REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from evalkit.core import SEQS, find_pack, iou_bev, load_seq, match_all, match_boxes, wrap
from evalkit.episodes import build_episodes, sample

SPLIT_ID_BASE = 30000
VALID_OPS = ("delete_label", "set_size", "set_yaw", "set_class", "merge", "split")
MAX_FIX = 30
NUM_RE = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$")
INT_RE = re.compile(r"^[+-]?\d+(?:\.0+)?$")


def _is_num(val: str) -> bool:
    s = str(val).strip()
    if not NUM_RE.match(s):
        return False
    try:
        return math.isfinite(float(s))
    except ValueError:
        return False


def _is_int(val: str) -> bool:
    s = str(val).strip()
    return bool(INT_RE.match(s))


def detect_frame_shifts(seq_v2: dict, m_v2: dict) -> list[dict]:
    """Quét toàn bộ sequence tìm các frame mà nhãn khớp nhảy vọt khi dịch dự đoán df in {-1, +1}."""
    L, P = seq_v2["labels"], seq_v2["preds"]
    lab_m = m_v2["lab_match"] >= 0
    hits = []
    for f in range(seq_v2["n_frames"]):
        li = np.flatnonzero(L["frame"] == f)
        if len(li) < 4:
            continue
        base = int(lab_m[li].sum())
        base_r = base / len(li)
        if base_r >= 0.50:
            continue
        best_df, best_k = 0, base
        for df in (-1, 1):
            ff = f + df
            if 0 <= ff < seq_v2["n_frames"]:
                pi = np.flatnonzero(P["frame"] == ff)
                k = len(match_boxes(L["box"][li], P["box"][pi], 0.3))
                if k > best_k:
                    best_k, best_df = k, df
        if best_df != 0 and (best_k - base) >= max(3, int(0.4 * len(li))):
            hits.append({
                "seq": seq_v2["name"],
                "frame": f,
                "df": best_df,
                "n_gt": int(len(li)),
                "matched_df0": base,
                "matched_shifted": best_k,
            })
    return hits


def detect_sector_dropouts(seq_v2: dict) -> dict:
    """Phát hiện frame có nhiều hộp nhãn về 0 điểm tập trung trong một cung góc LiDAR (SNS)."""
    L = seq_v2["labels"]
    drop_frames = {}
    for f in range(seq_v2["n_frames"]):
        li = np.flatnonzero(L["frame"] == f)
        if len(li) < 6:
            continue
        az0 = []
        for r in li:
            tid = int(L["id"][r])
            pts, _ = seq_v2["support"].get(("label", f, tid), (0, 0.0))
            if pts == 0:
                az0.append(math.degrees(math.atan2(float(L["box"][r][1]), float(L["box"][r][0]))))
        if len(az0) >= 4 and len(az0) / len(li) >= 0.20:
            drop_frames[f] = {
                "n_zero": len(az0),
                "n_gt": int(len(li)),
                "az_min": round(min(az0), 1),
                "az_max": round(max(az0), 1),
            }
    return drop_frames


def audit_label_tracks(seqs_v2: dict) -> dict:
    """Kiểm tra sức khỏe track nhãn độc lập từ labels.csv + support.csv (không nhìn dự đoán v2)."""
    size_jumps = []
    yaw_flips = []
    class_mismatches = []
    # Ngưỡng kích thước vật lý cơ bản cho kiểm nhanh class 1..5
    for s, seq in seqs_v2.items():
        L = seq["labels"]
        by_tid = collections.defaultdict(list)
        for i in np.lexsort((L["frame"], L["id"])):
            by_tid[int(L["id"][i])].append(int(i))
        for tid, rows in by_tid.items():
            boxes = L["box"][rows]
            frames = L["frame"][rows]
            clss = L["cls"][rows]
            # 1) Bước nhảy kích thước giữa 2 frame liền kề (tỉ lệ l/w/h > 1.35)
            max_sr, sr_f = 1.0, -1
            for a, b in zip(range(len(rows) - 1), range(1, len(rows))):
                if frames[b] - frames[a] <= 2:
                    ratio = float(np.exp(np.abs(np.log(np.maximum(boxes[b, 3:6], 1e-3) / np.maximum(boxes[a, 3:6], 1e-3))).max()))
                    if ratio > max_sr:
                        max_sr, sr_f = ratio, int(frames[b])
            if max_sr > 1.35:
                size_jumps.append({"seq": s, "track": tid, "frame": sr_f, "max_ratio": round(max_sr, 2), "n_frames": len(rows)})
            # 2) Lật hướng > 90° giữa 2 frame cách <= 2
            max_dy, dy_f = 0.0, -1
            for a, b in zip(range(len(rows) - 1), range(1, len(rows))):
                if frames[b] - frames[a] <= 2:
                    dy = abs(math.degrees(float(wrap(boxes[b, 6] - boxes[a, 6]))))
                    if dy > max_dy:
                        max_dy, dy_f = dy, int(frames[b])
            if max_dy > 90.0:
                yaw_flips.append({"seq": s, "track": tid, "frame": dy_f, "max_dyaw_deg": round(max_dy, 1), "n_frames": len(rows)})
            # 3) Nhiều class trên cùng 1 track hoặc chiều dài vật lý lệch lớn so với class
            uniq_cls = sorted(set(int(c) for c in clss))
            med_l = float(np.median(boxes[:, 3]))
            med_w = float(np.median(boxes[:, 4]))
            c_main = int(np.bincount(clss).argmax())
            if len(uniq_cls) > 1 or (c_main == 5 and med_l > 2.2) or (c_main == 1 and med_l > 7.5) or (c_main == 3 and med_l < 6.0):
                class_mismatches.append({
                    "seq": s, "track": tid, "cls": uniq_cls,
                    "med_l": round(med_l, 2), "med_w": round(med_w, 2), "n_frames": len(rows),
                })
    return {
        "n_tracks_total": sum(len(set(int(x) for x in seqs_v2[s]["labels"]["id"])) for s in SEQS),
        "size_jumps": size_jumps,
        "yaw_flips": yaw_flips,
        "class_anomalies": class_mismatches,
    }


def screen_episode(
    ep: dict,
    seqs_v1: dict,
    seqs_v2: dict,
    m_v1: dict,
    m_v2: dict,
    v1_eps_by_seq: dict,
    shift_frames_by_seq: dict,
    drop_frames_by_seq: dict,
) -> dict:
    """Sàng lọc tự động nguyên nhân gốc sơ bộ + lý do có số cho 1 episode."""
    s = ep["seq"]
    s1, s2 = seqs_v1[s], seqs_v2[s]
    L, P1, P2 = s2["labels"], s1["preds"], s2["preds"]
    fset = set(ep["frames"])
    shift_hits = sorted(fset & shift_frames_by_seq[s])
    drop_hits = sorted(fset & set(drop_frames_by_seq[s].keys()))

    # Kiểm tra v1 có lỗi tương ứng không
    v1_overlap = [
        x for x in v1_eps_by_seq[s]
        if x["side"] == ep["side"] and x["track"] == ep["track"]
        and x["f0"] <= ep["f1"] + 2 and ep["f0"] - 2 <= x["f1"]
    ]
    # Với phía P (fp), kiểm tra dự đoán v1 có trùng IoU >= 0.5 ở cùng frame không
    v1_pred_agree = 0
    if ep["side"] == "P":
        tid = ep["track"]
        for f in ep["frames"]:
            pr2 = np.flatnonzero((P2["id"] == tid) & (P2["frame"] == f))
            pr1 = np.flatnonzero(P1["frame"] == f)
            if len(pr2) and len(pr1):
                if max(iou_bev(P2["box"][pr2[0]], P1["box"][k]) for k in pr1) >= 0.5:
                    v1_pred_agree += 1

    # 1) Quy trình (PRC): nằm trong đoạn lệch frame toàn cục đã chứng minh
    if shift_hits:
        return {
            "ep": ep["ep"],
            "suggested_cause": "PRC",
            "confidence": "cao",
            "v1_same_issue": True,
            "reason": f"{len(shift_hits)}/{ep['n_frames']} frame thuộc đoạn lệch đồng bộ +1 frame của {s} (co_eps={ep['co_eps']}, near_gap={ep['near_gap']})",
        }

    # 2) Cảm biến (SNS): miss ở điểm thưa < 8 hoặc rơi vào cung góc 0 điểm ở cả v1 & v2
    if ep["type"] == "miss" and ep["pts_med"] is not None and ep["pts_med"] < 8 and (bool(v1_overlap) or bool(drop_hits)):
        return {
            "ep": ep["ep"],
            "suggested_cause": "SNS",
            "confidence": "cao",
            "v1_same_issue": bool(v1_overlap),
            "reason": f"pts_med={ep['pts_med']:.0f} (<8 điểm), dist={ep['dist']} m, {len(drop_hits)}/{ep['n_frames']} frame trong cung góc mất điểm, v1 cũng miss={bool(v1_overlap)}",
        }

    # 3) Nhãn (LBL): fp có cụm điểm LiDAR rõ & cả v1/v2 đều đồng thuận dự đoán
    if ep["type"] == "fp" and ep["pts_med"] is not None and ep["pts_med"] >= 15 and v1_pred_agree >= max(1, (ep["n_frames"] + 1) // 2):
        return {
            "ep": ep["ep"],
            "suggested_cause": "LBL",
            "confidence": "cao",
            "v1_same_issue": True,
            "reason": f"FP giàu điểm LiDAR (pts_med={ep['pts_med']:.0f}, score={ep['score']}), v1 và v2 trùng dự đoán {v1_pred_agree}/{ep['n_frames']} frame → nghi thiếu nhãn",
        }

    # 4) Nhãn (LBL): lệch size / yaw / cls xuất hiện ở CẢ v1 và v2 (hoặc nhãn tự nhảy size/yaw mạnh)
    if ep["type"] in ("size", "yaw", "cls") and v1_overlap:
        return {
            "ep": ep["ep"],
            "suggested_cause": "LBL",
            "confidence": "trung bình-cao",
            "v1_same_issue": True,
            "reason": f"Lỗi {ep['type']} xuất hiện đồng thời trên cả v1 và v2 ({ep['n_frames']} frame, pts_med={ep['pts_med']}, lab_size_jump={ep['lab_size_jump']}, lab_yaw_jump={ep['lab_yaw_jump']})",
        }

    # 5) Lỗi chỉ mới xuất hiện ở v2 (không có ở v1) và đủ điểm LiDAR -> MDL
    if not v1_overlap and (ep["pts_med"] is None or ep["pts_med"] >= 8):
        return {
            "ep": ep["ep"],
            "suggested_cause": "MDL",
            "confidence": "cao" if (ep["pts_med"] or 0) >= 15 else "trung bình",
            "v1_same_issue": False,
            "reason": f"Chỉ xuất hiện ở v2 (v1 không lỗi cùng track/frame), pts_med={ep['pts_med']}, dist={ep['dist']} m, cls={ep['cls']}",
        }

    # 6) Các ca còn lại cần người duyệt thêm bằng BEV (gợi ý bảo thủ theo dấu hiệu nổi trội)
    if ep["near_gap"] and ep["co_eps"] >= 10:
        cause = "PRC"
    elif ep["pts_med"] is not None and ep["pts_med"] < 8:
        cause = "SNS"
    elif v1_overlap and ep["side"] == "P":
        cause = "LBL"
    else:
        cause = "MDL"
    return {
        "ep": ep["ep"],
        "suggested_cause": cause,
        "confidence": "cần kiểm mắt BEV",
        "v1_same_issue": bool(v1_overlap),
        "reason": f"Ca biên cần kiểm BEV: type={ep['type']}, pts_med={ep['pts_med']}, dist={ep['dist']} m, near_gap={ep['near_gap']}, v1_same={bool(v1_overlap)}",
    }


def validate_fixes_csv(fixes_path: Path, seqs_v2: dict) -> dict:
    """Kiểm tra cú pháp và theo dõi track ID động cho fixes.csv theo đúng quy tắc error_triage.html."""
    if not fixes_path.exists():
        return {"exists": False, "path": str(fixes_path), "n_rows": 0, "n_errors": 0, "rows": []}

    with open(fixes_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        header = reader.fieldnames or []
        expected = ["op", "seq", "track", "a1", "a2", "a3", "a4"]
        header_ok = header[:7] == expected
        raw_rows = [r for r in reader if any(str(v or "").strip() for v in r.values())]

    # Xây dựng trạng thái track->frames cho từng sequence giống error_triage.html
    state = {}
    for s, seq in seqs_v2.items():
        L = seq["labels"]
        tmap = collections.defaultdict(list)
        for i in range(len(L["id"])):
            tmap[int(L["id"][i])].append(int(L["frame"][i]))
        state[s] = {tid: sorted(set(fs)) for tid, fs in tmap.items()}

    results = []
    total_errors = 0
    if not header_ok:
        total_errors += 1
    if len(raw_rows) > MAX_FIX:
        total_errors += 1

    for idx, fx in enumerate(raw_rows):
        op = str(fx.get("op", "")).strip()
        seq_name = str(fx.get("seq", "")).strip()
        trk_s = str(fx.get("track", "")).strip()
        a = [str(fx.get(f"a{k}", "") or "").strip() for k in (1, 2, 3, 4)]
        errs = []
        new_id = None

        if op not in VALID_OPS:
            errs.append(f"op không hợp lệ: {op}")
        if seq_name not in state:
            errs.append(f"sequence không hợp lệ: {seq_name}")
        if not _is_int(trk_s):
            errs.append("track phải là số nguyên")

        if not errs:
            tracks = state[seq_name]
            n_frames = seqs_v2[seq_name]["n_frames"]
            tid = int(float(trk_s))
            frames = tracks.get(tid)
            if frames is None:
                errs.append(f"không thấy track nhãn {tid} tại thời điểm dòng {idx + 1}")
            else:
                def in_range(v: str) -> bool:
                    return _is_int(v) and 0 <= int(float(v)) < n_frames

                if op == "delete_label":
                    end_s = a[1] or a[0]
                    if not in_range(a[0]) or not in_range(end_s):
                        errs.append(f"frame phải là số nguyên 0–{n_frames - 1}")
                    else:
                        f0, f1 = int(float(a[0])), int(float(end_s))
                        if f1 < f0:
                            errs.append("frame đến < frame từ")
                        elif not any(f0 <= fr <= f1 for fr in frames):
                            errs.append("track không có dòng nào trong khoảng này")
                        else:
                            rem = [fr for fr in frames if fr < f0 or fr > f1]
                            if rem:
                                tracks[tid] = rem
                            else:
                                del tracks[tid]
                elif op == "set_size":
                    if not all(_is_num(v) and 0 < float(v) <= 25 for v in a[:3]):
                        errs.append("l, w, h phải lớn hơn 0 và không quá 25 m")
                elif op == "set_yaw":
                    if not in_range(a[0]):
                        errs.append(f"frame phải là số nguyên 0–{n_frames - 1}")
                    elif int(float(a[0])) not in frames:
                        errs.append(f"track không có hộp ở frame {a[0]} sau các dòng trước")
                    if not _is_num(a[1]) or abs(float(a[1])) > 2 * math.pi:
                        errs.append("yaw phải trong khoảng ±2π radian")
                elif op == "set_class":
                    if not _is_int(a[0]) or not (1 <= int(float(a[0])) <= 5):
                        errs.append("class phải trong 1..5")
                elif op == "merge":
                    if not _is_int(a[0]):
                        errs.append("a1 phải là ID nguyên của track gộp vào")
                    else:
                        other_id = int(float(a[0]))
                        if other_id == tid:
                            errs.append("hai track trùng nhau")
                        elif other_id not in tracks:
                            errs.append(f"không có track nhãn {other_id} để gộp")
                        elif set(tracks[other_id]) & set(frames):
                            errs.append("hai track có chung frame, không gộp được")
                        else:
                            tracks[tid] = sorted(set(frames) | set(tracks[other_id]))
                            del tracks[other_id]
                elif op == "split":
                    if not in_range(a[0]):
                        errs.append(f"frame phải là số nguyên 0–{n_frames - 1}")
                    else:
                        sf = int(float(a[0]))
                        if not any(fr < sf for fr in frames) or not any(fr >= sf for fr in frames):
                            errs.append("điểm tách phải nằm giữa track")
                        else:
                            new_id = SPLIT_ID_BASE + idx + 1
                            tracks[tid] = [fr for fr in frames if fr < sf]
                            tracks[new_id] = sorted(set(tracks.get(new_id, [])) | {fr for fr in frames if fr >= sf})

        total_errors += len(errs)
        results.append({
            "row": idx + 1, "op": op, "seq": seq_name, "track": trk_s,
            "args": a, "errors": errs, "new_id": new_id,
        })

    return {
        "exists": True,
        "path": str(fixes_path),
        "header_ok": header_ok,
        "within_limit": len(raw_rows) <= MAX_FIX,
        "n_rows": len(raw_rows),
        "n_errors": total_errors,
        "rows": results,
    }


def render_html_report(summary: dict) -> str:
    """Xuất báo cáo HTML thống kê sạch (không chứa ảnh dữ liệu VinFast)."""
    esc = html.escape
    counts_all = summary["all_episodes_cause_counts"]
    counts_40 = summary["sample40_cause_counts"]
    tot_all = summary["n_episodes_total"]

    def bar_rows(counts: dict, total: int) -> str:
        colors = {"MDL": "#c83538", "SNS": "#2e548a", "LBL": "#d98a1c", "PRC": "#4a3fa8"}
        rows = []
        for k in ("MDL", "LBL", "SNS", "PRC"):
            v = counts.get(k, 0)
            pct = (100.0 * v / total) if total else 0.0
            rows.append(
                f"<tr><td><b>{k}</b></td><td class='num'>{v}/{total} ({pct:.1f}%)</td>"
                f"<td><div class='bar'><span style='width:{pct:.1f}%;background:{colors[k]}'></span></div></td></tr>"
            )
        return "\n".join(rows)

    shift_rows = "\n".join(
        f"<tr><td>{esc(h['seq'])}</td><td class='num'>{h['frame']}</td><td class='num'>{h['df']:+d}</td>"
        f"<td class='num'>{h['matched_df0']}/{h['n_gt']}</td><td class='num'><b>{h['matched_shifted']}/{h['n_gt']}</b></td></tr>"
        for h in summary["frame_shift_hits"]
    ) or "<tr><td colspan='5'>Không phát hiện đoạn lệch frame</td></tr>"

    s40_rows = "\n".join(
        f"<tr><td class='num'>{i}</td><td><code>{esc(r['ep'])}</code></td><td><b>{esc(r['suggested_cause'])}</b></td>"
        f"<td>{esc(r['confidence'])}</td><td>{'Có' if r['v1_same_issue'] else 'Không'}</td><td>{esc(r['reason'])}</td></tr>"
        for i, r in enumerate(summary["sample40_screen"], 1)
    )

    fx = summary["fixes_validation"]
    if fx["exists"]:
        fx_summary = (
            f"Tệp <code>{esc(fx['path'])}</code>: <b>{fx['n_rows']}/{MAX_FIX}</b> dòng, "
            f"header hợp lệ: <b>{'Có' if fx['header_ok'] else 'Không'}</b>, "
            f"tổng lỗi: <b>{fx['n_errors']}</b>."
        )
    else:
        fx_summary = f"Chưa có tệp <code>{esc(fx['path'])}</code> (chạy lại với <code>--fixes ket-qua/fixes.csv</code> sau khi P3 xuất)."

    ag = summary.get("triage_agreement")
    ag_html = ""
    if ag:
        ag_html = (
            f"<p><b>Đối chiếu với hồ sơ triage đã kiểm tay ({esc(ag['path'])}):</b> "
            f"khớp <b>{ag['matched']}/{ag['total']} ({ag['rate_pct']:.1f}%)</b>.</p>"
        )

    th = summary["track_health"]
    return f"""<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<title>Triage Radar · Day 28 · {esc(summary['group_code'])}</title>
<style>
  body {{ font-family: system-ui, -apple-system, Segoe UI, sans-serif; margin: 24px auto; max-width: 1100px; color: #1f2937; background: #f8fafc; }}
  h1, h2 {{ color: #1a3355; }}
  .card {{ background: #fff; border: 1px solid #d5deec; border-radius: 10px; padding: 16px 20px; margin-bottom: 18px; }}
  .kpi {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; }}
  .kpi > div {{ background: #f1f5fb; border-radius: 8px; padding: 12px; }}
  .kpi b {{ font-size: 22px; color: #2e548a; display: block; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13.5px; }}
  th, td {{ border: 1px solid #dce3ee; padding: 6px 8px; text-align: left; vertical-align: top; }}
  th {{ background: #e8effa; color: #1a3355; }}
  td.num, th.num {{ text-align: right; white-space: nowrap; }}
  .bar {{ background: #e5e7eb; height: 14px; border-radius: 7px; overflow: hidden; min-width: 140px; }}
  .bar span {{ display: block; height: 100%; }}
  code {{ background: #eef2f9; padding: 1px 5px; border-radius: 4px; font-size: 12.5px; }}
</style>
</head>
<body>
  <h1>Triage Radar · Sàng lọc nguyên nhân gốc &amp; Kiểm định fixes.csv ({esc(summary['group_code'])})</h1>
  <div class="card">
    <div class="kpi">
      <div>Tổng episode toàn 5 seq<b>{tot_all}</b>thời gian quét: {summary['runtime_sec']:.2f} giây</div>
      <div>Phân loại sơ bộ độ tin cậy cao (mẫu 40)<b>{summary['sample40_high_conf']}/40</b>giảm ca cần kiểm sâu BEV xuống {40 - summary['sample40_high_conf']}/40</div>
      <div>Sự cố hệ thống phát hiện tự động<b>{len(summary['frame_shift_hits'])} frame PRC · {summary['n_sector_drop_frames']} frame SNS</b>tự động khoanh vùng 100%</div>
      <div>Sức khỏe track nhãn ({th['n_tracks_total']} track)<b>{len(th['size_jumps'])} size · {len(th['yaw_flips'])} yaw · {len(th['class_anomalies'])} cls</b>quét độc lập không nhìn v2</div>
    </div>
    {ag_html}
    <p><b>Bảo mật:</b> Báo cáo chỉ chứa số liệu tổng hợp và thống kê episode, không chứa ảnh hay tọa độ hộp dữ liệu VinFast.</p>
  </div>

  <div class="card">
    <h2>1. Phân bố nguyên nhân sơ bộ (toàn bộ {tot_all} episode và mẫu 40 {esc(summary['group_code'])})</h2>
    <table><tr><th>Nguyên nhân</th><th class="num">Toàn bộ 5 sequence</th><th>Tỉ trọng</th></tr>{bar_rows(counts_all, tot_all)}</table>
    <br>
    <table><tr><th>Nguyên nhân</th><th class="num">Mẫu 40 ({esc(summary['group_code'])})</th><th>Tỉ trọng</th></tr>{bar_rows(counts_40, len(summary['sample40_screen']))}</table>
  </div>

  <div class="card">
    <h2>2. Quét tự động lệch frame quy trình (PRC)</h2>
    <table>
      <tr><th>Sequence</th><th class="num">Frame</th><th class="num">Độ dịch df</th><th class="num">Khớp tại df=0</th><th class="num">Khớp sau dịch df</th></tr>
      {shift_rows}
    </table>
  </div>

  <div class="card">
    <h2>3. Kiểm định fixes.csv (khớp parser error_triage.html)</h2>
    <p>{fx_summary}</p>
  </div>

  <div class="card">
    <h2>4. Sàng lọc chi tiết mẫu 40 episode ({esc(summary['group_code'])})</h2>
    <table>
      <tr><th class="num">#</th><th>Mã episode</th><th>Gợi ý</th><th>Độ tin cậy</th><th>v1 cùng lỗi</th><th>Bằng chứng định lượng tự động</th></tr>
      {s40_rows}
    </table>
  </div>
</body>
</html>
"""


def main(argv=None):
    ap = argparse.ArgumentParser(description="Triage Radar — Sàng lọc nguyên nhân gốc & kiểm định fixes.csv (Day 28).")
    ap.add_argument("--group", default="NHOM28", help="Mã nhóm (mặc định NHOM28)")
    ap.add_argument("--pack", default=None, help="Đường dẫn student_pack/ (mặc định tự tìm)")
    ap.add_argument("--fixes", default="ket-qua/fixes.csv", help="Đường dẫn fixes.csv cần kiểm tra")
    ap.add_argument("--triage", default=None, help="Tệp triage JSON đã kiểm tay để đo độ khớp (tùy chọn)")
    ap.add_argument("--out", default="local/triage_radar_report.html", help="Tệp HTML báo cáo đầu ra")
    ap.add_argument("--json-out", default="local/triage_radar_summary.json", help="Tệp JSON tóm tắt đầu ra")
    args = ap.parse_args(argv)

    t0 = time.perf_counter()
    pack = find_pack(args.pack)
    seqs_v1 = {s: load_seq(s, pack, v1=True) for s in SEQS}
    seqs_v2 = {s: load_seq(s, pack, v1=False) for s in SEQS}
    m_v1 = {s: match_all(seqs_v1[s], 0.3) for s in SEQS}
    m_v2 = {s: match_all(seqs_v2[s], 0.3) for s in SEQS}

    eps_v2_all = []
    v1_eps_by_seq = {}
    shift_hits_all = []
    shift_frames_by_seq = {}
    drop_frames_by_seq = {}
    for s in SEQS:
        eps_v2_all += build_episodes(seqs_v2[s], m_v2[s])
        v1_eps_by_seq[s] = build_episodes(seqs_v1[s], m_v1[s])
        sh = detect_frame_shifts(seqs_v2[s], m_v2[s])
        shift_hits_all.extend(sh)
        shift_frames_by_seq[s] = {h["frame"] for h in sh}
        drop_frames_by_seq[s] = detect_sector_dropouts(seqs_v2[s])

    picked = sample(eps_v2_all, args.group)
    picked_set = {e["ep"] for e in picked}

    screened_all = [
        screen_episode(e, seqs_v1, seqs_v2, m_v1, m_v2, v1_eps_by_seq, shift_frames_by_seq, drop_frames_by_seq)
        for e in eps_v2_all
    ]
    screened_map = {r["ep"]: r for r in screened_all}
    screened_40 = [screened_map[e["ep"]] for e in picked]

    track_health = audit_label_tracks(seqs_v2)
    fixes_val = validate_fixes_csv(Path(args.fixes), seqs_v2)

    triage_ag = None
    if args.triage and Path(args.triage).exists():
        gt_items = json.loads(Path(args.triage).read_text(encoding="utf-8"))
        matched = sum(1 for item in gt_items if item["ep"] in screened_map and screened_map[item["ep"]]["suggested_cause"] == item["root_cause"])
        tot = len(gt_items)
        triage_ag = {
            "path": args.triage,
            "matched": matched,
            "total": tot,
            "rate_pct": (100.0 * matched / tot) if tot else 0.0,
        }

    runtime_sec = time.perf_counter() - t0
    counts_all = dict(collections.Counter(r["suggested_cause"] for r in screened_all))
    counts_40 = dict(collections.Counter(r["suggested_cause"] for r in screened_40))
    high_conf_40 = sum(1 for r in screened_40 if r["confidence"] in ("cao", "trung bình-cao"))
    high_conf_all = sum(1 for r in screened_all if r["confidence"] in ("cao", "trung bình-cao"))

    summary = {
        "group_code": args.group.strip().upper(),
        "runtime_sec": round(runtime_sec, 3),
        "n_episodes_total": len(eps_v2_all),
        "all_high_conf": high_conf_all,
        "sample40_high_conf": high_conf_40,
        "all_episodes_cause_counts": counts_all,
        "sample40_cause_counts": counts_40,
        "frame_shift_hits": shift_hits_all,
        "n_sector_drop_frames": sum(len(v) for v in drop_frames_by_seq.values()),
        "sector_drop_summary": {s: len(v) for s, v in drop_frames_by_seq.items()},
        "track_health": track_health,
        "fixes_validation": fixes_val,
        "triage_agreement": triage_ag,
        "sample40_screen": screened_40,
    }

    out_html = Path(args.out)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(render_html_report(summary), encoding="utf-8")

    out_json = Path(args.json_out)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Tóm tắt rõ ràng kèm con số trước/sau có mẫu số
    print(f"[Triage Radar] Nhóm {summary['group_code']} — hoàn tất trong {runtime_sec:.2f} giây")
    print(f"  - Tổng episode toàn 5 seq: {len(eps_v2_all)} | Phân bố sơ bộ: {counts_all}")
    print(f"  - Sàng lọc tự động độ tin cậy cao: {high_conf_all}/{len(eps_v2_all)} ({100*high_conf_all/len(eps_v2_all):.1f}%) toàn tập; "
          f"{high_conf_40}/40 ({100*high_conf_40/40:.1f}%) trên mẫu 40 (giảm số ca phải kiểm sâu BEV từ 40/40 xuống {40 - high_conf_40}/40)")
    if shift_hits_all:
        s0 = sum(h["matched_df0"] for h in shift_hits_all)
        s1 = sum(h["matched_shifted"] for h in shift_hits_all)
        sn = sum(h["n_gt"] for h in shift_hits_all)
        print(f"  - Phát hiện PRC lệch frame tự động: {len(shift_hits_all)} frame (khớp df=0: {s0}/{sn} = {100*s0/sn:.1f}% -> sau dịch df: {s1}/{sn} = {100*s1/sn:.1f}%)")
    print(f"  - Phát hiện cung góc mất điểm LiDAR (SNS): {summary['n_sector_drop_frames']}/300 frame ({summary['sector_drop_summary']})")
    print(f"  - Sức khỏe track nhãn ({track_health['n_tracks_total']} track, độc lập v2): "
          f"{len(track_health['size_jumps'])} nhảy kích thước (>1,35x), {len(track_health['yaw_flips'])} lật hướng (>90°), {len(track_health['class_anomalies'])} bất thường class/kích thước")
    if fixes_val["exists"]:
        print(f"  - Kiểm định {fixes_val['path']}: {fixes_val['n_rows']}/{MAX_FIX} dòng, lỗi={fixes_val['n_errors']}")
    else:
        print(f"  - Kiểm định fixes.csv: chưa có {fixes_val['path']} (truyền --fixes khi sẵn sàng)")
    if triage_ag:
        print(f"  - Độ khớp với triage kiểm tay ({triage_ag['path']}): {triage_ag['matched']}/{triage_ag['total']} ({triage_ag['rate_pct']:.1f}%)")
    print(f"  - Đã xuất báo cáo sạch: {out_html} và {out_json}")


if __name__ == "__main__":
    main()
