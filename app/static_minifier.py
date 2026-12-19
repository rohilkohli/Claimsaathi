"""Safe, pure-Python CSS & JS minifier with in-memory caching for production serving."""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path


def minify_css(css_text: str) -> str:
    """Strip CSS comments and collapse redundant whitespace safely."""
    out = re.sub(r"/\*[\s\S]*?\*/", "", css_text)
    out = re.sub(r"\s+", " ", out)
    out = re.sub(r"\s*([{};:,>~])\s*", r"\1", out)
    out = out.replace(";}", "}")
    return out.strip()


def minify_js(js_text: str) -> str:
    """Safely strip JS comments (outside strings/template literals) and collapse blank lines/indentation."""
    out: list[str] = []
    i = 0
    n = len(js_text)
    in_single = False
    in_double = False
    in_template = False

    while i < n:
        ch = js_text[i]
        nxt = js_text[i + 1] if i + 1 < n else ""

        if in_single:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(nxt)
                i += 2
                continue
            if ch == "'":
                in_single = False
            i += 1
            continue

        if in_double:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(nxt)
                i += 2
                continue
            if ch == '"':
                in_double = False
            i += 1
            continue

        if in_template:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(nxt)
                i += 2
                continue
            if ch == "`":
                in_template = False
            i += 1
            continue

        # Not inside string/template literal
        if ch == "/" and nxt == "*":
            end = js_text.find("*/", i + 2)
            if end == -1:
                break
            i = end + 2
            continue

        if ch == "/" and nxt == "/":
            # Strip full-line comments safely (preserve inline URLs like https://)
            prev = js_text[i - 1] if i > 0 else "\n"
            if prev in ("\n", "\r", " ", "\t", ";", "{", "}"):
                end = js_text.find("\n", i + 2)
                if end == -1:
                    break
                i = end
                continue

        if ch == "'":
            in_single = True
        elif ch == '"':
            in_double = True
        elif ch == "`":
            in_template = True

        out.append(ch)
        i += 1

    lines = [line.strip() for line in "".join(out).splitlines()]
    return "\n".join(line for line in lines if line)


@lru_cache(maxsize=8)
def get_minified_asset(file_path_str: str, mtime_ns: int, kind: str) -> bytes:
    """Read and minify a static asset once per file modification time."""
    text = Path(file_path_str).read_text(encoding="utf-8")
    minified = minify_css(text) if kind == "css" else minify_js(text)
    return minified.encode("utf-8")
