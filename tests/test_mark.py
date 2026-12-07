"""高亮 ==文字==：生成 <mark>，规则和 ~~删除线~~ 一样，== 要紧贴文字。"""
import unittest

import md_render
import numbered
import support  # noqa: F401  把编辑器文件夹加进 sys.path
from doc_render import MD_CUSTOM, MD_NUMBERED


class Mark(unittest.TestCase):
    def test_highlight(self):
        md = md_render.make_markdown()
        cases = {
            "这是==重点==内容": "这是<mark>重点</mark>内容",
            "是==“重点”==，好": "是<mark>“重点”</mark>，好",  # 中文和标点挨着也算，和粗体一样
            "==a== and ==b==": "<mark>a</mark> and <mark>b</mark>",
            "==**粗体高亮**==": "<mark><strong>粗体高亮</strong></mark>",
            "**==x==**": "<strong><mark>x</mark></strong>",
            "==a ~~b~~ c==": "<mark>a <s>b</s> c</mark>",
        }
        for source, expected in cases.items():
            with self.subTest(source=source):
                self.assertEqual(md.renderInline(source), expected)

    def test_not_highlight(self):
        md = md_render.make_markdown()
        for source in ["a == b and c == d", "x ==not closed", "===x===", "== a ==", r"\==x=="]:
            with self.subTest(source=source):
                self.assertNotIn("<mark>", md.renderInline(source))

    def test_code_and_math_untouched(self):
        html = md_render.make_markdown().render("`x==y==z` and $a==b==c$")
        self.assertNotIn("<mark>", html)

    def test_templates_too(self):
        self.assertIn("<mark>重点</mark>", MD_CUSTOM.render("这是==重点==内容"))
        env = {"numbered_text": numbered.text_for(None)}
        self.assertIn("<mark>重点</mark>", MD_NUMBERED.render("这是==重点==内容", env))


if __name__ == "__main__":
    unittest.main()
