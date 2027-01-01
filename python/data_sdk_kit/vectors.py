"""跨语言契约向量校验辅助（结构 + 消费者标记）。

与三仓 ``contract/verify.py`` 的 vectors 检查同口径，抽成可复用模块：

向量文件结构：
- ``version``（int >=1）、``note``、``meta.authority``、``meta.consumers``；
- 每个行为组是 case 数组，case 必须有稳定且不重复的 ``id``。

消费者标记（写在各语言测试文件里）：
- ``PARITY_VECTOR_VERSION: <version>``
- ``PARITY_COVERAGE: all``
- 文本中需引用 ``vectors.json`` 并出现每个组名。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def load_vectors(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def infer_groups(data: dict[str, Any]) -> list[str]:
    return [key for key, value in data.items() if isinstance(value, list)]


def validate_vectors(data: dict[str, Any], *, groups: list[str] | tuple[str, ...] | None = None) -> list[str]:
    problems: list[str] = []
    if not isinstance(data.get("version"), int) or isinstance(data.get("version"), bool) or data["version"] < 1:
        problems.append("vectors.version 必须是 >=1 的整数")
    if not isinstance(data.get("note"), str) or not data["note"].strip():
        problems.append("vectors.note 不能为空")
    meta = data.get("meta")
    if not isinstance(meta, dict):
        problems.append("vectors.meta 必须是对象")
    else:
        if not isinstance(meta.get("authority"), str) or not meta["authority"].strip():
            problems.append("vectors.meta.authority 不能为空")
        consumers = meta.get("consumers")
        if not isinstance(consumers, list) or not consumers or not all(isinstance(c, str) and c for c in consumers):
            problems.append("vectors.meta.consumers 必须是非空字符串数组")

    target_groups = list(groups) if groups else infer_groups(data)
    if not target_groups:
        problems.append("vectors 未包含任何行为组（case 数组）")
    seen_ids: dict[str, str] = {}
    for group in target_groups:
        cases = data.get(group)
        if not isinstance(cases, list) or not cases:
            problems.append(f"组 {group} 必须是非空数组")
            continue
        for index, case in enumerate(cases):
            if not isinstance(case, dict):
                problems.append(f"{group}[{index}] 必须是对象")
                continue
            case_id = case.get("id")
            if not isinstance(case_id, str) or not case_id.strip():
                problems.append(f"{group}[{index}] 缺少稳定 id")
                continue
            if case_id in seen_ids:
                problems.append(f"重复 case id: {case_id}（{seen_ids[case_id]} 与 {group}）")
                continue
            seen_ids[case_id] = group
    return problems


def check_consumer_markers(
    root: str | Path,
    consumers: list[str],
    *,
    version: int,
    groups: list[str] | tuple[str, ...] | None = None,
    vectors_name: str = "vectors.json",
    require_markers: bool = True,
) -> list[str]:
    base = Path(root)
    problems: list[str] = []
    target_groups = list(groups or [])
    for rel in consumers:
        path = base / rel
        if not path.exists():
            problems.append(f"消费者文件不存在: {rel}")
            continue
        text = path.read_text(encoding="utf-8")
        if vectors_name not in text:
            problems.append(f"{rel}: 未引用 {vectors_name}")
        for group in target_groups:
            if group not in text:
                problems.append(f"{rel}: 未覆盖组 {group}")
        if require_markers:
            if f"PARITY_VECTOR_VERSION: {version}" not in text:
                problems.append(f"{rel}: 缺少 PARITY_VECTOR_VERSION: {version}")
            if "PARITY_COVERAGE: all" not in text:
                problems.append(f"{rel}: 缺少 PARITY_COVERAGE: all")
    return problems


def verify_vectors(
    vectors_path: str | Path,
    root: str | Path,
    *,
    groups: list[str] | tuple[str, ...] | None = None,
    check_consumers: bool = True,
) -> list[str]:
    """一次跑完结构校验 + 消费者标记校验；返回问题列表（空=通过）。"""
    try:
        data = load_vectors(vectors_path)
    except (OSError, json.JSONDecodeError) as exc:
        return [f"vectors.json 无法读取: {exc}"]
    problems = validate_vectors(data, groups=groups)
    if check_consumers:
        meta = data.get("meta") if isinstance(data.get("meta"), dict) else {}
        consumers = meta.get("consumers") if isinstance(meta.get("consumers"), list) else []
        target_groups = list(groups) if groups else infer_groups(data)
        version = data.get("version", 0)
        problems.extend(
            check_consumer_markers(
                root,
                [str(item) for item in consumers],
                version=version,
                groups=target_groups,
                vectors_name=Path(vectors_path).name,
            )
        )
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="校验跨语言契约向量结构与消费者标记")
    parser.add_argument("--vectors", required=True, help="vectors.json 路径")
    parser.add_argument("--root", default=".", help="仓库根目录（消费者路径相对它解析）")
    parser.add_argument("--groups", default="", help="逗号分隔的行为组；默认自动推断")
    parser.add_argument("--no-consumers", action="store_true", help="只校验向量结构，不校验消费者文件")
    args = parser.parse_args(argv)
    groups = [g.strip() for g in args.groups.split(",") if g.strip()] or None
    problems = verify_vectors(args.vectors, args.root, groups=groups, check_consumers=not args.no_consumers)
    for problem in problems:
        print("  -", problem)
    print(f"[{'FAIL' if problems else 'OK'}] vectors:{args.vectors}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
