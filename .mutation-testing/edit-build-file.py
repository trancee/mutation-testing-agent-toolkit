#!/usr/bin/env python3
"""Render bootstrap edits to a Kotlin DSL build file read from stdin.

Braces inside comments, strings, character literals, and string templates are
ignored, so only top-level `plugins {}` and `dependencies {}` blocks are used as
anchors. Exit status 2 reports a layout that needs manual setup.

Commands:
  plugins                    print the top-level plugins block body without comments
  add-to-plugins LINE...     insert LINEs first in the plugins block
  add-to-dependencies LINE...insert LINEs first in the dependencies block, or append one
  apply-after-plugins LINE   insert LINE after the plugins block, separated by a blank line
"""

from dataclasses import dataclass
import re
import sys

INDENT = "    "


class Unsupported(Exception):
    pass


@dataclass
class Block:
    open: int
    close: int


class BuildFile:
    def __init__(self, text: str):
        self.text = text
        self.code = bytearray(len(text))
        self.comment = bytearray(len(text))
        self._scan()

    def _scan(self) -> None:
        text, n = self.text, len(self.text)

        def line_comment(i: int) -> int:
            end = text.find("\n", i)
            return n if end < 0 else end

        def block_comment(i: int) -> int:
            depth = 0
            while i < n:
                if text.startswith("/*", i):
                    depth, i = depth + 1, i + 2
                elif text.startswith("*/", i):
                    depth, i = depth - 1, i + 2
                    if depth == 0:
                        return i
                else:
                    i += 1
            raise Unsupported("unterminated block comment")

        def string(i: int) -> int:
            raw = text.startswith('"""', i)
            i += 3 if raw else 1
            while i < n:
                if raw and text.startswith('"""', i):
                    i += 3
                    while i < n and text[i] == '"':
                        i += 1
                    return i
                if not raw and text[i] == "\\":
                    i += 2
                elif not raw and text[i] == '"':
                    return i + 1
                elif not raw and text[i] == "\n":
                    raise Unsupported("unterminated string literal")
                elif text.startswith("${", i):
                    i = code(i + 2, nested=True)
                else:
                    i += 1
            raise Unsupported("unterminated string literal")

        def character(i: int) -> int:
            end = text.find("'", i + (3 if text.startswith("\\", i + 1) else 2))
            if end < 0 or "\n" in text[i:end]:
                raise Unsupported("unterminated character literal")
            return end + 1

        def code(i: int, nested: bool) -> int:
            depth = 0
            while i < n:
                if text.startswith("//", i):
                    end = line_comment(i)
                    self.comment[i:end] = b"\x01" * (end - i)
                elif text.startswith("/*", i):
                    end = block_comment(i)
                    self.comment[i:end] = b"\x01" * (end - i)
                elif text[i] == '"':
                    end = string(i)
                elif text[i] == "'":
                    end = character(i)
                elif text[i] == "`":
                    end = text.find("`", i + 1) + 1
                    if end == 0 or "\n" in text[i:end]:
                        raise Unsupported("unterminated backtick identifier")
                else:
                    if text[i] == "{":
                        depth += 1
                    elif text[i] == "}":
                        if nested and depth == 0:
                            return i + 1
                        depth -= 1
                    if not nested:
                        self.code[i] = 1
                    i += 1
                    continue
                i = end
            if nested:
                raise Unsupported("unterminated string template")
            return i

        code(0, nested=False)

    def masked(self) -> str:
        return "".join(c if self.code[i] else " " for i, c in enumerate(self.text))

    def block(self, name: str) -> Block | None:
        masked = self.masked()
        depth = 0
        depths = []
        for c in masked:
            depths.append(depth)
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth < 0:
                    raise Unsupported("unbalanced braces")
        if depth != 0:
            raise Unsupported("unbalanced braces")
        for match in re.finditer(r"(?<![\w.`])" + name + r"\s*\{", masked):
            if depths[match.start()] != 0:
                continue
            open_index = match.end() - 1
            level = 0
            for index in range(open_index, len(masked)):
                if masked[index] == "{":
                    level += 1
                elif masked[index] == "}":
                    level -= 1
                    if level == 0:
                        return Block(open_index, index)
        return None

    def required_block(self, name: str) -> Block:
        found = self.block(name)
        if found is None:
            raise Unsupported("no top-level {} block".format(name))
        return found

    def line_end(self, index: int) -> int:
        end = self.text.find("\n", index)
        return len(self.text) if end < 0 else end

    def without_comments(self, start: int, end: int) -> str:
        return "".join(" " if self.comment[i] else self.text[i] for i in range(start, end))

    def insert_first(self, block: Block, lines: list[str]) -> str:
        text = self.text
        entries = "".join(INDENT + line + "\n" for line in lines)
        end = self.line_end(block.open)
        if block.close < end:
            inner = text[block.open + 1:block.close].strip()
            body = entries + (INDENT + inner + "\n" if inner else "")
            return text[:block.open + 1] + "\n" + body + text[block.close:]
        if not self.without_comments(block.open + 1, end).strip():
            if not self.code[end]:
                raise Unsupported("a comment or string continues past the block's opening line")
            return text[:end + 1] + entries + text[end + 1:]
        rest = text[block.open + 1:].lstrip(" \t")
        return text[:block.open + 1] + "\n" + entries + INDENT + rest

    def append_after(self, block: Block, line: str) -> str:
        text = self.text
        end = self.line_end(block.close)
        if end == len(text):
            return text + "\n\n" + line + "\n"
        if not self.code[end]:
            raise Unsupported("a comment or string continues past the plugins block")
        return text[:end + 1] + "\n" + line + "\n" + text[end + 1:]


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in {"plugins", "add-to-plugins", "add-to-dependencies", "apply-after-plugins"}:
        print(__doc__, file=sys.stderr)
        return 64
    command, arguments = argv[0], argv[1:]
    if command != "plugins" and not arguments:
        print("{} requires at least one line".format(command), file=sys.stderr)
        return 64
    text = sys.stdin.read()
    try:
        build = BuildFile(text)
        if command == "plugins":
            plugins = build.required_block("plugins")
            result = build.without_comments(plugins.open + 1, plugins.close)
        elif command == "add-to-plugins":
            result = build.insert_first(build.required_block("plugins"), arguments)
        elif command == "apply-after-plugins":
            if len(arguments) != 1:
                print("apply-after-plugins takes exactly one line", file=sys.stderr)
                return 64
            result = build.append_after(build.required_block("plugins"), arguments[0])
        else:
            dependencies = build.block("dependencies")
            if dependencies is None:
                result = text + "\ndependencies {\n" + "".join(INDENT + line + "\n" for line in arguments) + "}\n"
            else:
                result = build.insert_first(dependencies, arguments)
    except Unsupported as error:
        print("Unsupported build file layout: {}.".format(error), file=sys.stderr)
        return 2
    sys.stdout.write(result)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
