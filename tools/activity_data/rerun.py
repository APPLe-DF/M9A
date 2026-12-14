"""复刻活动名称补全。"""

import unicodedata
from collections.abc import Mapping
from typing import Any


class RerunNameError(ValueError):
    """复刻活动身份无法可靠确定。"""


def _text(value: Any) -> str | None:
    if isinstance(value, str):
        value = value.strip()
        if value:
            return value
    return None


def _identity_key(value: Any) -> str | None:
    text = _text(value)
    if text is None:
        return None
    normalized = unicodedata.normalize("NFKC", text).casefold()
    return " ".join(normalized.split())


def backfill_re_release_names(
    target: dict[str, Any],
    source: Mapping[str, Any],
    notice_titles: Mapping[str, str | None] | None = None,
) -> list[str]:
    """补全目标服复刻活动的 name/alias。

    传入 ``notice_titles`` 时只处理这些版本（用于新增版本与同档期修复）；
    不传时处理全部复刻块。身份无法确定且 name/alias 均缺失时抛出
    :class:`RerunNameError`，避免把残缺数据写回。
    """
    versions = list(notice_titles) if notice_titles is not None else list(target)
    changed_versions: list[str] = []

    for version in versions:
        target_item = target.get(version)
        if not isinstance(target_item, dict):
            continue
        target_activity = target_item.get("activity")
        if not isinstance(target_activity, dict):
            continue
        block = target_activity.get("re-release")
        if not isinstance(block, dict):
            continue

        parsed_title = _text(block.pop("notice_title", None))
        changed = parsed_title is not None
        if _text(block.get("name")) is not None or _text(block.get("alias")) is not None:
            if changed:
                changed_versions.append(version)
            continue

        title = (notice_titles.get(version) if notice_titles is not None else None) or parsed_title
        if title is None:
            raise RerunNameError(f"版本 {version} 的复刻活动缺少可匹配标题")

        title_key = _identity_key(title)
        matches = [
            source_version
            for source_version, source_item in target.items()
            if source_version != version
            and isinstance(source_item, dict)
            and _identity_key(source_item.get("version_name")) == title_key
        ]
        if not matches:
            raise RerunNameError(f"版本 {version} 的复刻活动标题 {title!r} 无法精确匹配该服历史 version_name")
        if len(matches) > 1:
            raise RerunNameError(f"版本 {version} 的复刻活动标题 {title!r} 匹配到多个历史版本: {matches}")

        source_version = matches[0]
        source_item = source.get(source_version)
        source_name = _text(source_item.get("version_name")) if isinstance(source_item, dict) else None
        if source_name is None:
            raise RerunNameError(f"国服版本 {source_version} 缺少 version_name")

        block["name"] = source_name

        cn_item = source.get(version)
        cn_activity = cn_item.get("activity") if isinstance(cn_item, dict) else None
        cn_block = cn_activity.get("re-release") if isinstance(cn_activity, dict) else None
        if isinstance(cn_block, dict) and _identity_key(cn_block.get("name")) == _identity_key(source_name):
            alias = _text(cn_block.get("alias"))
            if alias is not None:
                block["alias"] = alias

        changed_versions.append(version)

    return changed_versions
