"""::: moments：像朋友圈一样，配文下面的图片排成格子。"""
import re
import unittest

from support import RenderTest

NONE = "title: t"


def photos(count):
    return "\n".join(f"![]({n}.jpg)" for n in range(count))


class Moments(RenderTest):
    def block(self, body, info="", head=NONE):
        return self.html(f"::: moments{info}\n{body}\n:::", head)

    def test_columns_follow_wechat(self):
        for count, columns in ((1, 1), (2, 3), (3, 3), (4, 2), (5, 3), (9, 3), (10, 3)):
            with self.subTest(count=count):
                html = self.block(photos(count))
                self.assertIn(f"--photo-columns: {columns}", html)
                self.assertEqual(html.count('class="photo"'), count)
                self.assertEqual(html.count("photo-grid"), 1)
        self.assertIn("photo-single", self.block(photos(1)))

    def test_columns_can_be_set(self):
        self.assertIn("--photo-columns: 2", self.block(photos(6), " cols=2"))
        self.assertIn("--photo-columns: 6", self.block(photos(6), " cols=99"))
        self.assertIn("--photo-columns: 1", self.block(photos(6), " cols=0"))

    def test_images_on_one_line_or_apart(self):
        self.assertEqual(self.block("![](a.jpg) ![](b.jpg)\n\n![](c.jpg)").count('class="photo"'), 3)
        self.assertEqual(self.block("![](a.jpg)\n中间\n![](b.jpg)").count("photo-grid"), 2)

    def test_text_and_note(self):
        html = self.block("今天**下雪**了\n![](a.jpg)", " 21:30 · <b>斯德哥尔摩</b> cols=3")
        self.assertIn("今天<strong>下雪</strong>了", html)
        self.assertIn('<p class="moments-note">21:30 · &lt;b&gt;斯德哥尔摩&lt;/b&gt;</p>', html)
        self.assertLess(html.index("下雪"), html.index("photo-grid"))
        self.assertLess(html.index("photo-grid"), html.index("moments-note"))
        self.assertNotIn("moments-note", self.block("x"))

    def test_link_stays_around_the_image(self):
        self.assertRegex(self.block("[![](a.jpg)](https://e.com)"), r'<div class="photo"><a href="https://e.com"[^>]*><img [^>]*></a></div>')

    def test_not_numbered_in_a_template(self):
        for template in ("numbered", "report", "article", "resume"):
            with self.subTest(template=template):
                html = self.block("![说明](a.jpg)\n![](b.jpg)", head=f"template: {template}")
                self.assertEqual(html.count('class="photo"'), 2)
                self.assertNotIn("figcaption", html)

    def test_outside_and_similar_names_unchanged(self):
        self.assertNotIn("photo", self.html("![](a.jpg)\n![](b.jpg)", NONE))
        self.assertNotIn("photo", self.html("::: momentsx\n![](a.jpg)\n:::", NONE))
        after = self.html("::: moments\nx\n:::\n\n![](a.jpg)", NONE)
        self.assertNotIn("photo", after)

    def test_two_blocks_keep_their_notes(self):
        html = self.html("::: moments 一\na\n:::\n\n::: moments 二\nb\n:::\n\n:::: moments 外\n::: moments 内\nc\n:::\n::::", NONE)
        self.assertEqual(re.findall(r'moments-note">([^<]*)', html), ["一", "二", "内", "外"])

    def test_line_number_for_scrolling(self):
        self.assertRegex(self.render("a\n\n::: moments\nx\n:::")["html"], r'<div[^>]*data-line="2"[^>]*>')


if __name__ == "__main__":
    unittest.main()
