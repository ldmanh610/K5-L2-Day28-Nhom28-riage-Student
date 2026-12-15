"""Kiểm thử đơn vị, stress-test tổng hợp và tích hợp cho Triage Radar v4.0."""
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
    assert radar._in_azimuth_sector(175.0, -160.0, 160.0)
    assert radar._in_azimuth_sector(-175.0, -160.0, 160.0)
    assert not radar._in_azimuth_sector(0.0, -160.0, 160.0)


def test_validate_fixes_dynamic_split_merge_and_errors(tmp_path: Path):
    seqs = _synthetic_seqs()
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
    assert res_ok["n_rows"] == 6 and res_ok["n_errors"] == 0 and res_ok["rows"][0]["new_id"] == 30001

    bad_csv = tmp_path / "bad.csv"
    bad_csv.write_text("op,seq,track,a1,a2,a3,a4\nmerge,sequence_01,1101,1102,,,\n", encoding="utf-8")
    assert radar.validate_fixes_csv(bad_csv, seqs)["n_errors"] == 1


def test_validate_fixes_add_label_flag_and_row_cap(tmp_path: Path):
    seqs = _synthetic_seqs()
    add_csv = tmp_path / "add.csv"
    add_csv.write_text("op,seq,track,a1,a2,a3,a4\nadd_label,sequence_01,9001,2,4,1,\n", encoding="utf-8")
    assert radar.validate_fixes_csv(add_csv, seqs, allow_add_label=False)["n_errors"] == 1
    assert radar.validate_fixes_csv(add_csv, seqs, allow_add_label=True)["n_errors"] == 0

    cap_csv = tmp_path / "cap.csv"
    lines = ["op,seq,track,a1,a2,a3,a4"] + ["set_class,sequence_01,1101,1,,," for _ in range(31)]
    cap_csv.write_text("\n".join(lines) + "\n", encoding="utf-8")
    res_cap = radar.validate_fixes_csv(cap_csv, seqs)
    assert not res_cap["within_limit"] and res_cap["n_errors"] >= 1


def test_cusum_zero_fp_on_clean_and_detects_drop():
    def _make_seq(name: str, drop_frames: set[int]):
        frames, ids, boxes, clss, lab_match = [], [], [], [], []
        for f in range(20):
            for k in range(10):
                frames.append(f); ids.append(1100 + k)
                boxes.append([10.0 + k, 0.0, 0.0, 4.0, 1.8, 1.5, 0.0]); clss.append(1)
                lab_match.append((0 if k == 0 else -1) if f in drop_frames else (0 if k < 9 else -1))
        seq = {
            "name": name, "n_frames": 20,
            "labels": {"frame": np.array(frames, int), "id": np.array(ids, int), "box": np.array(boxes, float), "cls": np.array(clss, int)},
        }
        return seq, {"lab_match": np.array(lab_match, int)}

    s2, m2 = _make_seq("sequence_02", set())
    s3, m3 = _make_seq("sequence_03", set(range(8, 15)))
    cusum = radar.detect_cusum_changepoints({"sequence_02": s2, "sequence_03": s3}, {"sequence_02": m2, "sequence_03": m3})
    assert cusum["baseline_false_positives"] == 0
    s3_alerts = [a for a in cusum["alerts"] if a["seq"] == "sequence_03"]
    assert len(s3_alerts) == 1 and s3_alerts[0]["start_frame"] in (8, 9)


def test_v4_synthetic_stress_test_all_five_scenarios():
    res = radar.run_synthetic_stress_test()
    assert res["all_passed"] is True
    assert res["n_passed"] == res["n_total"] == 5


def test_v4_release_gate_hold_vs_release_and_manifest():
    fx_clean = {"exists": True, "n_rows": 30, "n_errors": 0, "within_limit": True}
    wr_bad = {
        "class5_ge20pts": {"gt": 100, "tp1": 95, "tp2": 35},
        "idsw_total": {"v1_consec": 20, "v2_consec": 51},
        "weighted_safety": {"r1_pct": 83.5, "r2_pct": 76.3, "delta_pp": -7.2},
    }
    g_hold = radar.evaluate_release_gate(wr_bad, fx_clean, privacy_leaks=[])
    assert g_hold["verdict"] == "HOLD" and g_hold["passed_gates"] == 2

    wr_good = {
        "class5_ge20pts": {"gt": 100, "tp1": 95, "tp2": 96},
        "idsw_total": {"v1_consec": 20, "v2_consec": 22},
        "weighted_safety": {"r1_pct": 83.5, "r2_pct": 85.0, "delta_pp": 1.5},
    }
    g_rel = radar.evaluate_release_gate(wr_good, fx_clean, privacy_leaks=[])
    assert g_rel["verdict"] == "RELEASE" and g_rel["passed_gates"] == g_rel["total_gates"]

    # Rò rỉ 1 file cấm phải lập tức chặn thành HOLD
    g_leak = radar.evaluate_release_gate(wr_good, fx_clean, privacy_leaks=["student_pack/secret.bin"])
    assert g_leak["verdict"] == "HOLD"

    manifest = radar.generate_privacy_manifest(REPO_ROOT)
    assert manifest["n_files"] >= 10
    assert all(len(e["sha256"]) == 64 for e in manifest["files"])


def test_v4_cohens_kappa_and_disagreement_log():
    a = {"e1": "MDL", "e2": "LBL", "e3": "SNS", "e4": "PRC", "e5": "MDL"}
    b_same = dict(a)
    res_perf = radar.compute_cohens_kappa(a, b_same)
    assert res_perf["agreement_pct"] == 100.0 and res_perf["cohens_kappa"] == 1.0 and res_perf["disagreements"] == []

    b_diff = {"e1": "MDL", "e2": "LBL", "e3": "PRC", "e4": "PRC", "e5": "MDL"}
    res_part = radar.compute_cohens_kappa(a, b_diff)
    assert res_part["matched"] == 4 and len(res_part["disagreements"]) == 1
    assert res_part["disagreements"][0]["ep"] == "e3"
    assert 0.5 < res_part["cohens_kappa"] < 1.0


def test_v4_active_learning_queue_prioritizes_vru():
    eps = [
        {"ep": "01-miss-L1-1", "seq": "sequence_01", "type": "miss", "cls": 1, "f0": 1, "f1": 3, "n_frames": 3, "pts_med": 60, "dist": 18.0},
        {"ep": "04-miss-L2-5", "seq": "sequence_04", "type": "miss", "cls": 5, "f0": 5, "f1": 8, "n_frames": 4, "pts_med": 80, "dist": 16.0},
        {"ep": "03-miss-L3-9", "seq": "sequence_03", "type": "miss", "cls": 5, "f0": 9, "f1": 10, "n_frames": 2, "pts_med": 0, "dist": 30.0},
    ]
    smap = {
        "01-miss-L1-1": {"suggested_cause": "MDL"},
        "04-miss-L2-5": {"suggested_cause": "MDL"},
        "03-miss-L3-9": {"suggested_cause": "SNS"},
    }
    q = radar.build_active_learning_queue(eps, smap, top_k=10)
    assert q["total_mined"] == 2
    assert q["top_queue"][0]["ep"] == "04-miss-L2-5"  # Class 5 VRU ưu tiên trên Class 1


def test_integration_on_student_pack_if_present():
    try:
        pack = radar.find_pack()
    except FileNotFoundError:
        pytest.skip("Không có student_pack/ trong môi trường CI")

    seqs_v1 = {s: radar.load_seq(s, pack, v1=True) for s in radar.SEQS}
    seqs_v2 = {s: radar.load_seq(s, pack, v1=False) for s in radar.SEQS}
    m_v1 = {s: radar.match_all(seqs_v1[s], 0.3) for s in radar.SEQS}
    m_v2 = {s: radar.match_all(seqs_v2[s], 0.3) for s in radar.SEQS}

    cusum = radar.detect_cusum_changepoints(seqs_v2, m_v2, baseline_seq="sequence_02")
    assert cusum["baseline_false_positives"] == 0 and len(cusum["alerts"]) >= 3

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

    # Release-Gate trên dữ liệu thật phải chốt HOLD (nhất quán 100% với ket-qua/decision.md)
    gate = radar.evaluate_release_gate(wr_before, fx, radar.scan_repo_privacy_leaks(REPO_ROOT))
    assert gate["verdict"] == "HOLD"
