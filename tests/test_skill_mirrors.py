"""Verify skill mirrors stay synchronized and skill markdown links resolve."""

import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
CANONICAL = ROOT / ".agents" / "skills"
MIRRORS = [ROOT / ".claude" / "skills", ROOT / ".gemini" / "skills"]


def _snapshot(tree: pathlib.Path) -> dict[str, bytes]:
    files = {}
    for path in sorted(tree.rglob("*")):
        if "__pycache__" in path.parts or path.suffix == ".pyc":
            continue
        if path.is_file():
            files[path.relative_to(tree).as_posix()] = path.read_bytes()
    return files


class SkillMirrorTests(unittest.TestCase):
    def test_mirrors_match_canonical_skills(self):
        self.assertTrue(CANONICAL.is_dir())
        expected = _snapshot(CANONICAL)
        self.assertGreater(len(expected), 0)
        for mirror in MIRRORS:
            self.assertTrue(mirror.exists(), f"Missing skill mirror: {mirror}")
            if mirror.is_symlink():
                self.assertEqual(mirror.resolve(), CANONICAL.resolve())
            else:
                self.assertEqual(_snapshot(mirror), expected, f"Drift detected in {mirror}")

    def test_skills_have_frontmatter_and_valid_local_links(self):
        for skill_md in sorted(CANONICAL.glob("*/SKILL.md")):
            text = skill_md.read_text(encoding="utf-8")
            self.assertTrue(text.startswith("---\n"), f"{skill_md} missing YAML frontmatter")
            fm = text.split("\n---\n", 1)[0]
            self.assertIn("name:", fm, f"{skill_md} missing name in frontmatter")
            self.assertIn("description:", fm, f"{skill_md} missing description in frontmatter")
            for match in re.finditer(r"\[[^\]]+\]\(([^)#]+)", text):
                target = match.group(1).strip()
                if "://" in target or target.startswith("mailto:"):
                    continue
                resolved = (skill_md.parent / target).resolve()
                self.assertTrue(
                    resolved.exists(),
                    f"Broken link '{target}' in {skill_md.relative_to(ROOT)}",
                )


if __name__ == "__main__":
    unittest.main()
