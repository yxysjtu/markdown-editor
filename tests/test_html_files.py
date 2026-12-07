"""HTML 文件：在文件树里显示，只看不改，能重命名和删除；查看时网页和它旁边的文件从 /raw/ 读，网页里的脚本隔离运行。"""
import base64
import os
import threading
import unittest
import urllib.error
import urllib.request
from unittest import mock

import editor
from support import RenderTest


def names(tree):
    found = []
    for item in tree:
        found.append(item["path"])
        found += names(item.get("children", []))
    return found


class HtmlFiles(RenderTest):
    def test_tree_lists_html(self):
        self.write("a.md", "x")
        self.write("page.html", "<p>x</p>")
        self.write("old/page.htm", "<p>x</p>")
        self.write("script.js", "x")
        self.write("_site/index.html", "built")
        found = names(editor.api_tree(str(self.root))["tree"])
        self.assertIn("page.html", found)
        self.assertIn("old/page.htm", found)
        self.assertNotIn("script.js", found)
        self.assertNotIn("_site/index.html", found)  # 博客生成的网页不列出来

    def test_view_only(self):
        self.write("page.html", "<p>old</p>\n")
        with self.assertRaises(editor.ApiError):  # 不当文字读进编辑区
            editor.api_read(str(self.root), "page.html")
        mtime = editor.api_mtime(str(self.root), "page.html")["mtime"]
        with self.assertRaises(editor.ApiError):
            editor.api_save({"root": str(self.root), "path": "page.html", "content": "<p>new</p>\n", "mtime": mtime})
        self.assertEqual((self.root / "page.html").read_text(encoding="utf-8"), "<p>old</p>\n")
        with self.assertRaises(editor.ApiError):  # 预览、粘贴图片这些只给 Markdown
            self.render("<p>x</p>", path="page.html")

    def test_mtime_follows_outside_changes(self):
        self.write("page.md", "old")
        before = editor.api_mtime(str(self.root), "page.md")["mtime"]
        self.assertEqual(before, editor.api_read(str(self.root), "page.md")["mtime"])
        path = self.root / "page.md"
        path.write_text("new", encoding="utf-8")  # 别的程序改了文件
        os.utime(path, ns=(path.stat().st_atime_ns, int(before) + 10**9))
        self.assertNotEqual(editor.api_mtime(str(self.root), "page.md")["mtime"], before)
        with self.assertRaises(editor.ApiError):
            editor.api_mtime(str(self.root), "missing.md")
        self.write("script.js", "x")
        with self.assertRaises(editor.ApiError):
            editor.api_mtime(str(self.root), "script.js")

    def test_rename_keeps_html(self):
        self.write("page.html", "x")
        editor.api_move({"root": str(self.root), "from": "page.html", "to": "renamed"})
        self.assertTrue((self.root / "renamed.html").is_file())
        editor.api_move({"root": str(self.root), "from": "renamed.html", "to": "notes.md"})  # 不能改成 Markdown
        self.assertTrue((self.root / "notes.md.html").is_file())
        self.write("old.htm", "x")
        editor.api_move({"root": str(self.root), "from": "old.htm", "to": "new"})
        self.assertTrue((self.root / "new.htm").is_file())

    def test_delete_html(self):
        self.write("page.html", "x")
        with mock.patch.object(editor, "send2trash") as trash:
            editor.api_delete({"root": str(self.root), "path": "page.html"})
        trash.assert_called_once()


class RawFiles(RenderTest):
    def setUp(self):
        super().setUp()
        self.write("site/style.css", "p { color: red }")
        self.write("site/sub/page.html", "<p>x</p><script>alert(1)</script>")
        self.write("site/app.js", "alert(1)")
        self.write("site/data.json", "{}")
        (self.root / "site" / "logo.png").write_bytes(b"\x89PNG")
        self.server = editor.Server(("127.0.0.1", 0), editor.Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def get(self, rel, headers=None):
        token = base64.urlsafe_b64encode(str(self.root).encode("utf-8")).decode().rstrip("=")
        url = f"http://127.0.0.1:{self.server.server_address[1]}/raw/{token}/{rel}"
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers or {})) as response:
                return response.status, dict(response.headers), response.read()
        except urllib.error.HTTPError as err:
            return err.code, dict(err.headers), err.read()

    def test_page_runs_scripts_in_isolation(self):
        status, headers, body = self.get("site/sub/page.html")
        self.assertEqual((status, body), (200, b"<p>x</p><script>alert(1)</script>"))  # 原样给出，不改文件内容
        policy = headers["Content-Security-Policy"]
        self.assertIn("sandbox allow-scripts", policy)
        self.assertNotIn("allow-same-origin", policy)  # 碰不到编辑器的页面和接口
        self.assertNotIn("allow-forms", policy)
        port = self.server.server_address[1]  # 只有编辑器能把它嵌进去，别的网站不行
        self.assertIn(f"frame-ancestors http://localhost:{port} http://127.0.0.1:{port};", policy)

    def test_files_next_to_the_page(self):
        status, headers, body = self.get("site/style.css")
        self.assertEqual((status, headers["Content-Type"], body), (200, "text/css", b"p { color: red }"))
        self.assertEqual(self.get("site/logo.png")[1]["Content-Type"], "image/png")
        status, headers, _ = self.get("site/app.js")
        self.assertEqual((status, headers["Content-Type"]), (200, "text/javascript"))
        self.assertIn("sandbox", headers["Content-Security-Policy"])  # 直接打开也不运行

    def test_cross_origin_only_for_fonts_and_scripts(self):
        self.assertNotIn("Access-Control-Allow-Origin", self.get("site/app.js")[1])
        self.assertNotIn("Access-Control-Allow-Origin", self.get("site/app.js", {"Sec-Fetch-Dest": "empty"})[1])  # fetch() 读不到
        self.assertEqual(self.get("site/app.js", {"Sec-Fetch-Dest": "script"})[1]["Access-Control-Allow-Origin"], "*")

    def test_refused(self):
        self.assertEqual(self.get("site/data.json")[0], 403)
        self.assertEqual(self.get("site/missing.css")[0], 404)
        self.assertEqual(self.get("..%2Fsecret.css")[0], 400)
        self.assertEqual(self.get("site/.hidden.css")[0], 400)


if __name__ == "__main__":
    unittest.main()
