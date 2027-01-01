"""跨语言契约向量校验辅助测试。"""

from __future__ import annotations

import copy
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))

from data_sdk_kit import vectors  # noqa: E402

EXAMPLE_VECTORS = ROOT / "examples" / "data-sdk" / "vectors" / "vectors.json"


def _load():
    return json.loads(EXAMPLE_VECTORS.read_text(encoding="utf-8"))


class VectorStructureTests(unittest.TestCase):
    def test_example_vectors_valid(self):
        self.assertEqual(vectors.validate_vectors(_load()), [])
        self.assertEqual(vectors.infer_groups(_load()), ["canonical", "errors"])

    def test_verify_vectors_with_consumers(self):
        self.assertEqual(vectors.verify_vectors(EXAMPLE_VECTORS, ROOT), [])

    def test_bad_version_and_meta(self):
        data = _load()
        data["version"] = 0
        data["meta"] = {"authority": "", "consumers": []}
        problems = "\n".join(vectors.validate_vectors(data))
        self.assertIn("version", problems)
        self.assertIn("authority", problems)
        self.assertIn("consumers", problems)

    def test_missing_or_duplicate_ids(self):
        data = _load()
        data["canonical"][1]["id"] = data["canonical"][0]["id"]
        data["errors"][0].pop("id")
        problems = "\n".join(vectors.validate_vectors(data))
        self.assertIn("重复 case id", problems)
        self.assertIn("缺少稳定 id", problems)

    def test_missing_group(self):
        data = _load()
        problems = vectors.validate_vectors(data, groups=["canonical", "sign"])
        self.assertIn("sign", "\n".join(problems))

    def test_empty_group(self):
        data = _load()
        data["canonical"] = []
        problems = "\n".join(vectors.validate_vectors(data))
        self.assertIn("非空数组", problems)

    def test_consumer_markers(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            shutil.copytree(ROOT / "examples" / "data-sdk" / "vectors", tmp_path / "examples" / "data-sdk" / "vectors")
            data = _load()
            data["meta"]["consumers"].append("examples/data-sdk/vectors/missing.py")
            (tmp_path / "examples" / "data-sdk" / "vectors" / "vectors.json").write_text(
                json.dumps(data, ensure_ascii=False), encoding="utf-8"
            )
            problems = "\n".join(vectors.verify_vectors(tmp_path / "examples" / "data-sdk" / "vectors" / "vectors.json", tmp_path))
            self.assertIn("消费者文件不存在", problems)

            # 去掉标记
            consumer = tmp_path / "examples" / "data-sdk" / "vectors" / "consumer.ts"
            consumer.write_text("// 只提到 vectors.json 和 canonical/errors\n", encoding="utf-8")
            problems = "\n".join(vectors.verify_vectors(tmp_path / "examples" / "data-sdk" / "vectors" / "vectors.json", tmp_path))
            self.assertIn("PARITY_VECTOR_VERSION: 3", problems)
            self.assertIn("PARITY_COVERAGE: all", problems)

    def test_cli(self):
        self.assertEqual(vectors.main(["--vectors", str(EXAMPLE_VECTORS), "--root", str(ROOT)]), 0)
        data = copy.deepcopy(_load())
        data["version"] = "bad"
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "vectors.json"
            bad.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            self.assertEqual(vectors.main(["--vectors", str(bad), "--root", str(ROOT), "--no-consumers"]), 1)


if __name__ == "__main__":
    unittest.main()
