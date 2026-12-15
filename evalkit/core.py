"""Đọc gói dữ liệu Ngày 28, tính IoU BEV, khớp tham lam và chỉ số (chỉ cần numpy).

Giao thức mặc định giống đội mô hình đã công bố: BEV IoU >= 0,3, khớp tham lam theo IoU
(cặp có IoU cao nhất được nhận trước), không xét class, gộp các sequence bằng cách cộng tử số
và mẫu số.
"""
from __future__ import annotations

import csv
import json
import math
import os
from pathlib import Path

import numpy as np

SEQS = [f"sequence_0{i}" for i in range(1, 6)]
BOX_COLS = ("x", "y", "z", "l", "w", "h", "yaw")


SEQUENCE_INPUT_FILES = ("labels.csv", "predictions.csv", "predictions_v1.csv", "support.csv", "ego.json")
PACK_REQUIRED_FILES = {Path("model_report.json"), Path("triage_data.js")} | {
    Path(seq) / name for seq in SEQS for name in (*SEQUENCE_INPUT_FILES, "bev_points.js")
}
PACK_OPTIONAL_FILES = {Path(seq) / "bev_points.json" for seq in SEQS}


def find_pack(pack=None) -> Path:
    """Tìm gói từ đường dẫn đã chỉ định hoặc các vị trí mặc định."""
    here = Path(__file__).resolve().parent.parent
    explicit = pack if pack is not None else os.environ.get("D28_PACK")
    candidates = [Path(explicit)] if explicit is not None else [
        Path("student_pack"), here / "student_pack", here.parent / "student_pack", here / "data" / "student_pack",
    ]
    for candidate in candidates:
        if any((candidate / seq / "ego.json").is_file() for seq in SEQS):
            return candidate.resolve()
    hint = explicit if explicit is not None else "student_pack/"
    raise FileNotFoundError(
        f"Không thấy dữ liệu sequence trong {hint}. "
        "Giải nén gói coach phát hoặc chỉ đường dẫn bằng --pack hay D28_PACK."
    )


def pack_files(pack: Path) -> set[Path]:
    """Kiểm danh sách tệp thực sự được phát và trả các đường dẫn tương đối."""
    if not pack.is_dir():
        raise ValueError(f"không thấy thư mục student_pack tại {pack}")
    allowed = PACK_REQUIRED_FILES | PACK_OPTIONAL_FILES
    directories = {Path(seq) for seq in SEQS}
    files, extra = set(), set()
    for entry in pack.rglob("*"):
        rel = entry.relative_to(pack)
        if entry.is_symlink() or (rel not in allowed and rel not in directories and entry.name != ".DS_Store"):
            extra.add(rel)
        elif rel in allowed and entry.is_file():
            files.add(rel)
        elif rel in directories and not entry.is_dir():
            extra.add(rel)
    missing = PACK_REQUIRED_FILES - files
    problems = []
    if missing:
        problems.append("thiếu " + ", ".join(p.as_posix() for p in sorted(missing)))
    if extra:
        problems.append("tệp hoặc thư mục lạ " + ", ".join(p.as_posix() for p in sorted(extra)))
    if problems:
        raise ValueError("Gói student_pack " + ". ".join(problems))
    return files


def _table(path: Path, idcol: str, with_score: bool):
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        needed = {"frame", "timestamp", idcol, *BOX_COLS, "cls"}
        if with_score:
            needed.add("score")
        if not needed <= set(reader.fieldnames or ()):
            raise ValueError(f"{path.name}: thiếu cột bắt buộc")
        rows = list(reader)
    t = {
        "frame": np.array([int(r["frame"]) for r in rows], int),
        "ts": np.array([int(r["timestamp"]) for r in rows], np.int64),
        "id": np.array([int(r[idcol]) for r in rows], int),
        "box": np.array([[float(r[k]) for k in BOX_COLS] for r in rows], float).reshape(-1, 7),
        "cls": np.array([int(float(r["cls"])) for r in rows], int),
    }
    if with_score:
        t["score"] = np.array([float(r["score"]) for r in rows], float)
    return t


def load_seq(seq: str, pack=None, v1: bool = False) -> dict:
    """Đọc một sequence. Trả về dict gồm nhãn, dự đoán (v2 hoặc v1), hỗ trợ điểm LiDAR và ego.

    labels / preds: dict mảng cùng độ dài: frame, ts, id, box (N×7: x y z l w h yaw), cls (+ score).
    ego["T"][k]: ma trận 3×3 đưa tọa độ frame k-1 về frame k, None nếu k = 0 hoặc khoảng đứt.
    support[(src, frame, id)] = (số điểm LiDAR trong hộp, khoảng cách tới xe thu).
    """
    root = find_pack(pack) / seq
    if not root.exists():
        raise FileNotFoundError(f"Không có {root}")
    ego = json.loads((root / "ego.json").read_text(encoding="utf-8"))
    T = [None if e is None else np.array(e + [[0.0, 0.0, 1.0]], float) for e in ego["T"]]
    pred_file = "predictions_v1.csv" if v1 else "predictions.csv"
    support = {}
    with open(root / "support.csv", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if not {"src", "frame", "id", "n_points", "dist"} <= set(reader.fieldnames or ()):
            raise ValueError("support.csv: thiếu cột bắt buộc")
        for r in reader:
            support[(r["src"], int(r["frame"]), int(r["id"]))] = (int(r["n_points"]), float(r["dist"]))
    return {
        "name": seq,
        "version": "v1" if v1 else "v2",
        "n_frames": len(ego["timestamps_ms"]),
        "ts": list(ego["timestamps_ms"]),
        "ego": T,
        "gaps": [k for k in range(1, len(T)) if T[k] is None],
        "labels": _table(root / "labels.csv", "track_id", False),
        "preds": _table(root / pred_file, "pred_id", True),
        "support": support,
        "pred_src": "pred_v1" if v1 else "pred",
    }


# ---------------------------------------------------------------- IoU trong BEV
def corners(b) -> np.ndarray:
    """4 góc (ngược chiều kim đồng hồ) của hộp b = (x, y, z, l, w, h, yaw) trong BEV."""
    x, y, l, w, yaw = b[0], b[1], b[3], b[4], b[6]
    c, s = math.cos(yaw), math.sin(yaw)
    dx = np.array([l, -l, -l, l]) / 2
    dy = np.array([w, w, -w, -w]) / 2
    return np.stack([x + c * dx - s * dy, y + s * dx + c * dy], 1)


def _clip(subject, clip):
    """Cắt đa giác lồi subject bằng đa giác lồi clip (Sutherland–Hodgman)."""
    out = [tuple(p) for p in subject]
    n = len(clip)
    for i in range(n):
        if not out:
            break
        ax, ay = clip[i]
        bx, by = clip[(i + 1) % n]
        inp, out = out, []
        for j in range(len(inp)):
            px, py = inp[j]
            qx, qy = inp[(j + 1) % len(inp)]
            sp = (bx - ax) * (py - ay) - (by - ay) * (px - ax)
            sq = (bx - ax) * (qy - ay) - (by - ay) * (qx - ax)
            if sp >= 0:
                out.append((px, py))
            if (sp >= 0) != (sq >= 0):
                t = sp / (sp - sq)
                out.append((px + t * (qx - px), py + t * (qy - py)))
    return out


def _area(poly) -> float:
    if len(poly) < 3:
        return 0.0
    a = 0.0
    for i in range(len(poly)):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % len(poly)]
        a += x0 * y1 - x1 * y0
    return abs(a) / 2


def iou_bev(a, b) -> float:
    """IoU của hai hộp xoay trong mặt phẳng BEV (bỏ qua z và h)."""
    r = (math.hypot(a[3], a[4]) + math.hypot(b[3], b[4])) / 2
    if abs(a[0] - b[0]) > r or abs(a[1] - b[1]) > r:
        return 0.0
    inter = _area(_clip(corners(a), corners(b)))
    union = a[3] * a[4] + b[3] * b[4] - inter
    return inter / union if union > 0 else 0.0


# ---------------------------------------------------------------- khớp
def match_boxes(A: np.ndarray, B: np.ndarray, thr: float = 0.3):
    """Khớp tham lam theo IoU giữa hai tập hộp của cùng một frame.

    Trả về list (i, j, iou) với iou >= thr; cặp IoU cao nhận trước, hòa thì theo chỉ số i rồi j.
    """
    cand = []
    if len(A) and len(B):
        # lọc nhanh theo khoảng cách tâm trước khi cắt đa giác
        d = np.hypot(A[:, None, 0] - B[None, :, 0], A[:, None, 1] - B[None, :, 1])
        r = (np.hypot(A[:, 3], A[:, 4])[:, None] + np.hypot(B[:, 3], B[:, 4])[None, :]) / 2
        for i, j in zip(*np.nonzero(d <= r)):
            v = iou_bev(A[i], B[j])
            if v >= thr and v > 0:
                cand.append((-v, int(i), int(j)))
    cand.sort()
    used_a, used_b, out = set(), set(), []
    for nv, i, j in cand:
        if i in used_a or j in used_b:
            continue
        used_a.add(i)
        used_b.add(j)
        out.append((i, j, -nv))
    return out


def match_all(seq: dict, iou: float = 0.3) -> dict:
    """Khớp nhãn với dự đoán cho mọi frame của sequence.

    Trả về dict: lab_match[i] = chỉ số dòng dự đoán khớp với dòng nhãn i (−1 nếu không khớp),
    pred_match[j] tương tự, pair_iou[i] = IoU của cặp (nan nếu không khớp), iou = ngưỡng.
    """
    L, P = seq["labels"], seq["preds"]
    lab = np.full(len(L["id"]), -1, int)
    prd = np.full(len(P["id"]), -1, int)
    piou = np.full(len(L["id"]), np.nan)
    for f in range(seq["n_frames"]):
        li = np.flatnonzero(L["frame"] == f)
        pi = np.flatnonzero(P["frame"] == f)
        if not len(li) or not len(pi):
            continue
        for a, b, v in match_boxes(L["box"][li], P["box"][pi], iou):
            lab[li[a]] = pi[b]
            prd[pi[b]] = li[a]
            piou[li[a]] = v
    return {"lab_match": lab, "pred_match": prd, "pair_iou": piou, "iou": iou}


def _track_rows(table: dict):
    """{id: chỉ số dòng sắp theo frame}."""
    out = {}
    for i in np.lexsort((table["frame"], table["id"])):
        out.setdefault(int(table["id"][i]), []).append(int(i))
    return out


def count_seq(seq: dict, M: dict, consecutive_idsw: bool = False) -> dict:
    """Đếm tử số/mẫu số cho một sequence.

    ID switch: trên mỗi track nhãn, đếm số lần pred ID của lần khớp hiện tại khác pred ID của
    lần khớp gần nhất trước đó (consecutive_idsw=True: chỉ đếm khi lần khớp trước ở frame liền kề).
    Fragmentation: trên mỗi track nhãn, (số đoạn dòng liên tiếp được khớp) − 1.
    """
    L, P = seq["labels"], seq["preds"]
    lab = M["lab_match"]
    tp = int((lab >= 0).sum())
    idsw = frag = 0
    for rows in _track_rows(L).values():
        last, last_f, segs, prev_m = None, None, 0, False
        for i in rows:
            m = lab[i] >= 0
            if m:
                pid = int(P["id"][lab[i]])
                f = int(L["frame"][i])
                if last is not None and pid != last and (not consecutive_idsw or last_f == f - 1):
                    idsw += 1
                last, last_f = pid, f
                if not prev_m:
                    segs += 1
            prev_m = m
        frag += max(0, segs - 1)
    return {"tp": tp, "n_gt": int(len(L["id"])), "n_pred": int(len(P["id"])),
            "fn": int(len(L["id"]) - tp), "fp": int(len(P["id"]) - tp), "idsw": idsw, "frag": frag}


def summarize(items, consecutive_idsw: bool = False) -> dict:
    """Gộp chỉ số: items là một (seq, M) hoặc list các (seq, M). Cộng tử số, mẫu số rồi mới chia."""
    if isinstance(items, tuple):
        items = [items]
    tot = {"tp": 0, "n_gt": 0, "n_pred": 0, "fn": 0, "fp": 0, "idsw": 0, "frag": 0}
    for seq, M in items:
        c = count_seq(seq, M, consecutive_idsw)
        for k in tot:
            tot[k] += c[k]
    tot["recall"] = tot["tp"] / tot["n_gt"] if tot["n_gt"] else float("nan")
    tot["precision"] = tot["tp"] / tot["n_pred"] if tot["n_pred"] else float("nan")
    return tot


def wrap(a):
    """Đưa góc về [−π, π)."""
    return (np.asarray(a) + np.pi) % (2 * np.pi) - np.pi
