"""按 frontmatter 选的模板渲染一篇文档：编辑器预览和博客共用。

    meta, body, warning = template_loader.split_frontmatter(text)
    html, info, problems = render_body(meta, body, env, root, rel)

root 是打开的文件夹（博客就是博客根目录），rel 是文档相对它的路径，用来找模板文件。
info 里有 doc_class、template_css、show_head 等，告诉页面怎么显示；problems 是写错的设置，给作者看。
博客仓库里有这个文件和它用到的几个文件的副本，本机构建博客时自动同步，只改编辑器这一份就行。
"""
import os
import posixpath
import re
from pathlib import Path
from urllib.parse import quote, unquote

import numbered
import template_loader
import template_style
from md_render import enable_custom_markup, escape_html, make_markdown
from paths import ApiError, read_markdown

MD = make_markdown()
MD_NUMBERED = enable_custom_markup(numbered.enable(make_markdown()))  # 基于 numbered 的模板用这个
MD_CUSTOM = enable_custom_markup(make_markdown())  # 基于 none 的模板用这个


def read_autocorrect(meta, problems):
    """frontmatter 的 autocorrect: true 打开英文的自动修正（句首大写、单独的 i、标点后的空格），见 md_render.autocorrect。"""
    value = meta.get("autocorrect", False)
    if isinstance(value, bool):
        return value
    problems.append(f'Invalid value for "autocorrect": {value}. Expected true or false')
    return False


# ---------- 调用别的文件 @[file](路径) ----------
HTML_TAG = re.compile(r"<[a-zA-Z][^<>]*>")
URL_ATTRIBUTE = re.compile(r"""(\s(?:src|poster|href)\s*=\s*)(["'])(.*?)\2""", re.I)


def move_html(html, source, rel, prefix):
    """source 渲染出的 HTML 要放进 rel 里：相对路径改成从 rel 出发的，锚点和脚注加上前缀，不和 rel 自己的重名。"""
    folder = quote(posixpath.relpath(posixpath.dirname(source) or ".", posixpath.dirname(rel) or "."))

    def replace_url(match):
        start, mark, url = match.groups()
        if url.startswith("#") and len(url) > 1:
            url = f"#{prefix}{url[1:]}"
        elif url and not re.match(r"[a-zA-Z][a-zA-Z0-9+.-]*:|/|#|\?", url):
            path, rest = re.match(r"([^?#]*)(.*)", url, re.S).groups()
            url = posixpath.normpath(f"{folder}/{path}") + rest
        return f"{start}{mark}{url}{mark}"

    def replace_tag(match):
        tag = re.sub(r"""(\sid\s*=\s*["'])""", lambda m: m.group(1) + prefix, match.group(0), flags=re.I)
        return URL_ATTRIBUTE.sub(replace_url, tag)

    return HTML_TAG.sub(replace_tag, html)


def include_files(root, rel, problems, check=None, md=MD, parents=()):
    """返回渲染 @[file](路径) 用的函数，放进 env["include"]。路径从 rel 所在的文件夹算起，以 / 开头就从 root 算起。
    被调用的文件单独渲染，不跟着外面的文档编号；它也可以再调用别的文件。读不到时在原处显示原因，也记进 problems。
    check(路径, 那个文件的 frontmatter) 让博客检查能不能公开。"""
    parents = parents or (os.path.normcase((Path(root) / rel).resolve()),)
    count = 0

    def include(written):
        nonlocal count
        count += 1
        name = unquote(written)
        target = posixpath.normpath(name.lstrip("/") if name.startswith("/") else posixpath.join(posixpath.dirname(rel), name))
        try:
            if target.startswith("../"):
                raise ApiError(400, "It is outside the opened folder")
            path, source = read_markdown(root, target)
            key = os.path.normcase(path)
            if key in parents:
                raise ApiError(400, "The files include each other in a loop")
        except (ApiError, OSError) as err:
            message = f'Cannot show "{written}": {err.message if isinstance(err, ApiError) else err.strerror}'
            problems.append(message)
            return f'<p class="include-error">{escape_html(message)}</p>\n'
        meta, body, warning = template_loader.split_frontmatter(source)
        if warning:
            problems.append(f"{target}: {warning}")
        if check:
            check(target, meta)
        env = {"autocorrect": read_autocorrect(meta, problems),
               "include": include_files(root, target, problems, check, md, parents + (key,))}
        return move_html(md.render(body, env), target, rel, f"file{count}-")

    return include


def render_body(meta, body, env, root, rel, check=None):
    """按 frontmatter 选的模板渲染正文，返回 (HTML, 给前端的模板信息, 问题)。前端只看模板信息，不需要知道是哪个模板。"""
    template = template_loader.load_template(meta, root, rel)
    env["autocorrect"] = read_autocorrect(meta, template["problems"])
    env["include"] = include_files(root, rel, template["problems"], check, MD if template["base"] is None else MD_CUSTOM)
    info = {
        "doc_class": template["doc_class"],
        "show_head": template["base"] != "numbered",  # numbered 的题目、作者和摘要在正文的开头
        "template_css": template["css"],
        "toc_title": "Table of Contents",
        "pdf_bookmarks": template["pdf_bookmarks"],
        "base": template["base"],
    }
    if template["base"] is None:
        return MD.render(body, env), info, template["problems"]
    if template["base"] == "none":
        return MD_CUSTOM.render(body, env), info, template["problems"]
    text = template_style.apply_text(numbered.text_for(template["lang"]), template["values"])
    env["numbered_text"] = text
    info["toc_title"] = text["toc"]
    render_inline = lambda value: MD_CUSTOM.renderInline(value, {"line_offset": 0, "autocorrect": env["autocorrect"]})  # noqa: E731
    html = numbered.front_matter_html(meta, text, render_inline) + MD_NUMBERED.render(numbered.prepare_source(body), env)
    return html, info, template["problems"]
