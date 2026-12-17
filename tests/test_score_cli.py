"""End-to-end: a made-up data folder and predictions folder through `fpl-score`."""

import json

from fpl_assistant.collector.storage import append_manifest, gzip_bytes
from fpl_assistant.evaluation.score_cli import main
from tests.test_inputs import write_snapshot


def write_gz(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gzip_bytes(json.dumps(obj).encode()))


def test_fpl_score_end_to_end(tmp_path):
    data = tmp_path / "data"
    preds = tmp_path / "predictions"
    append_manifest(
        data / "manifest.csv",
        {
            "snapshot_utc": "2026-12-19T10:07:00Z",
            "next_gw": 16,
            "deadline_utc": "2026-12-19T11:00:00Z",
        },
    )
    write_snapshot(data, "2026-12-19", "1007")  # 600 players, player 1 flagged at 75%

    # Players 2-61 start every week from GW8 to GW15, so they are regulars for GW16.
    regulars = list(range(2, 62))
    for gw in range(8, 16):
        write_gz(
            data / f"results/gw{gw:02d}_live.json.gz",
            {"elements": [{"id": i, "stats": {"starts": 1}} for i in regulars]},
        )
    # GW16: players 2-7 are rotated out (6 of 60 = 10%), the rest start.
    write_gz(
        data / "results/gw16_live.json.gz",
        {"elements": [{"id": i, "stats": {"starts": 1}} for i in regulars[6:]]},
    )
    clubs = sorted({1 + i % 20 for i in range(1, 601)})
    write_gz(
        data / "results/gw16_fixtures.json.gz",
        [{"team_h": a, "team_a": b} for a, b in zip(clubs[::2], clubs[1::2], strict=True)],
    )

    (preds / "gw16").mkdir(parents=True)
    (preds / "gw16/chatbot_sample.csv").write_text(
        "player_id,web_name,club,position,group\n2,P2,C,MID,regular\n10,P10,C,MID,regular\n"
    )
    (preds / "gw16/chatbot_answer.md").write_text(
        "```csv\nplayer_id,starts,probability,reason,source\n2,No,20,rotation,x\n10,Yes,90,ever-present,x\n```\n"
    )

    out = tmp_path / "results.md"
    code = main(
        [
            "--gameweeks",
            "16",
            "--data-dir",
            str(data),
            "--predictions-dir",
            str(preds),
            "--sources-usable",
            "yes",
            "--out",
            str(out),
        ]
    )

    assert code == 0
    page = out.read_text()
    assert "Players scored: 61." in page  # 60 regulars + 1 flagged
    assert "Unflagged regulars who did not start: 10.0%" in page
    assert "**passes**" in page
    assert "Coverage: ChatGPT answered 2 of 2" in page
    assert "go ahead with the news reader" in page


def test_fpl_score_reports_missing_inputs(tmp_path, capsys):
    code = main(["--gameweeks", "16", "--data-dir", str(tmp_path), "--out", str(tmp_path / "r.md")])
    assert code == 1
    assert "Missing" in capsys.readouterr().err
