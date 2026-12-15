"""Kiểm thử đơn vị và tích hợp cho Triage Radar v3.0 (src/tinh-nang/triage_radar.py)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
RADAR_PATH = REPO_ROOT / "src" / "tinh-nang" / "triage_radar.py"


def _load_radar():
    spec = importlib.util.spec_from_file_location("triage_radar", RADAR_PATH)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


radar = _load_radar()


def _synthetic_seqs():
    """Tạo bộ sequence giả lập tối giản để kiểm thử validator & CUSUM không phụ thuộc student_pack."""
    labels = {
        "frame": np.array([0, 1, 2, 3, 4, 0, 1, 5, 6], dtype=int),
        "ts": np.array([0, 1000, 2000, 3000, 4000, 0, 1000, 5000, 6000], dtype=np.int64),
        "id": np.array([1101, 1101, 1101, 1101, 1101, 1102, 1102, 1103, 1103], dtype=int),
        "box": np.tile(np.array([10.0, 2.0, 0.0, 4.5, 1.8, 1.5, 0.0]), (9, 1)),
        "cls": np.ones(9, dtype=int),
    }
    return {
        "sequence_01": {"name": "sequence_01", "n_frames": 10, "labels": labels},
        "sequence_02": {"name": "sequence_02", "n_frames": 10, "labels": labels},
    }


def test_azimuth_sector_normal_and_wrap():
    assert radar._in_azimuth_sector(60.0, 0.0, 120.0)
    assert not radar._in_azimuth_sector(-140.0, 0.0, 120.0)
    # Cung cắt qua ±180° (160° .. -160°)
    assert radar._in_azimuth_sector(175.0, -160.0, 160.0)
    assert radar._in_azimuth_sector(-175.0, -160.0, 160.0)
    assert not radar._in_azimuth_sector(0.0, -160.0, 160.0)


def test_validate_fixes_dynamic_split_merge_and_errors(tmp_path: Path):
    seqs = _synthetic_seqs()
    # Hợp lệ: split 1101 tại f=3 -> sinh ID 30001 (f=3,4); rồi set_yaw trên 30001 ở f=4; rồi merge 1103 vào 1102 (không trùng frame)
    ok_csv = tmp_path / "ok.csv"
    ok_csv.write_text(
        "op,seq,track,a1,a2,a3,a4\n"
        "split,sequence_01,1101,3,,,\n"
        "set_yaw,sequence_01,30001,4,1.50,,\n"
        "merge,sequence_01,1102,1103,,,\n"
        "set_size,sequence_01,1102,4.4,1.8,1.5,\n"
        "set_class,sequence_01,1102,1,,,\n"
        "delete_label,sequence_01,1101,0,1,,\n",
        encoding="utf-8",
    )
    res_ok = radar.validate_fixes_csv(ok_csv, seqs)
    assert res_ok["n_rows"] == 6
    assert res_ok["n_errors"] == 0
    assert res_ok["rows"][0]["new_id"] == 30001

    # Lỗi: merge hai track trùng frame (1101 và 1102 đều có f=0,1)
    bad_csv = tmp_path / "bad.csv"
    bad_csv.write_text(
        "op,seq,track,a1,a2,a3,a4\n"
        "merge,sequence_01,1101,1102,,,\n",
        encoding="utf-8",
    )
    res_bad = radar.validate_fixes_csv(bad_csv, seqs)
    assert res_bad["n_errors"] == 1


def test_validate_fixes_add_label_flag_and_row_cap(tmp_path: Path):
    seqs = _synthetic_seqs()
    add_csv = tmp_path / "add.csv"
    add_csv.write_text(
        "op,seq,track,a1,a2,a3,a4\n"
        "add_label,sequence_01,9001,2,4,1,\n",
        encoding="utf-8",
    )
    # Mặc định parser 6 op phải từ chối add_label
    assert radar.validate_fixes_csv(add_csv, seqs, allow_add_label=False)["n_errors"] == 1
    # Chế độ thử nghiệm Tính năng #6 chấp nhận add_label hợp lệ
    assert radar.validate_fixes_csv(add_csv, seqs, allow_add_label=True)["n_errors"] == 0

    # Quá 30 dòng phải báo lỗi
    cap_csv = tmp_path / "cap.csv"
    lines = ["op,seq,track,a1,a2,a3,a4"] + ["set_class,sequence_01,1101,1,,," for _ in range(31)]
    cap_csv.write_text("\n".join(lines) + "\n", encoding="utf-8")
    res_cap = radar.validate_fixes_csv(cap_csv, seqs)
    assert not res_cap["within_limit"]
    assert res_cap["n_errors"] >= 1


def test_cusum_zero_fp_on_clean_and_detects_drop():
    # Tạo 2 sequence tổng hợp: sequence_02 sạch (90% khớp mọi frame), sequence_03 sập về 10% từ f=8..14
    def _make_seq(name: str, drop_frames: set[int]):
        frames, ids, boxes, clss = [], [], [], []
        lab_match = []
        for f in range(20):
            for k in range(10):
                frames.append(f)
                ids.append(1100 + k)
                boxes.append([10.0 + k, 0.0, 0.0, 4.0, 1.8, 1.5, 0.0])
                clss.append(1)
                if f in drop_frames:
                    lab_match.append(0 if k == 0 else -1)
                else:
                    lab_match.append(0 if k < 9 else -1)
        seq = {
            "name": name, "n_frames": 20,
            "labels": {
                "frame": np.array(frames, int), "id": np.array(ids, int),
                "box": np.array(boxes, float), "cls": np.array(clss, int),
            },
        }
        return seq, {"lab_match": np.array(lab_match, int)}

    s2, m2 = _make_seq("sequence_02", set())
    s3, m3 = _make_seq("sequence_03", set(range(8, 15)))
    cusum = radar.detect_cusum_changepoints({"sequence_02": s2, "sequence_03": s3}, {"sequence_02": m2, "sequence_03": m3})
    assert cusum["baseline_false_positives"] == 0
    s3_alerts = [a for a in cusum["alerts"] if a["seq"] == "sequence_03"]
    assert len(s3_alerts) == 1
    assert s3_alerts[0]["start_frame"] in (8, 9)


def test_integration_on_student_pack_if_present():
    try:
        pack = radar.find_pack()
    except FileNotFoundError:
        pytest.skip("Không có student_pack/ trong môi trường CI")

    seqs_v1 = {s: radar.load_seq(s, pack, v1=True) for s in radar.SEQS}
    seqs_v2 = {s: radar.load_seq(s, pack, v1=False) for s in radar.SEQS}
    m_v1 = {s: radar.match_all(seqs_v1[s], 0.3) for s in radar.SEQS}
    m_v2 = {s: radar.match_all(seqs_v2[s], 0.3) for s in radar.SEQS}

    # 1) CUSUM 0 cờ giả trên sequence_02 sạch
    cusum = radar.detect_cusum_changepoints(seqs_v2, m_v2, baseline_seq="sequence_02")
    assert cusum["baseline_false_positives"] == 0
    assert len(cusum["alerts"]) >= 3

    # 2) fixes.csv đạt 30/30 dòng, 0 lỗi và mô phỏng tác động cải thiện đối xứng cả v1 & v2
    fixes_path = REPO_ROOT / "ket-qua" / "fixes.csv"
    fx = radar.validate_fixes_csv(fixes_path, seqs_v2)
    assert fx["n_rows"] == 30 and fx["n_errors"] == 0

    eps_before = []
    for s in radar.SEQS:
        eps_before += radar.build_episodes(seqs_v2[s], m_v2[s])
    wr_before = radar.compute_weighted_recall_and_slices(seqs_v1, seqs_v2, m_v1, m_v2)
    sim = radar.simulate_fixes_impact(fixes_path, seqs_v1, seqs_v2, eps_before, wr_before)
    assert sim is not None
    assert sim["recall_v1_after"] > sim["recall_v1_before"]
    assert sim["recall_v2_after"] > sim["recall_v2_before"]
    assert abs((sim["recall_v2_after"] - sim["recall_v2_before"]) - (sim["recall_v1_after"] - sim["recall_v1_before"])) < 0.2
    assert sim["episodes_v2_after"] < sim["episodes_v2_before"]
