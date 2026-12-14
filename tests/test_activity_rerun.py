import copy
import json
from pathlib import Path
from typing import Any

import pytest

from tools.activity_data.analyzeContent import analyzeContent
from tools.activity_data.main import save_activity_data
from tools.activity_data.rerun import RerunNameError, backfill_re_release_names

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _load_activity_data(resource: str) -> dict[str, Any]:
    return json.loads((PROJECT_ROOT / f"data/activity/{resource}.json").read_text(encoding="utf-8"))


def test_cn_re_release_title_fills_name_and_alias() -> None:
    content = json.dumps(
        [
            {"content": "「迁流的盛宴」活动限时重映"},
            {"content": "活动关卡开放时间：12/4 5:00 - 12/14 4:59"},
        ],
        ensure_ascii=False,
    )

    activity = analyzeContent("cn", content)

    assert activity["re-release"]["name"] == "迁流的盛宴"
    assert activity["re-release"]["alias"] == "迁流的盛宴"
    assert "start_time" in activity["re-release"]
    assert "end_time" in activity["re-release"]


def test_notice_title_maps_through_overseas_history_to_cn_version_name() -> None:
    target = copy.deepcopy(_load_activity_data("en"))
    source = _load_activity_data("cn")
    block = target["3.5"]["activity"]["re-release"]
    block.pop("name", None)
    block.pop("alias", None)
    block["notice_title"] = "1987 Cosmic Overture"
    start_time = block["start_time"]
    end_time = block["end_time"]

    changed = backfill_re_release_names(target, source, {"3.5": "1987 Cosmic Overture"})

    assert changed == ["3.5"]
    assert block["name"] == source["2.7"]["version_name"] == "1987宇宙组曲"
    assert block["alias"] == "1987宇宙"
    assert block["start_time"] == start_time
    assert block["end_time"] == end_time
    assert "notice_title" not in block
    assert backfill_re_release_names(target, source, {"3.5": "1987 Cosmic Overture"}) == []


def test_same_version_lookup_rejects_divergent_overseas_rerun() -> None:
    target = copy.deepcopy(_load_activity_data("en"))
    source = _load_activity_data("cn")
    block = target["3.0"]["activity"]["re-release"]
    block.pop("name", None)
    block.pop("alias", None)
    block["notice_title"] = "圣火纪行：东区黎明"

    with pytest.raises(RerunNameError, match="无法精确匹配"):
        backfill_re_release_names(target, source, {"3.0": "圣火纪行：东区黎明"})

    assert source["3.0"]["activity"]["re-release"]["name"] == "77号往事"
    assert "name" not in block
    assert "alias" not in block


def test_cn_alias_only_borrowed_when_same_slot_name_matches() -> None:
    target = {
        "2.5": {"version_name": "Showdown in Chinatown"},
        "3.9": {
            "version_name": "Rekindled! Games of the Summer-Gold Sea",
            "activity": {"re-release": {"start_time": 1, "end_time": 2}},
        },
    }
    source = {
        "2.5": {"version_name": "朔日手记"},
        "3.9": {
            "version_name": "重燃！流金之海",
            "activity": {"re-release": {"name": "迁流的盛宴", "alias": "迁流的盛宴"}},
        },
    }

    changed = backfill_re_release_names(target, source, {"3.9": "Showdown in Chinatown"})

    block = target["3.9"]["activity"]["re-release"]
    assert changed == ["3.9"]
    assert block["name"] == "朔日手记"
    assert "alias" not in block


@pytest.mark.parametrize("field", ["name", "alias"])
def test_valid_name_or_alias_short_circuits_without_adding_missing_field(field: str) -> None:
    target = {
        "2.7": {"version_name": "1987 Cosmic Overture"},
        "3.5": {
            "version_name": "The Turquoise Serpent Club",
            "activity": {
                "re-release": {
                    field: "1987宇宙组曲",
                    "start_time": 10,
                    "end_time": 20,
                    "override": {"JudgeDuringRe_release": {"next": []}},
                }
            },
        },
    }
    source = {
        "2.7": {"version_name": "1987宇宙组曲"},
        "3.5": {
            "version_name": "《绿松石蛇俱乐部》",
            "activity": {"re-release": {"name": "1987宇宙组曲", "alias": "1987宇宙"}},
        },
    }

    changed = backfill_re_release_names(target, source, {"3.5": "1987 Cosmic Overture"})

    block = target["3.5"]["activity"]["re-release"]
    assert changed == []
    assert block[field] == "1987宇宙组曲"
    assert set(block) == {field, "start_time", "end_time", "override"}
    assert block["start_time"] == 10
    assert block["end_time"] == 20
    assert block["override"] == {"JudgeDuringRe_release": {"next": []}}


def test_missing_identity_raises_without_filling_incomplete_block() -> None:
    target = {
        "3.9": {
            "version_name": "重燃！流金之海",
            "activity": {"re-release": {"start_time": 1, "end_time": 2}},
        }
    }
    source = {"3.9": {"version_name": "重燃！流金之海", "activity": {"re-release": {}}}}

    with pytest.raises(RerunNameError, match="缺少可匹配"):
        backfill_re_release_names(target, source)

    assert target["3.9"]["activity"]["re-release"] == {"start_time": 1, "end_time": 2}


def test_ambiguous_history_match_raises() -> None:
    target = {
        "2.5": {"version_name": "Same Name"},
        "sp01": {"version_name": "Same Name"},
        "3.9": {"version_name": "Current", "activity": {"re-release": {"start_time": 1, "end_time": 2}}},
    }
    source = {"2.5": {"version_name": "同名活动"}, "3.9": {"version_name": "当前版本"}}

    with pytest.raises(RerunNameError, match="多个历史版本"):
        backfill_re_release_names(target, source, {"3.9": "Same Name"})


@pytest.mark.parametrize(
    ("version_name", "notice_title"),
    [
        ("1987宇宙組曲", "１９８７宇宙組曲"),
        ("聖火紀行：東區黎明", "聖火紀行:東區黎明"),
    ],
)
def test_notice_title_matching_normalizes_width(version_name: str, notice_title: str) -> None:
    target = {
        "2.7": {"version_name": version_name},
        "3.5": {
            "version_name": "Test Version",
            "activity": {"re-release": {"start_time": 1, "end_time": 2}},
        },
    }
    source = {
        "2.7": {"version_name": "1987宇宙组曲"},
        "3.5": {
            "version_name": "测试版本",
            "activity": {"re-release": {"name": "1987宇宙组曲", "alias": "1987宇宙"}},
        },
    }

    changed = backfill_re_release_names(target, source, {"3.5": notice_title})

    assert changed == ["3.5"]
    assert target["3.5"]["activity"]["re-release"]["name"] == "1987宇宙组曲"
    assert target["3.5"]["activity"]["re-release"]["alias"] == "1987宇宙"


def test_save_rerun_checks_window_and_preserves_overrides(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    history = _load_activity_data("en")
    source = _load_activity_data("cn")
    item = history.pop("3.9")
    block = item["activity"]["re-release"]
    del block["name"], block["alias"]
    directory = tmp_path / "data/activity"
    directory.mkdir(parents=True)
    path = directory / "en.json"
    (directory / "cn.json").write_text(json.dumps(source), encoding="utf-8")
    path.write_text(json.dumps(history), encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    notice = copy.deepcopy(item)
    notice["activity"]["re-release"]["notice_title"] = "A Flowing Feast"
    assert save_activity_data("en", {"3.9": copy.deepcopy(notice)})
    saved = json.loads(path.read_text(encoding="utf-8"))["3.9"]["activity"]["re-release"]
    assert saved == {**block, "name": "迁流的盛宴", "alias": "迁流的盛宴"}
    block["override"] = {"manual": True}
    history["3.9"] = item
    path.write_text(json.dumps(history), encoding="utf-8")
    with pytest.raises(RerunNameError, match="档期"):
        save_activity_data("en", {"3.9": {"activity": {"re-release": {**block, "start_time": 1}}}})
    assert json.loads(path.read_text(encoding="utf-8")) == history
    assert save_activity_data("en", {"3.9": notice})
    assert not save_activity_data("en", {"3.9": notice})
    assert json.loads(path.read_text(encoding="utf-8"))["3.9"]["activity"]["re-release"] == {
        **saved,
        "override": {"manual": True},
    }


@pytest.mark.parametrize("resource", ["cn", "en", "jp", "tw"])
def test_all_re_release_blocks_have_name_or_alias(resource: str) -> None:
    data = _load_activity_data(resource)
    missing = [
        version
        for version, item in data.items()
        if isinstance((block := item.get("activity", {}).get("re-release")), dict)
        and (
            "notice_title" in block
            or not any(isinstance(block.get(field), str) and block[field].strip() for field in ("name", "alias"))
        )
    ]

    assert missing == []
