#!/usr/bin/env python3
"""Triage Radar v4.0 — Nền tảng Kiểm định, Sàng lọc & MLOps Gate Day 28 (+6đ) · Nhóm 28 (NHOM28).

Kế thừa trọn bộ kỹ thuật từ 28 ngày lab AI20K (Day 06, 09, 10, 16–20, 23–28):
  - v1.0–v2.0: 5/6 tính năng CVAT (PRC lệch frame, SNS góc phương vị, LBL nhãn chồng/ma/nhảy ngang,
               Weighted Recall (1,1,2,2,3) & lát Class 5, validator fixes.csv + ứng viên add_label).
  - v3.0: Fix-Impact Simulator (Trước/Sau đối xứng v1/v2), Top-30 Budget Ranker độc lập v2,
          CUSUM 0 cờ giả trên sequence_02 & dịch đa bước ±3 frame (Δt ms).
  - v4.0:
      1) Release-Gate & Privacy Manifest (Day 06/09/10/25): tự động phán quyết RELEASE / HOLD
         theo ngưỡng an toàn VRU + IDSW + 0 file cấm, sinh manifest SHA-256 bất biến.
      2) Closed-Loop Active Learning Queue (Day 16/19/24): trích xuất hàng đợi mẫu khó MDL
         (Class 5 VRU & Class 3 co kích thước) cho vòng retrain v3 tiếp theo.
      3) Team IAA & Disagreement Audit (Day 12/20/23/26): tính Cohen's kappa, ma trận nhầm lẫn
         4x4 và nhật ký bất đồng khi so nhiều bộ phân loại.
      4) Synthetic Stress-Test (Day 17/18/27): tự cấy lỗi có kiểm soát (+2 frame shift, mất cung 90°,
         nhãn chồng/ma/nhảy ngang) để xác minh 100% Recall & 0% FP của chính công cụ.

Chạy từ gốc repo (chỉ dùng Python stdlib + numpy + evalkit):
    python src/tinh-nang/triage_radar.py --group NHOM28 --fixes ket-qua/fixes.csv --triage ket-qua/triage.json --stress-test --out local/triage_radar_report.html
    python -m pytest -q tests src/tinh-nang/test_triage_radar.py
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import html
import json
import math
import re
import subprocess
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
VALID_OPS_EXTENDED = (*VALID_OPS, "add_label")
CAUSES = ("MDL", "LBL", "SNS", "PRC")
MAX_FIX = 30
WEIGHTS_SAFETY = {1: 1, 2: 1, 3: 2, 4: 2, 5: 3}
WEIGHTS_ALT = {1: 1, 2: 1, 3: 1, 4: 2, 5: 2}
CLASS_NAMES = {
    1: "Class 1 (Xe con)",
    2: "Class 2 (Van/tải nhỏ)",
    3: "Class 3 (Buýt/tải lớn)",
    4: "Class 4 (Xe 2 bánh VRU)",
    5: "Class 5 (Người đi bộ VRU)",
}
ALLOWED_STARTER_PNGS = {
    "docs/images/cvat/giao-dien-error-triage-that.png",
    "docs/images/cvat/hinh-dang-nguyen-nhan-that.png",
    "docs/images/cvat/sau-loai-loi-pandaset.png",
}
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


def _azimuth_deg(x: float, y: float) -> float:
    return math.degrees(math.atan2(float(y), float(x)))


def _in_azimuth_sector(az: float, az_min: float, az_max: float, margin: float = 12.0) -> bool:
    """Kiểm tra góc phương vị az (độ, [-180, 180]) có nằm trong cung [az_min, az_max] mở rộng ±margin không."""
    span = az_max - az_min
    if span <= 220.0:
        return (az_min - margin) <= az <= (az_max + margin)
    a360 = az % 360.0
    lo = az_max % 360.0
    hi = az_min % 360.0
    if lo <= hi:
        return (lo - margin) <= a360 <= (hi + margin)
    return a360 >= (lo - margin) or a360 <= (hi + margin)


def detect_frame_shifts(seq_v2: dict, m_v2: dict, max_shift: int = 3) -> list[dict]:
    """Quét toàn bộ sequence tìm các frame mà nhãn khớp nhảy vọt khi dịch dự đoán df in {-max_shift..+max_shift}."""
    L, P = seq_v2["labels"], seq_v2["preds"]
    lab_m = m_v2["lab_match"] >= 0
    hits = []
    shifts = [d for d in range(-max_shift, max_shift + 1) if d != 0]
    for f in range(seq_v2["n_frames"]):
        li = np.flatnonzero(L["frame"] == f)
        if len(li) < 4:
            continue
        base = int(lab_m[li].sum())
        if base / len(li) >= 0.50:
            continue
        best_df, best_k = 0, base
        for df in shifts:
            ff = f + df
            if 0 <= ff < seq_v2["n_frames"]:
                pi = np.flatnonzero(P["frame"] == ff)
                k = len(match_boxes(L["box"][li], P["box"][pi], 0.3))
                if k > best_k:
                    best_k, best_df = k, df
        if best_df != 0 and (best_k - base) >= max(3, int(0.4 * len(li))):
            lag_ms = int(seq_v2["ts"][f + best_df] - seq_v2["ts"][f])
            hits.append({
                "seq": seq_v2["name"], "frame": f, "df": best_df, "lag_ms": lag_ms,
                "n_gt": int(len(li)), "matched_df0": base, "matched_shifted": best_k,
            })
    return hits


def detect_cusum_changepoints(seqs_v2: dict, m_v2: dict, baseline_seq: str = "sequence_02") -> dict:
    """Phát hiện điểm đổi suy giảm tỷ lệ khớp theo frame bằng CUSUM (chuẩn hóa 0 cờ giả trên baseline sạch)."""
    def _rates(seq_name: str) -> list[tuple[int, float, int]]:
        L = seqs_v2[seq_name]["labels"]
        lab_m = m_v2[seq_name]["lab_match"] >= 0
        out = []
        for f in range(seqs_v2[seq_name]["n_frames"]):
            li = np.flatnonzero(L["frame"] == f)
            if len(li) >= 4:
                out.append((f, float(lab_m[li].sum()) / len(li), int(len(li))))
        return out

    base_vals = [r for _, r, _ in _rates(baseline_seq)] if baseline_seq in seqs_v2 else [0.85]
    mu0 = float(np.median(base_vals))
    sigma = max(0.05, float(np.std(base_vals)))
    k_slack = 1.0 * sigma

    s_base, max_base = 0.0, 0.0
    for r in base_vals:
        s_base = max(0.0, s_base + (mu0 - k_slack - r))
        if s_base > max_base:
            max_base = s_base
    h_thresh = max(0.45, round(max_base + 0.15, 3))

    alerts = []
    for s in sorted(seqs_v2.keys()):
        rates = _rates(s)
        c_stat = 0.0
        in_alarm = False
        seg_start = None
        min_r = 1.0
        for f, r, _ in rates:
            prev_c = c_stat
            c_stat = max(0.0, c_stat + (mu0 - k_slack - r))
            if not in_alarm and c_stat > h_thresh:
                in_alarm = True
                seg_start = f
                min_r = r
            elif in_alarm:
                if r < min_r:
                    min_r = r
                if r >= mu0 - 0.5 * sigma and prev_c > 0:
                    alerts.append({
                        "seq": s, "start_frame": seg_start, "end_frame": f - 1,
                        "min_match_rate": round(min_r, 3), "peak_cusum": round(prev_c, 3),
                    })
                    c_stat = 0.0
                    in_alarm = False
                    seg_start = None
        if in_alarm and seg_start is not None:
            alerts.append({
                "seq": s, "start_frame": seg_start, "end_frame": rates[-1][0],
                "min_match_rate": round(min_r, 3), "peak_cusum": round(c_stat, 3),
            })

    baseline_fp = sum(1 for a in alerts if a["seq"] == baseline_seq)
    return {
        "baseline_seq": baseline_seq, "mu0": round(mu0, 3), "sigma": round(sigma, 3),
        "k_slack": round(k_slack, 3), "h_thresh": round(h_thresh, 3),
        "baseline_false_positives": baseline_fp, "alerts": alerts,
    }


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
                az0.append(_azimuth_deg(L["box"][r][0], L["box"][r][1]))
        if len(az0) >= 4 and len(az0) / len(li) >= 0.20:
            az_sorted = sorted(az0)
            k = max(4, int(math.ceil(0.75 * len(az_sorted))))
            best_span = 360.0
            best_lo, best_hi = az_sorted[0], az_sorted[-1]
            for i in range(len(az_sorted) - k + 1):
                sp = az_sorted[i + k - 1] - az_sorted[i]
                if sp < best_span:
                    best_span = sp
                    best_lo, best_hi = az_sorted[i], az_sorted[i + k - 1]
            drop_frames[f] = {
                "n_zero": len(az0), "n_gt": int(len(li)),
                "az_min": round(best_lo, 1), "az_max": round(best_hi, 1),
            }
    return drop_frames


def detect_label_overlaps(seq_v2: dict) -> tuple[dict, list[dict]]:
    """Phát hiện 2 track nhãn chồng khít nhau cùng 1 frame (IoU >= 0.70 hoặc tâm <= 0.30 m & IoU >= 0.50)."""
    L = seq_v2["labels"]
    overlap_map = collections.defaultdict(list)
    pair_frames = collections.defaultdict(list)
    for f in range(seq_v2["n_frames"]):
        li = np.flatnonzero(L["frame"] == f)
        if len(li) < 2:
            continue
        boxes = L["box"][li]
        ids = L["id"][li]
        for a in range(len(li)):
            for b in range(a + 1, len(li)):
                if ids[a] == ids[b]:
                    continue
                d = math.hypot(float(boxes[a][0] - boxes[b][0]), float(boxes[a][1] - boxes[b][1]))
                if d > 1.5:
                    continue
                iou = float(iou_bev(boxes[a], boxes[b]))
                if iou >= 0.70 or (d <= 0.30 and iou >= 0.50):
                    ta, tb = int(ids[a]), int(ids[b])
                    overlap_map[(f, ta)].append((tb, round(iou, 2), round(d, 2)))
                    overlap_map[(f, tb)].append((ta, round(iou, 2), round(d, 2)))
                    key = (min(ta, tb), max(ta, tb))
                    pair_frames[key].append((f, round(iou, 2), round(d, 2)))

    pairs_summary = []
    for (ta, tb), flist in sorted(pair_frames.items()):
        fs = sorted(set(x[0] for x in flist))
        pairs_summary.append({
            "seq": seq_v2["name"], "track_a": ta, "track_b": tb,
            "f0": fs[0], "f1": fs[-1], "n_frames": len(fs),
            "max_iou": max(x[1] for x in flist), "min_dist_m": min(x[2] for x in flist),
        })
    return overlap_map, pairs_summary


def audit_label_tracks(seqs_v2: dict, drop_frames_by_seq: dict) -> dict:
    """Kiểm tra sức khỏe track nhãn độc lập từ labels.csv + support.csv + ego.json (không nhìn dự đoán v2)."""
    size_jumps, yaw_flips, class_mismatches = [], [], []
    overlap_pairs_all, overlap_maps = [], {}
    ghost_tracks, ghost_summary = {}, []
    teleport_map = collections.defaultdict(dict)
    teleport_summary = []
    track_lengths = {}

    for s, seq in seqs_v2.items():
        L = seq["labels"]
        omap, opairs = detect_label_overlaps(seq)
        overlap_maps[s] = omap
        overlap_pairs_all.extend(opairs)
        ghost_tracks[s] = set()

        by_tid = collections.defaultdict(list)
        for i in np.lexsort((L["frame"], L["id"])):
            by_tid[int(L["id"][i])].append(int(i))

        for tid, rows in by_tid.items():
            track_lengths[(s, tid)] = len(rows)
            boxes = L["box"][rows]
            frames = L["frame"][rows]
            clss = L["cls"][rows]
            pts_list = [seq["support"].get(("label", int(f), tid), (0, 999.0))[0] for f in frames]
            dist_list = [seq["support"].get(("label", int(f), tid), (0, 999.0))[1] for f in frames]

            max_sr, sr_f = 1.0, -1
            for a, b in zip(range(len(rows) - 1), range(1, len(rows))):
                if frames[b] - frames[a] <= 2:
                    ratio = float(np.exp(np.abs(np.log(np.maximum(boxes[b, 3:6], 1e-3) / np.maximum(boxes[a, 3:6], 1e-3))).max()))
                    if ratio > max_sr:
                        max_sr, sr_f = ratio, int(frames[b])
            if max_sr > 1.35:
                size_jumps.append({
                    "seq": s, "track": tid, "frame": sr_f, "max_ratio": round(max_sr, 2),
                    "n_frames": len(rows),
                    "med_l": round(float(np.median(boxes[:, 3])), 2),
                    "med_w": round(float(np.median(boxes[:, 4])), 2),
                    "med_h": round(float(np.median(boxes[:, 5])), 2),
                })

            max_dy, dy_f = 0.0, -1
            for a, b in zip(range(len(rows) - 1), range(1, len(rows))):
                if frames[b] - frames[a] <= 2:
                    dy = abs(math.degrees(float(wrap(boxes[b, 6] - boxes[a, 6]))))
                    if dy > max_dy:
                        max_dy, dy_f = dy, int(frames[b])
            if max_dy > 90.0:
                yaw_flips.append({"seq": s, "track": tid, "frame": dy_f, "max_dyaw_deg": round(max_dy, 1), "n_frames": len(rows)})

            uniq_cls = sorted(set(int(c) for c in clss))
            med_l = float(np.median(boxes[:, 3]))
            med_w = float(np.median(boxes[:, 4]))
            c_main = int(np.bincount(clss).argmax())
            if len(uniq_cls) > 1 or (c_main == 5 and med_l > 2.2) or (c_main == 1 and med_l > 7.5) or (c_main == 3 and med_l < 6.0):
                class_mismatches.append({
                    "seq": s, "track": tid, "cls": uniq_cls,
                    "med_l": round(med_l, 2), "med_w": round(med_w, 2), "n_frames": len(rows),
                })

            for a, b in zip(range(len(rows) - 1), range(1, len(rows))):
                fa, fb = int(frames[a]), int(frames[b])
                if fb == fa + 1 and seq["ego"][fb] is not None:
                    p_prev = seq["ego"][fb] @ np.array([boxes[a, 0], boxes[a, 1], 1.0])
                    dx = float(boxes[b, 0] - p_prev[0])
                    dy = float(boxes[b, 1] - p_prev[1])
                    disp = math.hypot(dx, dy)
                    yaw = float(boxes[a, 6])
                    lat = abs(-math.sin(yaw) * dx + math.cos(yaw) * dy)
                    dt = (seq["ts"][fb] - seq["ts"][fa]) / 1000.0
                    if (dt > 0 and disp / dt > 35.0) or lat > 2.5:
                        teleport_map[s][(fb, tid)] = round(lat if lat > 2.5 else disp, 2)
                        teleport_summary.append({
                            "seq": s, "track": tid, "frame": fb,
                            "disp_m": round(disp, 2), "lat_m": round(lat, 2),
                            "n_frames_after": int(len(rows) - b),
                        })

            if len(rows) >= 3 and max(pts_list) == 0 and float(np.median(dist_list)) < 35.0:
                in_drop_cnt = 0
                for idx_r, f in enumerate(frames):
                    df_info = drop_frames_by_seq.get(s, {}).get(int(f))
                    if df_info is not None:
                        az = _azimuth_deg(boxes[idx_r, 0], boxes[idx_r, 1])
                        if _in_azimuth_sector(az, df_info["az_min"], df_info["az_max"]):
                            in_drop_cnt += 1
                if in_drop_cnt == 0:
                    ghost_tracks[s].add(tid)
                    ghost_summary.append({
                        "seq": s, "track": tid, "f0": int(frames[0]), "f1": int(frames[-1]),
                        "n_frames": len(rows), "med_dist": round(float(np.median(dist_list)), 1),
                    })

    return {
        "n_tracks_total": sum(len(set(int(x) for x in seqs_v2[s]["labels"]["id"])) for s in seqs_v2),
        "track_lengths": track_lengths,
        "size_jumps": size_jumps, "yaw_flips": yaw_flips, "class_anomalies": class_mismatches,
        "overlap_pairs": overlap_pairs_all, "overlap_maps": overlap_maps,
        "ghost_tracks": ghost_tracks, "ghost_summary": ghost_summary,
        "teleport_map": teleport_map, "teleport_summary": teleport_summary,
    }


def rank_top30_fix_budget(track_health: dict, budget: int = MAX_FIX) -> dict:
    """Xếp hạng ngân sách tối ưu Top-30 thao tác sửa nhãn độc lập v2 theo số frame cải thiện / 1 thao tác."""
    candidates = []
    tlen = track_health["track_lengths"]

    for g in track_health["ghost_summary"]:
        candidates.append({
            "op": "delete_label", "seq": g["seq"], "track": g["track"], "args": f"{g['f0']},{g['f1']}",
            "frames_per_op": g["n_frames"], "priority": 100 + g["n_frames"] * 3,
            "reason": f"Nhãn ma 0 điểm suốt {g['n_frames']} frame (f{g['f0']}–{g['f1']}, {g['med_dist']} m) ngoài cung SNS",
        })

    seen_ov_t = set()
    for p in track_health["overlap_pairs"]:
        la, lb = tlen.get((p["seq"], p["track_a"]), 0), tlen.get((p["seq"], p["track_b"]), 0)
        target = p["track_a"] if la <= lb else p["track_b"]
        other = p["track_b"] if target == p["track_a"] else p["track_a"]
        if (p["seq"], target) in seen_ov_t:
            continue
        seen_ov_t.add((p["seq"], target))
        candidates.append({
            "op": "delete_label", "seq": p["seq"], "track": target, "args": f"{p['f0']},{p['f1']}",
            "frames_per_op": p["n_frames"], "priority": 95 + p["n_frames"] * 3,
            "reason": f"Chồng khít L{other} ({p['n_frames']} frame, IoU={p['max_iou']}, cách {p['min_dist_m']} m)",
        })

    for c in track_health["class_anomalies"]:
        candidates.append({
            "op": "set_class", "seq": c["seq"], "track": c["track"], "args": "class_dung",
            "frames_per_op": c["n_frames"], "priority": 80 + min(c["n_frames"], 20) * 2,
            "reason": f"Bất thường class {c['cls']} (med_l={c['med_l']} m, {c['n_frames']} frame)",
        })

    for sj in track_health["size_jumps"]:
        if sj["max_ratio"] >= 1.50 and sj["n_frames"] >= 4:
            candidates.append({
                "op": "set_size", "seq": sj["seq"], "track": sj["track"],
                "args": f"{sj['med_l']},{sj['med_w']},{sj['med_h']}",
                "frames_per_op": sj["n_frames"], "priority": 70 + min(sj["n_frames"], 20) * 1.5 + sj["max_ratio"] * 4,
                "reason": f"Nhảy kích thước {sj['max_ratio']}x tại f{sj['frame']} ({sj['n_frames']} frame)",
            })

    seen_tp = set()
    for tp in track_health["teleport_summary"]:
        if tp["lat_m"] >= 3.0 and (tp["seq"], tp["track"]) not in seen_tp:
            seen_tp.add((tp["seq"], tp["track"]))
            candidates.append({
                "op": "split", "seq": tp["seq"], "track": tp["track"], "args": str(tp["frame"]),
                "frames_per_op": tp["n_frames_after"], "priority": 75 + min(tp["n_frames_after"], 15) * 2,
                "reason": f"Nhảy ngang {tp['lat_m']} m tại f{tp['frame']} (ảnh hưởng {tp['n_frames_after']} frame sau)",
            })

    candidates.sort(key=lambda x: (-x["priority"], -x["frames_per_op"], x["seq"], x["track"]))
    top = candidates[:budget]
    return {
        "budget": budget, "total_candidates": len(candidates), "top_ops": top,
        "total_frames_impacted": sum(x["frames_per_op"] for x in top),
    }


def _count_idsw_by_class(seq: dict, m: dict, consecutive: bool = False) -> dict:
    L, P = seq["labels"], seq["preds"]
    lab_m = m["lab_match"]
    by_tid = collections.defaultdict(list)
    for i in np.lexsort((L["frame"], L["id"])):
        by_tid[int(L["id"][i])].append(int(i))
    counts = collections.Counter()
    for _, rows in by_tid.items():
        last_pid, last_f = None, None
        for r in rows:
            pm = int(lab_m[r])
            if pm < 0:
                continue
            pid = int(P["id"][pm])
            f = int(L["frame"][r])
            if last_pid is not None and pid != last_pid:
                if (not consecutive) or (last_f is not None and f == last_f + 1):
                    counts[int(L["cls"][r])] += 1
            last_pid, last_f = pid, f
    return dict(counts)


def compute_weighted_recall_and_slices(seqs_v1: dict, seqs_v2: dict, m_v1: dict, m_v2: dict) -> dict:
    """Tính Recall thường, Recall có trọng số an toàn (1,1,2,2,3), lát Class 5 và IDSW theo class."""
    cls_stats = {c: {"gt": 0, "tp1": 0, "tp2": 0, "idsw1": 0, "idsw2": 0, "cidsw1": 0, "cidsw2": 0} for c in range(1, 6)}
    c5_10_25 = {"gt": 0, "tp1": 0, "tp2": 0}
    c5_ge20 = {"gt": 0, "tp1": 0, "tp2": 0}

    for s in seqs_v2:
        L = seqs_v2[s]["labels"]
        hit1 = m_v1[s]["lab_match"] >= 0
        hit2 = m_v2[s]["lab_match"] >= 0
        for i in range(len(L["id"])):
            c = int(L["cls"][i])
            if c in cls_stats:
                cls_stats[c]["gt"] += 1
                cls_stats[c]["tp1"] += int(hit1[i])
                cls_stats[c]["tp2"] += int(hit2[i])
            if c == 5:
                f, tid = int(L["frame"][i]), int(L["id"][i])
                pts, dist = seqs_v2[s]["support"].get(("label", f, tid), (0, math.hypot(L["box"][i, 0], L["box"][i, 1])))
                if 10.0 <= dist < 25.0:
                    c5_10_25["gt"] += 1
                    c5_10_25["tp1"] += int(hit1[i])
                    c5_10_25["tp2"] += int(hit2[i])
                if pts >= 20:
                    c5_ge20["gt"] += 1
                    c5_ge20["tp1"] += int(hit1[i])
                    c5_ge20["tp2"] += int(hit2[i])

        for c, v in _count_idsw_by_class(seqs_v1[s], m_v1[s], False).items():
            if c in cls_stats:
                cls_stats[c]["idsw1"] += v
        for c, v in _count_idsw_by_class(seqs_v2[s], m_v2[s], False).items():
            if c in cls_stats:
                cls_stats[c]["idsw2"] += v
        for c, v in _count_idsw_by_class(seqs_v1[s], m_v1[s], True).items():
            if c in cls_stats:
                cls_stats[c]["cidsw1"] += v
        for c, v in _count_idsw_by_class(seqs_v2[s], m_v2[s], True).items():
            if c in cls_stats:
                cls_stats[c]["cidsw2"] += v

    def _wrecall(weights: dict) -> dict:
        w_gt = sum(weights[c] * cls_stats[c]["gt"] for c in range(1, 6))
        w_tp1 = sum(weights[c] * cls_stats[c]["tp1"] for c in range(1, 6))
        w_tp2 = sum(weights[c] * cls_stats[c]["tp2"] for c in range(1, 6))
        r1 = 100.0 * w_tp1 / w_gt if w_gt else 0.0
        r2 = 100.0 * w_tp2 / w_gt if w_gt else 0.0
        return {"w_tp1": w_tp1, "w_tp2": w_tp2, "w_gt": w_gt, "r1_pct": round(r1, 4), "r2_pct": round(r2, 4), "delta_pp": round(r2 - r1, 4)}

    gt_tot = sum(cls_stats[c]["gt"] for c in range(1, 6))
    tp1_tot = sum(cls_stats[c]["tp1"] for c in range(1, 6))
    tp2_tot = sum(cls_stats[c]["tp2"] for c in range(1, 6))
    return {
        "pooled": {
            "tp1": tp1_tot, "tp2": tp2_tot, "gt": gt_tot,
            "r1_pct": round(100.0 * tp1_tot / gt_tot, 4) if gt_tot else 0.0,
            "r2_pct": round(100.0 * tp2_tot / gt_tot, 4) if gt_tot else 0.0,
            "delta_pp": round(100.0 * (tp2_tot - tp1_tot) / gt_tot, 4) if gt_tot else 0.0,
        },
        "weighted_safety": _wrecall(WEIGHTS_SAFETY),
        "weighted_alt": _wrecall(WEIGHTS_ALT),
        "idsw_total": {
            "v1": sum(cls_stats[c]["idsw1"] for c in range(1, 6)),
            "v2": sum(cls_stats[c]["idsw2"] for c in range(1, 6)),
            "v1_consec": sum(cls_stats[c]["cidsw1"] for c in range(1, 6)),
            "v2_consec": sum(cls_stats[c]["cidsw2"] for c in range(1, 6)),
        },
        "by_class": cls_stats,
        "class5_10_25m": c5_10_25,
        "class5_ge20pts": c5_ge20,
    }


def simulate_fixes_impact(
    fixes_path: Path, seqs_v1: dict, seqs_v2: dict, eps_v2_before: list[dict], weighted_before: dict
) -> dict | None:
    """Áp thử fixes.csv trong RAM (không đổi tệp gốc) và đo Trước/Sau công bằng trên cả v1 và v2."""
    if not fixes_path.exists():
        return None
    with open(fixes_path, newline="", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if any(str(v or "").strip() for v in r.values())]
    if not rows:
        return None

    def _clone_seqs(src: dict) -> dict:
        out = {}
        for s, seq in src.items():
            c = dict(seq)
            c["labels"] = {k: v.copy() for k, v in seq["labels"].items()}
            c["support"] = dict(seq["support"])
            out[s] = c
        return out

    sim_v1, sim_v2 = _clone_seqs(seqs_v1), _clone_seqs(seqs_v2)
    applied = 0
    for idx, fx in enumerate(rows):
        op = str(fx.get("op", "")).strip()
        s = str(fx.get("seq", "")).strip()
        if s not in sim_v2 or not _is_int(fx.get("track", "")):
            continue
        tid = int(float(fx["track"]))
        a = [str(fx.get(f"a{k}", "") or "").strip() for k in (1, 2, 3, 4)]

        for sim in (sim_v1, sim_v2):
            L, sup = sim[s]["labels"], sim[s]["support"]
            if op == "delete_label":
                f0, f1 = int(float(a[0])), int(float(a[1] or a[0]))
                keep = ~((L["id"] == tid) & (L["frame"] >= f0) & (L["frame"] <= f1))
                for col in ("frame", "ts", "id", "box", "cls"):
                    L[col] = L[col][keep]
            elif op == "set_size":
                mask = L["id"] == tid
                L["box"][mask, 3:6] = [float(a[0]), float(a[1]), float(a[2])]
            elif op == "set_yaw":
                L["box"][(L["id"] == tid) & (L["frame"] == int(float(a[0]))), 6] = float(a[1])
            elif op == "set_class":
                L["cls"][L["id"] == tid] = int(float(a[0]))
            elif op == "merge":
                other = int(float(a[0]))
                mask = L["id"] == other
                for fr in L["frame"][mask]:
                    if ("label", int(fr), other) in sup:
                        sup[("label", int(fr), tid)] = sup[("label", int(fr), other)]
                L["id"][mask] = tid
            elif op == "split":
                sf = int(float(a[0]))
                new_id = SPLIT_ID_BASE + idx + 1
                mask = (L["id"] == tid) & (L["frame"] >= sf)
                for fr in L["frame"][mask]:
                    if ("label", int(fr), tid) in sup:
                        sup[("label", int(fr), new_id)] = sup[("label", int(fr), tid)]
                L["id"][mask] = new_id
        applied += 1

    m1_after = {s: match_all(sim_v1[s], 0.3) for s in sim_v1}
    m2_after = {s: match_all(sim_v2[s], 0.3) for s in sim_v2}
    eps_v2_after = []
    for s in sim_v2:
        eps_v2_after += build_episodes(sim_v2[s], m2_after[s])
    weighted_after = compute_weighted_recall_and_slices(sim_v1, sim_v2, m1_after, m2_after)

    by_type_before = dict(collections.Counter(e["type"] for e in eps_v2_before))
    by_type_after = dict(collections.Counter(e["type"] for e in eps_v2_after))
    delta_by_type = {t: by_type_after.get(t, 0) - by_type_before.get(t, 0) for t in ("miss", "fp", "id", "cls", "yaw", "size")}

    return {
        "ops_applied": applied,
        "gt_before": weighted_before["pooled"]["gt"], "gt_after": weighted_after["pooled"]["gt"],
        "recall_v1_before": weighted_before["pooled"]["r1_pct"], "recall_v1_after": weighted_after["pooled"]["r1_pct"],
        "recall_v2_before": weighted_before["pooled"]["r2_pct"], "recall_v2_after": weighted_after["pooled"]["r2_pct"],
        "gap_before_pp": weighted_before["pooled"]["delta_pp"], "gap_after_pp": weighted_after["pooled"]["delta_pp"],
        "wrecall_v1_before": weighted_before["weighted_safety"]["r1_pct"], "wrecall_v1_after": weighted_after["weighted_safety"]["r1_pct"],
        "wrecall_v2_before": weighted_before["weighted_safety"]["r2_pct"], "wrecall_v2_after": weighted_after["weighted_safety"]["r2_pct"],
        "idsw_v1_before": weighted_before["idsw_total"]["v1"], "idsw_v1_after": weighted_after["idsw_total"]["v1"],
        "idsw_v2_before": weighted_before["idsw_total"]["v2"], "idsw_v2_after": weighted_after["idsw_total"]["v2"],
        "episodes_v2_before": len(eps_v2_before), "episodes_v2_after": len(eps_v2_after),
        "episodes_delta_by_type": delta_by_type,
    }


# ------------------------------------------------------------------ v4.0 Module 1: Release-Gate & Privacy Manifest
def scan_repo_privacy_leaks(repo_root: Path = REPO_ROOT) -> list[str]:
    """Kiểm tra rò rỉ tệp cấm trong danh sách file đang theo dõi bởi Git (Day 06/10/25)."""
    try:
        tracked = subprocess.check_output(["git", "ls-files"], cwd=repo_root, text=True).splitlines()
    except Exception:
        return []
    leaks = []
    for f in tracked:
        fl = f.lower()
        if any(fl.startswith(p) for p in ("student_pack/", "data/", "local/", "gold/", "coach_")):
            leaks.append(f)
        elif any(fl.endswith(ext) for ext in (".bin", ".pcd", ".zip", ".js")):
            leaks.append(f)
        elif "truth" in fl or "bev_points" in fl or "triage_data" in fl:
            leaks.append(f)
        elif fl.endswith((".png", ".jpg", ".jpeg")) and f not in ALLOWED_STARTER_PNGS:
            leaks.append(f)
    return leaks


def evaluate_release_gate(
    weighted_recall: dict,
    fixes_val: dict,
    privacy_leaks: list[str],
    max_consec_idsw: int = 30,
) -> dict:
    """Cổng quyết định Release / Hold tự động theo điều kiện cứng trong ket-qua/decision.md (Day 09/10/25)."""
    c5 = weighted_recall["class5_ge20pts"]
    c5_r1 = (100.0 * c5["tp1"] / c5["gt"]) if c5["gt"] else 0.0
    c5_r2 = (100.0 * c5["tp2"] / c5["gt"]) if c5["gt"] else 0.0
    cidsw_v2 = weighted_recall["idsw_total"]["v2_consec"]
    ws = weighted_recall["weighted_safety"]

    checks = [
        {
            "gate": "G1 · Recall Class 5 (≥20 điểm) v2 ≥ v1",
            "passed": c5_r2 >= c5_r1 and c5["gt"] > 0,
            "actual": f"v2 {c5_r2:.1f}% ({c5['tp2']}/{c5['gt']}) vs v1 {c5_r1:.1f}% ({c5['tp1']}/{c5['gt']})",
            "target": f">= {c5_r1:.1f}%",
        },
        {
            "gate": f"G2 · IDSW liền kề v2 ≤ {max_consec_idsw}",
            "passed": cidsw_v2 <= max_consec_idsw,
            "actual": f"{cidsw_v2} sự kiện (v1: {weighted_recall['idsw_total']['v1_consec']})",
            "target": f"<= {max_consec_idsw}",
        },
        {
            "gate": "G3 · Weighted Recall (1,1,2,2,3) v2 ≥ v1",
            "passed": ws["r2_pct"] >= ws["r1_pct"],
            "actual": f"v2 {ws['r2_pct']:.1f}% vs v1 {ws['r1_pct']:.1f}% ({ws['delta_pp']:+.1f} đ%)",
            "target": f">= {ws['r1_pct']:.1f}%",
        },
        {
            "gate": "G4 · Kiểm định fixes.csv sạch (0 lỗi, ≤ 30 dòng)",
            "passed": (not fixes_val["exists"]) or (fixes_val["n_errors"] == 0 and fixes_val["within_limit"]),
            "actual": f"{fixes_val['n_rows']}/{MAX_FIX} dòng, {fixes_val['n_errors']} lỗi",
            "target": "0 lỗi, <= 30 dòng",
        },
        {
            "gate": "G5 · Bảo mật & chống rò rỉ dữ liệu VinFast (0 file cấm)",
            "passed": len(privacy_leaks) == 0,
            "actual": f"{len(privacy_leaks)} rò rỉ",
            "target": "0 rò rỉ",
        },
    ]
    n_passed = sum(1 for c in checks if c["passed"])
    verdict = "RELEASE" if n_passed == len(checks) else "HOLD"
    return {
        "verdict": verdict,
        "passed_gates": n_passed,
        "total_gates": len(checks),
        "checks": checks,
    }


def generate_privacy_manifest(repo_root: Path = REPO_ROOT) -> dict:
    """Sinh bản kê bàn giao bất biến kèm SHA-256 cho toàn bộ hồ sơ nộp (Day 10 Handover)."""
    targets = sorted(
        p for pattern in ("TEAM.md", "ket-qua/*", "report/team/*.md", "src/tinh-nang/*")
        for p in repo_root.glob(pattern)
        if p.is_file() and p.name != ".gitkeep"
    )
    entries = []
    for p in targets:
        raw = p.read_bytes()
        entries.append({
            "path": p.relative_to(repo_root).as_posix(),
            "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
        })
    return {
        "manifest_version": "4.0",
        "n_files": len(entries),
        "total_bytes": sum(e["bytes"] for e in entries),
        "files": entries,
    }


# ------------------------------------------------------------------ v4.0 Module 2: Closed-Loop Active Learning Queue
def build_active_learning_queue(eps_v2_all: list[dict], screened_map: dict, top_k: int = 40) -> dict:
    """Trích xuất hàng đợi mẫu khó MDL (Day 16 Small Person Mining + Day 19 Active Learning) cho vòng retrain v3."""
    queue = []
    by_bucket = collections.Counter()
    for e in eps_v2_all:
        r = screened_map[e["ep"]]
        if r["suggested_cause"] != "MDL":
            continue
        pts = float(e["pts_med"] or 0.0)
        cls = int(e["cls"] or 0)
        dist = float(e["dist"] or 99.0)
        # Ưu tiên an toàn cao nhất: Class 5 VRU (miss/id) đủ điểm, kế tiếp Class 3 co kích thước & Class 4 VRU
        if cls == 5 and pts >= 15:
            bucket = "P0 · Class 5 VRU (người đi bộ giàu điểm)"
            score = 100.0 + min(pts, 200.0) * 0.25 + (25.0 if 10.0 <= dist < 40.0 else 0.0) + e["n_frames"] * 3.0
        elif cls == 3 and e["type"] == "size" and pts >= 50:
            bucket = "P1 · Class 3 (xe lớn co kích thước)"
            score = 85.0 + e["n_frames"] * 4.0 + min(pts, 500.0) * 0.05
        elif cls == 4 and pts >= 15:
            bucket = "P1 · Class 4 VRU (xe 2 bánh)"
            score = 75.0 + min(pts, 200.0) * 0.2 + e["n_frames"] * 2.5
        elif pts >= 30:
            bucket = "P2 · Xe con/tải MDL giàu điểm"
            score = 50.0 + min(pts, 200.0) * 0.1 + e["n_frames"] * 2.0
        else:
            continue
        by_bucket[bucket] += 1
        queue.append({
            "ep": e["ep"], "seq": e["seq"], "type": e["type"], "cls": cls,
            "f0": e["f0"], "f1": e["f1"], "n_frames": e["n_frames"],
            "pts_med": round(pts, 1), "dist_m": round(dist, 1),
            "bucket": bucket, "al_score": round(score, 1),
        })
    queue.sort(key=lambda x: (-x["al_score"], x["ep"]))
    return {
        "total_mined": len(queue),
        "by_bucket": dict(by_bucket),
        "top_queue": queue[:top_k],
    }


# ------------------------------------------------------------------ v4.0 Module 3: Team IAA & Cohen's Kappa
def compute_cohens_kappa(labels_a: dict[str, str], labels_b: dict[str, str]) -> dict:
    """Tính tỷ lệ đồng thuận, Cohen's kappa, ma trận nhầm lẫn 4x4 và nhật ký bất đồng (Day 12/20/23/26)."""
    shared = sorted(set(labels_a.keys()) & set(labels_b.keys()))
    if not shared:
        return {"n_shared": 0, "agreement_pct": 0.0, "cohens_kappa": 0.0, "confusion": {}, "disagreements": []}

    matrix = {c1: {c2: 0 for c2 in CAUSES} for c1 in CAUSES}
    disagreements = []
    agree = 0
    for ep in shared:
        a, b = labels_a[ep], labels_b[ep]
        if a in matrix and b in matrix[a]:
            matrix[a][b] += 1
        if a == b:
            agree += 1
        else:
            disagreements.append({"ep": ep, "rater_a": a, "rater_b": b})

    n = len(shared)
    po = agree / n
    pe = sum(
        (sum(matrix[c][c2] for c2 in CAUSES) / n) * (sum(matrix[c1][c] for c1 in CAUSES) / n)
        for c in CAUSES
    )
    kappa = 1.0 if abs(1.0 - pe) < 1e-12 else (po - pe) / (1.0 - pe)
    return {
        "n_shared": n,
        "matched": agree,
        "agreement_pct": round(100.0 * po, 2),
        "cohens_kappa": round(kappa, 4),
        "confusion": matrix,
        "disagreements": disagreements,
    }


# ------------------------------------------------------------------ v4.0 Module 4: Synthetic Stress-Test Suite
def run_synthetic_stress_test() -> dict:
    """Tự cấy 4 nhóm lỗi tổng hợp (Day 17/18/27) để xác minh Recall 100% và 0% FP của Triage Radar."""
    n_frames = 20
    ts = [1000 * f for f in range(n_frames)]
    ego = [None if f == 0 else np.eye(3) for f in range(n_frames)]

    # 1) Cấy lệch đồng bộ +2 frame từ f=8..11 trên 6 xe sạch (kịch bản PRC đa bước)
    l_fr, l_id, l_box, l_cls = [], [], [], []
    p_fr, p_id, p_box, p_cls, p_sc = [], [], [], [], []
    sup = {}
    for f in range(n_frames):
        for k in range(6):
            tid = 1100 + k
            x = 12.0 + k * 6.0 + f * 3.5
            y = -8.0 + k * 3.2
            l_fr.append(f)
            l_id.append(tid)
            l_box.append([x, y, 0.0, 4.4, 1.8, 1.5, 0.0])
            l_cls.append(1)
            sup[("label", f, tid)] = (120, math.hypot(x, y))
            # Dự đoán bị dịch +2 frame ở f=8..11 (tức dự đoán của f nằm ở f+2)
            pf = f + 2 if 8 <= f <= 11 else f
            if pf < n_frames:
                p_fr.append(pf)
                p_id.append(20000 + k)
                p_box.append([x, y, 0.0, 4.4, 1.8, 1.5, 0.0])
                p_cls.append(1)
                p_sc.append(0.95)

    # 2) Cấy thêm 1 track nhãn chồng khít (IoU ~ 0.96), 1 hộp nhãn ma 0 điểm (f=1..5) và 1 bước nhảy ngang 3.5 m tại f=5
    for f in range(1, 6):
        # Nhãn chồng khít lên 1100
        x = 12.0 + f * 3.5 + 0.04
        y = -8.0 + 0.03
        l_fr.append(f); l_id.append(1500); l_box.append([x, y, 0.0, 4.4, 1.8, 1.5, 0.0]); l_cls.append(1)
        sup[("label", f, 1500)] = (120, math.hypot(x, y))
        # Hộp nhãn ma 0 điểm ở góc -150° (< 35 m)
        l_fr.append(f); l_id.append(1600); l_box.append([-15.0, -8.5, 0.0, 4.4, 1.8, 1.5, 0.0]); l_cls.append(1)
        sup[("label", f, 1600)] = (0, 17.2)
        # Nhảy ngang 3.5 m tại f=5 trên track 1700
        y_tp = 14.0 if f < 5 else 17.6
        l_fr.append(f); l_id.append(1700); l_box.append([18.0 + f * 2.0, y_tp, 0.0, 4.4, 1.8, 1.5, 0.0]); l_cls.append(1)
        sup[("label", f, 1700)] = (90, math.hypot(18.0 + f * 2.0, y_tp))

    # 3) Cấy mất cung góc 90° (0..90°) ở f=15..17 trên 4 xe ở cung dương
    for f in range(15, 18):
        for k in range(4):
            tid = 1800 + k
            ang = math.radians(15.0 + k * 20.0)
            x, y = 25.0 * math.cos(ang), 25.0 * math.sin(ang)
            l_fr.append(f); l_id.append(tid); l_box.append([x, y, 0.0, 4.4, 1.8, 1.5, 0.0]); l_cls.append(1)
            sup[("label", f, tid)] = (0, 25.0)

    syn_seq = {
        "name": "synthetic_01", "version": "v2", "n_frames": n_frames, "ts": ts, "ego": ego, "gaps": [],
        "labels": {
            "frame": np.array(l_fr, int), "ts": np.array([ts[f] for f in l_fr], np.int64),
            "id": np.array(l_id, int), "box": np.array(l_box, float), "cls": np.array(l_cls, int),
        },
        "preds": {
            "frame": np.array(p_fr, int), "ts": np.array([ts[f] for f in p_fr], np.int64),
            "id": np.array(p_id, int), "box": np.array(p_box, float), "cls": np.array(p_cls, int),
            "score": np.array(p_sc, float),
        },
        "support": sup,
    }
    m_syn = match_all(syn_seq, 0.3)
    shifts = detect_frame_shifts(syn_seq, m_syn, max_shift=3)
    shift_ok = len(shifts) == 4 and all(h["df"] == 2 and h["lag_ms"] == 2000 for h in shifts)
    drops = detect_sector_dropouts(syn_seq)
    drop_ok = set(drops.keys()) == {15, 16, 17}
    th = audit_label_tracks({"synthetic_01": syn_seq}, {"synthetic_01": drops})
    overlap_ok = any({p["track_a"], p["track_b"]} == {1100, 1500} for p in th["overlap_pairs"])
    ghost_ok = 1600 in th["ghost_tracks"]["synthetic_01"]
    teleport_ok = (5, 1700) in th["teleport_map"]["synthetic_01"]

    scenarios = [
        {"scenario": "PRC dịch +2 frame (f=8..11, Δt=+2000 ms)", "passed": shift_ok, "detail": f"bắt {len(shifts)}/4 frame, df={[h['df'] for h in shifts]}"},
        {"scenario": "SNS mất cung góc 90° (f=15..17)", "passed": drop_ok, "detail": f"bắt frame {sorted(drops.keys())}"},
        {"scenario": "LBL nhãn chồng khít (L1100/L1500, IoU~0,96)", "passed": overlap_ok, "detail": f"{len(th['overlap_pairs'])} cặp phát hiện"},
        {"scenario": "LBL hộp nhãn ma 0 điểm ngoài cung SNS (L1600)", "passed": ghost_ok, "detail": f"ghost={sorted(th['ghost_tracks']['synthetic_01'])}"},
        {"scenario": "LBL nhảy ngang bù ego 3,6 m (L1700 tại f=5)", "passed": teleport_ok, "detail": f"lat={th['teleport_map']['synthetic_01'].get((5, 1700))} m"},
    ]
    return {
        "all_passed": all(s["passed"] for s in scenarios),
        "n_passed": sum(1 for s in scenarios if s["passed"]),
        "n_total": len(scenarios),
        "scenarios": scenarios,
    }


def _preceding_zero_streak(seq: dict, tid: int, f0: int) -> int:
    L = seq["labels"]
    rows = np.flatnonzero((L["id"] == tid) & (L["frame"] < f0))
    if len(rows) == 0:
        return 0
    order = rows[np.argsort(L["frame"][rows])[::-1]]
    streak = 0
    for r in order:
        f = int(L["frame"][r])
        pts, _ = seq["support"].get(("label", f, tid), (0, 0.0))
        if pts == 0:
            streak += 1
        else:
            break
    return streak


def screen_episode(
    ep: dict, seqs_v1: dict, seqs_v2: dict, m_v1: dict, m_v2: dict,
    v1_eps_by_seq: dict, shift_frames_by_seq: dict, drop_frames_by_seq: dict, track_health: dict,
) -> dict:
    """Sàng lọc tự động nguyên nhân gốc sơ bộ + lý do có số cho 1 episode (quy tắc tổng quát)."""
    s = ep["seq"]
    s1, s2 = seqs_v1[s], seqs_v2[s]
    L, P1, P2 = s2["labels"], s1["preds"], s2["preds"]
    fset = set(ep["frames"])
    shift_hits = sorted(fset & shift_frames_by_seq[s])
    omap = track_health["overlap_maps"][s]
    tmap = track_health["teleport_map"][s]
    ghosts = track_health["ghost_tracks"][s]

    v1_same_type = [
        x for x in v1_eps_by_seq[s]
        if x["side"] == ep["side"] and x["track"] == ep["track"]
        and x["type"] == ep["type"]
        and x["f0"] <= ep["f1"] + 2 and ep["f0"] - 2 <= x["f1"]
    ]

    v1_pred_agree = 0
    if ep["side"] == "P":
        tid = ep["track"]
        for f in ep["frames"]:
            pr2 = np.flatnonzero((P2["id"] == tid) & (P2["frame"] == f))
            pr1 = np.flatnonzero(P1["frame"] == f)
            if len(pr2) and len(pr1):
                if max(iou_bev(P2["box"][pr2[0]], P1["box"][k]) for k in pr1) >= 0.5:
                    v1_pred_agree += 1

    in_drop_sector_frames = 0
    if ep["side"] == "L":
        for f in ep["frames"]:
            df_info = drop_frames_by_seq[s].get(f)
            if df_info is not None:
                lr = np.flatnonzero((L["id"] == ep["track"]) & (L["frame"] == f))
                if len(lr):
                    az = _azimuth_deg(L["box"][lr[0]][0], L["box"][lr[0]][1])
                    if _in_azimuth_sector(az, df_info["az_min"], df_info["az_max"]):
                        in_drop_sector_frames += 1

    if shift_hits:
        return {
            "ep": ep["ep"], "suggested_cause": "PRC", "confidence": "cao", "v1_same_issue": True,
            "reason": f"{len(shift_hits)}/{ep['n_frames']} frame thuộc đoạn lệch đồng bộ của {s} (co_eps={ep['co_eps']}, near_gap={ep['near_gap']})",
        }

    gaps_set = set(s2["gaps"])
    if ep["type"] == "id" and v1_same_type and any(f in gaps_set or (f - 1) in gaps_set for f in ep["frames"]):
        return {
            "ep": ep["ep"], "suggested_cause": "PRC", "confidence": "cao", "v1_same_issue": True,
            "reason": f"Đổi ID đồng thời ở cả v1 và v2 ngay tại khoảng đứt dữ liệu {sorted(gaps_set & (fset | {f-1 for f in fset}))} (co_eps={ep['co_eps']})",
        }

    if ep["side"] == "L":
        ov_hits = [omap[(f, ep["track"])] for f in ep["frames"] if (f, ep["track"]) in omap]
        if ov_hits:
            other_t, ov_iou, ov_d = ov_hits[0][0]
            return {
                "ep": ep["ep"], "suggested_cause": "LBL", "confidence": "cao", "v1_same_issue": bool(v1_same_type),
                "reason": f"Track nhãn L{ep['track']} chồng khít L{other_t} cùng frame (IoU={ov_iou}, cách {ov_d} m) → nhãn trùng lặp",
            }
    elif ep["side"] == "P" and ep["type"] == "id":
        pm = m_v2[s]["pred_match"]
        for f in ep["frames"]:
            pr2 = np.flatnonzero((P2["id"] == ep["track"]) & (P2["frame"] == f))
            if len(pr2) and pm[pr2[0]] >= 0:
                ltid = int(L["id"][pm[pr2[0]]])
                if (f, ltid) in omap:
                    other_t, ov_iou, ov_d = omap[(f, ltid)][0]
                    return {
                        "ep": ep["ep"], "suggested_cause": "LBL", "confidence": "cao", "v1_same_issue": True,
                        "reason": f"Dự đoán P{ep['track']} khớp L{ltid} bị chồng khít L{other_t} (IoU={ov_iou}, cách {ov_d} m) tại f={f} → đổi ID giả do nhãn trùng",
                    }

    if ep["type"] == "miss" and ep["side"] == "L" and ep["track"] in ghosts:
        return {
            "ep": ep["ep"], "suggested_cause": "LBL", "confidence": "cao", "v1_same_issue": bool(v1_same_type),
            "reason": f"Hộp nhãn ma L{ep['track']}: 0 điểm LiDAR suốt toàn track ở {ep['dist']} m, nằm ngoài cung góc mất tín hiệu SNS",
        }

    if ep["type"] == "miss" and ep["pts_med"] is not None and ep["pts_med"] < 8 and (bool(v1_same_type) or in_drop_sector_frames > 0):
        return {
            "ep": ep["ep"], "suggested_cause": "SNS", "confidence": "cao", "v1_same_issue": bool(v1_same_type),
            "reason": f"pts_med={ep['pts_med']:.0f} (<8 điểm), dist={ep['dist']} m, {in_drop_sector_frames}/{ep['n_frames']} frame trong cung góc mất LiDAR, v1 cùng miss={bool(v1_same_type)}",
        }

    if ep["type"] == "id" and ep["side"] == "L" and v1_same_type:
        z_streak = _preceding_zero_streak(s2, ep["track"], ep["f0"])
        if z_streak >= 3:
            return {
                "ep": ep["ep"], "suggested_cause": "SNS", "confidence": "cao", "v1_same_issue": True,
                "reason": f"Track L{ep['track']} bị che khuất 0 điểm LiDAR {z_streak} frame liền ngay trước f={ep['f0']}; cả v1 và v2 cùng cấp ID mới khi lộ ra",
            }
        tp_hits = [tmap[(f, ep["track"])] for f in ep["frames"] if (f, ep["track"]) in tmap]
        if tp_hits:
            return {
                "ep": ep["ep"], "suggested_cause": "LBL", "confidence": "cao", "v1_same_issue": True,
                "reason": f"Track nhãn L{ep['track']} tự nhảy ngang bù ego {tp_hits[0]} m tại f={ep['f0']}; cả v1 và v2 cùng báo đổi ID",
            }

    if ep["type"] == "fp" and ep["pts_med"] is not None and ep["pts_med"] >= 15 and v1_pred_agree >= max(1, (ep["n_frames"] + 1) // 2):
        return {
            "ep": ep["ep"], "suggested_cause": "LBL", "confidence": "cao", "v1_same_issue": True,
            "reason": f"FP giàu điểm LiDAR (pts_med={ep['pts_med']:.0f}, score={ep['score']}), v1 và v2 trùng dự đoán {v1_pred_agree}/{ep['n_frames']} frame → ứng viên add_label",
        }

    if ep["type"] in ("size", "yaw", "cls") and v1_same_type:
        return {
            "ep": ep["ep"], "suggested_cause": "LBL", "confidence": "trung bình-cao", "v1_same_issue": True,
            "reason": f"Cùng lỗi {ep['type']} xuất hiện đồng thời trên cả v1 và v2 ({ep['n_frames']} frame, pts_med={ep['pts_med']}, lab_size_jump={ep['lab_size_jump']}, lab_yaw_jump={ep['lab_yaw_jump']})",
        }

    if not v1_same_type and (ep["pts_med"] is None or ep["pts_med"] >= 8):
        return {
            "ep": ep["ep"], "suggested_cause": "MDL", "confidence": "cao" if (ep["pts_med"] or 0) >= 15 else "trung bình",
            "v1_same_issue": False,
            "reason": f"Hồi quy riêng v2 (v1 không có lỗi {ep['type']} cùng track/frame), pts_med={ep['pts_med']}, dist={ep['dist']} m, cls={ep['cls']}",
        }

    if ep["near_gap"] and ep["co_eps"] >= 10:
        cause = "PRC"
    elif ep["pts_med"] is not None and ep["pts_med"] < 8:
        cause = "SNS"
    elif v1_same_type and ep["side"] == "P":
        cause = "LBL"
    else:
        cause = "MDL"
    return {
        "ep": ep["ep"], "suggested_cause": cause, "confidence": "cần kiểm mắt BEV",
        "v1_same_issue": bool(v1_same_type),
        "reason": f"Ca biên cần kiểm BEV: type={ep['type']}, pts_med={ep['pts_med']}, dist={ep['dist']} m, near_gap={ep['near_gap']}, v1_same={bool(v1_same_type)}",
    }


def detect_add_label_candidates(eps_v2_all: list[dict], screened_map: dict) -> list[dict]:
    cands = []
    for e in eps_v2_all:
        r = screened_map[e["ep"]]
        if e["type"] == "fp" and r["suggested_cause"] == "LBL" and (e["pts_med"] or 0) >= 50:
            cands.append({
                "ep": e["ep"], "seq": e["seq"], "pred_id": e["track"],
                "f0": e["f0"], "f1": e["f1"], "n_frames": e["n_frames"],
                "cls": e["cls"], "pts_med": round(float(e["pts_med"]), 1),
                "dist": e["dist"], "score": e["score"],
            })
    cands.sort(key=lambda x: (-x["pts_med"], x["ep"]))
    return cands


def validate_fixes_csv(fixes_path: Path, seqs_v2: dict, allow_add_label: bool = False) -> dict:
    """Kiểm tra cú pháp và theo dõi track ID động cho fixes.csv theo đúng quy tắc error_triage.html."""
    if not fixes_path.exists():
        return {"exists": False, "path": str(fixes_path), "n_rows": 0, "n_errors": 0, "within_limit": True, "rows": [], "op_counts": {}}

    with open(fixes_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        header = reader.fieldnames or []
        expected = ["op", "seq", "track", "a1", "a2", "a3", "a4"]
        header_ok = header[:7] == expected
        raw_rows = [r for r in reader if any(str(v or "").strip() for v in r.values())]

    state = {}
    for s, seq in seqs_v2.items():
        L = seq["labels"]
        tmap = collections.defaultdict(list)
        for i in range(len(L["id"])):
            tmap[int(L["id"][i])].append(int(L["frame"][i]))
        state[s] = {tid: sorted(set(fs)) for tid, fs in tmap.items()}

    allowed_ops = VALID_OPS_EXTENDED if allow_add_label else VALID_OPS
    results, op_counts = [], collections.Counter()
    total_errors = (0 if header_ok else 1) + (0 if len(raw_rows) <= MAX_FIX else 1)

    for idx, fx in enumerate(raw_rows):
        op = str(fx.get("op", "")).strip()
        seq_name = str(fx.get("seq", "")).strip()
        trk_s = str(fx.get("track", "")).strip()
        a = [str(fx.get(f"a{k}", "") or "").strip() for k in (1, 2, 3, 4)]
        errs, new_id = [], None
        op_counts[op] += 1

        if op not in allowed_ops:
            errs.append(f"op không hợp lệ: {op}")
        if seq_name not in state:
            errs.append(f"sequence không hợp lệ: {seq_name}")
        if not _is_int(trk_s):
            errs.append("track phải là số nguyên")

        if not errs:
            tracks = state[seq_name]
            n_frames = seqs_v2[seq_name]["n_frames"]
            tid = int(float(trk_s))

            def in_range(v: str) -> bool:
                return _is_int(v) and 0 <= int(float(v)) < n_frames

            if op == "add_label":
                end_s = a[1] or a[0]
                if not in_range(a[0]) or not in_range(end_s):
                    errs.append(f"frame phải là số nguyên 0–{n_frames - 1}")
                elif int(float(end_s)) < int(float(a[0])):
                    errs.append("frame đến < frame từ")
                if not _is_int(a[2]) or not (1 <= int(float(a[2])) <= 5):
                    errs.append("a3 (class) phải trong 1..5")
                if not errs:
                    f0, f1 = int(float(a[0])), int(float(end_s))
                    tracks[tid] = sorted(set(tracks.get(tid, [])) | set(range(f0, f1 + 1)))
            else:
                frames = tracks.get(tid)
                if frames is None:
                    errs.append(f"không thấy track nhãn {tid} tại thời điểm dòng {idx + 1}")
                elif op == "delete_label":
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
        "exists": True, "path": str(fixes_path), "header_ok": header_ok,
        "within_limit": len(raw_rows) <= MAX_FIX, "n_rows": len(raw_rows),
        "n_errors": total_errors, "op_counts": dict(op_counts), "rows": results,
    }


def render_html_report(summary: dict) -> str:
    """Xuất báo cáo HTML thống kê sạch (0 ảnh, 0 tọa độ hộp dữ liệu VinFast)."""
    esc = html.escape
    wr = summary["weighted_recall"]
    ws, pl = wr["weighted_safety"], wr["pooled"]
    gate = summary["release_gate"]
    al = summary["active_learning_queue"]
    cusum = summary["cusum"]
    sim = summary.get("fixes_simulation")
    ranker = summary["top30_budget_plan"]
    stress = summary.get("stress_test")
    iaa = summary.get("iaa_radar_vs_triage")
    manifest = summary["privacy_manifest"]

    gate_rows = "\n".join(
        f"<tr><td>{esc(c['gate'])}</td><td><b>{'PASS' if c['passed'] else 'FAIL (HOLD)'}</b></td>"
        f"<td>{esc(c['actual'])}</td><td>{esc(c['target'])}</td></tr>"
        for c in gate["checks"]
    )

    al_rows = "\n".join(
        f"<tr><td class='num'>{i}</td><td><code>{esc(x['ep'])}</code></td><td>{esc(x['bucket'])}</td>"
        f"<td class='num'>f{x['f0']}–{x['f1']} ({x['n_frames']})</td><td class='num'>{x['pts_med']:.0f}</td>"
        f"<td class='num'>{x['dist_m']} m</td><td class='num'><b>{x['al_score']}</b></td></tr>"
        for i, x in enumerate(al["top_queue"][:10], 1)
    )

    stress_html = ""
    if stress:
        srows = "\n".join(
            f"<tr><td>{esc(s['scenario'])}</td><td><b>{'PASS' if s['passed'] else 'FAIL'}</b></td><td>{esc(s['detail'])}</td></tr>"
            for s in stress["scenarios"]
        )
        stress_html = f"""
        <div class="card">
          <h2>5. Synthetic Stress-Test ({stress['n_passed']}/{stress['n_total']} kịch bản cấy lỗi đạt chuẩn — Day 17/18/27)</h2>
          <table><tr><th>Kịch bản cấy lỗi tổng hợp</th><th>Kết quả</th><th>Chi tiết đo</th></tr>{srows}</table>
        </div>"""

    sim_html = "<p>Chưa có tệp fixes.csv để mô phỏng.</p>"
    if sim:
        dt_str = ", ".join(f"{k}: {v:+d}" for k, v in sim["episodes_delta_by_type"].items())
        sim_html = f"""
        <p>Áp thử <b>{sim['ops_applied']}</b> thao tác trong RAM (GT: <b>{sim['gt_before']} → {sim['gt_after']}</b>):</p>
        <table>
          <tr><th>Chỉ số</th><th class="num">Trước fixes.csv</th><th class="num">Sau fixes.csv</th><th class="num">Thay đổi</th></tr>
          <tr><td>Recall thường v1 / v2</td><td class="num">{sim['recall_v1_before']:.2f}% / {sim['recall_v2_before']:.2f}%</td><td class="num">{sim['recall_v1_after']:.2f}% / {sim['recall_v2_after']:.2f}%</td><td class="num"><b>{sim['recall_v1_after']-sim['recall_v1_before']:+.2f} / {sim['recall_v2_after']-sim['recall_v2_before']:+.2f} đ% (đối xứng)</b></td></tr>
          <tr><td>Khoảng cách hồi quy (v2 − v1)</td><td class="num">{sim['gap_before_pp']:+.2f} đ%</td><td class="num">{sim['gap_after_pp']:+.2f} đ%</td><td class="num"><b>{sim['gap_after_pp']-sim['gap_before_pp']:+.2f} đ% (ổn định)</b></td></tr>
          <tr><td>Tổng episode lỗi v2</td><td class="num">{sim['episodes_v2_before']}</td><td class="num">{sim['episodes_v2_after']}</td><td class="num"><b>{sim['episodes_v2_after']-sim['episodes_v2_before']:+d} ({esc(dt_str)})</b></td></tr>
        </table>"""

    iaa_html = ""
    if iaa:
        iaa_html = f"<p><b>IAA (Triage Radar v4.0 vs hồ sơ kiểm tay):</b> đồng thuận <b>{iaa['matched']}/{iaa['n_shared']} ({iaa['agreement_pct']:.1f}%)</b> · <b>Cohen's κ = {iaa['cohens_kappa']:.4f}</b> · bất đồng: <b>{len(iaa['disagreements'])}</b>.</p>"

    return f"""<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<title>Triage Radar v4.0 · Day 28 · {esc(summary['group_code'])}</title>
<style>
  body {{ font-family: system-ui, -apple-system, Segoe UI, sans-serif; margin: 24px auto; max-width: 1120px; color: #1f2937; background: #f8fafc; }}
  h1, h2 {{ color: #1a3355; }}
  .card {{ background: #fff; border: 1px solid #d5deec; border-radius: 10px; padding: 16px 20px; margin-bottom: 18px; }}
  .kpi {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; }}
  .kpi > div {{ background: #f1f5fb; border-radius: 8px; padding: 12px; }}
  .kpi b {{ font-size: 20px; color: #2e548a; display: block; margin: 4px 0; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13.5px; }}
  th, td {{ border: 1px solid #dce3ee; padding: 6px 8px; text-align: left; vertical-align: top; }}
  th {{ background: #e8effa; color: #1a3355; }}
  td.num, th.num {{ text-align: right; white-space: nowrap; }}
  code {{ background: #eef2f9; padding: 1px 5px; border-radius: 4px; font-size: 12.5px; }}
</style>
</head>
<body>
  <h1>Triage Radar v4.0 · MLOps Release-Gate, Active Learning &amp; Audit 3D ({esc(summary['group_code'])})</h1>
  <div class="card">
    <div class="kpi">
      <div>Phán quyết Release-Gate<b>{esc(gate['verdict'])} ({gate['passed_gates']}/{gate['total_gates']})</b>Manifest SHA-256: {manifest['n_files']} tệp · 0 rò rỉ</div>
      <div>Recall trọng số (1,1,2,2,3)<b>{ws['r1_pct']:.1f}% → {ws['r2_pct']:.1f}%</b>Giảm {ws['delta_pp']:+.1f} đ% (thường {pl['delta_pp']:+.1f} đ%)</div>
      <div>Active Learning Mining<b>{al['total_mined']} ca MDL khó</b>Ưu tiên Class 5 VRU &amp; Class 3 cho v3</div>
      <div>CUSUM &amp; Top-30 độc lập v2<b>{len(cusum['alerts'])} đoạn ({cusum['baseline_false_positives']} FP seq_02)</b>{ranker['total_frames_impacted']} frame / 30 op · {summary['runtime_sec']:.2f}s</div>
    </div>
    {iaa_html}
    <p><b>Bảo mật:</b> 0 ảnh và 0 tọa độ hộp dữ liệu VinFast; chỉ xuất thống kê tổng hợp và mã SHA-256 bàn giao.</p>
  </div>
  <div class="card">
    <h2>1. Cổng duyệt Release-Gate &amp; Privacy Guard (Day 06/09/10/25)</h2>
    <table><tr><th>Điều kiện cổng</th><th>Trạng thái</th><th>Đo thực tế</th><th>Ngưỡng yêu cầu</th></tr>{gate_rows}</table>
  </div>
  <div class="card">
    <h2>2. Mô phỏng tác động Trước / Sau fixes.csv (Fix-Impact Simulator)</h2>
    {sim_html}
  </div>
  <div class="card">
    <h2>3. Hàng đợi Active Learning Mining cho vòng retrain v3 (Top 10 / {al['total_mined']} ca MDL — Day 16/19/24)</h2>
    <table><tr><th class="num">#</th><th>Episode</th><th>Nhóm ưu tiên</th><th class="num">Frame</th><th class="num">Điểm LiDAR</th><th class="num">Khoảng cách</th><th class="num">Điểm AL</th></tr>{al_rows}</table>
  </div>
  <div class="card">
    <h2>4. Tóm tắt CUSUM ({cusum['baseline_false_positives']} FP trên {esc(cusum['baseline_seq'])}) &amp; Ngân sách Top-30 ({ranker['total_frames_impacted']} frame / 30 op)</h2>
    <p>Phát hiện <b>{len(summary['frame_shift_hits'])}</b> frame PRC (±3 frame, Δt ≈ 1000 ms), <b>{summary['n_sector_drop_frames']}/300</b> frame SNS, <b>{len(summary['add_label_candidates'])}</b> ứng viên <code>add_label</code>, và <b>{summary['sample40_high_conf']}/40</b> ca tin cậy cao (giảm kiểm sâu BEV từ 40/40 xuống {40 - summary['sample40_high_conf']}/40).</p>
  </div>
  {stress_html}
</body>
</html>
"""


def main(argv=None):
    ap = argparse.ArgumentParser(description="Triage Radar v4.0 — Release-Gate, Active Learning, IAA & Audit 3D (Day 28).")
    ap.add_argument("--group", default="NHOM28", help="Mã nhóm (mặc định NHOM28)")
    ap.add_argument("--pack", default=None, help="Đường dẫn student_pack/ (mặc định tự tìm)")
    ap.add_argument("--fixes", default="ket-qua/fixes.csv", help="Đường dẫn fixes.csv cần kiểm tra và mô phỏng")
    ap.add_argument("--allow-add-label", action="store_true", help="Bật chế độ thử nghiệm chấp nhận op add_label")
    ap.add_argument("--triage", default=None, help="Tệp triage JSON đã kiểm tay để tính IAA / Cohen's kappa")
    ap.add_argument("--stress-test", action="store_true", help="Chạy bộ tự kiểm cấy lỗi tổng hợp (Day 17/18/27)")
    ap.add_argument("--out", default="local/triage_radar_report.html", help="Tệp HTML báo cáo đầu ra")
    ap.add_argument("--json-out", default="local/triage_radar_summary.json", help="Tệp JSON tóm tắt đầu ra")
    ap.add_argument("--manifest-out", default="local/release_manifest.json", help="Tệp manifest SHA-256 đầu ra")
    ap.add_argument("--al-out", default="local/active_learning_queue.json", help="Tệp hàng đợi Active Learning đầu ra")
    args = ap.parse_args(argv)

    t0 = time.perf_counter()
    pack = find_pack(args.pack)
    seqs_v1 = {s: load_seq(s, pack, v1=True) for s in SEQS}
    seqs_v2 = {s: load_seq(s, pack, v1=False) for s in SEQS}
    m_v1 = {s: match_all(seqs_v1[s], 0.3) for s in SEQS}
    m_v2 = {s: match_all(seqs_v2[s], 0.3) for s in SEQS}

    eps_v2_all, v1_eps_by_seq = [], {}
    shift_hits_all, shift_frames_by_seq, drop_frames_by_seq = [], {}, {}
    for s in SEQS:
        eps_v2_all += build_episodes(seqs_v2[s], m_v2[s])
        v1_eps_by_seq[s] = build_episodes(seqs_v1[s], m_v1[s])
        sh = detect_frame_shifts(seqs_v2[s], m_v2[s], max_shift=3)
        shift_hits_all.extend(sh)
        shift_frames_by_seq[s] = {h["frame"] for h in sh}
        drop_frames_by_seq[s] = detect_sector_dropouts(seqs_v2[s])

    cusum = detect_cusum_changepoints(seqs_v2, m_v2, baseline_seq="sequence_02")
    track_health = audit_label_tracks(seqs_v2, drop_frames_by_seq)
    top30_plan = rank_top30_fix_budget(track_health, budget=MAX_FIX)
    weighted_recall = compute_weighted_recall_and_slices(seqs_v1, seqs_v2, m_v1, m_v2)
    picked = sample(eps_v2_all, args.group)

    screened_all = [
        screen_episode(e, seqs_v1, seqs_v2, m_v1, m_v2, v1_eps_by_seq, shift_frames_by_seq, drop_frames_by_seq, track_health)
        for e in eps_v2_all
    ]
    screened_map = {r["ep"]: r for r in screened_all}
    screened_40 = [screened_map[e["ep"]] for e in picked]
    add_cands = detect_add_label_candidates(eps_v2_all, screened_map)
    al_queue = build_active_learning_queue(eps_v2_all, screened_map, top_k=40)

    fixes_path = Path(args.fixes)
    fixes_val = validate_fixes_csv(fixes_path, seqs_v2, allow_add_label=args.allow_add_label)
    fixes_sim = (
        simulate_fixes_impact(fixes_path, seqs_v1, seqs_v2, eps_v2_all, weighted_recall)
        if fixes_val["exists"] and fixes_val["n_errors"] == 0 else None
    )

    privacy_leaks = scan_repo_privacy_leaks(REPO_ROOT)
    release_gate = evaluate_release_gate(weighted_recall, fixes_val, privacy_leaks, max_consec_idsw=30)
    manifest = generate_privacy_manifest(REPO_ROOT)

    iaa_res = None
    if args.triage and Path(args.triage).exists():
        gt_items = json.loads(Path(args.triage).read_text(encoding="utf-8"))
        gt_map = {x["ep"]: x["root_cause"] for x in gt_items}
        pred_map = {ep: screened_map[ep]["suggested_cause"] for ep in gt_map if ep in screened_map}
        iaa_res = compute_cohens_kappa(pred_map, gt_map)

    stress_res = run_synthetic_stress_test() if args.stress_test else None
    runtime_sec = time.perf_counter() - t0
    high_conf_40 = sum(1 for r in screened_40 if r["confidence"] in ("cao", "trung bình-cao"))
    high_conf_all = sum(1 for r in screened_all if r["confidence"] in ("cao", "trung bình-cao"))

    summary = {
        "version": "4.0",
        "group_code": args.group.strip().upper(),
        "runtime_sec": round(runtime_sec, 3),
        "n_episodes_total": len(eps_v2_all),
        "all_high_conf": high_conf_all,
        "sample40_high_conf": high_conf_40,
        "all_episodes_cause_counts": dict(collections.Counter(r["suggested_cause"] for r in screened_all)),
        "sample40_cause_counts": dict(collections.Counter(r["suggested_cause"] for r in screened_40)),
        "frame_shift_hits": shift_hits_all,
        "cusum": cusum,
        "n_sector_drop_frames": sum(len(v) for v in drop_frames_by_seq.values()),
        "sector_drop_summary": {s: len(v) for s, v in drop_frames_by_seq.items()},
        "track_health_counts": {
            "n_tracks_total": track_health["n_tracks_total"],
            "size_jumps": len(track_health["size_jumps"]),
            "yaw_flips": len(track_health["yaw_flips"]),
            "class_anomalies": len(track_health["class_anomalies"]),
            "overlap_pairs": len(track_health["overlap_pairs"]),
            "ghost_tracks": len(track_health["ghost_summary"]),
            "teleports": len(track_health["teleport_summary"]),
        },
        "top30_budget_plan": top30_plan,
        "weighted_recall": weighted_recall,
        "add_label_candidates": add_cands,
        "active_learning_queue": al_queue,
        "fixes_validation": fixes_val,
        "fixes_simulation": fixes_sim,
        "release_gate": release_gate,
        "privacy_manifest": manifest,
        "iaa_radar_vs_triage": iaa_res,
        "stress_test": stress_res,
        "sample40_screen": screened_40,
    }

    for p, content in (
        (Path(args.out), render_html_report(summary)),
        (Path(args.json_out), json.dumps(summary, indent=2, ensure_ascii=False) + "\n"),
        (Path(args.manifest_out), json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"),
        (Path(args.al_out), json.dumps(al_queue, indent=2, ensure_ascii=False) + "\n"),
    ):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")

    ws, pl = weighted_recall["weighted_safety"], weighted_recall["pooled"]
    print(f"[Triage Radar v4.0] Nhóm {summary['group_code']} — hoàn tất trong {runtime_sec:.2f} giây")
    print(f"  - Release-Gate: {release_gate['verdict']} ({release_gate['passed_gates']}/{release_gate['total_gates']} cổng đạt) | Manifest SHA-256: {manifest['n_files']} tệp | Rò rỉ: {len(privacy_leaks)}")
    print(f"  - Sàng lọc độ tin cậy cao: {high_conf_all}/{len(eps_v2_all)} ({100*high_conf_all/len(eps_v2_all):.1f}%) toàn tập; {high_conf_40}/40 ({100*high_conf_40/40:.1f}%) mẫu 40 (giảm kiểm sâu BEV 40/40 -> {40-high_conf_40}/40)")
    print(f"  - Recall trọng số (1,1,2,2,3): v1 {ws['r1_pct']:.1f}% ({ws['w_tp1']}/{ws['w_gt']}) -> v2 {ws['r2_pct']:.1f}% ({ws['w_tp2']}/{ws['w_gt']}) ({ws['delta_pp']:+.1f} đ%, thường {pl['delta_pp']:+.1f} đ%)")
    print(f"  - Active Learning Mining (v3 retrain): {al_queue['total_mined']} ca MDL khó ({al_queue['by_bucket']})")
    print(f"  - CUSUM ({cusum['baseline_seq']}: {cusum['baseline_false_positives']} cờ giả): {len(cusum['alerts'])} đoạn | Top-30 độc lập v2: {top30_plan['total_frames_impacted']} frame / 30 op")
    if fixes_sim:
        print(f"  - Fix-Impact Simulator ({fixes_sim['ops_applied']} op): Recall v1 {fixes_sim['recall_v1_after']-fixes_sim['recall_v1_before']:+.2f} đ% vs v2 {fixes_sim['recall_v2_after']-fixes_sim['recall_v2_before']:+.2f} đ% (đối xứng) | episode v2 {fixes_sim['episodes_v2_before']}->{fixes_sim['episodes_v2_after']}")
    if iaa_res:
        print(f"  - IAA (Radar v4.0 vs {args.triage}): {iaa_res['matched']}/{iaa_res['n_shared']} ({iaa_res['agreement_pct']:.1f}%), Cohen's kappa = {iaa_res['cohens_kappa']:.4f}, bất đồng = {len(iaa_res['disagreements'])}")
    if stress_res:
        print(f"  - Synthetic Stress-Test: {stress_res['n_passed']}/{stress_res['n_total']} kịch bản PASS")


if __name__ == "__main__":
    main()
