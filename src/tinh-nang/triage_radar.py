#!/usr/bin/env python3
"""Triage Radar v2.0 — Công cụ nâng cao Day 28 (+6đ) · Nhóm 28 (NHOM28).

Hiện thực hóa 5/6 tính năng CVAT đề xuất trong ket-qua/cvat_features.md:
  1. Quét tự động lệch đồng bộ frame quy trình (PRC) quanh khoảng đứt dữ liệu.
  2. Bản đồ mất cung góc LiDAR (SNS) có kiểm tra góc phương vị từng hộp.
  3. Kiểm định sức khỏe track nhãn độc lập: nhảy size, lật yaw, nhãn chồng khít
     (IoU >= 0,70), nhãn nhảy vị trí bù ego (> 3,0 m) và hộp nhãn ma 0 điểm ngoài cung SNS.
  4. Tính trực tiếp Recall có trọng số an toàn (1,1,2,2,3), lát sụp đổ Class 5 và IDSW theo class.
  5. Kiểm định cứng fixes.csv (khớp parser error_triage.html + hỗ trợ thử nghiệm op add_label)
     và tự động gợi ý các ứng viên vật thật thiếu nhãn (add_label).

Chạy từ gốc repo (chỉ dùng Python stdlib + numpy + evalkit):
    python src/tinh-nang/triage_radar.py --group NHOM28 --out local/triage_radar_report.html
    python src/tinh-nang/triage_radar.py --group NHOM28 --fixes ket-qua/fixes.csv --triage ket-qua/triage.json --out local/triage_radar_report.html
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
VALID_OPS_EXTENDED = (*VALID_OPS, "add_label")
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
    # Trường hợp cung đi qua ranh ±180° (chuyển về [0, 360))
    a360 = az % 360.0
    lo = az_max % 360.0
    hi = az_min % 360.0
    if lo <= hi:
        return (lo - margin) <= a360 <= (hi + margin)
    return a360 >= (lo - margin) or a360 <= (hi + margin)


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
        if base / len(li) >= 0.50:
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
                az0.append(_azimuth_deg(L["box"][r][0], L["box"][r][1]))
        if len(az0) >= 4 and len(az0) / len(li) >= 0.20:
            # Dùng cung chứa cụm chính (bỏ ngoại lai đơn lẻ khác phía bằng độ rộng nhỏ nhất)
            az_sorted = sorted(az0)
            # Tìm cung hẹp nhất chứa ít nhất 75% điểm 0 (loại hộp nhãn ma ở góc đối diện)
            k = max(4, int(math.ceil(0.75 * len(az_sorted))))
            best_span = 360.0
            best_lo, best_hi = az_sorted[0], az_sorted[-1]
            for i in range(len(az_sorted) - k + 1):
                sp = az_sorted[i + k - 1] - az_sorted[i]
                if sp < best_span:
                    best_span = sp
                    best_lo, best_hi = az_sorted[i], az_sorted[i + k - 1]
            drop_frames[f] = {
                "n_zero": len(az0),
                "n_gt": int(len(li)),
                "az_min": round(best_lo, 1),
                "az_max": round(best_hi, 1),
            }
    return drop_frames


def detect_label_overlaps(seq_v2: dict) -> tuple[dict, list[dict]]:
    """Phát hiện 2 track nhãn chồng khít nhau cùng 1 frame (IoU >= 0.70 hoặc tâm < 0.30 m & IoU >= 0.50)."""
    L = seq_v2["labels"]
    overlap_map = collections.defaultdict(list)  # (frame, tid) -> list[(other_tid, iou, dist_m)]
    pairs_summary = []
    seen_pairs = set()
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
                    if key not in seen_pairs:
                        seen_pairs.add(key)
                        pairs_summary.append({
                            "seq": seq_v2["name"], "frame": f,
                            "track_a": key[0], "track_b": key[1],
                            "iou": round(iou, 2), "dist_m": round(d, 2),
                        })
    return overlap_map, pairs_summary


def audit_label_tracks(seqs_v2: dict, drop_frames_by_seq: dict) -> dict:
    """Kiểm tra sức khỏe track nhãn độc lập từ labels.csv + support.csv + ego.json (không nhìn dự đoán v2)."""
    size_jumps = []
    yaw_flips = []
    class_mismatches = []
    overlap_pairs_all = []
    overlap_maps = {}
    ghost_tracks = {}      # seq -> set[tid]
    ghost_summary = []
    teleport_map = collections.defaultdict(dict)  # seq -> {(frame, tid): disp_m}
    teleport_summary = []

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
            boxes = L["box"][rows]
            frames = L["frame"][rows]
            clss = L["cls"][rows]
            pts_list = [seq["support"].get(("label", int(f), tid), (0, 999.0))[0] for f in frames]
            dist_list = [seq["support"].get(("label", int(f), tid), (0, 999.0))[1] for f in frames]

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

            # 4) Nhảy ngang phi lý vuông góc hướng đầu xe (nhảy sang làn/xe khác > 2.5 m) hoặc vận tốc > 35 m/s sau bù ego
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
                        })

            # 5) Hộp nhãn ma: 100% các frame của track đều có đúng 0 điểm LiDAR ở khoảng cách gần (< 35 m)
            #    và KHÔNG rơi vào cung góc mất tín hiệu SNS của frame tương ứng
            if len(rows) >= 3 and max(pts_list) == 0 and float(np.median(dist_list)) < 35.0:
                in_drop_cnt = 0
                for idx_r, f in enumerate(frames):
                    df_info = drop_frames_by_seq[s].get(int(f))
                    if df_info is not None:
                        az = _azimuth_deg(boxes[idx_r, 0], boxes[idx_r, 1])
                        if _in_azimuth_sector(az, df_info["az_min"], df_info["az_max"]):
                            in_drop_cnt += 1
                if in_drop_cnt == 0:
                    ghost_tracks[s].add(tid)
                    ghost_summary.append({
                        "seq": s, "track": tid, "n_frames": len(rows),
                        "med_dist": round(float(np.median(dist_list)), 1),
                    })

    return {
        "n_tracks_total": sum(len(set(int(x) for x in seqs_v2[s]["labels"]["id"])) for s in SEQS),
        "size_jumps": size_jumps,
        "yaw_flips": yaw_flips,
        "class_anomalies": class_mismatches,
        "overlap_pairs": overlap_pairs_all,
        "overlap_maps": overlap_maps,
        "ghost_tracks": ghost_tracks,
        "ghost_summary": ghost_summary,
        "teleport_map": teleport_map,
        "teleport_summary": teleport_summary,
    }


def _count_idsw_by_class(seq: dict, m: dict, consecutive: bool = False) -> dict:
    """Đếm IDSW theo từng class nhãn (chuẩn hoặc liền kề)."""
    L, P = seq["labels"], seq["preds"]
    lab_m = m["lab_match"]
    by_tid = collections.defaultdict(list)
    for i in np.lexsort((L["frame"], L["id"])):
        by_tid[int(L["id"][i])].append(int(i))
    counts = collections.Counter()
    for tid, rows in by_tid.items():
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

    for s in SEQS:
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
            "r1_pct": round(100.0 * tp1_tot / gt_tot, 2),
            "r2_pct": round(100.0 * tp2_tot / gt_tot, 2),
            "delta_pp": round(100.0 * (tp2_tot - tp1_tot) / gt_tot, 2),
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


def _preceding_zero_streak(seq: dict, tid: int, f0: int) -> int:
    """Đếm số frame liên tiếp có 0 điểm LiDAR ngay trước frame f0 trên track nhãn tid."""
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
    ep: dict,
    seqs_v1: dict,
    seqs_v2: dict,
    m_v1: dict,
    m_v2: dict,
    v1_eps_by_seq: dict,
    shift_frames_by_seq: dict,
    drop_frames_by_seq: dict,
    track_health: dict,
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

    # Chỉ tính trùng lỗi v1 khi CÙNG loại lỗi (type) trên cùng track & vùng frame (±2)
    v1_same_type = [
        x for x in v1_eps_by_seq[s]
        if x["side"] == ep["side"] and x["track"] == ep["track"]
        and x["type"] == ep["type"]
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

    # Kiểm tra hộp nhãn có nằm TRONG cung góc mất tín hiệu SNS không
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

    # 1) Quy trình (PRC): nằm trong đoạn lệch đồng bộ frame toàn cục đã chứng minh
    if shift_hits:
        return {
            "ep": ep["ep"],
            "suggested_cause": "PRC",
            "confidence": "cao",
            "v1_same_issue": True,
            "reason": f"{len(shift_hits)}/{ep['n_frames']} frame thuộc đoạn lệch đồng bộ +1 frame của {s} (co_eps={ep['co_eps']}, near_gap={ep['near_gap']})",
        }

    # 2) Quy trình (PRC): đổi ID xảy ra đúng tại khoảng đứt dữ liệu (ego[f]=None) trên cả v1 và v2
    gaps_set = set(s2["gaps"])
    if ep["type"] == "id" and v1_same_type and any(f in gaps_set or (f - 1) in gaps_set for f in ep["frames"]):
        return {
            "ep": ep["ep"],
            "suggested_cause": "PRC",
            "confidence": "cao",
            "v1_same_issue": True,
            "reason": f"Đổi ID đồng thời ở cả v1 và v2 ngay tại khoảng đứt dữ liệu {sorted(gaps_set & (fset | {f-1 for f in fset}))} (co_eps={ep['co_eps']})",
        }

    # 3) Nhãn (LBL) — Tính năng #3A: hai track nhãn chồng khít cùng 1 vật (IoU >= 0,70 hoặc tâm < 0,30 m)
    if ep["side"] == "L":
        ov_hits = [omap[(f, ep["track"])] for f in ep["frames"] if (f, ep["track"]) in omap]
        if ov_hits:
            other_t, ov_iou, ov_d = ov_hits[0][0]
            return {
                "ep": ep["ep"],
                "suggested_cause": "LBL",
                "confidence": "cao",
                "v1_same_issue": bool(v1_same_type),
                "reason": f"Track nhãn L{ep['track']} chồng khít L{other_t} cùng frame (IoU={ov_iou}, cách {ov_d} m) → nhãn trùng lặp",
            }
    elif ep["side"] == "P" and ep["type"] == "id":
        # Kiểm tra track nhãn đang khớp với dự đoán P2 có bị chồng khít nhãn khác cùng frame không
        pm = m_v2[s]["pred_match"]
        for f in ep["frames"]:
            pr2 = np.flatnonzero((P2["id"] == ep["track"]) & (P2["frame"] == f))
            if len(pr2) and pm[pr2[0]] >= 0:
                ltid = int(L["id"][pm[pr2[0]]])
                if (f, ltid) in omap:
                    other_t, ov_iou, ov_d = omap[(f, ltid)][0]
                    return {
                        "ep": ep["ep"],
                        "suggested_cause": "LBL",
                        "confidence": "cao",
                        "v1_same_issue": True,
                        "reason": f"Dự đoán P{ep['track']} khớp L{ltid} bị chồng khít L{other_t} (IoU={ov_iou}, cách {ov_d} m) tại f={f} → đổi ID giả do nhãn trùng",
                    }

    # 4) Nhãn (LBL) — Tính năng #3B: hộp nhãn ma 0 điểm suốt toàn track (< 35 m) nằm ngoài cung góc mất LiDAR
    if ep["type"] == "miss" and ep["side"] == "L" and ep["track"] in ghosts:
        return {
            "ep": ep["ep"],
            "suggested_cause": "LBL",
            "confidence": "cao",
            "v1_same_issue": bool(v1_same_type),
            "reason": f"Hộp nhãn ma L{ep['track']}: 0 điểm LiDAR suốt toàn track ở {ep['dist']} m, nằm ngoài cung góc mất tín hiệu SNS",
        }

    # 5) Cảm biến (SNS): miss ở điểm thưa < 8 trong cung góc mất LiDAR hoặc cả v1 & v2 cùng miss
    if ep["type"] == "miss" and ep["pts_med"] is not None and ep["pts_med"] < 8 and (bool(v1_same_type) or in_drop_sector_frames > 0):
        return {
            "ep": ep["ep"],
            "suggested_cause": "SNS",
            "confidence": "cao",
            "v1_same_issue": bool(v1_same_type),
            "reason": f"pts_med={ep['pts_med']:.0f} (<8 điểm), dist={ep['dist']} m, {in_drop_sector_frames}/{ep['n_frames']} frame trong cung góc mất LiDAR, v1 cùng miss={bool(v1_same_type)}",
        }

    # 6) Cảm biến (SNS): đổi ID đồng thời ở v1 & v2 ngay sau chuỗi >= 3 frame che khuất 0 điểm LiDAR
    if ep["type"] == "id" and ep["side"] == "L" and v1_same_type:
        z_streak = _preceding_zero_streak(s2, ep["track"], ep["f0"])
        if z_streak >= 3:
            return {
                "ep": ep["ep"],
                "suggested_cause": "SNS",
                "confidence": "cao",
                "v1_same_issue": True,
                "reason": f"Track L{ep['track']} bị che khuất 0 điểm LiDAR {z_streak} frame liền ngay trước f={ep['f0']}; cả v1 và v2 cùng cấp ID mới khi lộ ra",
            }
        # Hoặc chính track nhãn nhảy vị trí đột ngột bù ego (> 3 m) -> LBL
        tp_hits = [tmap[(f, ep["track"])] for f in ep["frames"] if (f, ep["track"]) in tmap]
        if tp_hits:
            return {
                "ep": ep["ep"],
                "suggested_cause": "LBL",
                "confidence": "cao",
                "v1_same_issue": True,
                "reason": f"Track nhãn L{ep['track']} tự nhảy vị trí bù ego {tp_hits[0]} m tại f={ep['f0']}; cả v1 và v2 cùng báo đổi ID",
            }

    # 7) Nhãn (LBL) — Tính năng #6: FP giàu điểm LiDAR & cả v1/v2 đều đồng thuận dự đoán (thiếu nhãn thật)
    if ep["type"] == "fp" and ep["pts_med"] is not None and ep["pts_med"] >= 15 and v1_pred_agree >= max(1, (ep["n_frames"] + 1) // 2):
        return {
            "ep": ep["ep"],
            "suggested_cause": "LBL",
            "confidence": "cao",
            "v1_same_issue": True,
            "reason": f"FP giàu điểm LiDAR (pts_med={ep['pts_med']:.0f}, score={ep['score']}), v1 và v2 trùng dự đoán {v1_pred_agree}/{ep['n_frames']} frame → ứng viên add_label",
        }

    # 8) Nhãn (LBL): cùng loại lỗi size / yaw / cls xuất hiện đồng thời trên CẢ v1 và v2
    if ep["type"] in ("size", "yaw", "cls") and v1_same_type:
        return {
            "ep": ep["ep"],
            "suggested_cause": "LBL",
            "confidence": "trung bình-cao",
            "v1_same_issue": True,
            "reason": f"Cùng lỗi {ep['type']} xuất hiện đồng thời trên cả v1 và v2 ({ep['n_frames']} frame, pts_med={ep['pts_med']}, lab_size_jump={ep['lab_size_jump']}, lab_yaw_jump={ep['lab_yaw_jump']})",
        }

    # 9) Mô hình (MDL): lỗi chỉ mới xuất hiện ở v2 (không có cùng loại lỗi ở v1) và đủ điểm LiDAR
    if not v1_same_type and (ep["pts_med"] is None or ep["pts_med"] >= 8):
        return {
            "ep": ep["ep"],
            "suggested_cause": "MDL",
            "confidence": "cao" if (ep["pts_med"] or 0) >= 15 else "trung bình",
            "v1_same_issue": False,
            "reason": f"Hồi quy riêng v2 (v1 không có lỗi {ep['type']} cùng track/frame), pts_med={ep['pts_med']}, dist={ep['dist']} m, cls={ep['cls']}",
        }

    # 10) Ca biên cần kiểm mắt BEV
    if ep["near_gap"] and ep["co_eps"] >= 10:
        cause = "PRC"
    elif ep["pts_med"] is not None and ep["pts_med"] < 8:
        cause = "SNS"
    elif v1_same_type and ep["side"] == "P":
        cause = "LBL"
    else:
        cause = "MDL"
    return {
        "ep": ep["ep"],
        "suggested_cause": cause,
        "confidence": "cần kiểm mắt BEV",
        "v1_same_issue": bool(v1_same_type),
        "reason": f"Ca biên cần kiểm BEV: type={ep['type']}, pts_med={ep['pts_med']}, dist={ep['dist']} m, near_gap={ep['near_gap']}, v1_same={bool(v1_same_type)}",
    }


def detect_add_label_candidates(eps_v2_all: list[dict], screened_map: dict) -> list[dict]:
    """Liệt kê ứng viên vật thật thiếu nhãn (đề xuất op add_label trong cvat_features.md #6)."""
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
        return {"exists": False, "path": str(fixes_path), "n_rows": 0, "n_errors": 0, "rows": [], "op_counts": {}}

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
    results = []
    op_counts = collections.Counter()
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
        "exists": True,
        "path": str(fixes_path),
        "header_ok": header_ok,
        "within_limit": len(raw_rows) <= MAX_FIX,
        "n_rows": len(raw_rows),
        "n_errors": total_errors,
        "op_counts": dict(op_counts),
        "rows": results,
    }


def render_html_report(summary: dict) -> str:
    """Xuất báo cáo HTML thống kê sạch (không chứa ảnh hay tọa độ hộp dữ liệu VinFast)."""
    esc = html.escape
    counts_all = summary["all_episodes_cause_counts"]
    counts_40 = summary["sample40_cause_counts"]
    tot_all = summary["n_episodes_total"]
    wr = summary["weighted_recall"]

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

    cls_rows = []
    for c in range(1, 6):
        st = wr["by_class"][c]
        r1 = 100.0 * st["tp1"] / st["gt"] if st["gt"] else 0.0
        r2 = 100.0 * st["tp2"] / st["gt"] if st["gt"] else 0.0
        cls_rows.append(
            f"<tr><td>{esc(CLASS_NAMES[c])}</td><td class='num'>{WEIGHTS_SAFETY[c]}</td>"
            f"<td class='num'>{r1:.1f}% ({st['tp1']}/{st['gt']})</td>"
            f"<td class='num'>{r2:.1f}% ({st['tp2']}/{st['gt']})</td>"
            f"<td class='num'><b>{r2 - r1:+.1f} đ%</b></td>"
            f"<td class='num'>{st['idsw1']} → {st['idsw2']}</td></tr>"
        )

    add_rows = "\n".join(
        f"<tr><td><code>{esc(c['ep'])}</code></td><td>{esc(c['seq'])}</td><td class='num'>P{c['pred_id']}</td>"
        f"<td class='num'>f{c['f0']}–{c['f1']} ({c['n_frames']})</td><td class='num'>cls {c['cls']}</td>"
        f"<td class='num'><b>{c['pts_med']:.0f}</b></td><td class='num'>{c['dist']} m</td></tr>"
        for c in summary["add_label_candidates"][:10]
    ) or "<tr><td colspan='7'>Không có ứng viên add_label nào đạt ngưỡng</td></tr>"

    s40_rows = "\n".join(
        f"<tr><td class='num'>{i}</td><td><code>{esc(r['ep'])}</code></td><td><b>{esc(r['suggested_cause'])}</b></td>"
        f"<td>{esc(r['confidence'])}</td><td>{'Có' if r['v1_same_issue'] else 'Không'}</td><td>{esc(r['reason'])}</td></tr>"
        for i, r in enumerate(summary["sample40_screen"], 1)
    )

    fx = summary["fixes_validation"]
    if fx["exists"]:
        ops_str = ", ".join(f"{k}×{v}" for k, v in fx["op_counts"].items())
        fx_summary = (
            f"Tệp <code>{esc(fx['path'])}</code>: <b>{fx['n_rows']}/{MAX_FIX}</b> dòng ({esc(ops_str)}), "
            f"header hợp lệ: <b>{'Có' if fx['header_ok'] else 'Không'}</b>, "
            f"tổng lỗi: <b>{fx['n_errors']}</b>."
        )
    else:
        fx_summary = f"Chưa có tệp <code>{esc(fx['path'])}</code>."

    ag = summary.get("triage_agreement")
    ag_html = ""
    if ag:
        ag_html = (
            f"<p><b>Đối chiếu với hồ sơ triage kiểm tay ({esc(ag['path'])}):</b> "
            f"khớp <b>{ag['matched']}/{ag['total']} ({ag['rate_pct']:.1f}%)</b>.</p>"
        )

    th = summary["track_health_counts"]
    ws = wr["weighted_safety"]
    pl = wr["pooled"]
    return f"""<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<title>Triage Radar v2.0 · Day 28 · {esc(summary['group_code'])}</title>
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
  .bar {{ background: #e5e7eb; height: 14px; border-radius: 7px; overflow: hidden; min-width: 140px; }}
  .bar span {{ display: block; height: 100%; }}
  code {{ background: #eef2f9; padding: 1px 5px; border-radius: 4px; font-size: 12.5px; }}
</style>
</head>
<body>
  <h1>Triage Radar v2.0 · Sàng lọc 5/6 tính năng CVAT &amp; Kiểm định ({esc(summary['group_code'])})</h1>
  <div class="card">
    <div class="kpi">
      <div>Tổng episode 5 seq<b>{tot_all} ({summary['runtime_sec']:.2f}s)</b>Sàng lọc tin cậy cao: {summary['sample40_high_conf']}/40 (còn {40 - summary['sample40_high_conf']}/40 kiểm BEV)</div>
      <div>Recall có trọng số (1,1,2,2,3)<b>{ws['r1_pct']:.1f}% → {ws['r2_pct']:.1f}%</b>Giảm {ws['delta_pp']:+.1f} đ% (thường {pl['delta_pp']:+.1f} đ%)</div>
      <div>Sự cố hệ thống tự động<b>{len(summary['frame_shift_hits'])} PRC · {summary['n_sector_drop_frames']} SNS</b>+ {th['overlap_pairs']} cặp nhãn chồng · {th['ghost_tracks']} nhãn ma</div>
      <div>Sức khỏe track ({th['n_tracks_total']} track)<b>{th['size_jumps']} size · {th['yaw_flips']} yaw</b>{th['class_anomalies']} cls · {th['teleports']} nhảy vị trí</div>
    </div>
    {ag_html}
    <p><b>Bảo mật:</b> Báo cáo chỉ chứa số liệu tổng hợp và thống kê episode, 0 ảnh và 0 tọa độ hộp dữ liệu VinFast.</p>
  </div>

  <div class="card">
    <h2>1. Recall có trọng số theo class &amp; IDSW (Tính năng #4 &amp; #5)</h2>
    <p><b>Recall thường:</b> v1 {pl['r1_pct']:.1f}% ({pl['tp1']}/{pl['gt']}) → v2 {pl['r2_pct']:.1f}% ({pl['tp2']}/{pl['gt']}) ({pl['delta_pp']:+.1f} đ%).
    <b>Recall trọng số (1,1,2,2,3):</b> v1 {ws['r1_pct']:.1f}% ({ws['w_tp1']}/{ws['w_gt']}) → v2 {ws['r2_pct']:.1f}% ({ws['w_tp2']}/{ws['w_gt']}) ({ws['delta_pp']:+.1f} đ%).
    <b>IDSW:</b> {wr['idsw_total']['v1']} → {wr['idsw_total']['v2']} (liền kề: {wr['idsw_total']['v1_consec']} → {wr['idsw_total']['v2_consec']}).</p>
    <table>
      <tr><th>Class nhãn</th><th class="num">Trọng số</th><th class="num">Recall v1</th><th class="num">Recall v2</th><th class="num">Chênh lệch</th><th class="num">IDSW (v1 → v2)</th></tr>
      {"".join(cls_rows)}
    </table>
  </div>

  <div class="card">
    <h2>2. Phân bố nguyên nhân sơ bộ (toàn bộ {tot_all} episode và mẫu 40 {esc(summary['group_code'])})</h2>
    <table><tr><th>Nguyên nhân</th><th class="num">Toàn bộ 5 sequence</th><th>Tỉ trọng</th></tr>{bar_rows(counts_all, tot_all)}</table>
    <br>
    <table><tr><th>Nguyên nhân</th><th class="num">Mẫu 40 ({esc(summary['group_code'])})</th><th>Tỉ trọng</th></tr>{bar_rows(counts_40, len(summary['sample40_screen']))}</table>
  </div>

  <div class="card">
    <h2>3. Quét tự động lệch frame quy trình (PRC — Tính năng #1)</h2>
    <table>
      <tr><th>Sequence</th><th class="num">Frame</th><th class="num">Độ dịch df</th><th class="num">Khớp tại df=0</th><th class="num">Khớp sau dịch df</th></tr>
      {shift_rows}
    </table>
  </div>

  <div class="card">
    <h2>4. Kiểm định fixes.csv &amp; Ứng viên add_label vật thật thiếu nhãn (Tính năng #6)</h2>
    <p>{fx_summary}</p>
    <table>
      <tr><th>Episode FP</th><th>Sequence</th><th class="num">Pred ID</th><th class="num">Khoảng frame</th><th class="num">Class</th><th class="num">Điểm LiDAR (TV)</th><th class="num">Khoảng cách</th></tr>
      {add_rows}
    </table>
  </div>

  <div class="card">
    <h2>5. Sàng lọc chi tiết mẫu 40 episode ({esc(summary['group_code'])})</h2>
    <table>
      <tr><th class="num">#</th><th>Mã episode</th><th>Gợi ý</th><th>Độ tin cậy</th><th>v1 cùng lỗi</th><th>Bằng chứng định lượng tự động</th></tr>
      {s40_rows}
    </table>
  </div>
</body>
</html>
"""


def main(argv=None):
    ap = argparse.ArgumentParser(description="Triage Radar v2.0 — Sàng lọc 5/6 tính năng CVAT & kiểm định fixes.csv (Day 28).")
    ap.add_argument("--group", default="NHOM28", help="Mã nhóm (mặc định NHOM28)")
    ap.add_argument("--pack", default=None, help="Đường dẫn student_pack/ (mặc định tự tìm)")
    ap.add_argument("--fixes", default="ket-qua/fixes.csv", help="Đường dẫn fixes.csv cần kiểm tra")
    ap.add_argument("--allow-add-label", action="store_true", help="Bật chế độ thử nghiệm chấp nhận op add_label (Tính năng #6)")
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

    track_health = audit_label_tracks(seqs_v2, drop_frames_by_seq)
    weighted_recall = compute_weighted_recall_and_slices(seqs_v1, seqs_v2, m_v1, m_v2)
    picked = sample(eps_v2_all, args.group)

    screened_all = [
        screen_episode(e, seqs_v1, seqs_v2, m_v1, m_v2, v1_eps_by_seq, shift_frames_by_seq, drop_frames_by_seq, track_health)
        for e in eps_v2_all
    ]
    screened_map = {r["ep"]: r for r in screened_all}
    screened_40 = [screened_map[e["ep"]] for e in picked]
    add_cands = detect_add_label_candidates(eps_v2_all, screened_map)
    fixes_val = validate_fixes_csv(Path(args.fixes), seqs_v2, allow_add_label=args.allow_add_label)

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

    th_counts = {
        "n_tracks_total": track_health["n_tracks_total"],
        "size_jumps": len(track_health["size_jumps"]),
        "yaw_flips": len(track_health["yaw_flips"]),
        "class_anomalies": len(track_health["class_anomalies"]),
        "overlap_pairs": len(track_health["overlap_pairs"]),
        "ghost_tracks": len(track_health["ghost_summary"]),
        "teleports": len(track_health["teleport_summary"]),
    }

    summary = {
        "version": "2.0",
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
        "track_health_counts": th_counts,
        "weighted_recall": weighted_recall,
        "add_label_candidates": add_cands,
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

    ws = weighted_recall["weighted_safety"]
    pl = weighted_recall["pooled"]
    print(f"[Triage Radar v2.0] Nhóm {summary['group_code']} — hoàn tất trong {runtime_sec:.2f} giây")
    print(f"  - Tổng episode toàn 5 seq: {len(eps_v2_all)} | Phân bố sơ bộ: {counts_all}")
    print(f"  - Sàng lọc tự động độ tin cậy cao: {high_conf_all}/{len(eps_v2_all)} ({100*high_conf_all/len(eps_v2_all):.1f}%) toàn tập; "
          f"{high_conf_40}/40 ({100*high_conf_40/40:.1f}%) trên mẫu 40 (giảm ca phải kiểm sâu BEV từ 40/40 xuống {40 - high_conf_40}/40)")
    print(f"  - Recall trọng số (1,1,2,2,3): v1 {ws['r1_pct']:.1f}% ({ws['w_tp1']}/{ws['w_gt']}) -> v2 {ws['r2_pct']:.1f}% ({ws['w_tp2']}/{ws['w_gt']}) "
          f"({ws['delta_pp']:+.1f} đ%, thường {pl['delta_pp']:+.1f} đ%) | IDSW: {weighted_recall['idsw_total']['v1']} -> {weighted_recall['idsw_total']['v2']}")
    if shift_hits_all:
        s0 = sum(h["matched_df0"] for h in shift_hits_all)
        s1 = sum(h["matched_shifted"] for h in shift_hits_all)
        sn = sum(h["n_gt"] for h in shift_hits_all)
        print(f"  - Phát hiện PRC lệch frame tự động: {len(shift_hits_all)} frame (df=0: {s0}/{sn} = {100*s0/sn:.1f}% -> sau dịch df: {s1}/{sn} = {100*s1/sn:.1f}%)")
    print(f"  - Phát hiện cung góc mất LiDAR (SNS): {summary['n_sector_drop_frames']}/300 frame ({summary['sector_drop_summary']})")
    print(f"  - Sức khỏe track nhãn ({th_counts['n_tracks_total']} track, độc lập v2): "
          f"{th_counts['size_jumps']} size, {th_counts['yaw_flips']} yaw, {th_counts['class_anomalies']} cls, "
          f"{th_counts['overlap_pairs']} cặp nhãn chồng, {th_counts['ghost_tracks']} nhãn ma, {th_counts['teleports']} nhảy vị trí")
    print(f"  - Ứng viên vật thật thiếu nhãn (đề xuất add_label, >=50 điểm): {len(add_cands)} episode")
    if fixes_val["exists"]:
        print(f"  - Kiểm định {fixes_val['path']}: {fixes_val['n_rows']}/{MAX_FIX} dòng, lỗi={fixes_val['n_errors']}")
    if triage_ag:
        print(f"  - Độ khớp với triage kiểm tay ({triage_ag['path']}): {triage_ag['matched']}/{triage_ag['total']} ({triage_ag['rate_pct']:.1f}%)")
    print(f"  - Đã xuất báo cáo sạch: {out_html} và {out_json}")


if __name__ == "__main__":
    main()
