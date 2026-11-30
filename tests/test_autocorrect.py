"""frontmatter 写 autocorrect: true 时，渲染结果里修正英文的小错误：句首大写、单独的 i、标点后面的空格。"""
import unittest

import md_render
from support import RenderTest


def fix(source):
    return md_render.make_markdown().renderInline(source, {"autocorrect": True})


class Autocorrect(unittest.TestCase):
    def test_off_by_default(self):
        source = "hello world. i think so,yes."
        self.assertEqual(md_render.make_markdown().renderInline(source), source)

    def test_sentence_starts(self):
        cases = {
            "hello world. this is a test.": "Hello world. This is a test.",
            "really? yes! ok.": "Really? Yes! Ok.",
            '"quoted" start. "another" one.': "&quot;Quoted&quot; start. &quot;Another&quot; one.",
            "**bold** start. *it* goes on.": "<strong>Bold</strong> start. <em>It</em> goes on.",
        }
        for source, expected in cases.items():
            with self.subTest(source=source):
                self.assertEqual(fix(source), expected)

    def test_not_sentence_ends(self):
        cases = {
            "see e.g. the docs, i.e. the manual.": "See e.g. the docs, i.e. the manual.",
            "made in the U.S. by them.": "Made in the U.S. by them.",
            "wait... then what": "Wait... then what",
            "it is 3.5 cm long.": "It is 3.5 cm long.",
            "as fig. 3 shows, etc. and more.": "As fig. 3 shows, etc. and more.",
            "J. Smith wrote it.": "J. Smith wrote it.",
        }
        for source, expected in cases.items():
            with self.subTest(source=source):
                self.assertEqual(fix(source), expected)

    def test_lone_i(self):
        cases = {
            "i think i'm right and i've said i'll go.": "I think I'm right and I've said I'll go.",
            "so i’d say": "So I’d say",
            "the item (i) and (ii)": "The item (i) and (ii)",
            "using i.e. here": "Using i.e. here",
            "pi is iron": "Pi is iron",
        }
        for source, expected in cases.items():
            with self.subTest(source=source):
                self.assertEqual(fix(source), expected)

    def test_space_after_punctuation(self):
        cases = {
            "hello,world;foo:bar": "Hello, world; foo: bar",
            "ok!fine?sure": "Ok! Fine? Sure",
            "hello.World and Mr.Smith": "Hello. World and Mr. Smith",
            "1,000 at 12:30 is 3.5": "1,000 at 12:30 is 3.5",
            "open main.py on example.com": "Open main.py on example.com",
        }
        for source, expected in cases.items():
            with self.subTest(source=source):
                self.assertEqual(fix(source), expected)

    def test_code_math_and_links_untouched(self):
        self.assertEqual(fix("`npm i` works. fine"), "<code>npm i</code> works. Fine")
        self.assertIn('href="http://x.org/a,b"', fix("see [the page](http://x.org/a,b)"))
        self.assertEqual(fix("中文 hello world"), "中文 hello world")


class Frontmatter(RenderTest):
    def test_option(self):
        on = self.render("---\nautocorrect: true\n---\nhello. i agree")
        self.assertIn("<p>Hello. I agree</p>", on["html"].replace(' data-line="3"', ""))
        off = self.render("hello. i agree")
        self.assertIn("hello. i agree", off["html"])
        wrong = self.render("---\nautocorrect: yes please\n---\nx")
        self.assertIn("autocorrect", wrong["warning"])

    def test_with_template(self):
        data = self.render("---\ntemplate: article\nautocorrect: true\n---\n# intro\n\nhello. i agree")
        self.assertIn("Hello. I agree", data["html"])


if __name__ == "__main__":
    unittest.main()
