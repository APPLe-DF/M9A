import json
from pathlib import Path
from typing import Any

if __package__:
    from .analyzeContent import analyzeContent
    from .rerun import RerunNameError, backfill_re_release_names
else:
    from analyzeContent import analyzeContent
    from rerun import RerunNameError, backfill_re_release_names


def save_activity_data(resource: str, data: dict[str, Any]) -> bool:
    """新增版本，或仅修复相同复刻档期缺失的名称。"""
    path = Path(f"data/activity/{resource}.json")
    history = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    version, item = next(iter(data.items()))
    incoming = item["activity"].get("re-release")
    if version in history:
        block = history[version]["activity"].get("re-release")
        if (
            not incoming
            or block is None
            or any(isinstance(block.get(field), str) and block[field].strip() for field in ("name", "alias"))
        ):
            return False
        if any(incoming.get(key) is None or block.get(key) != incoming[key] for key in ("start_time", "end_time")):
            raise RerunNameError(f"{version} 复刻档期不一致，拒绝回填")
        if resource == "cn":
            block.update({key: incoming[key] for key in ("name", "alias") if key in incoming})
    else:
        history[version] = item

    if incoming is not None:
        source = history if resource == "cn" else json.loads(Path("data/activity/cn.json").read_text(encoding="utf-8"))
        backfill_re_release_names(history, source, {version: incoming.get("notice_title")})

    path.write_text(json.dumps(history, ensure_ascii=False, indent=4) + "\n", encoding="utf-8")
    return True


if __name__ == "__main__":
    from getContent import getContent

    updated_resources = []
    skipped_resources = []
    failed_resources = []

    for resource in ["cn", "en", "jp", "tw"]:
        try:
            success, result = getContent(resource)
            if not success or result is None:
                print(f"[{resource}] Failed to fetch matching activity notice")
                failed_resources.append(resource)
                continue

            activity = analyzeContent(resource, result[-1])
            combat = activity.get("combat", {})
            start_time = combat.get("start_time")
            combat_end_time = combat.get("end_time")

            if start_time is None or combat_end_time is None:
                print(f"[{resource}] Parsed notice but combat time is incomplete, skipping version {result[1]}")
                failed_resources.append(resource)
                continue

            end_time = combat_end_time + 3 * 24 * 60 * 60 * 1000
            data = {
                f"{result[1]}": {
                    "version_name": result[2],
                    "start_time": start_time,
                    "end_time": end_time,
                    "activity": activity,
                }
            }

            saved = save_activity_data(resource, data)
            if saved:
                updated_resources.append(resource)
            else:
                skipped_resources.append(resource)
        except RerunNameError as error:
            raise SystemExit(f"[{resource}] {error}") from error
        except Exception as error:
            print(f"[{resource}] Unexpected error: {error}")
            failed_resources.append(resource)

    print(
        "Summary:",
        {
            "updated": updated_resources,
            "skipped": skipped_resources,
            "failed": failed_resources,
        },
    )
