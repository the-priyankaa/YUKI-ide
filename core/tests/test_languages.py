import unittest

from stdedit.languages.schema import (
    detect_language,
    language_keywords,
    language_label,
    tokenize,
)


class TestLanguageDetection(unittest.TestCase):
    def test_detects_python_by_extension(self):
        self.assertEqual(detect_language("main.py"), "python")
        self.assertEqual(detect_language("script.pyw"), "python")

    def test_detects_javascript_by_extension(self):
        self.assertEqual(detect_language("app.js"), "javascript")
        self.assertEqual(detect_language("component.jsx"), "javascript")
        self.assertEqual(detect_language("module.mjs"), "javascript")

    def test_detects_typescript_by_extension(self):
        self.assertEqual(detect_language("app.ts"), "typescript")
        self.assertEqual(detect_language("component.tsx"), "typescript")

    def test_detects_html_by_extension(self):
        self.assertEqual(detect_language("index.html"), "html")
        self.assertEqual(detect_language("page.htm"), "html")

    def test_detects_css_by_extension(self):
        self.assertEqual(detect_language("style.css"), "css")
        self.assertEqual(detect_language("style.scss"), "css")

    def test_detects_c_by_extension(self):
        self.assertEqual(detect_language("main.c"), "c")
        self.assertEqual(detect_language("header.h"), "c")

    def test_detects_cpp_by_extension(self):
        self.assertEqual(detect_language("main.cpp"), "cpp")
        self.assertEqual(detect_language("header.hpp"), "cpp")

    def test_detects_java_by_extension(self):
        self.assertEqual(detect_language("Main.java"), "java")

    def test_detects_rust_by_extension(self):
        self.assertEqual(detect_language("main.rs"), "rust")

    def test_detects_go_by_extension(self):
        self.assertEqual(detect_language("main.go"), "go")

    def test_detects_json_by_extension(self):
        self.assertEqual(detect_language("config.json"), "json")

    def test_detects_yaml_by_extension(self):
        self.assertEqual(detect_language("config.yaml"), "yaml")
        self.assertEqual(detect_language("config.yml"), "yaml")

    def test_detects_markdown_by_extension(self):
        self.assertEqual(detect_language("README.md"), "markdown")

    def test_detects_shell_by_extension(self):
        self.assertEqual(detect_language("script.sh"), "shell")
        self.assertEqual(detect_language("script.bash"), "shell")

    def test_detects_sql_by_extension(self):
        self.assertEqual(detect_language("query.sql"), "sql")

    def test_detects_xml_by_extension(self):
        self.assertEqual(detect_language("config.xml"), "xml")

    def test_unknown_extension_is_plaintext(self):
        self.assertEqual(detect_language("notes.txt"), "plaintext")
        self.assertEqual(detect_language("no_extension"), "plaintext")


class TestLanguageKeywords(unittest.TestCase):
    """Suggestion keyword pools differ per file type."""
    def test_detected_language_fall_backs_to_plaintext(self):
        self.assertEqual(detect_language(""), "plaintext")
        self.assertEqual(detect_language("untitled"), "plaintext")

    def test_main_languages_have_distinct_keyword_sets(self):
        langs = ["python", "javascript", "typescript", "c", "cpp", "java",
                 "rust", "go", "sql", "shell"]
        pools = [language_keywords(lg) for lg in langs]
        for lg, pool in zip(langs, pools):
            self.assertTrue(pool, f"{lg} keyword pool is empty")
        for i in range(len(langs)):
            for j in range(i + 1, len(langs)):
                self.assertNotEqual(
                    set(pools[i]), set(pools[j]),
                    f"{langs[i]} and {langs[j]} share identical keyword pools")

    def test_html_xml_css_have_distinct_keyword_sets(self):
        pools = [language_keywords(lg) for lg in ("html", "xml", "css")]
        for pool in pools:
            self.assertTrue(pool)
        self.assertNotEqual(set(pools[0]), set(pools[1]))
        self.assertNotEqual(set(pools[0]), set(pools[2]))
        self.assertNotEqual(set(pools[1]), set(pools[2]))

    def test_html_suggests_tags_and_css_suggests_properties(self):
        html_kw = set(language_keywords("html"))
        css_kw = set(language_keywords("css"))
        self.assertIn("div", html_kw)
        self.assertIn("form", html_kw)
        self.assertIn("color", css_kw)
        self.assertIn("justify-content", css_kw)

    def test_markdown_and_plaintext_have_no_keywords(self):
        self.assertFalse(language_keywords("markdown"))
        self.assertFalse(language_keywords("plaintext"))


class TestPythonTokenizer(unittest.TestCase):
    def test_keyword_detected(self):
        spans = tokenize("def foo():", "python")
        kinds = [s[2] for s in spans]
        self.assertIn("keyword", kinds)

    def test_string_detected(self):
        spans = tokenize('x = "hello"', "python")
        text_spans = [("string", "hello")]
        found = [s for s in spans if s[2] == "string"]
        self.assertTrue(found)
        start, end, _ = found[0]
        self.assertEqual('x = "hello"'[start:end], '"hello"')

    def test_comment_detected(self):
        spans = tokenize("x = 1  # a comment", "python")
        found = [s for s in spans if s[2] == "comment"]
        self.assertTrue(found)
        start, end, _ = found[0]
        self.assertEqual("x = 1  # a comment"[start:end], "# a comment")

    def test_number_detected(self):
        spans = tokenize("x = 42", "python")
        found = [s for s in spans if s[2] == "number"]
        self.assertEqual(len(found), 1)

    def test_comment_wins_over_keyword_inside_it(self):
        # 'if' appears inside the comment text but should stay tagged
        # as part of the comment, not split out as a keyword.
        line = "y = 2  # if this breaks, oops"
        spans = tokenize(line, "python")
        comment_spans = [s for s in spans if s[2] == "comment"]
        self.assertEqual(len(comment_spans), 1)
        start, end, _ = comment_spans[0]
        self.assertEqual(line[start:end], "# if this breaks, oops")

    def test_plaintext_returns_no_tokens(self):
        self.assertEqual(tokenize("anything at all", "plaintext"), [])

    def test_unknown_language_returns_no_tokens(self):
        self.assertEqual(tokenize("anything at all", "made_up_lang"), [])


class TestJavaScriptTokenizer(unittest.TestCase):
    def test_keyword_detected(self):
        spans = tokenize("function test() {}", "javascript")
        kinds = [s[2] for s in spans]
        self.assertIn("keyword", kinds)

    def test_string_detected(self):
        spans = tokenize('const x = "hello"', "javascript")
        found = [s for s in spans if s[2] == "string"]
        self.assertTrue(found)

    def test_comment_detected(self):
        spans = tokenize("let x = 1; // comment", "javascript")
        found = [s for s in spans if s[2] == "comment"]
        self.assertTrue(found)

    def test_function_detected(self):
        spans = tokenize("myFunc()", "javascript")
        found = [s for s in spans if s[2] == "function"]
        self.assertTrue(found)


class TestTypeScriptTokenizer(unittest.TestCase):
    def test_type_keyword_detected(self):
        spans = tokenize("let x: string = 'hello'", "typescript")
        found = [s for s in spans if s[2] == "type"]
        self.assertTrue(found)

    def test_interface_keyword_detected(self):
        spans = tokenize("interface User {}", "typescript")
        kinds = [s[2] for s in spans]
        self.assertIn("keyword", kinds)


class TestHTMLTokenizer(unittest.TestCase):
    def test_tag_detected(self):
        spans = tokenize('<div class="container">', "html")
        found = [s for s in spans if s[2] == "tag"]
        self.assertTrue(found)

    def test_attribute_detected(self):
        spans = tokenize('<div class="test">', "html")
        found = [s for s in spans if s[2] == "attribute"]
        self.assertTrue(found)


class TestCSSTokenizer(unittest.TestCase):
    def test_property_detected(self):
        spans = tokenize("color: red;", "css")
        found = [s for s in spans if s[2] == "property"]
        self.assertTrue(found)

    def test_comment_detected(self):
        spans = tokenize("/* comment */", "css")
        found = [s for s in spans if s[2] == "comment"]
        self.assertTrue(found)


class TestCTokenizer(unittest.TestCase):
    def test_keyword_detected(self):
        spans = tokenize("int main() {", "c")
        kinds = [s[2] for s in spans]
        self.assertIn("keyword", kinds)

    def test_function_detected(self):
        spans = tokenize("printf()", "c")
        found = [s for s in spans if s[2] == "function"]
        self.assertTrue(found)


class TestRustTokenizer(unittest.TestCase):
    def test_keyword_detected(self):
        spans = tokenize("fn main() {", "rust")
        kinds = [s[2] for s in spans]
        self.assertIn("keyword", kinds)

    def test_type_detected(self):
        spans = tokenize("let x: i32 = 5;", "rust")
        found = [s for s in spans if s[2] == "type"]
        self.assertTrue(found)


class TestJavaTokenizer(unittest.TestCase):
    def test_keyword_detected(self):
        spans = tokenize("public class Main {", "java")
        kinds = [s[2] for s in spans]
        self.assertIn("keyword", kinds)

    def test_type_detected(self):
        spans = tokenize("String name;", "java")
        found = [s for s in spans if s[2] == "type"]
        self.assertTrue(found)


class TestIndentSpecs(unittest.TestCase):
    def test_all_languages_have_indent_size(self):
        from stdedit.languages.schema import LANGUAGES, get_indent_spec

        for name in LANGUAGES:
            spec = get_indent_spec(name)
            self.assertIn("size", spec, name)
            self.assertIsInstance(spec["size"], int, name)
            self.assertGreater(spec["size"], 0, name)

    def test_brace_languages_have_decrease(self):
        from stdedit.languages.schema import get_indent_spec

        for lang in ("javascript", "typescript", "c", "cpp", "java",
                     "rust", "go", "css"):
            spec = get_indent_spec(lang)
            self.assertIn("increase", spec, lang)
            self.assertIn("decrease", spec, lang)


class TestLanguageLabels(unittest.TestCase):
    def test_friendly_names(self):
        self.assertEqual(language_label("python"), "Python")
        self.assertEqual(language_label("javascript"), "JavaScript")
        self.assertEqual(language_label("cpp"), "C++")
        self.assertEqual(language_label("shell"), "Shell")
        self.assertEqual(language_label("plaintext"), "Text")

    def test_unknown_language_falls_back_to_text(self):
        self.assertEqual(language_label("made_up_lang"), "Text")


if __name__ == "__main__":
    unittest.main()


class TestExtraLanguages(unittest.TestCase):
    NEW_LANGUAGES = {
        "kotlin": "Main.kt",
        "dart": "main.dart",
        "php": "index.php",
        "ruby": "app.rb",
        "swift": "main.swift",
        "csharp": "Program.cs",
        "fsharp": "Program.fs",
        "scala": "Main.scala",
        "lua": "main.lua",
        "perl": "script.pl",
        "r": "analysis.R",
        "julia": "main.jl",
        "zig": "main.zig",
        "nim": "main.nim",
        "haskell": "Main.hs",
        "elixir": "app.ex",
        "erlang": "app.erl",
        "ocaml": "main.ml",
        "groovy": "build.gradle",
        "solidity": "Token.sol",
        "assembly": "boot.s",
        "powershell": "setup.ps1",
        "fish": "config.fish",
        "batch": "run.bat",
        "vue": "App.vue",
        "svelte": "App.svelte",
        "astro": "index.astro",
        "graphql": "schema.graphql",
        "toml": "Cargo.toml",
        "ini": "settings.ini",
        "csv": "data.csv",
        "jsonc": "tsconfig.json",
        "json5": "config.json5",
        "dockerfile": "Dockerfile",
        "makefile": "Makefile",
        "cmake": "CMakeLists.txt",
        "terraform": "main.tf",
        "latex": "paper.tex",
    }

    SPECIAL_FILENAMES = {
        "Containerfile": "dockerfile",
        "GNUmakefile": "makefile",
        "Gemfile": "ruby",
        "Rakefile": "ruby",
        "Vagrantfile": "ruby",
        "Jenkinsfile": "groovy",
        "Cargo.lock": "toml",
        ".editorconfig": "ini",
        "jsconfig.json": "jsonc",
    }

    COMMENT_CASES = {
        "kotlin": "// note",
        "dart": "// note",
        "php": "# note",
        "ruby": "# note",
        "swift": "// note",
        "csharp": "// note",
        "fsharp": "// note",
        "scala": "// note",
        "lua": "-- note",
        "perl": "# note",
        "r": "# note",
        "julia": "# note",
        "zig": "// note",
        "nim": "# note",
        "haskell": "-- note",
        "elixir": "# note",
        "erlang": "% note",
        "ocaml": "(* note *)",
        "groovy": "// note",
        "solidity": "// note",
        "assembly": "; note",
        "powershell": "# note",
        "fish": "# note",
        "batch": "rem note",
        "vue": "<!-- note -->",
        "svelte": "<!-- note -->",
        "astro": "<!-- note -->",
        "graphql": "# note",
        "toml": "# note",
        "ini": "; note",
        "jsonc": "// note",
        "json5": "// note",
        "dockerfile": "# note",
        "makefile": "# note",
        "cmake": "# note",
        "terraform": "# note",
        "latex": "% note",
    }

    STRING_LANGUAGES = (
        "kotlin", "dart", "php", "swift", "csharp", "scala", "julia", "zig",
        "groovy", "solidity", "jsonc", "json5", "dockerfile", "cmake",
        "terraform",
    )

    def test_detects_new_languages_by_extension(self):
        for language, filename in self.NEW_LANGUAGES.items():
            with self.subTest(language=language):
                self.assertEqual(detect_language(filename), language)

    def test_detects_special_filenames(self):
        for filename, language in self.SPECIAL_FILENAMES.items():
            with self.subTest(filename=filename):
                self.assertEqual(detect_language(filename), language)

    def test_new_languages_have_labels_indent_and_keywords(self):
        from stdedit.languages.schema import get_indent_spec

        for language in self.NEW_LANGUAGES:
            with self.subTest(language=language):
                self.assertNotEqual(language_label(language), "Text")
                self.assertGreater(get_indent_spec(language)["size"], 0)
                words = language_keywords(language)
                if language == "csv":
                    self.assertEqual(words, [])
                    continue
                self.assertTrue(words)
                sample = "\\documentclass" if language == "latex" else words[0]
                kinds = [span[2] for span in tokenize(sample, language)]
                self.assertIn("keyword", kinds, (language, sample))

    def test_comment_highlighting(self):
        for language, line in self.COMMENT_CASES.items():
            with self.subTest(language=language):
                kinds = [span[2] for span in tokenize(line, language)]
                self.assertIn("comment", kinds, (language, line))

    def test_string_highlighting(self):
        for language in self.STRING_LANGUAGES:
            with self.subTest(language=language):
                kinds = [span[2] for span in tokenize('x = "hi"', language)]
                self.assertIn("string", kinds)


class TestAdditionalLanguages(unittest.TestCase):
    # Label, extension, completion, comment, block opener, indent width.
    CASES = (
        ("D", "d", "module", "//", "struct S {", 4),
        ("Clojure", "clj", "defn", ";", "(defn f [x]", 2),
        ("LESS", "less", "when", "//", ".box {", 2),
        ("GDScript", "gd", "func", "#", "func run():", 4),
        ("GLSL", "frag", "uniform", "//", "void main() {", 4),
        ("WGSL", "wgsl", "fn", "//", "fn main() {", 4),
        ("Protobuf", "proto", "message", "//", "message M {", 2),
        ("Prisma", "prisma", "model", "//", "model User {", 2),
        ("Haxe", "hx", "class", "//", "class Main {", 4),
        ("Vala", "vala", "namespace", "//", "namespace App {", 4),
        ("Crystal", "cr", "def", "#", "def run", 2),
        ("AWK", "awk", "BEGIN", "#", "BEGIN {", 4),
        ("Fortran", "F90", "program", "!", "IF (ok) THEN", 2),
        ("COBOL", "cbl", "DISPLAY", "*>", "IF X = 1", 4),
        ("Pascal", "pas", "procedure", "//", "BEGIN", 2),
        ("Ada", "adb", "procedure", "--", "begin", 3),
        ("Lisp", "lisp", "defun", ";", "(defun f (x)", 2),
        ("Scheme", "scm", "define", ";", "(define (f x)", 2),
        ("Racket", "rkt", "require", ";", "(define (f x)", 2),
        ("Elm", "elm", "module", "--", "main =", 4),
        ("PureScript", "purs", "module", "--", "module Main where", 2),
        ("ReasonML", "re", "let", "//", "let f = x => {", 2),
        ("ReScript", "res", "let", "//", "let f = x => {", 2),
        ("Nix", "nix", "inherit", "#", "{", 2),
        ("Dhall", "dhall", "let", "--", "let x =", 2),
        ("VHDL", "vhd", "entity", "--", "entity test is", 2),
        ("Verilog", "v", "module", "//", "module top;", 2),
        ("SystemVerilog", "sv", "always_ff", "//", "always_comb begin", 2),
        ("CUDA", "cu", "__global__", "//", "__global__ void f() {", 4),
        ("WAT", "wat", "module", ";;", "(module", 2),
    )

    def test_detection_labels_and_completion(self):
        from stdedit.suggest import candidates
        for label, ext, word, *_ in self.CASES:
            with self.subTest(label=label):
                lang = detect_language("dir/example." + ext)
                self.assertEqual(lang, label.lower())
                self.assertEqual(language_label(lang), label)
                self.assertIn(word, candidates(lang, {}, word[:2]))

    def test_exact_spans_and_comments(self):
        for label, _, word, comment, *_ in self.CASES:
            with self.subTest(label=label):
                line = f'{word} "{comment}" 42 {comment} {word}'
                spans = tokenize(line, label.lower())
                self.assertEqual([(line[a:b], kind) for a, b, kind in spans], [
                    (word, "keyword"), (f'"{comment}"', "string"),
                    ("42", "number"), (f"{comment} {word}", "comment")])

    def test_newline_indent(self):
        from stdedit.buffer import Buffer
        for label, _, _, _, line, width in self.CASES:
            with self.subTest(label=label):
                buf = Buffer()
                buf.configure_for_language(label.lower())
                buf.lines = [line]
                buf.move_to(len(line), 0)
                buf.insert_newline()
                self.assertEqual(buf.lines[1], " " * width)

    def test_aliases_and_existing_precedence(self):
        for filename, lang in {"x.cljc": "clojure", "x.vert": "glsl", "x.ads": "ada",
                               "x.svh": "systemverilog", "x.cuh": "cuda", "x.resi": "rescript",
                               "tsconfig.json": "jsonc", "x.C": "cpp", "x.fs": "fsharp"}.items():
            self.assertEqual(detect_language(filename), lang, filename)

    def test_language_specific_tokens(self):
        for lang, text, kind in (
            ("racket", "define/contract", "keyword"), ("scheme", "set!", "keyword"),
            ("clojure", "defn-", "keyword"), ("fortran", "PrOgRaM", "keyword"),
            ("cobol", "program-id", "keyword"), ("systemverilog", "8'hFF", "number"),
            ("less", "@accent", "type"), ("wat", "(; note ;)", "comment"),
        ):
            self.assertEqual(tokenize(text, lang), [(0, len(text), kind)], text)


class TestVersion(unittest.TestCase):
    def test_cli_version_matches_constant(self):
        from contextlib import redirect_stdout
        from io import StringIO

        from stdedit.main import main
        from stdedit.version import VERSION

        self.assertEqual(VERSION, "0.1.3")
        output = StringIO()
        with redirect_stdout(output):
            result = main(["--version"])
        self.assertEqual(result, 0)
        self.assertEqual(output.getvalue().strip(), f"yuki {VERSION}")
