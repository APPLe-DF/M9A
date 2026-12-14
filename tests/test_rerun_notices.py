import json
from pathlib import Path

import pytest

from tools.activity_data.analyzeContent import (
    _analyze_en_lines,
    _analyze_jp_lines,
    _analyze_tw_lines,
    analyzeContent,
)

FIXTURE_LINES = (
    (Path(__file__).parent / "fixtures" / "activity_jp_ver38_notice_lines.txt").read_text(encoding="utf-8").splitlines()
)

EN_START = 1796378400000
EN_END = 1797242399000
JP_START = 1796328000000
JP_END = 1797191999000
TW_START = 1796331600000
TW_END = 1797195599000
JP38_START = 1792699200000
JP38_END = 1793563199000


def test_cn_re_release_keeps_first_title_and_window() -> None:
    lines = [
        {"content": "「迁流的盛宴」活动限时重映"},
        {"content": "活动关卡开放时间：12/4 5:00 - 12/14 4:59"},
        {"content": "「后续活动」活动限时重映"},
        {"content": "活动关卡开放时间：12/20 5:00 - 12/25 4:59"},
    ]
    activity = analyzeContent("cn", json.dumps(lines, ensure_ascii=False))
    first = analyzeContent("cn", json.dumps(lines[:2], ensure_ascii=False))

    assert activity["re-release"] == first["re-release"]
    assert activity["re-release"]["name"] == "迁流的盛宴"
    assert activity["re-release"]["alias"] == "迁流的盛宴"


def test_cn_re_release_title_without_stage_time_creates_no_empty_block() -> None:
    content = json.dumps([{"content": "「只有标题」活动限时重映"}], ensure_ascii=False)

    assert "re-release" not in analyzeContent("cn", content)


def test_rerun_rejects_missing_title_and_unrelated_dates() -> None:
    with pytest.raises(ValueError, match="标题"):
        analyzeContent(
            "cn", json.dumps(["活动限时重映", "活动关卡开放时间：12/4 5:00 - 12/14 4:59"], ensure_ascii=False)
        )
    with pytest.raises(ValueError, match="档期"):
        _analyze_en_lines(
            [
                "[A Flowing Feast]",
                "Time-Limited Re-Release",
                "[Event Stages]",
                "[Event Shop]: 2026-12-04 05:00 - 2026-12-14 04:59 (UTC-5)",
            ]
        )


def test_en_re_release_records_notice_title_and_window() -> None:
    lines = [
        "[A Flowing Feast]",
        "Time-Limited Re-Release",
        "[Event Stages]: 2026-12-04 05:00 - 2026-12-14 04:59 (UTC-5)",
    ]

    block = _analyze_en_lines(lines)["re-release"]

    assert block["notice_title"] == "A Flowing Feast"
    assert (block["start_time"], block["end_time"]) == (EN_START, EN_END)
    assert "name" not in block
    assert "alias" not in block


def test_en_re_release_supports_inline_title() -> None:
    lines = [
        "[Eligibility]: Complete the main story 1ST-16 [Heaven Apostles].",
        "[Showdown in Chinatown] Time-Limited Re-Release",
        "[Eligibility]: Complete the main story 1ST-16 [Heaven Apostles].",
        "[Event Stages]: 2026-05-15 05:00 - 2026-05-25 04:59 (UTC-5)",
        "[Event Shop]: 2026-05-15 05:00 - 2026-05-28 04:59 (UTC-5)",
    ]

    block = _analyze_en_lines(lines)["re-release"]

    assert block["notice_title"] == "Showdown in Chinatown"
    assert (block["start_time"], block["end_time"]) == (1778835600000, 1779699599000)


def test_en_notice_without_rerun_still_allows_event_stages() -> None:
    lines = [
        "[Some Event]",
        "Main Event",
        "[Event Stages] 2026-12-04 05:00 - 2026-12-14 04:59 (UTC-5)",
    ]

    assert "re-release" not in _analyze_en_lines(lines)


def test_jp_re_release_records_notice_title_and_window() -> None:
    lines = [
        "「うつろう饗宴」",
        "期間限定再上映",
        "【イベントステージ開放期間】2026年12月4日（金） 5:00 ～ 12月14日（月） 4:59",
    ]

    block = _analyze_jp_lines(lines)["re-release"]

    assert block["notice_title"] == "うつろう饗宴"
    assert (block["start_time"], block["end_time"]) == (JP_START, JP_END)
    assert "name" not in block
    assert "alias" not in block


def test_jp_re_release_supports_inline_title() -> None:
    lines = [
        "「うつろう饗宴」期間限定再上映",
        "【イベントステージ開放期間】2026年12月4日（金） 5:00 ～ 12月14日（月） 4:59",
    ]

    block = _analyze_jp_lines(lines)["re-release"]

    assert block["notice_title"] == "うつろう饗宴"
    assert (block["start_time"], block["end_time"]) == (JP_START, JP_END)


def test_jp_notice_without_rerun_still_allows_stage_period() -> None:
    lines = [
        "新イベント",
        "【イベントステージ】開放期間：2026年12月4日（金） 5:00 ～ 12月14日（月） 4:59",
    ]

    assert "re-release" not in _analyze_jp_lines(lines)


def test_jp_38_fixture_keeps_re_release_title_and_window() -> None:
    block = _analyze_jp_lines(FIXTURE_LINES)["re-release"]

    assert block["notice_title"] == "長き夜に汽笛は鳴る"
    assert (block["start_time"], block["end_time"]) == (JP38_START, JP38_END)


def test_tw_re_release_records_notice_title_and_window() -> None:
    lines = [
        "「遷流的盛宴」活動限時重映",
        "【活動關卡開放時間】12/4 5:00 - 12/14 4:59",
    ]

    block = _analyze_tw_lines(lines, 2026, 12)["re-release"]

    assert block["notice_title"] == "遷流的盛宴"
    assert (block["start_time"], block["end_time"]) == (TW_START, TW_END)
    assert "name" not in block
    assert "alias" not in block


def test_re_release_requires_region_specific_stage_time_marker() -> None:
    en = _analyze_en_lines(
        [
            "[A Flowing Feast]",
            "Time-Limited Re-Release",
            "[Duration]: 2026-12-04 05:00 - 2026-12-14 04:59 (UTC-5)",
        ]
    )
    jp = _analyze_jp_lines(
        [
            "「うつろう饗宴」",
            "期間限定再上映",
            "【イベント交換所開放期間】2026年12月4日（金） 5:00 ～ 12月14日（月） 4:59",
        ]
    )
    tw = _analyze_tw_lines(
        [
            "「遷流的盛宴」活動限時重映",
            "【商店兌換時間】12/4 5:00 - 12/14 4:59",
        ],
        2026,
        12,
    )

    assert "re-release" not in en
    assert "re-release" not in jp
    assert "re-release" not in tw
