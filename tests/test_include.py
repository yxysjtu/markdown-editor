"""@[file](路径)：把另一个 Markdown 文件的内容显示在这里。"""
import re
import unittest

from support import RenderTest, editor

NONE = "title: t"


class Include(RenderTest):
    def show(self, body, path="d/doc.md", head=NONE):
        return self.render(f"---\n{head}\n---\n{body}", path)

    def test_content_without_frontmatter(self):
        self.write("d/_m/a.md", "---\ntitle: 不显示\n---\n内容**粗**")
        result = self.show("前\n@[file](_m/a.md)\n后")
        self.assertRegex(result["html"], r'(?s)前.*<div class="include" data-line="4">\s*<p>内容<strong>粗</strong></p>\s*</div>.*后')
        self.assertNotIn("不显示", result["html"])
        self.assertEqual(result["warning"], "")

    def test_paths(self):
        for name, written in (("d/有 空格.md", "有 空格.md"), ("d/有 空格.md", "<有 空格.md>"), ("d/有 空格.md", "有%20空格.md"),
                              ("d/a(1).md", "a(1).md"), ("up.md", "../up.md"), ("up.md", "/up.md")):
            with self.subTest(written=written):
                self.write(name, "找到了")
                self.assertIn("找到了", self.show(f"@[file]({written})")["html"])

    def test_images_and_links_follow_the_file(self):
        self.write("d/_m 月/a.md", '![](_images/x.jpg)\n<video src="v.mp4#t=1" poster="p.jpg"></video>\n\n[k](../o.md#s) [w](https://e.com/a) ![](/root.png)')
        html = self.show("@[file](_m 月/a.md)")["html"]
        for path in ("d/_m 月/_images/x.jpg", "d/_m 月/v.mp4", "d/_m 月/p.jpg"):
            self.assertIn("path=" + editor.quote(path, safe=""), html)
        self.assertIn('href="o.md#s"', html)
        self.assertIn('href="https://e.com/a"', html)
        self.assertIn('src="/root.png"', html)

    def test_nested(self):
        self.write("d/m/a.md", "一\n@[file](n/b.md)")
        self.write("d/m/n/b.md", "二 ![](x.jpg)")
        html = self.show("@[file](m/a.md)")["html"]
        self.assertIn("二", html)
        self.assertIn("path=" + editor.quote("d/m/n/x.jpg", safe=""), html)

    def test_ids_do_not_clash(self):
        self.write("d/a.md", "## 标题\n\n文[^1]\n\n[^1]: 注\n\n[跳](#标题)")
        html = self.show("## 标题\n\n文[^1]\n\n@[file](a.md)\n@[file](a.md)\n\n[^1]: 注")["html"]
        ids = re.findall(r'\sid="([^"]+)"', html)
        self.assertEqual(len(ids), len(set(ids)), ids)
        for target in re.findall(r'href="#([^"]+)"', html):
            self.assertIn(editor.unquote(target), ids)

    def test_problems_are_shown_in_place(self):
        self.write("d/a.md", "A\n@[file](b.md)")
        self.write("d/b.md", "B\n@[file](a.md)")
        self.write("d/me.md", "")
        (self.work / "secret.md").write_text("秘密", encoding="utf-8")
        (self.root / "d/gbk.md").write_bytes("中文".encode("gbk"))
        for body, reason in (("@[file](no.md)", "not found"), ("@[file](a.md)", "loop"), ("@[file](me.md)", "loop"),
                             ("@[file](../../secret.md)", "outside"), ("@[file](.git/x.md)", "not allowed"),
                             ("@[file](x.txt)", "Markdown"), ("@[file](gbk.md)", "UTF-8")):
            with self.subTest(body=body):
                result = self.show(f"前\n{body}\n后", "d/me.md")
                self.assertRegex(result["html"], rf'(?s)前.*class="include-error">[^<]*{reason}[^<]*<.*后')
                self.assertIn(reason, result["warning"])
                self.assertNotIn("秘密", result["html"])

    def test_error_text_is_escaped(self):
        self.assertNotIn("<img", self.show("@[file](<img src=x>.md)")["html"].replace("&lt;img", ""))

    def test_same_file_twice_is_not_a_loop(self):
        self.write("d/a.md", "甲")
        self.assertEqual(self.show("@[file](a.md)\n@[file](a.md)")["html"].count("甲"), 2)

    def test_code_and_inline_stay_text(self):
        self.write("d/a.md", "甲")
        for body in ("```\n@[file](a.md)\n```", "    @[file](a.md)", "看 @[file](a.md)", "`@[file](a.md)`"):
            self.assertNotIn("甲", self.show(body)["html"])

    def test_templates(self):
        self.write("d/a.md", "::: moments 21:30\n甲\n![](1.jpg)\n:::")
        for template in ("numbered", "report", "article", "resume"):
            html = self.show("# x\n\n@[file](a.md)", head=f"template: {template}")["html"]
            self.assertIn("甲", html)
            self.assertIn("photo-grid", html)

    def test_images_of_the_file_are_not_unused(self):
        self.write("d/doc.md", "@[file](_m/a.md)")
        self.write("d/_m/a.md", "::: moments\n![](_images/x.jpg)\n:::")
        self.write("d/_m/_images/x.jpg", "x")
        self.write("d/_m/_images/y.jpg", "y")
        self.assertEqual([i["path"] for i in editor.api_unused_images(str(self.root), "")["images"]], ["d/_m/_images/y.jpg"])


if __name__ == "__main__":
    unittest.main()
