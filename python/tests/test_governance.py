"""治理契约校验脚本 + kit 同步/漂移检查测试。"""

from __future__ import annotations

import importlib.util
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


check_governance = _load_module("kit_check_governance", ROOT / "tools" / "check_governance.py")
kit_sync = _load_module("kit_sync", ROOT / "tools" / "kit_sync.py")


class GovernanceCheckTests(unittest.TestCase):
    def test_kit_governance_passes_for_all_projects(self):
        for project, prefix in (("altdatahub", "altdatahub"), ("elecredit", "elecredit"), ("xyj-api", "xyj")):
            self.assertEqual(check_governance.check(ROOT, project, prefix), [], project)

    def test_unknown_project_fails(self):
        problems = check_governance.check(ROOT, "unknown", None)
        self.assertTrue(any("retry.projects 缺少 unknown" in p for p in problems))

    def test_metric_prefix_mismatch(self):
        problems = check_governance.check(ROOT, "xyj-api", "wrong")
        self.assertTrue(any("metricPrefix" in p for p in problems))

    def test_legacy_v1_governance_still_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "contract").mkdir()
            shutil.copy(ROOT / "examples" / "data-sdk" / "legacy-governance.v1.json", root / "contract" / "governance.json")
            for project, prefix in (("altdatahub", "altdatahub"), ("elecredit", "elecredit"), ("xyj-api", "xyj")):
                self.assertEqual(check_governance.check(root, project, prefix), [], project)
            problems = check_governance.main(["--root", str(root), "--project", "xyj-api", "--metric-prefix", "xyj"])
            self.assertEqual(problems, 0)

    def _mutate(self, mutate):
        data = json.loads((ROOT / "contract" / "governance.json").read_text(encoding="utf-8"))
        mutate(data)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "contract").mkdir()
            (root / "contract" / "governance.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            return check_governance.check(root, "altdatahub", "altdatahub")

    def test_v2_requires_source_and_idempotency_header(self):
        problems = "\n".join(self._mutate(lambda d: (
            d.__setitem__("source", "service-template/contracts/governance.yaml"),
            d["envelope"].pop("idempotencyHeader"),
        )))
        self.assertIn("source 必须为", problems)
        self.assertIn("idempotencyHeader", problems)

    def test_v2_requires_timeouts_backoff_and_side_effect_rule(self):
        def mutate(d):
            d["retry"]["timeouts"]["connectSeconds"] = 0
            d["retry"]["backoff"]["jitterFraction"] = 2
            d["retry"]["sideEffectWithoutIdempotencyKey"]["maxAttempts"] = 2
            d["retry"].pop("honorRetryAfter")
            d["retry"]["retryAfterHeader"] = "X-Retry"
        problems = "\n".join(self._mutate(mutate))
        self.assertIn("connectSeconds", problems)
        self.assertIn("jitterFraction", problems)
        self.assertIn("sideEffectWithoutIdempotencyKey", problems)
        self.assertIn("honorRetryAfter", problems)
        self.assertIn("retryAfterHeader", problems)

    def test_v2_requires_error_model(self):
        def mutate(d):
            d["errors"]["fields"] = ["category"]
            d["errors"]["exitCodes"].pop("upstream")
        problems = "\n".join(self._mutate(mutate))
        self.assertIn("errors.fields 缺少 retryable", problems)
        self.assertIn("errors.exitCodes.upstream", problems)

    def test_project_flags_must_be_bool(self):
        def mutate(d):
            d["retry"]["projects"]["altdatahub"]["billable"] = "no"
        problems = "\n".join(self._mutate(mutate))
        self.assertIn("billable", problems)


class KitSyncTests(unittest.TestCase):
    def test_sync_then_check_and_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            consumer = Path(tmp)
            code = kit_sync.main(["--root", str(consumer), "sync", "--kit-dir", str(ROOT), "--ref", "data-sdk-v1.0.0"])
            self.assertEqual(code, 0)
            pin = json.loads((consumer / "contract" / "kit-pin.json").read_text(encoding="utf-8"))
            self.assertEqual(pin["kit"], "h1s97x/toolkit")
            self.assertEqual(pin["ref"], "data-sdk-v1.0.0")
            self.assertEqual(pin["version"], json.loads((ROOT / "kit-files.json").read_text(encoding="utf-8"))["version"])
            self.assertEqual(
                sorted(pin["files"]),
                sorted(["contract/governance.json", "tools/check_governance.py", "tools/kit_sync.py"]),
            )
            self.assertEqual(kit_sync.main(["--root", str(consumer), "check"]), 0)
            self.assertEqual(kit_sync.main(["--root", str(consumer), "check", "--kit-dir", str(ROOT)]), 0)

            # 本地漂移 -> 红灯
            governance = consumer / "contract" / "governance.json"
            governance.write_text(governance.read_text(encoding="utf-8") + "\n", encoding="utf-8")
            self.assertEqual(kit_sync.main(["--root", str(consumer), "check"]), 1)
            self.assertEqual(kit_sync.main(["--root", str(consumer), "check", "--kit-dir", str(ROOT)]), 1)

            # 重新同步恢复
            self.assertEqual(kit_sync.main(["--root", str(consumer), "sync", "--kit-dir", str(ROOT), "--ref", "data-sdk-v1.0.0"]), 0)
            self.assertEqual(kit_sync.main(["--root", str(consumer), "check"]), 0)

            # pin 版本与 kit 不一致 -> 红灯
            pin["version"] = "0.0.1"
            (consumer / "contract" / "kit-pin.json").write_text(json.dumps(pin, ensure_ascii=False), encoding="utf-8")
            self.assertEqual(kit_sync.main(["--root", str(consumer), "check"]), 0)
            self.assertEqual(kit_sync.main(["--root", str(consumer), "check", "--kit-dir", str(ROOT)]), 1)

    def test_check_without_pin_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(kit_sync.main(["--root", tmp, "check"]), 1)

    def test_sync_requires_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(kit_sync.main(["--root", tmp, "sync"]), 2)


class KitConsistencyTests(unittest.TestCase):
    def test_versions_match(self):
        version = json.loads((ROOT / "kit-files.json").read_text(encoding="utf-8"))["version"]
        from data_sdk_kit import __version__

        self.assertEqual(version, __version__)
        pyproject = (ROOT / "python" / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn(f'version = "{version}"', pyproject)
        self.assertTrue((ROOT / "packages" / "data-sdk" / "package.json").exists())


if __name__ == "__main__":
    unittest.main()
