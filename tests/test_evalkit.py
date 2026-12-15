"""Kiểm evalkit: phần thuần tính toán luôn chạy; phần cần dữ liệu tự bỏ qua khi chưa có student_pack."""
import csv
import json
import math
from pathlib import Path
import sys

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from evalkit.core import SEQS, find_pack, iou_bev, load_seq, match_all, match_boxes, summarize  # noqa: E402
from evalkit.episodes import SAMPLE_STRUCT, build_episodes, fnv1a, sample  # noqa: E402


def box(x, y, l=4.0, w=2.0, yaw=0.0):
    return np.array([x, y, 0.0, l, w, 1.5, yaw])


# ------------------------------------------------------------ không cần dữ liệu
def test_fnv1a_known_values():
    assert fnv1a("") == 0x811C9DC5
    assert fnv1a("a") == 0xE40C292C
    assert fnv1a("foobar") == 0xBF9CF968


def test_iou_identical_disjoint_and_rotation():
    assert iou_bev(box(0, 0), box(0, 0)) == pytest.approx(1.0)
    assert iou_bev(box(0, 0), box(20, 0)) == 0.0
    assert iou_bev(box(0, 0), box(2, 0)) == pytest.approx(4 / 12)
    # hộp quay 180° trùng hình với hộp gốc trên BEV
    assert iou_bev(box(0, 0), box(0, 0, yaw=math.pi)) == pytest.approx(1.0)
    # vuông góc: giao 2x2 = 4, hợp 8 + 8 - 4
    assert iou_bev(box(0, 0), box(0, 0, yaw=math.pi / 2)) == pytest.approx(4 / 12)


def test_match_boxes_greedy_prefers_highest_iou():
    A = np.stack([box(0, 0), box(10, 0)])
    B = np.stack([box(0.5, 0), box(0.1, 0)])
    m = match_boxes(A, B, 0.3)
    assert [(i, j) for i, j, _ in m] == [(0, 1)]
    assert match_boxes(A, B[:0], 0.3) == []


def fake_eps():
    eps = []
    for k in range(30):
        eps.append({"ep": f"01-id-P{k}-{k}", "type": "id", "n_frames": 1})
    for k in range(30):
        eps.append({"ep": f"02-miss-L{k}-{k}", "type": "miss", "n_frames": 1 + k % 5})
    for k in range(10):
        eps.append({"ep": f"03-fp-P{k}-{k}", "type": "fp", "n_frames": 1})
    return eps


def test_sample_is_deterministic_and_tiered():
    eps = fake_eps()
    a = sample(eps, " team-a ")
    b = sample(list(reversed(eps)), "TEAM-A")
    assert [e["ep"] for e in a] == [e["ep"] for e in b]
    assert len(a) == 40 and len({e["ep"] for e in a}) == 40
    struct = [e for e in a if e["type"] in ("id", "cls", "yaw", "size")]
    assert len(struct) == SAMPLE_STRUCT
    rest = a[SAMPLE_STRUCT:]
    long_missfp = [e for e in eps if e["type"] in ("miss", "fp") and e["n_frames"] >= 3]
    assert len(long_missfp) >= 16
    assert all(e["type"] in ("miss", "fp") and e["n_frames"] >= 3 for e in rest)
    assert [e["ep"] for e in sample(eps, "TEAM-B")] != [e["ep"] for e in a]


def test_sample_small_pool_takes_everything():
    eps = fake_eps()[:5]
    assert len(sample(eps, "X")) == 5


# ------------------------------------------------------------ khuôn nộp
def test_templates_parse():
    rows = list(csv.reader(open(ROOT / "templates" / "fixes.csv", encoding="utf-8")))
    assert rows[0] == ["op", "seq", "track", "a1", "a2", "a3", "a4"]
    t = json.loads((ROOT / "templates" / "triage.json").read_text(encoding="utf-8"))
    assert isinstance(t, list) and {"ep", "root_cause", "evidence"} <= set(t[0])


# ------------------------------------------------------------ cần student_pack
def _pack():
    try:
        return find_pack()
    except FileNotFoundError:
        pytest.skip("chưa có student_pack (đặt cạnh repo hoặc dùng biến D28_PACK)")


@pytest.mark.parametrize("v1", [True, False])
def test_metrics_reproduce_published_report(v1):
    pack = _pack()
    rep = json.loads((pack / "model_report.json").read_text(encoding="utf-8"))
    pub = rep["versions"]["v1" if v1 else "v2"]["pooled"]
    items = []
    for s in SEQS:
        seq = load_seq(s, pack, v1)
        items.append((seq, match_all(seq)))
    got = summarize(items)
    for k in ("idsw", "frag"):
        if k in pub:
            assert got[k] == pub[k]
    if "recall" in pub:
        assert got["recall"] == pytest.approx(pub["recall"], abs=5e-4)


def test_episode_codes_unique_and_sample_stable():
    pack = _pack()
    eps = []
    for s in SEQS:
        seq = load_seq(s, pack)
        eps += build_episodes(seq, match_all(seq))
    codes = [e["ep"] for e in eps]
    assert len(codes) == len(set(codes))
    a = sample(eps, "TEST")
    assert len(a) == 40
    assert [e["ep"] for e in a] == [e["ep"] for e in sample(eps, "test")]
