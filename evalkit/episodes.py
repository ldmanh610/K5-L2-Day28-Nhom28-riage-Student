"""Gom lỗi theo frame thành "episode" và lấy mẫu 40 episode theo mã nhóm.

Sáu loại episode (frame là chỉ số trong sequence):
  miss  dòng nhãn không có dự đoán khớp                (phía nhãn, L)
  fp    dòng dự đoán không có nhãn khớp                 (phía dự đoán, P)
  id    trên một track nhãn, pred ID đổi so với lần khớp trước (L);
        hoặc trên một track dự đoán, track ID nhãn đổi so với lần khớp trước (P)
  cls   cặp khớp có class khác nhau                     (L)
  yaw   cặp khớp lệch hướng quá 90°                     (L)
  size  cặp khớp có l, w hoặc h chênh quá 1,3 lần       (L)
Các frame lỗi cùng loại, cùng track, cách nhau tối đa 2 frame bị gộp thành một episode.
Mã episode: "<2 số cuối sequence>-<loại>-<L|P><track id>-<frame đầu>", ví dụ "01-miss-L1234-17".
"""
from __future__ import annotations

import math

import numpy as np

from .core import _track_rows, wrap

TYPES = ("miss", "fp", "id", "cls", "yaw", "size")
SIZE_RATIO = 1.3
YAW_DEG = 90.0
MERGE_GAP = 2
SAMPLE_N = 40
SAMPLE_STRUCT = 24  # tối đa 24 episode loại id/cls/yaw/size trong mẫu


def _group(frames, gap=MERGE_GAP):
    """Chia list frame tăng dần thành các nhóm, nối khi khoảng trống <= gap frame."""
    out = []
    for f in frames:
        if out and f - out[-1][-1] - 1 <= gap:
            out[-1].append(f)
        else:
            out.append([f])
    return out


def _events(seq, M):
    """Danh sách sự kiện lỗi theo frame: (loại, phía, track id, frame, chỉ số dòng nhãn, chỉ số dòng dự đoán)."""
    L, P = seq["labels"], seq["preds"]
    lab, prd = M["lab_match"], M["pred_match"]
    ev = []
    for i in np.flatnonzero(lab < 0):
        ev.append(("miss", "L", int(L["id"][i]), int(L["frame"][i]), int(i), -1))
    for j in np.flatnonzero(prd < 0):
        ev.append(("fp", "P", int(P["id"][j]), int(P["frame"][j]), -1, int(j)))
    for i in np.flatnonzero(lab >= 0):
        j = lab[i]
        lb, pb = L["box"][i], P["box"][j]
        tid, f = int(L["id"][i]), int(L["frame"][i])
        if L["cls"][i] != P["cls"][j]:
            ev.append(("cls", "L", tid, f, int(i), int(j)))
        if abs(math.degrees(float(wrap(lb[6] - pb[6])))) > YAW_DEG:
            ev.append(("yaw", "L", tid, f, int(i), int(j)))
        r = np.abs(np.log(np.maximum(pb[3:6], 1e-3) / np.maximum(lb[3:6], 1e-3)))
        if r.max() > math.log(SIZE_RATIO):
            ev.append(("size", "L", tid, f, int(i), int(j)))
    # đổi ID: phía nhãn (pred ID đổi) và phía dự đoán (track ID nhãn đổi)
    for side, table, match, other in (("L", L, lab, P), ("P", P, prd, L)):
        for tid, rows in _track_rows(table).items():
            last = None
            for r_ in rows:
                m = match[r_]
                if m < 0:
                    continue
                oid = int(other["id"][m])
                if last is not None and oid != last:
                    li, pj = (r_, int(m)) if side == "L" else (int(m), r_)
                    ev.append(("id", side, tid, int(table["frame"][r_]), int(li), int(pj)))
                last = oid
    return ev


def _speed(seq, rows):
    """Tốc độ (m/s) đã bù chuyển động xe thu, trung vị trên các cặp frame liền kề của một track nhãn."""
    L = seq["labels"]
    sp = []
    for a, b in zip(rows[:-1], rows[1:]):
        fa, fb = int(L["frame"][a]), int(L["frame"][b])
        if fb != fa + 1 or seq["ego"][fb] is None:
            continue
        T = seq["ego"][fb]
        p = T @ np.array([L["box"][a][0], L["box"][a][1], 1.0])
        dt = (seq["ts"][fb] - seq["ts"][fa]) / 1000.0
        if dt > 0:
            sp.append(math.hypot(L["box"][b][0] - p[0], L["box"][b][1] - p[1]) / dt)
    return float(np.median(sp)) if sp else None


def _jump(vals):
    """Bước nhảy lớn nhất giữa hai giá trị liền kề (list số)."""
    return float(max(abs(b - a) for a, b in zip(vals[:-1], vals[1:]))) if len(vals) > 1 else 0.0


def build_episodes(seq, M) -> list:
    """Gom sự kiện thành episode kèm bằng chứng số. Trả về list dict sắp theo (frame đầu, mã)."""
    L, P = seq["labels"], seq["preds"]
    tag = seq["name"][-2:]
    by_key = {}
    for e in _events(seq, M):
        by_key.setdefault(e[:3], []).append(e)
    lab_tracks, pred_tracks = _track_rows(L), _track_rows(P)
    eps = []
    for (typ, side, tid), evs in by_key.items():
        evs.sort(key=lambda e: e[3])
        frames_all = sorted({e[3] for e in evs})
        for grp in _group(frames_all):
            gset = set(grp)
            sub = [e for e in evs if e[3] in gset]
            li = sorted({e[4] for e in sub if e[4] >= 0})
            pj = sorted({e[5] for e in sub if e[5] >= 0})
            eps.append(_evidence(seq, M, typ, side, tid, grp, li, pj, lab_tracks, pred_tracks, tag))
    eps.sort(key=lambda e: (e["f0"], e["ep"]))
    # số episode khác cùng sequence chồng lên khoảng frame này
    for e in eps:
        e["co_eps"] = sum(1 for o in eps if o is not e and o["f0"] <= e["f1"] and e["f0"] <= o["f1"])
    return eps


def _evidence(seq, M, typ, side, tid, grp, li, pj, lab_tracks, pred_tracks, tag):
    L, P = seq["labels"], seq["preds"]
    f0, f1 = grp[0], grp[-1]
    # dòng dùng để tính số điểm/khoảng cách: phía của episode
    if side == "L":
        rows = [r for r in lab_tracks[tid] if f0 <= L["frame"][r] <= f1]
        sup = [seq["support"].get(("label", int(L["frame"][r]), tid)) for r in rows]
        cls = int(np.bincount(L["cls"][rows]).argmax())
        track_rows = lab_tracks[tid]
        trk_len = len(track_rows)
    else:
        rows = [r for r in pred_tracks[tid] if f0 <= P["frame"][r] <= f1]
        sup = [seq["support"].get((seq["pred_src"], int(P["frame"][r]), tid)) for r in rows]
        cls = int(np.bincount(P["cls"][rows]).argmax())
        track_rows = pred_tracks[tid]
        trk_len = len(track_rows)
    sup = [s for s in sup if s is not None]
    pts = [s[0] for s in sup]
    dist = [s[1] for s in sup]
    near_gap = any(abs(f - g) <= 1 or abs(f - (g - 1)) <= 1 for f in range(f0, f1 + 1) for g in seq["gaps"])
    ev = {
        "ep": f"{tag}-{typ}-{side}{tid}-{f0}",
        "seq": seq["name"], "type": typ, "side": side, "track": tid,
        "f0": f0, "f1": f1, "frames": grp, "n_frames": len(grp),
        "cls": cls, "track_len": trk_len,
        "pts_med": float(np.median(pts)) if pts else None,
        "pts_min": int(min(pts)) if pts else None,
        "dist": round(float(np.median(dist)), 2) if dist else None,
        "near_gap": bool(near_gap),
        "speed": None, "score": None, "other_ids": [], "iou": None,
        "lab_size_jump": None, "lab_yaw_jump": None,
    }
    if side == "L":
        win = [r for r in lab_tracks[tid] if f0 - 2 <= L["frame"][r] <= f1 + 2]
        ev["speed"] = _speed(seq, lab_tracks[tid])
        ev["lab_size_jump"] = round(_jump([float(L["box"][r][3] * L["box"][r][4]) for r in win]), 2)
        ev["lab_yaw_jump"] = round(_jump([math.degrees(float(L["box"][r][6])) % 360 for r in win]), 1)
        # với yaw: dùng lệch góc thay vì nhảy tuyệt đối có thể vượt 360
        ys = [float(L["box"][r][6]) for r in win]
        if len(ys) > 1:
            ev["lab_yaw_jump"] = round(max(abs(math.degrees(float(wrap(b - a)))) for a, b in zip(ys[:-1], ys[1:])), 1)
    if pj:
        ev["score"] = round(float(np.mean(P["score"][pj])), 3)
    elif side == "P":
        ev["score"] = round(float(np.mean(P["score"][rows])), 3) if rows else None
    if typ in ("id", "cls", "yaw", "size") and li and pj:
        if side == "L":
            ev["other_ids"] = sorted({int(P["id"][j]) for j in pj})
        else:
            ev["other_ids"] = sorted({int(L["id"][i]) for i in li})
        v = M["pair_iou"][li]
        v = v[~np.isnan(v)]
        ev["iou"] = round(float(v.mean()), 3) if len(v) else None
    if typ == "id":
        # ID trước và sau lần đổi
        prev = _prev_other(seq, M, side, tid, f0)
        ev["other_ids"] = sorted(set(ev["other_ids"]) | ({prev} if prev is not None else set()))
    if typ in ("cls", "size", "yaw") and li and pj:
        lb = L["box"][li].mean(0)
        pb = P["box"][pj].mean(0)
        ev["lab_lwh"] = [round(float(x), 2) for x in lb[3:6]]
        ev["pred_lwh"] = [round(float(x), 2) for x in pb[3:6]]
        ev["pred_cls"] = int(np.bincount(P["cls"][pj]).argmax())
    return ev


def _prev_other(seq, M, side, tid, f0):
    L, P = seq["labels"], seq["preds"]
    table, match, other = (L, M["lab_match"], P) if side == "L" else (P, M["pred_match"], L)
    best = None
    for r in _track_rows(table)[tid]:
        if table["frame"][r] >= f0:
            break
        if match[r] >= 0:
            best = int(other["id"][match[r]])
    return best


# ---------------------------------------------------------------- lấy mẫu
def fnv1a(s: str) -> int:
    """FNV-1a 32 bit trên byte UTF-8 (giống hàm JS trong error_triage.html)."""
    h = 0x811C9DC5
    for b in s.encode("utf-8"):
        h ^= b
        h = (h * 0x01000193) & 0xFFFFFFFF
    return h


def sample(eps: list, code: str, n: int = SAMPLE_N) -> list:
    """Chọn n episode xác định theo mã nhóm: tối đa 24 episode id/cls/yaw/size, rồi miss/fp dài >= 3 frame,
    rồi bất kỳ. Trong mỗi tầng sắp theo hash FNV-1a của "<mã nhóm>|<mã episode>"."""
    code = code.strip().upper()
    order = sorted(eps, key=lambda e: (fnv1a(code + "|" + e["ep"]), e["ep"]))
    picked, seen = [], set()

    def take(pred, limit):
        for e in order:
            if len(picked) >= limit:
                return
            if e["ep"] not in seen and pred(e):
                picked.append(e)
                seen.add(e["ep"])

    take(lambda e: e["type"] in ("id", "cls", "yaw", "size"), min(SAMPLE_STRUCT, n))
    take(lambda e: e["type"] in ("miss", "fp") and e["n_frames"] >= 3, n)
    take(lambda e: True, n)
    return picked
