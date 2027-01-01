"""把共享 kit（h1s97x/toolkit）的治理基线钉到消费者仓库（stdlib only）。

无需 npm / PyPI 发布 token：消费者仓库里 commit 三个文件 + 一个 pin 文件：

    tools/kit_sync.py           本脚本（从 kit 复制一次作为 bootstrap）
    contract/governance.json    kit 权威治理契约（由 sync 覆盖）
    tools/check_governance.py   kit 权威校验脚本（由 sync 覆盖）
    contract/kit-pin.json       pin：kit 版本 / ref / 每个文件的 sha256（由 sync 生成）

常用命令（在消费者仓库根目录执行）：

    python tools/kit_sync.py check
    python tools/kit_sync.py check --remote            # 用 GitHub API 校验 pin 与 kit 发布版本一致
    python tools/kit_sync.py check --kit-dir ../toolkit
    python tools/kit_sync.py sync --kit-dir ../toolkit --ref data-sdk-v1.0.0
    python tools/kit_sync.py sync --kit-ref data-sdk-v1.0.0  # 从 GitHub 浅克隆 toolkit 指定 tag/commit

``check`` 在本地文件与 pin 哈希不一致时红灯（exit 1）；CI 里直接跑它即可防漂移。
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

KIT_REPO = "h1s97x/toolkit"
KIT_URL = "https://github.com/h1s97x/toolkit.git"
PIN_PATH = "contract/kit-pin.json"
MANIFEST_PATH = "kit-files.json"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def _kit_version(kit_dir: Path) -> str:
    manifest_path = kit_dir / MANIFEST_PATH
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        version = manifest.get("version")
        if isinstance(version, str) and version.strip():
            return version.strip()
    return "unknown"


def _load_manifest(kit_dir: Path) -> list[str]:
    manifest = json.loads((kit_dir / MANIFEST_PATH).read_text(encoding="utf-8"))
    files = manifest.get("files")
    if not isinstance(files, list) or not files:
        raise ValueError(f"{MANIFEST_PATH} 缺少非空 files 数组")
    return [str(item) for item in files]


def _load_pin(root: Path, pin_path: Path | None = None) -> dict[str, Any]:
    path = pin_path if pin_path is not None else root / PIN_PATH
    return json.loads(path.read_text(encoding="utf-8"))


def _write_pin(root: Path, kit_version: str, ref: str, hashes: dict[str, str]) -> Path:
    path = root / PIN_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    pin = {
        "kit": KIT_REPO,
        "version": kit_version,
        "ref": ref,
        "files": hashes,
    }
    path.write_text(json.dumps(pin, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def _remote_fetch(kit_ref: str, rel: str) -> bytes:
    url = f"https://api.github.com/repos/{KIT_REPO}/contents/{rel}?ref={kit_ref}"
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "toolkit-data-sdk-sync",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    token = os.getenv("KIT_GITHUB_TOKEN") or os.getenv("GH_TOKEN") or os.getenv("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.loads(response.read().decode("utf-8"))
    content = payload.get("content")
    encoding = payload.get("encoding")
    if encoding != "base64" or not isinstance(content, str):
        raise ValueError(f"GitHub API 返回非 base64 内容: {rel}")
    return base64.b64decode(content)


def _check_local(root: Path, pin: dict[str, Any]) -> list[str]:
    problems: list[str] = []
    files = pin.get("files") or {}
    if not isinstance(files, dict) or not files:
        return ["kit-pin 缺少 files 哈希表"]
    for rel, expected in sorted(files.items()):
        path = root / rel
        if not path.exists():
            problems.append(f"缺少被 pin 的文件: {rel}")
            continue
        actual = sha256_file(path)
        if actual != expected:
            problems.append(f"文件与 pin 不一致（发生漂移）: {rel} expected={expected[:12]} actual={actual[:12]}")
    return problems


def _check_against_kit_dir(kit_dir: Path, pin: dict[str, Any]) -> list[str]:
    problems: list[str] = []
    kit_version = _kit_version(kit_dir)
    if pin.get("version") and pin["version"] != kit_version:
        problems.append(f"pin.version={pin.get('version')} 与 kit 版本={kit_version} 不一致")
    files = pin.get("files") or {}
    for rel, expected in sorted(files.items()):
        path = kit_dir / rel
        if not path.exists():
            problems.append(f"kit 目录缺少文件: {rel}")
            continue
        actual = sha256_file(path)
        if actual != expected:
            problems.append(f"pin 与 kit 内容不一致: {rel} pin={expected[:12]} kit={actual[:12]}")
    return problems


def _check_against_remote(pin: dict[str, Any]) -> list[str]:
    problems: list[str] = []
    ref = pin.get("ref") or f"v{pin.get('version')}"
    files = pin.get("files") or {}
    for rel, expected in sorted(files.items()):
        try:
            data = _remote_fetch(ref, rel)
        except urllib.error.HTTPError as exc:
            return [f"GitHub API 读取 {rel}@{ref} 失败: HTTP {exc.code}（私有仓需设置 KIT_GITHUB_TOKEN/GH_TOKEN）"]
        except (urllib.error.URLError, ValueError) as exc:
            return [f"GitHub API 读取 {rel}@{ref} 失败: {exc}"]
        actual = sha256_bytes(data)
        if actual != expected:
            problems.append(f"pin 与 kit@{ref} 发布内容不一致: {rel} pin={expected[:12]} remote={actual[:12]}")
    return problems


def command_check(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    pin_path = Path(args.pin).resolve() if args.pin else None
    try:
        pin = _load_pin(root, pin_path)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"  - 无法读取 kit-pin: {exc}")
        print("[FAIL] kit-pin 缺失或非法；请先运行 tools/kit_sync.py sync")
        return 1

    problems = _check_local(root, pin)
    for problem in problems:
        print("  -", problem)
    if args.kit_dir:
        kit_dir = Path(args.kit_dir).resolve()
        for problem in _check_against_kit_dir(kit_dir, pin):
            print("  -", problem)
            problems.append(problem)
    if args.remote:
        for problem in _check_against_remote(pin):
            print("  -", problem)
            problems.append(problem)
    print(
        f"[{'FAIL' if problems else 'OK'}] kit-pin {pin.get('kit')}@{pin.get('ref')} "
        f"(version {pin.get('version')}, {len(pin.get('files') or {})} files)"
    )
    return 1 if problems else 0


def _clone_kit(ref: str, dest: Path) -> Path:
    url = os.getenv("KIT_REPO_URL", KIT_URL)
    result = subprocess.run(
        ["git", "clone", "--depth", "1", "--branch", ref, "--quiet", url, str(dest)],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"浅克隆 kit@{ref} 失败: {result.stderr.strip()}")
    return dest


def command_sync(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    tmp_dir: str | None = None
    if args.kit_dir:
        kit_dir = Path(args.kit_dir).resolve()
    elif args.kit_ref:
        tmp_dir = tempfile.mkdtemp(prefix="toolkit-data-sdk-")
        kit_dir = _clone_kit(args.kit_ref, Path(tmp_dir) / "kit")
    else:
        print("  - sync 需要 --kit-dir <本地 kit 目录> 或 --kit-ref <tag/commit>")
        return 2

    try:
        files = _load_manifest(kit_dir)
        # 先全部读入内存，避免自我覆写时读到半截内容
        payloads: dict[str, bytes] = {}
        for rel in files:
            source = kit_dir / rel
            if not source.exists():
                print(f"  - kit 缺少清单文件: {rel}")
                return 1
            payloads[rel] = source.read_bytes()
        kit_version = _kit_version(kit_dir)
        ref = args.ref or (args.kit_ref or f"data-sdk-v{kit_version}")
        hashes: dict[str, str] = {}
        for rel, data in sorted(payloads.items()):
            target = root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            changed = not target.exists() or target.read_bytes() != data
            if changed:
                target.write_bytes(data)
            hashes[rel] = sha256_bytes(data)
            print(f"  {'updated' if changed else 'unchanged'} {rel}")
        pin_path = _write_pin(root, kit_version, ref, hashes)
        print(f"[OK] synced {len(hashes)} files from {KIT_REPO}@{ref} -> {pin_path.relative_to(root)}")
        return 0
    finally:
        if tmp_dir:
            shutil.rmtree(tmp_dir, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default="", help="消费者仓库根目录，默认为当前目录")
    parser.add_argument("--pin", default="", help="pin 文件路径，默认 <root>/contract/kit-pin.json")
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="校验本地文件与 pin 是否一致（漂移即退出码 1）")
    check.add_argument("--kit-dir", default="", help="同时校验 pin 与本地 kit 目录内容一致")
    check.add_argument("--remote", action="store_true", help="用 GitHub API 校验 pin 与 kit 指定 ref 一致")
    check.set_defaults(func=command_check)

    sync = sub.add_parser("sync", help="从 kit 同步治理基线并重写 pin")
    sync.add_argument("--kit-dir", default="", help="本地 kit 目录")
    sync.add_argument("--kit-ref", default="", help="kit 的 tag/commit（从 GitHub 浅克隆）")
    sync.add_argument("--ref", default="", help="写入 pin 的 ref，默认取 --kit-ref 或 data-sdk-v<version>")
    sync.set_defaults(func=command_sync)

    args = parser.parse_args(argv)
    if not args.root:
        args.root = str(Path(__file__).resolve().parent.parent)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
