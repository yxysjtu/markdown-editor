"""粘贴视频：和图片一样存进图片文件夹；预览能放出来，拖动进度条时只发需要的那一段。"""
import base64
import threading
import unittest
import urllib.error
import urllib.request
from unittest import mock
from urllib.parse import quote

import editor
from support import RenderTest


def paste(root, kind, data, path="notes/a.md"):
    return editor.api_save_image({"root": str(root), "path": path, "type": kind,
                                  "data": base64.b64encode(data).decode()})


class PasteVideo(RenderTest):
    def setUp(self):
        super().setUp()
        self.write("notes/a.md", "x")
        prefs = {"font_size": 14, "image_folder": "fig", "image_save_base": "current"}
        patcher = mock.patch.object(editor, "api_read_preferences", return_value=prefs)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_video_saved_next_to_images(self):
        saved = paste(self.root, "video/mp4", b"\x00\x00\x00\x18ftypmp42")
        self.assertRegex(saved["path"], r"^notes/fig/video-\d{8}-\d{6}\.mp4$")
        self.assertEqual(saved["link"], saved["path"][len("notes/"):])
        self.assertEqual((self.root / saved["path"]).read_bytes(), b"\x00\x00\x00\x18ftypmp42")
        self.assertTrue(paste(self.root, "video/quicktime", b"m")["path"].endswith(".mov"))
        self.assertTrue(paste(self.root, "image/png", b"p")["path"].split("/")[-1].startswith("image-"))

    def test_other_types_refused(self):
        for kind in ("video/x-msvideo", "application/pdf", "text/html"):
            with self.subTest(kind):
                with self.assertRaises(editor.ApiError) as caught:
                    paste(self.root, kind, b"x")
                self.assertEqual(caught.exception.status, 415)

    def test_video_size_limit(self):
        with mock.patch.object(editor, "MAX_VIDEO_BYTES", 4):
            with self.assertRaises(editor.ApiError) as caught:
                paste(self.root, "video/mp4", b"12345")
            self.assertEqual(caught.exception.status, 413)

    def test_preview_points_videos_at_files(self):
        html = self.render('<video controls src="fig/v.mp4" poster="fig/p.png"></video>\n\n'
                           '<video controls><source src="fig/w.webm"></video>\n\n'
                           '<video src="https://example.com/v.mp4"></video>', path="notes/a.md")["html"]
        self.assertIn('src="/files?root=', html)
        self.assertIn("path=notes%2Ffig%2Fv.mp4", html)
        self.assertIn("path=notes%2Ffig%2Fp.png", html)
        self.assertIn("path=notes%2Ffig%2Fw.webm", html)
        self.assertIn('src="https://example.com/v.mp4"', html)


class ServeVideo(RenderTest):
    def setUp(self):
        super().setUp()
        self.data = bytes(range(256)) * 40  # 10240 个字节
        (self.root / "v.mp4").write_bytes(self.data)
        (self.root / "notes.txt").write_text("secret", encoding="utf-8")
        self.server = editor.Server(("127.0.0.1", 0), editor.Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def get(self, name, range_header=None):
        port = self.server.server_address[1]
        url = f"http://127.0.0.1:{port}/files?root={quote(str(self.root))}&path={quote(name)}"
        request = urllib.request.Request(url, headers={"Range": range_header} if range_header else {})
        try:
            with urllib.request.urlopen(request) as response:
                return response.status, dict(response.headers), response.read()
        except urllib.error.HTTPError as err:
            return err.code, dict(err.headers), err.read()

    def test_whole_file(self):
        status, headers, body = self.get("v.mp4")
        self.assertEqual((status, headers["Content-Type"], headers["Accept-Ranges"]), (200, "video/mp4", "bytes"))
        self.assertEqual(body, self.data)

    def test_ranges(self):
        status, headers, body = self.get("v.mp4", "bytes=100-199")
        self.assertEqual((status, headers["Content-Range"], body), (206, "bytes 100-199/10240", self.data[100:200]))
        status, headers, body = self.get("v.mp4", "bytes=10000-")
        self.assertEqual((status, body), (206, self.data[10000:]))
        status, headers, body = self.get("v.mp4", "bytes=-40")
        self.assertEqual((status, body), (206, self.data[-40:]))
        status, headers, _ = self.get("v.mp4", "bytes=20000-")
        self.assertEqual((status, headers["Content-Range"]), (416, "bytes */10240"))

    def test_other_files_still_refused(self):
        self.assertEqual(self.get("notes.txt")[0], 403)


if __name__ == "__main__":
    unittest.main()
