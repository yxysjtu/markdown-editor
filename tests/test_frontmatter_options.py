"""写 frontmatter 时弹出的选项：模板名字和打开的文件夹里用过的标签。"""
import unittest

import editor
from support import RenderTest


class FrontmatterOptions(RenderTest):
    def test_tags_sorted_by_use(self):
        self.write("a.md", "---\ntags: [FPGA, 射频]\n---\nx")
        self.write("sub/b.md", "---\ntags: [FPGA]\n---\nx")
        self.write("c.md", "---\ntags: PCB, FPGA\n---\nx")
        self.write("d.md", "no frontmatter\ntags: [nope]")
        self.write(".hidden/e.md", "---\ntags: [secret]\n---\nx")
        self.write("node_modules/f.md", "---\ntags: [dep]\n---\nx")
        self.assertEqual(editor.api_frontmatter_options(str(self.root))["tags"], ["FPGA", "PCB", "射频"])

    def test_templates_include_the_open_folder(self):
        self.write("templates/mine.md", "---\nextends: none\n---\n")
        templates = editor.api_frontmatter_options(str(self.root))["templates"]
        self.assertIn("mine", templates)
        self.assertIn("article", templates)
        self.assertIn("numbered", templates)

    def test_broken_files_are_skipped(self):
        (self.root / "bad.md").write_bytes("---\ntags: [x]\n---\n".encode("gbk") + "中文".encode("gbk"))
        self.write("broken.md", "---\ntags: [a\n---\nx")
        self.assertEqual(editor.api_frontmatter_options(str(self.root))["tags"], [])  # 不是 UTF-8 的整个跳过


if __name__ == "__main__":
    unittest.main()
