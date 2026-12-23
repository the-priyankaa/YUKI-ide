"""Optional language specs loaded lazily by schema.py."""

import re

EXTRA_LANGUAGES = {
    "kotlin": {
        "extensions": [".kt", ".kts"],
        "keywords": [
            "as", "break", "class", "continue", "do", "else", "false", "for",
            "fun", "if", "in", "interface", "is", "null", "object", "package",
            "return", "super", "this", "throw", "true", "try", "typealias",
            "val", "var", "when", "while", "import", "data", "sealed", "enum",
            "companion", "override", "private", "public", "protected", "internal",
            "suspend",
        ],
        "indent": {"size": 4, "increase": r"\{\s*$", "decrease": r"\}"},
        "rules": [
            ("comment", r"//.*|/\*.*?\*/"),
            ("string", r'"""[\s\S]*?"""|"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\''),
            ("keyword", r"\b(?:as|break|class|continue|do|else|false|for|fun|if|in|interface|is|null|object|package|return|super|this|throw|true|try|typealias|val|var|when|while|import|data|sealed|enum|companion|override|private|public|protected|internal|suspend)\b"),
            ("type", r"\b(?:Int|Long|Short|Byte|Double|Float|Boolean|Char|String|Unit|Any|Nothing)\b"),
            ("number", r"\b(?:0x[0-9a-fA-F_]+|\d[\d_]*\.?[\d_]*(?:[eE][+-]?\d+)?[fFL]?)\b"),
            ("function", r"\b[a-zA-Z_][a-zA-Z0-9_]*(?=\s*\()"),
        ],
    },
    "dart": {
        "extensions": [".dart"],
        "keywords": [
            "abstract", "as", "assert", "async", "await", "break", "case",
            "catch", "class", "const", "continue", "default", "deferred", "do",
            "else", "enum", "export", "extends", "extension", "external",
            "factory", "false", "final", "finally", "for", "get", "if",
            "implements", "import", "in", "interface", "is", "late", "library",
            "mixin", "new", "null", "on", "operator", "part", "required",
            "return", "set", "static", "super", "switch", "this", "throw",
            "true", "try", "typedef", "var", "void", "while", "with", "yield",
        ],
        "indent": {"size": 2, "increase": r"\{\s*$", "decrease": r"\}"},
        "rules": [
            ("comment", r"//.*|/\*.*?\*/"),
            ("string", r"'''[\s\S]*?'''|\"\"\"[\s\S]*?\"\"\"|'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\""),
            ("keyword", r"\b(?:abstract|as|assert|async|await|break|case|catch|class|const|continue|default|deferred|do|else|enum|export|extends|extension|external|factory|false|final|finally|for|get|if|implements|import|in|interface|is|late|library|mixin|new|null|on|operator|part|required|return|set|static|super|switch|this|throw|true|try|typedef|var|void|while|with|yield)\b"),
            ("type", r"\b(?:int|double|num|bool|String|List|Map|Set|Object|Future|Stream)\b"),
            ("number", r"\b(?:0x[0-9a-fA-F]+|\d+\.?\d*(?:[eE][+-]?\d+)?)\b"),
            ("function", r"\b[a-zA-Z_][a-zA-Z0-9_]*(?=\s*\()"),
        ],
    },
    "php": {
        "extensions": [".php", ".phtml"],
        "keywords": [
            "abstract", "and", "array", "as", "break", "callable", "case",
            "catch", "class", "clone", "const", "continue", "declare", "default",
            "do", "echo", "else", "elseif", "empty", "enddeclare", "endfor",
            "endforeach", "endif", "endswitch", "endwhile", "enum", "eval",
            "exit", "extends", "final", "finally", "fn", "for", "foreach",
            "function", "global", "goto", "if", "implements", "include",
            "include_once", "instanceof", "insteadof", "interface", "isset",
            "list", "match", "namespace", "new", "or", "print", "private",
            "protected", "public", "readonly", "require", "require_once",
            "return", "static", "switch", "throw", "trait", "try", "unset",
            "use", "var", "while", "xor", "yield", "true", "false", "null",
        ],
        "indent": {"size": 4, "increase": r"\{\s*$", "decrease": r"\}"},
        "rules": [
            ("comment", r"//.*|#.*|/\*.*?\*/"),
            ("string", r"\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*'"),
            ("keyword", r"\b(?:abstract|and|array|as|break|callable|case|catch|class|clone|const|continue|declare|default|do|echo|else|elseif|empty|enddeclare|endfor|endforeach|endif|endswitch|endwhile|enum|eval|exit|extends|final|finally|fn|for|foreach|function|global|goto|if|implements|include|include_once|instanceof|insteadof|interface|isset|list|match|namespace|new|or|print|private|protected|public|readonly|require|require_once|return|static|switch|throw|trait|try|unset|use|var|while|xor|yield|true|false|null)\b"),
            ("number", r"\b(?:0x[0-9a-fA-F]+|\d+\.?\d*(?:[eE][+-]?\d+)?)\b"),
            ("function", r"\$?[a-zA-Z_][a-zA-Z0-9_]*(?=\s*\()"),
        ],
    },
    "ruby": {
        "extensions": [".rb", ".rake", ".gemspec"],
        "filenames": ["Gemfile", "Rakefile", "Vagrantfile"],
        "keywords": [
            "BEGIN", "END", "alias", "and", "begin", "break", "case", "class",
            "def", "defined?", "do", "else", "elsif", "end", "ensure", "false",
            "for", "if", "in", "module", "next", "nil", "not", "or", "redo",
            "rescue", "retry", "return", "self", "super", "then", "true",
            "undef", "unless", "until", "when", "while", "yield", "require",
            "require_relative", "include", "extend", "attr_reader", "attr_writer",
            "attr_accessor",
        ],
        "indent": {"size": 2, "increase": r"\b(?:def|class|module|if|unless|case|while|until|for|begin|do)\b.*$", "decrease": r"^\s*(?:end|else|elsif|rescue|ensure|when)\b"},
        "rules": [
            ("comment", r"#.*"),
            ("string", r"\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*'"),
            ("keyword", r"\b(?:BEGIN|END|alias|and|begin|break|case|class|def|defined\?|do|else|elsif|end|ensure|false|for|if|in|module|next|nil|not|or|redo|rescue|retry|return|self|super|then|true|undef|unless|until|when|while|yield|require|require_relative|include|extend|attr_reader|attr_writer|attr_accessor)\b"),
            ("number", r"\b(?:0x[0-9a-fA-F]+|\d+\.?\d*(?:[eE][+-]?\d+)?)\b"),
            ("function", r"\b[a-zA-Z_][a-zA-Z0-9_!?]*(?=\s*[\(\{]|\s+[^=\s])"),
        ],
    },
    "swift": {
        "extensions": [".swift"],
        "keywords": [
            "associatedtype", "class", "deinit", "enum", "extension", "fileprivate",
            "func", "import", "init", "inout", "internal", "let", "open",
            "operator", "private", "protocol", "public", "rethrows", "static",
            "struct", "subscript", "typealias", "var", "break", "case",
            "continue", "default", "defer", "do", "else", "fallthrough", "for",
            "guard", "if", "in", "repeat", "return", "switch", "where", "while",
            "as", "catch", "false", "is", "nil", "super", "self", "Self",
            "throw", "throws", "true", "try", "await", "async",
        ],
        "indent": {"size": 4, "increase": r"\{\s*$", "decrease": r"\}"},
        "rules": [
            ("comment", r"//.*|/\*.*?\*/"),
            ("string", r'"""[\s\S]*?"""|"(?:[^"\\]|\\.)*"'),
            ("keyword", r"\b(?:associatedtype|class|deinit|enum|extension|fileprivate|func|import|init|inout|internal|let|open|operator|private|protocol|public|rethrows|static|struct|subscript|typealias|var|break|case|continue|default|defer|do|else|fallthrough|for|guard|if|in|repeat|return|switch|where|while|as|catch|false|is|nil|super|self|Self|throw|throws|true|try|await|async)\b"),
            ("type", r"\b(?:Int|Double|Float|Bool|String|Array|Dictionary|Optional|Set|Any|Void)\b"),
            ("number", r"\b(?:0x[0-9a-fA-F]+|\d+\.?\d*(?:[eE][+-]?\d+)?)\b"),
            ("function", r"\b[a-zA-Z_][a-zA-Z0-9_]*(?=\s*\()"),
        ],
    },
    "csharp": {
        "extensions": [".cs"],
        "keywords": [
            "abstract", "as", "base", "bool", "break", "byte", "case", "catch",
            "char", "checked", "class", "const", "continue", "decimal", "default",
            "delegate", "do", "double", "else", "enum", "event", "explicit",
            "extern", "false", "finally", "fixed", "float", "for", "foreach",
            "goto", "if", "implicit", "in", "int", "interface", "internal", "is",
            "lock", "long", "namespace", "new", "null", "object", "operator",
            "out", "override", "params", "private", "protected", "public",
            "readonly", "ref", "return", "sbyte", "sealed", "short", "sizeof",
            "stackalloc", "static", "string", "struct", "switch", "this",
            "throw", "true", "try", "typeof", "uint", "ulong", "unchecked",
            "unsafe", "ushort", "using", "virtual", "void", "volatile", "while",
            "var", "record", "async", "await",
        ],
        "indent": {"size": 4, "increase": r"\{\s*$", "decrease": r"\}"},
        "rules": [
            ("comment", r"//.*|/\*.*?\*/"),
            ("string", r"@\"(?:[^\"]|\"\")*\"|\"(?:[^\"\\]|\\.)*\""),
            ("keyword", r"\b(?:abstract|as|base|bool|break|byte|case|catch|char|checked|class|const|continue|decimal|default|delegate|do|double|else|enum|event|explicit|extern|false|finally|fixed|float|for|foreach|goto|if|implicit|in|int|interface|internal|is|lock|long|namespace|new|null|object|operator|out|override|params|private|protected|public|readonly|ref|return|sbyte|sealed|short|sizeof|stackalloc|static|string|struct|switch|this|throw|true|try|typeof|uint|ulong|unchecked|unsafe|ushort|using|virtual|void|volatile|while|var|record|async|await)\b"),
            ("type", r"\b(?:Boolean|Byte|Char|Decimal|Double|Int16|Int32|Int64|Object|SByte|Single|String|UInt16|UInt32|UInt64|Void|Task|List|Dictionary)\b"),
            ("number", r"\b(?:0x[0-9a-fA-F]+|\d+\.?\d*(?:[eE][+-]?\d+)?[fFdDmMuUlL]*)\b"),
            ("function", r"\b[a-zA-Z_][a-zA-Z0-9_]*(?=\s*[<(])"),
        ],
    },
}
EXTRA_LANGUAGES.update({
    "fsharp": {
        "extensions": [".fs", ".fsi", ".fsx"],
        "keywords": [
            "abstract", "and", "as", "assert", "base", "begin", "class",
            "default", "delegate", "do", "done", "downcast", "downto", "elif",
            "else", "end", "exception", "extern", "false", "finally", "for",
            "fun", "function", "global", "if", "in", "inherit", "inline",
            "interface", "internal", "lazy", "let", "match", "member", "module",
            "mutable", "namespace", "new", "not", "null", "of", "open", "or",
            "override", "private", "public", "rec", "return", "select",
            "static", "struct", "then", "to", "true", "try", "type", "upcast",
            "use", "val", "void", "when", "while", "with", "yield",
        ],
        "indent": {"size": 4},
        "rules": [
            ("comment", r"//.*|\(\*.*?\*\)"),
            ("string", r'"""[\s\S]*?"""|"(?:[^"\\]|\\.)*"'),
            ("keyword", r"\b(?:abstract|and|as|assert|base|begin|class|default|delegate|do|done|downcast|downto|elif|else|end|exception|extern|false|finally|for|fun|function|global|if|in|inherit|inline|interface|internal|lazy|let|match|member|module|mutable|namespace|new|not|null|of|open|or|override|private|public|rec|return|select|static|struct|then|to|true|try|type|upcast|use|val|void|when|while|with|yield)\b"),
            ("type", r"\b(?:int|float|bool|string|char|unit|list|array|option|map|seq)\b"),
            ("number", r"\b(?:0x[0-9a-fA-F]+|\d+\.?\d*(?:[eE][+-]?\d+)?)\b"),
            ("function", r"\b[a-zA-Z_][a-zA-Z0-9_']*(?=\s+)"),
        ],
    },
    "scala": {
        "extensions": [".scala", ".sc"],
        "keywords": [
            "abstract", "case", "catch", "class", "def", "do", "else", "extends",
            "false", "final", "finally", "for", "forSome", "if", "implicit",
            "import", "lazy", "match", "new", "null", "object", "override",
            "package", "private", "protected", "return", "sealed", "super",
            "this", "throw", "trait", "try", "true", "type", "val", "var",
            "while", "with", "yield", "given", "enum", "using", "end",
        ],
        "indent": {"size": 2, "increase": r"\{\s*$", "decrease": r"\}"},
        "rules": [
            ("comment", r"//.*|/\*.*?\*/"),
            ("string", r'"""[\s\S]*?"""|"(?:[^"\\]|\\.)*"'),
            ("keyword", r"\b(?:abstract|case|catch|class|def|do|else|extends|false|final|finally|for|forSome|if|implicit|import|lazy|match|new|null|object|override|package|private|protected|return|sealed|super|this|throw|trait|try|true|type|val|var|while|with|yield|given|enum|using|end)\b"),
            ("type", r"\b(?:Int|Long|Short|Byte|Double|Float|Boolean|Char|String|Unit|Any|Nothing|Option|List|Seq|Map|Set)\b"),
            ("number", r"\b(?:0x[0-9a-fA-F]+|\d+\.?\d*(?:[eE][+-]?\d+)?[fFdDlL]*)\b"),
            ("function", r"\b[a-zA-Z_][a-zA-Z0-9_]*(?=\s*\()"),
        ],
    },
    "lua": {
        "extensions": [".lua"],
        "keywords": [
            "and", "break", "do", "else", "elseif", "end", "false", "for",
            "function", "goto", "if", "in", "local", "nil", "not", "or",
            "repeat", "return", "then", "true", "until", "while",
        ],
        "indent": {"size": 2, "increase": r"\b(?:function|then|do|repeat)\b|{\s*$", "decrease": r"^\s*(?:end|else|elseif|until)\b|^\s*\}"},
        "rules": [
            ("comment", r"--\[\[[\s\S]*?\]\]|--.*"),
            ("string", r"\[\[[\s\S]*?\]\]|\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*'"),
            ("keyword", r"\b(?:and|break|do|else|elseif|end|false|for|function|goto|if|in|local|nil|not|or|repeat|return|then|true|until|while)\b"),
            ("number", r"\b(?:0x[0-9a-fA-F]+|\d+\.?\d*(?:[eE][+-]?\d+)?)\b"),
            ("function", r"\b[a-zA-Z_][a-zA-Z0-9_]*(?=\s*\()"),
        ],
    },
    "perl": {
        "extensions": [".pl", ".pm", ".t"],
        "keywords": [
            "if", "elsif", "else", "unless", "while", "until", "for", "foreach",
            "do", "next", "last", "redo", "return", "sub", "my", "our", "local",
            "use", "require", "package", "no", "given", "when", "default",
            "print", "say", "die", "warn", "undef", "defined",
        ],
        "indent": {"size": 4, "increase": r"\{\s*$", "decrease": r"\}"},
        "rules": [
            ("comment", r"#.*"),
            ("string", r"\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*'"),
            ("keyword", r"\b(?:if|elsif|else|unless|while|until|for|foreach|do|next|last|redo|return|sub|my|our|local|use|require|package|no|given|when|default|print|say|die|warn|undef|defined)\b"),
            ("number", r"\b(?:0x[0-9a-fA-F]+|\d+\.?\d*(?:[eE][+-]?\d+)?)\b"),
            ("function", r"\b[a-zA-Z_][a-zA-Z0-9_]*(?=\s*\()"),
        ],
    },
    "r": {
        "extensions": [".r", ".R"],
        "keywords": [
            "if", "else", "repeat", "while", "function", "for", "in", "next",
            "break", "TRUE", "FALSE", "NULL", "Inf", "NaN", "NA", "return",
            "library", "require", "source",
        ],
        "indent": {"size": 2, "increase": r"\{\s*$", "decrease": r"\}"},
        "rules": [
            ("comment", r"#.*"),
            ("string", r"\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*'"),
            ("keyword", r"\b(?:if|else|repeat|while|function|for|in|next|break|TRUE|FALSE|NULL|Inf|NaN|NA|return|library|require|source)\b"),
            ("number", r"\b(?:0x[0-9a-fA-F]+|\d+\.?\d*(?:[eE][+-]?\d+)?L?)\b"),
            ("function", r"\b[a-zA-Z_.][a-zA-Z0-9_.]*(?=\s*\()"),
        ],
    },
    "julia": {
        "extensions": [".jl"],
        "keywords": [
            "baremodule", "begin", "break", "catch", "const", "continue", "do",
            "else", "elseif", "end", "export", "false", "finally", "for",
            "function", "global", "if", "import", "let", "local", "macro",
            "module", "quote", "return", "struct", "true", "try", "using",
            "while", "mutable", "where", "abstract", "primitive", "type",
        ],
        "indent": {"size": 4, "increase": r"\b(?:function|if|for|while|begin|struct|module|macro|let|do|try)\b.*$", "decrease": r"^\s*(?:end|else|elseif|catch|finally)\b"},
        "rules": [
            ("comment", r"#=.*?=#|#.*"),
            ("string", r'"""[\s\S]*?"""|"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\''),
            ("keyword", r"\b(?:baremodule|begin|break|catch|const|continue|do|else|elseif|end|export|false|finally|for|function|global|if|import|let|local|macro|module|quote|return|struct|true|try|using|while|mutable|where|abstract|primitive|type)\b"),
            ("number", r"\b(?:0x[0-9a-fA-F_]+|0b[01_]+|\d[\d_]*\.?[\d_]*(?:[eE][+-]?\d+)?)\b"),
            ("function", r"\b[a-zA-Z_][a-zA-Z0-9_!]*(?=\s*\()"),
        ],
    },
    "zig": {
        "extensions": [".zig"],
        "keywords": [
            "addrspace", "align", "allowzero", "and", "anyframe", "anytype",
            "asm", "async", "await", "break", "catch", "comptime", "const",
            "continue", "defer", "else", "enum", "errdefer", "error", "export",
            "extern", "fn", "for", "if", "inline", "linksection", "noalias",
            "nosuspend", "opaque", "or", "orelse", "packed", "pub", "resume",
            "return", "struct", "suspend", "switch", "test", "threadlocal",
            "try", "union", "unreachable", "usingnamespace", "var", "volatile",
            "while", "true", "false", "null", "undefined",
        ],
        "indent": {"size": 4, "increase": r"\{\s*$", "decrease": r"\}"},
        "rules": [
            ("comment", r"//.*"),
            ("string", r'"(?:[^"\\]|\\.)*"'),
            ("keyword", r"\b(?:addrspace|align|allowzero|and|anyframe|anytype|asm|async|await|break|catch|comptime|const|continue|defer|else|enum|errdefer|error|export|extern|fn|for|if|inline|linksection|noalias|nosuspend|opaque|or|orelse|packed|pub|resume|return|struct|suspend|switch|test|threadlocal|try|union|unreachable|usingnamespace|var|volatile|while|true|false|null|undefined)\b"),
            ("type", r"\b(?:i8|u8|i16|u16|i32|u32|i64|u64|i128|u128|isize|usize|f16|f32|f64|bool|void|noreturn|type|anyerror)\b"),
            ("number", r"\b(?:0x[0-9a-fA-F_]+|0b[01_]+|0o[0-7_]+|\d[\d_]*\.?[\d_]*(?:[eE][+-]?\d+)?)\b"),
            ("function", r"\b[a-zA-Z_][a-zA-Z0-9_]*(?=\s*\()"),
        ],
    },
    "nim": {
        "extensions": [".nim"],
        "keywords": [
            "addr", "and", "as", "asm", "bind", "block", "break", "case",
            "cast", "concept", "const", "continue", "converter", "defer",
            "discard", "distinct", "div", "do", "elif", "else", "end", "enum",
            "except", "export", "finally", "for", "from", "func", "if",
            "import", "in", "include", "interface", "is", "isnot", "iterator",
            "let", "macro", "method", "mixin", "mod", "nil", "not", "notin",
            "object", "of", "or", "out", "proc", "ptr", "raise", "ref",
            "return", "shl", "shr", "static", "template", "try", "tuple",
            "type", "using", "var", "when", "while", "xor", "yield", "true",
            "false",
        ],
        "indent": {"size": 2, "increase": r":\s*$"},
        "rules": [
            ("comment", r"#.*"),
            ("string", r'"""[\s\S]*?"""|"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\''),
            ("keyword", r"\b(?:addr|and|as|asm|bind|block|break|case|cast|concept|const|continue|converter|defer|discard|distinct|div|do|elif|else|end|enum|except|export|finally|for|from|func|if|import|in|include|interface|is|isnot|iterator|let|macro|method|mixin|mod|nil|not|notin|object|of|or|out|proc|ptr|raise|ref|return|shl|shr|static|template|try|tuple|type|using|var|when|while|xor|yield|true|false)\b"),
            ("number", r"\b(?:0x[0-9a-fA-F_]+|0b[01_]+|0o[0-7_]+|\d[\d_]*\.?[\d_]*(?:[eE][+-]?\d+)?)\b"),
            ("function", r"\b[a-zA-Z_][a-zA-Z0-9_]*(?=\s*\()"),
        ],
    },
})
EXTRA_LANGUAGES.update({
    "haskell": {
        "extensions": [".hs", ".lhs"],
        "keywords": [
            "case", "class", "data", "default", "deriving", "do", "else",
            "foreign", "if", "import", "in", "infix", "infixl", "infixr",
            "instance", "let", "module", "newtype", "of", "then", "type",
            "where", "forall", "mdo", "proc", "rec",
        ],
        "indent": {"size": 4},
        "rules": [
            ("comment", r"--.*|{-.*?-}"),
            ("string", r'"(?:[^"\\]|\\.)*"'),
            ("keyword", r"\b(?:case|class|data|default|deriving|do|else|foreign|if|import|in|infix|infixl|infixr|instance|let|module|newtype|of|then|type|where|forall|mdo|proc|rec)\b"),
            ("type", r"\b(?:Int|Integer|Double|Float|Bool|Char|String|Maybe|Either|IO|Ordering)\b"),
            ("number", r"\b(?:0x[0-9a-fA-F]+|\d+\.?\d*(?:[eE][+-]?\d+)?)\b"),
            ("function", r"\b[a-z][a-zA-Z0-9_']*(?=\s+)"),
        ],
    },
    "elixir": {
        "extensions": [".ex", ".exs"],
        "keywords": [
            "after", "and", "case", "catch", "cond", "def", "defmacro",
            "defmodule", "defp", "defprotocol", "defstruct", "do", "else",
            "end", "fn", "for", "if", "import", "in", "not", "or", "quote",
            "raise", "require", "rescue", "try", "unless", "unquote", "use",
            "when", "while", "with", "true", "false", "nil",
        ],
        "indent": {"size": 2, "increase": r"\b(?:do|fn|def|defmodule|defp|if|case|cond|try|for|with)\b.*$", "decrease": r"^\s*end\b"},
        "rules": [
            ("comment", r"#.*"),
            ("string", r'"""[\s\S]*?"""|"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\''),
            ("keyword", r"\b(?:after|and|case|catch|cond|def|defmacro|defmodule|defp|defprotocol|defstruct|do|else|end|fn|for|if|import|in|not|or|quote|raise|require|rescue|try|unless|unquote|use|when|while|with|true|false|nil)\b"),
            ("number", r"\b(?:0x[0-9a-fA-F]+|\d+\.?\d*(?:[eE][+-]?\d+)?)\b"),
            ("function", r"\b[a-zA-Z_][a-zA-Z0-9_?!]*(?=\s*\()"),
        ],
    },
    "erlang": {
        "extensions": [".erl", ".hrl"],
        "keywords": [
            "after", "begin", "case", "catch", "cond", "div", "end", "fun",
            "if", "receive", "rem", "try", "when", "and", "or", "not", "xor",
            "module", "export", "import", "record", "define", "include",
            "true", "false",
        ],
        "indent": {"size": 4, "increase": r"->\s*$", "decrease": r"^\s*end\b|^\s*\."},
        "rules": [
            ("comment", r"%.*"),
            ("string", r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\''),
            ("keyword", r"\b(?:after|begin|case|catch|cond|div|end|fun|if|receive|rem|try|when|and|or|not|xor|module|export|import|record|define|include|true|false)\b"),
            ("number", r"\b(?:16#[0-9a-fA-F]+|\d+\.?\d*(?:[eE][+-]?\d+)?)\b"),
            ("function", r"\b[a-z][a-zA-Z0-9_@]*(?=\s*\()"),
        ],
    },
    "ocaml": {
        "extensions": [".ml", ".mli"],
        "keywords": [
            "and", "as", "assert", "begin", "class", "constraint", "do",
            "done", "downto", "else", "end", "exception", "external", "false",
            "for", "fun", "function", "functor", "if", "in", "include",
            "inherit", "initializer", "lazy", "let", "match", "method",
            "module", "mutable", "new", "nonrec", "object", "of", "open",
            "or", "private", "rec", "sig", "struct", "then", "to", "true",
            "try", "type", "val", "virtual", "when", "while", "with",
        ],
        "indent": {"size": 2, "increase": r"\b(?:begin|sig|struct|object|fun|function)\b.*$", "decrease": r"^\s*end\b"},
        "rules": [
            ("comment", r"\(\*.*?\*\)"),
            ("string", r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\''),
            ("keyword", r"\b(?:and|as|assert|begin|class|constraint|do|done|downto|else|end|exception|external|false|for|fun|function|functor|if|in|include|inherit|initializer|lazy|let|match|method|module|mutable|new|nonrec|object|of|open|or|private|rec|sig|struct|then|to|true|try|type|val|virtual|when|while|with)\b"),
            ("type", r"\b(?:int|float|bool|char|string|unit|list|array|option)\b"),
            ("number", r"\b(?:0x[0-9a-fA-F]+|\d+\.?\d*(?:[eE][+-]?\d+)?)\b"),
            ("function", r"\b[a-z][a-zA-Z0-9_']*(?=\s+)"),
        ],
    },
    "groovy": {
        "extensions": [".groovy", ".gvy", ".gradle"],
        "filenames": ["Jenkinsfile"],
        "keywords": [
            "as", "assert", "break", "case", "catch", "class", "const",
            "continue", "def", "default", "do", "else", "enum", "extends",
            "false", "finally", "for", "if", "implements", "import", "in",
            "instanceof", "interface", "new", "null", "package", "return",
            "super", "switch", "this", "throw", "trait", "true", "try",
            "while", "var",
        ],
        "indent": {"size": 4, "increase": r"\{\s*$", "decrease": r"\}"},
        "rules": [
            ("comment", r"//.*|/\*.*?\*/"),
            ("string", r'"""[\s\S]*?"""|\'\'\'[\s\S]*?\'\'\'|"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\''),
            ("keyword", r"\b(?:as|assert|break|case|catch|class|const|continue|def|default|do|else|enum|extends|false|finally|for|if|implements|import|in|instanceof|interface|new|null|package|return|super|switch|this|throw|trait|true|try|while|var)\b"),
            ("number", r"\b(?:0x[0-9a-fA-F]+|\d+\.?\d*(?:[eE][+-]?\d+)?[fFdDgG]?)\b"),
            ("function", r"\b[a-zA-Z_][a-zA-Z0-9_]*(?=\s*\()"),
        ],
    },
    "solidity": {
        "extensions": [".sol"],
        "keywords": [
            "pragma", "solidity", "contract", "interface", "library", "using",
            "is", "constructor", "function", "modifier", "event", "struct",
            "enum", "mapping", "public", "private", "internal", "external",
            "view", "pure", "payable", "virtual", "override", "returns",
            "return", "if", "else", "for", "while", "do", "break", "continue",
            "require", "assert", "revert", "emit", "new", "delete", "this",
            "immutable", "constant", "memory", "storage", "calldata",
        ],
        "indent": {"size": 4, "increase": r"\{\s*$", "decrease": r"\}"},
        "rules": [
            ("comment", r"//.*|/\*.*?\*/"),
            ("string", r'"""[\s\S]*?"""|"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\''),
            ("keyword", r"\b(?:pragma|solidity|contract|interface|library|using|is|constructor|function|modifier|event|struct|enum|mapping|public|private|internal|external|view|pure|payable|virtual|override|returns|return|if|else|for|while|do|break|continue|require|assert|revert|emit|new|delete|this|immutable|constant|memory|storage|calldata)\b"),
            ("type", r"\b(?:address|bool|string|bytes|byte|int|uint|fixed|ufixed)\d*\b"),
            ("number", r"\b(?:0x[0-9a-fA-F]+|\d+\.?\d*(?:[eE][+-]?\d+)?)\b"),
            ("function", r"\b[a-zA-Z_][a-zA-Z0-9_]*(?=\s*\()"),
        ],
    },
})
EXTRA_LANGUAGES.update({
    "assembly": {
        "extensions": [".asm", ".s", ".S"],
        "keywords": [
            "mov", "lea", "push", "pop", "add", "sub", "mul", "div", "cmp",
            "test", "jmp", "je", "jne", "call", "ret", "nop", "xor", "and",
            "or", "not", "shl", "shr", "inc", "dec", "nop", "section", "global",
            "extern", "db", "dw", "dd", "dq", "byte", "word", "dword", "qword",
        ],
        "indent": {"size": 4},
        "rules": [
            ("comment", r";.*|#.*"),
            ("string", r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\''),
            ("keyword", r"\b(?:mov|lea|push|pop|add|sub|mul|div|cmp|test|jmp|je|jne|call|ret|nop|xor|and|or|not|shl|shr|inc|dec|section|global|extern|db|dw|dd|dq|byte|word|dword|qword)\b"),
            ("number", r"\b(?:0x[0-9a-fA-F]+|0b[01]+|\d+\.?\d*)\b"),
            ("function", r"^\s*[a-zA-Z_][a-zA-Z0-9_]*:"),
        ],
    },
    "powershell": {
        "extensions": [".ps1", ".psm1", ".psd1"],
        "keywords": [
            "function", "param", "begin", "process", "end", "if", "elseif",
            "else", "switch", "foreach", "for", "while", "do", "until", "break",
            "continue", "return", "throw", "try", "catch", "finally", "exit",
            "class", "enum", "using", "namespace", "import", "export", "filter",
            "trap", "in", "when", "default",
        ],
        "indent": {"size": 4, "increase": r"\{\s*$", "decrease": r"\}"},
        "rules": [
            ("comment", r"#.*|<#.*?#>"),
            ("string", r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\''),
            ("keyword", r"(?i:\b(?:function|param|begin|process|end|if|elseif|else|switch|foreach|for|while|do|until|break|continue|return|throw|try|catch|finally|exit|class|enum|using|namespace|import|export|filter|trap|in|when|default)\b)"),
            ("property", r"\$[a-zA-Z_][a-zA-Z0-9_]*"),
            ("number", r"\b(?:0x[0-9a-fA-F]+|\d+\.?\d*)\b"),
            ("function", r"\b[a-zA-Z_][a-zA-Z0-9_-]*(?=\s*\()"),
        ],
    },
    "fish": {
        "extensions": [".fish"],
        "keywords": [
            "if", "else", "elseif", "end", "for", "while", "function",
            "switch", "case", "break", "continue", "return", "and", "or",
            "not", "set", "set_color", "test", "source", "contains", "count",
            "begin", "builtin", "command", "time", "exec", "exit", "read",
        ],
        "indent": {"size": 4, "increase": r"\b(?:if|else|elseif|for|while|function|switch|case|begin)\b.*$", "decrease": r"^\s*end\b"},
        "rules": [
            ("comment", r"#.*"),
            ("string", r'"(?:[^"\\]|\\.)*"|\'[^\']*\''),
            ("keyword", r"\b(?:if|else|elseif|end|for|while|function|switch|case|break|continue|return|and|or|not|set|set_color|test|source|contains|count|begin|builtin|command|time|exec|exit|read)\b"),
            ("property", r"\$[a-zA-Z_][a-zA-Z0-9_]*"),
            ("number", r"\b\d+\.?\d*\b"),
            ("function", r"\b[a-zA-Z_][a-zA-Z0-9_-]*(?=\s*\()"),
        ],
    },
    "batch": {
        "extensions": [".bat", ".cmd"],
        "keywords": [
            "echo", "set", "if", "else", "for", "in", "do", "goto", "call",
            "exit", "rem", "pause", "shift", "cd", "dir", "copy", "move",
            "del", "mkdir", "rmdir", "start", "title", "errorlevel",
            "exist", "defined", "not", "equ", "neq", "lss", "leq", "gtr",
            "geq", "pushd", "popd", "setlocal", "endlocal",
        ],
        "indent": {"size": 4},
        "rules": [
            ("comment", r"(?i:(?:::|rem\b).*)"),
            ("string", r'"(?:[^"\\]|\\.)*"'),
            ("keyword", r"(?i:\b(?:echo|set|if|else|for|in|do|goto|call|exit|rem|pause|shift|cd|dir|copy|move|del|mkdir|rmdir|start|title|errorlevel|exist|defined|not|equ|neq|lss|leq|gtr|geq|pushd|popd|setlocal|endlocal)\b)"),
            ("number", r"\b\d+\.?\d*\b"),
            ("function", r"(?i:^:[a-zA-Z_][a-zA-Z0-9_]*)"),
        ],
    },
    "vue": {
        "extensions": [".vue"],
        "keywords": [
            "template", "script", "style", "setup", "export", "default",
            "import", "from", "const", "let", "var", "function", "return",
            "if", "else", "for", "while", "class", "new", "this", "async",
            "await", "props", "emit", "computed", "watch", "mounted",
            "ref", "reactive", "v-if", "v-else", "v-for", "v-model", "v-bind",
            "v-on", "v-show", "v-slot",
        ],
        "indent": {"size": 2, "increase": r"<(?:template|script|style)[^>]*>\s*$|\{\s*$", "decrease": r"</(?:template|script|style)>|^\s*\}"},
        "rules": [
            ("comment", r"<!--.*?-->|//.*|/\*.*?\*/"),
            ("tag", r"</?[a-zA-Z][a-zA-Z0-9-]*|/?>"),
            ("attribute", r"\b[v:@][a-zA-Z-]+|\b[a-zA-Z-]+(?==)"),
            ("string", r"\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*'"),
            ("keyword", r"\b(?:template|script|style|setup|export|default|import|from|const|let|var|function|return|if|else|for|while|class|new|this|async|await|props|emit|computed|watch|mounted|ref|reactive)\b"),
            ("number", r"\b\d+\.?\d*\b"),
            ("function", r"\b[a-zA-Z_$][a-zA-Z0-9_$]*(?=\s*\()"),
        ],
    },
    "svelte": {
        "extensions": [".svelte"],
        "keywords": [
            "script", "style", "export", "import", "from", "let", "const",
            "function", "return", "if", "else", "each", "await", "then",
            "catch", "on:", "bind:", "class:", "use:", "transition:", "in:",
            "out:", "store", "writable", "readable", "derived", "get", "set",
        ],
        "indent": {"size": 2, "increase": r"<(?:script|style)[^>]*>\s*$|\{\s*$|#(?:if|each|await)\b.*$", "decrease": r"</(?:script|style)>|^\s*\}|^[:]*/(?:if|each|await)"},
        "rules": [
            ("comment", r"<!--.*?-->|//.*|/\*.*?\*/"),
            ("tag", r"</?[a-zA-Z][a-zA-Z0-9-]*|/?>"),
            ("attribute", r"\b(?:on|bind|class|use|transition|in|out):[a-zA-Z-]+|\b[a-zA-Z-]+(?==)"),
            ("string", r"\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*'"),
            ("keyword", r"\b(?:script|style|export|import|from|let|const|function|return|if|else|each|await|then|catch|store|writable|readable|derived|get|set)\b"),
            ("number", r"\b\d+\.?\d*\b"),
            ("function", r"\b[a-zA-Z_$][a-zA-Z0-9_$]*(?=\s*\()"),
        ],
    },
})
EXTRA_LANGUAGES.update({
    "astro": {
        "extensions": [".astro"],
        "keywords": [
            "---", "frontmatter", "import", "export", "from", "const", "let",
            "var", "function", "return", "if", "else", "for", "await", "async",
            "class", "new", "this", "Props", "Astro", "slot", "fragment",
            "set:", "define:", "is:inline", "client:load", "client:visible",
        ],
        "indent": {"size": 2, "increase": r"<[a-zA-Z][^>]*>\s*$|\{\s*$|^---\s*$", "decrease": r"</[a-zA-Z][^>]*>|^\s*\}|^---\s*$"},
        "rules": [
            ("comment", r"<!--.*?-->|//.*|/\*.*?\*/"),
            ("tag", r"</?[a-zA-Z][a-zA-Z0-9-]*|/?>"),
            ("attribute", r"\b(?:set|define|is|client):[a-zA-Z-]+|\b[a-zA-Z-]+(?==)"),
            ("string", r"\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*'"),
            ("keyword", r"---|\b(?:frontmatter|import|export|from|const|let|var|function|return|if|else|for|await|async|class|new|this|Props|Astro|slot|fragment)\b"),
            ("number", r"\b\d+\.?\d*\b"),
            ("function", r"\b[a-zA-Z_$][a-zA-Z0-9_$]*(?=\s*\()"),
        ],
    },
    "graphql": {
        "extensions": [".graphql", ".gql"],
        "keywords": [
            "query", "mutation", "subscription", "fragment", "on", "schema",
            "type", "interface", "union", "enum", "input", "scalar", "directive",
            "extend", "implements", "true", "false", "null", "variable",
        ],
        "indent": {"size": 2, "increase": r"\{\s*$", "decrease": r"\}"},
        "rules": [
            ("comment", r"#.*"),
            ("string", r'"""[\s\S]*?"""|"(?:[^"\\]|\\.)*"'),
            ("keyword", r"\b(?:query|mutation|subscription|fragment|on|schema|type|interface|union|enum|input|scalar|directive|extend|implements|true|false|null|variable)\b"),
            ("property", r"\$[a-zA-Z_][a-zA-Z0-9_]*"),
            ("number", r"-?\d+\.?\d*"),
            ("function", r"\b[a-zA-Z_][a-zA-Z0-9_]*(?=\s*\()"),
        ],
    },
    "toml": {
        "extensions": [".toml"],
        "filenames": ["Cargo.lock"],
        "keywords": ["true", "false"],
        "indent": {"size": 2},
        "rules": [
            ("comment", r"#.*"),
            ("string", r'"""[\s\S]*?"""|\'\'\'[\s\S]*?\'\'\'|"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\''),
            ("keyword", r"\b(?:true|false)\b"),
            ("number", r"\b(?:0x[0-9a-fA-F]+|0o[0-7]+|0b[01]+|\d+\.?\d*(?:[eE][+-]?\d+)?)\b"),
        ],
    },
    "ini": {
        "extensions": [".ini", ".cfg"],
        "filenames": [".editorconfig"],
        "keywords": ["true", "false", "yes", "no", "on", "off"],
        "indent": {"size": 4},
        "rules": [
            ("comment", r"[;#].*"),
            ("string", r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\''),
            ("keyword", r"\b(?:true|false|yes|no|on|off)\b"),
            ("tag", r"^\s*\[[^\]]+\]"),
            ("property", r"^\s*[a-zA-Z_][a-zA-Z0-9_.-]*(?=\s*[=:])"),
            ("number", r"\b\d+\.?\d*\b"),
        ],
    },
    "csv": {
        "extensions": [".csv", ".tsv"],
        "keywords": [],
        "indent": {"size": 4},
        "rules": [
            ("string", r'"(?:[^"]|"")*"'),
            ("property", r"^\s*[^,\t]+(?=[,\t])"),
            ("number", r"\b-?\d+\.?\d*\b"),
        ],
    },
    "jsonc": {
        "extensions": [".jsonc"],
        "filenames": ["tsconfig.json", "jsconfig.json"],
        "keywords": ["true", "false", "null"],
        "indent": {"size": 2, "increase": r"[\[\{]\s*$", "decrease": r"[\]\}]"},
        "rules": [
            ("comment", r"//.*|/\*.*?\*/"),
            ("keyword", r"\b(?:true|false|null)\b"),
            ("string", r'"(?:[^"\\]|\\.)*"'),
            ("number", r"-?\d+\.?\d*(?:[eE][+-]?\d+)?"),
        ],
    },
    "json5": {
        "extensions": [".json5"],
        "keywords": ["true", "false", "null", "Infinity", "NaN"],
        "indent": {"size": 2, "increase": r"[\[\{]\s*$", "decrease": r"[\]\}]"},
        "rules": [
            ("comment", r"//.*|/\*.*?\*/"),
            ("keyword", r"\b(?:true|false|null|Infinity|NaN)\b"),
            ("string", r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\''),
            ("property", r"\b[a-zA-Z_$][a-zA-Z0-9_$]*(?=\s*:)"),
            ("number", r"[+-]?(?:0x[0-9a-fA-F]+|\d+\.?\d*(?:[eE][+-]?\d+)?)"),
        ],
    },
})
EXTRA_LANGUAGES.update({
    "dockerfile": {
        "extensions": [".dockerfile"],
        "filenames": ["Dockerfile", "Containerfile"],
        "keywords": [
            "FROM", "RUN", "CMD", "LABEL", "MAINTAINER", "EXPOSE", "ENV",
            "ADD", "COPY", "ENTRYPOINT", "VOLUME", "USER", "WORKDIR",
            "ARG", "ONBUILD", "STOPSIGNAL", "HEALTHCHECK", "SHELL",
            "as", "true", "false", "null",
        ],
        "indent": {"size": 4},
        "rules": [
            ("comment", r"#.*"),
            ("string", r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\''),
            ("keyword", r"(?i:\b(?:FROM|RUN|CMD|LABEL|MAINTAINER|EXPOSE|ENV|ADD|COPY|ENTRYPOINT|VOLUME|USER|WORKDIR|ARG|ONBUILD|STOPSIGNAL|HEALTHCHECK|SHELL|as|true|false|null)\b)"),
            ("property", r"\$\{?[a-zA-Z_][a-zA-Z0-9_]*\}?"),
            ("number", r"\b\d+\.?\d*\b"),
        ],
    },
    "makefile": {
        "extensions": [".mk"],
        "filenames": ["Makefile", "GNUmakefile", "makefile"],
        "keywords": [
            "include", "-include", "sinclude", "export", "unexport",
            "override", "define", "endef", "ifdef", "ifndef", "ifeq",
            "ifneq", "else", "endif", "PHONY",
        ],
        "indent": {"size": 8},
        "rules": [
            ("comment", r"#.*"),
            ("string", r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\''),
            ("keyword", r"^\s*(?:include|-include|sinclude|export|unexport|override|define|endef|ifdef|ifndef|ifeq|ifneq|else|endif)\b|\.PHONY"),
            ("property", r"\$\(?:[a-zA-Z_][a-zA-Z0-9_]*\)|\\$[a-zA-Z_]"),
            ("function", r"^\s*[a-zA-Z_][a-zA-Z0-9_.-]*(?=\s*:)"),
        ],
    },
    "cmake": {
        "extensions": [".cmake"],
        "filenames": ["CMakeLists.txt"],
        "keywords": [
            "cmake_minimum_required", "project", "add_executable", "add_library",
            "target_link_libraries", "include_directories", "target_include_directories",
            "set", "option", "if", "elseif", "else", "endif", "foreach",
            "endforeach", "while", "endwhile", "function", "endfunction",
            "macro", "endmacro", "find_package", "enable_testing", "add_test",
            "install", "message", "return", "TRUE", "FALSE", "ON", "OFF",
        ],
        "indent": {"size": 2, "increase": r"\b(?:if|foreach|while|function|macro|else)\s*\(.*$", "decrease": r"^\s*(?:endif|endforeach|endwhile|endfunction|endmacro|else)\s*\("},
        "rules": [
            ("comment", r"#.*|#\[\[[\s\S]*?\]\]"),
            ("string", r'"(?:[^"\\]|\\.)*"'),
            ("keyword", r"\b(?:cmake_minimum_required|project|add_executable|add_library|target_link_libraries|include_directories|target_include_directories|set|option|if|elseif|else|endif|foreach|endforeach|while|endwhile|function|endfunction|macro|endmacro|find_package|enable_testing|add_test|install|message|return|TRUE|FALSE|ON|OFF)\b"),
            ("property", r"\$\{?[a-zA-Z_][a-zA-Z0-9_]*\}?"),
            ("number", r"\b\d+\.?\d*\b"),
            ("function", r"\b[a-zA-Z_][a-zA-Z0-9_]*(?=\s*\()"),
        ],
    },
    "terraform": {
        "extensions": [".tf", ".tfvars"],
        "keywords": [
            "terraform", "provider", "resource", "data", "variable", "output",
            "module", "locals", "required_providers", "source", "version",
            "true", "false", "null", "for", "if", "in", "each", "count",
            "depends_on", "lifecycle", "dynamic", "for_each", "type", "default",
            "description", "sensitive", "validation", "condition", "error_message",
        ],
        "indent": {"size": 2, "increase": r"\{\s*$", "decrease": r"\}"},
        "rules": [
            ("comment", r"#.*|//.*|/\*.*?\*/"),
            ("string", r'"(?:[^"\\]|\\.)*"|<<-?[A-Za-z_]+[\s\S]*?[A-Za-z_]+'),
            ("keyword", r"\b(?:terraform|provider|resource|data|variable|output|module|locals|required_providers|source|version|true|false|null|for|if|in|each|count|depends_on|lifecycle|dynamic|for_each|type|default|description|sensitive|validation|condition|error_message)\b"),
            ("type", r"\b(?:string|number|bool|list|map|set|object|tuple|any)\b"),
            ("number", r"-?\d+\.?\d*"),
            ("function", r"\b[a-zA-Z_][a-zA-Z0-9_]*(?=\s*\()"),
        ],
    },
    "latex": {
        "extensions": [".tex", ".sty", ".cls"],
        "keywords": [
            "documentclass", "usepackage", "begin", "end", "title", "author",
            "date", "maketitle", "section", "subsection", "subsubsection",
            "chapter", "paragraph", "label", "ref", "cite", "includegraphics",
            "caption", "centering", "textbf", "textit", "emph", "item",
            "hline", "hline", "newenvironment", "newcommand", "input", "include",
        ],
        "indent": {"size": 2, "increase": r"\\begin\{[^}]+\}", "decrease": r"\\end\{[^}]+\}"},
        "rules": [
            ("comment", r"(?<!\\)%.*"),
            ("string", r'"(?:[^"\\]|\\.)*"'),
            ("keyword", r"\\(?:documentclass|usepackage|begin|end|title|author|date|maketitle|section\*?|subsection\*?|subsubsection\*?|chapter\*?|paragraph|label|ref|cite|includegraphics|caption|centering|textbf|textit|emph|item|hline|newenvironment|newcommand|input|include)\b"),
            ("type", r"\\(?:usepackage)\{[a-zA-Z0-9]+\}"),
            ("number", r"\b\d+\.?\d*\b"),
            ("function", r"\\[a-zA-Z]+\*?(?=\{|\[)"),
        ],
    },
})


_C_COMMENT = r"//.*|/\*.*?\*/"
_ML_COMMENT = r"--.*|\{-.*?-\}"
_DOUBLE = r'"(?:[^"\\]|\\.)*"'
_QUOTED = _DOUBLE + r"|'(?:[^'\\]|\\.)*'"
_NUMBER = r"\b(?:0[xX][\da-fA-F_]+|\d[\d_]*(?:\.\d+)?(?:[eE][+-]?\d+)?[uUfF]?)\b"
_HDL_NUMBER = r"\b\d*'[sS]?[bBoOdDhH][\da-fA-F_xXzZ]+|" + _NUMBER
_CALL = r"\b[A-Za-z_]\w*(?=\s*\()"
_PARENS = (r"\([^()]*(?:\([^()]*\)[^()]*)*$", r"\)")
_LAYOUT = (r"(?:=|->|\b(?:of|let|then|else|where|do))$", r"\b(?:in|else)\b")
_VERILOG = "module endmodule input output inout wire reg assign always initial begin end if else case endcase default for while generate endgenerate parameter localparam posedge negedge function endfunction task endtask"
_HDL = (r"\bbegin\b(?:\s*:\s*\w+)?$|^\s*(?:module|interface|class|package)\b.*;$",
        r"\bend(?:module|interface|class|package|case|function|task)?\b")
_ML = "let rec and type module open include external exception switch if else for in while try catch as mutable private true false"
_SCHEME = "define lambda let let* letrec if cond else begin set! quote quasiquote and or case do define-syntax syntax-rules"


def _spec(extensions, keywords, types="", *, size=2, comment=_C_COMMENT,
          indent=(r"\{$", r"\}"), string=_QUOTED, insensitive=False,
          number=_NUMBER, extra=()):
    """Build completion and highlighting rules from the same vocabulary."""
    def words(items):
        choices = "|".join(map(re.escape, items))
        if insensitive:
            choices = f"(?i:{choices})"
        boundary = r"[\w!?*/-]" if indent == _PARENS else r"\w"
        return rf"(?<!{boundary})(?:{choices})(?!{boundary})"

    keys = keywords.split()
    rules = [("comment", comment), ("string", string), *extra, ("keyword", words(keys))]
    if types:
        rules.append(("type", words(types.split())))
    rules.extend([("number", number), ("function", _CALL)])
    return {
        "extensions": extensions.split(),
        "keywords": keys + types.split(),
        "indent": {"size": size, "increase": indent[0], "decrease": indent[1]},
        "rules": rules,
    }


EXTRA_LANGUAGES.update({
    "d": _spec(".d .di", "module import alias auto class struct interface enum template mixin "
               "immutable const shared static public private protected override this new return "
               "if else foreach foreach_reverse for while switch case break continue in out "
               "scope version unittest assert try catch throw true false null",
               "void bool byte int uint long float double char string size_t", size=4,
               comment=_C_COMMENT + r"|/\+.*?\+/"),
    "clojure": _spec(".clj .cljs .cljc .edn", "defn defn- def defmacro fn ns require import "
                     "let if when cond do loop recur for doseq try catch throw true false nil "
                     "and or not map reduce filter println", comment=r";.*", indent=_PARENS,
                     string=_DOUBLE, extra=[("type", r"::?[\w./!?-]+")]),
    "less": _spec(".less", "when and not true false important import media extend each "
                  "color background display width height margin padding border font-size",
                  extra=[("type", r"@[\w-]+|#[a-fA-F0-9]{3,8}\b")],
                  number=r"\b\d+(?:\.\d+)?(?:px|em|rem|%|vh|vw|s)?"),
    "gdscript": _spec(".gd .gdscript", "extends class_name class func var const enum signal "
                      "static export onready preload load await yield if elif else match for "
                      "while in is as pass return break continue self super true false null",
                      "int float bool String Array Dictionary Vector2 Vector3 Node Node2D",
                      size=4, comment=r"#.*", indent=(r":\s*(?:#.*)?$", r"(?:elif|else)\b")),
    "glsl": _spec(".glsl .vert .frag .geom .tesc .tese .comp .vsh .fsh",
                  "uniform varying attribute layout in out inout const precision highp mediump "
                  "lowp struct buffer flat smooth if else for while return discard true false "
                  "#version #extension #define #ifdef #ifndef #endif",
                  "void bool int uint float double vec2 vec3 vec4 ivec2 ivec3 ivec4 mat2 mat3 mat4 sampler2D",
                  size=4),
    "wgsl": _spec(".wgsl", "fn var let const override struct alias enable return if else "
                  "switch case default loop continuing for while break continue discard true false "
                  "vertex fragment compute group binding location builtin uniform storage",
                  "bool i32 u32 f32 f16 vec2 vec3 vec4 mat4x4 array sampler texture_2d", size=4),
    "protobuf": _spec(".proto", "syntax edition package import public weak option message enum "
                      "service rpc returns stream oneof repeated optional required reserved "
                      "extensions extend map true false",
                      "double float int32 int64 uint32 uint64 sint32 sint64 fixed32 fixed64 sfixed32 sfixed64 bool string bytes"),
    "prisma": _spec(".prisma", "model enum type datasource generator provider url relation "
                    "default id unique index map updatedAt autoincrement env true false null",
                    "String Boolean Int BigInt Float Decimal DateTime Json Bytes Unsupported", string=_DOUBLE),
    "haxe": _spec(".hx", "package import using class interface abstract enum typedef extends "
                  "implements public private static inline override function var final new this "
                  "return if else for in while switch case default try catch throw true false null",
                  "Int Float Bool String Array Void Dynamic Null", size=4),
    "vala": _spec(".vala .vapi", "using namespace class interface struct enum public private "
                  "protected static virtual override abstract signal delegate async yield owned "
                  "unowned weak var new this get set if else foreach in while return true false null",
                  "void bool int uint long double float char string Object", size=4),
    "crystal": _spec(".cr", "def end class module struct enum lib fun macro alias abstract "
                     "include extend require private protected if elsif else unless while until "
                     "case when do begin rescue ensure yield return self true false nil",
                     "Int32 Int64 Float64 String Bool Array Hash Nil", comment=r"#.*",
                     indent=(r"^\s*(?:def|class|module|struct|enum|lib|macro|if|unless|while|until|case|when|begin|else|elsif|rescue|ensure)\b|\bdo(?:\s*\|.*\|)?$",
                             r"(?:end|else|elsif|when|rescue|ensure)\b")),
    "awk": _spec(".awk .gawk .mawk", "BEGIN END BEGINFILE ENDFILE function if else for in "
                 "while do break continue return exit next nextfile delete print printf getline "
                 "NF NR FS OFS RS ORS FILENAME FNR sub gsub split match length", size=4,
                 comment=r"#.*", string=_DOUBLE, extra=[("type", r"\$\d+")]),
    "fortran": _spec(".f .for .ftn .f77 .f90 .f95 .f03 .f08 .f18",
                     "program module use implicit none contains subroutine function result "
                     "parameter intent in out inout allocatable allocate deallocate if then else "
                     "do while select case end return call print read write stop cycle exit",
                     "integer real complex logical character double precision", insensitive=True,
                     comment=r"!.*|^[cC*]\s.*",
                     indent=(r"(?i)^\s*(?:program|module|subroutine|function|do|select|else|contains)\b|\bthen$", r"(?i)(?:end\w*|else)\b")),
    "cobol": _spec(".cob .cbl .cpy .cobol", "IDENTIFICATION DIVISION PROGRAM-ID ENVIRONMENT "
                   "DATA WORKING-STORAGE SECTION PROCEDURE PIC PICTURE VALUE MOVE TO DISPLAY "
                   "ACCEPT PERFORM UNTIL IF ELSE END-IF END-PERFORM EVALUATE WHEN END-EVALUATE "
                   "COMPUTE ADD SUBTRACT CALL STOP RUN GOBACK", size=4, insensitive=True,
                   comment=r"\*>.*|^.{6}\*.*",
                   indent=(r"(?i)^\s*(?:IF|ELSE|EVALUATE|WHEN|PERFORM UNTIL)\b", r"(?i)(?:END-|ELSE\b)")),
    "pascal": _spec(".pas .pp .dpr .lpr", "program unit uses interface implementation begin "
                    "end var const type procedure function record class array of if then else "
                    "case for to downto do while repeat until try except finally true false nil",
                    "integer real boolean char string", insensitive=True, comment=r"//.*|\{.*?\}|\(\*.*?\*\)",
                    indent=(r"(?i)\b(?:begin|then|else|do|repeat|record|try|of)$", r"(?i)(?:end|else|until)\b")),
    "ada": _spec(".adb .ads .ada", "with use package body is procedure function return "
                 "begin end declare type subtype record array of constant in out if then elsif "
                 "else loop for while case when others null exception raise task private",
                 "Integer Boolean Float String Character", size=3, insensitive=True, comment=r"--.*",
                 indent=(r"(?i)\b(?:begin|is|then|else|declare|record|loop|exception)$|=>$", r"(?i)(?:end|else|elsif|when)\b")),
    "lisp": _spec(".lisp .lsp .cl .asd", "defun defvar defparameter defmacro defclass "
                  "defmethod defpackage in-package lambda let let* if cond when unless loop "
                  "progn quote setf setq and or not nil t car cdr cons list format",
                  insensitive=True, comment=r";.*|#\|.*?\|#", string=_DOUBLE, indent=_PARENS),
    "scheme": _spec(".scm .ss .sld", _SCHEME + " display newline import library",
                    comment=r";.*|#\|.*?\|#", string=_DOUBLE, indent=_PARENS),
    "racket": _spec(".rkt .rktl .rktd", _SCHEME + " lang require provide module struct "
                    "match for define/contract displayln", comment=r";.*|#\|.*?\|#",
                    string=_DOUBLE, indent=_PARENS),
    "elm": _spec(".elm", "module exposing import as type alias port if then else case of let in "
                 "infix True False", "Int Float Bool String Char List Maybe Result",
                 size=4, comment=_ML_COMMENT, indent=_LAYOUT),
    "purescript": _spec(".purs", "module where import hiding as data newtype type class "
                        "instance derive foreign forall if then else case of let in do ado true false",
                        "Int Number String Boolean Array Unit", comment=_ML_COMMENT, indent=_LAYOUT),
    "reasonml": _spec(".re .rei", _ML + " fun function match with pub",
                      "int float string bool char unit list array option"),
    "rescript": _spec(".res .resi", _ML + " async await assert",
                      "int float string bool unit array option result"),
    "nix": _spec(".nix", "let in inherit rec with assert if then else or true false null "
                 "import builtins throw", comment=r"#.*|/\*.*?\*/",
                 indent=(r"[\[{]$|\blet$", r"[\]}]|in\b")),
    "dhall": _spec(".dhall", "let in if then else forall assert merge missing toMap "
                   "as using with True False", "Type Kind Bool Natural Integer Double Text List Optional Some None",
                   comment=_ML_COMMENT, indent=(r"[={\[]$|(?:->|then|else)$", r"[\]}]|in\b")),
    "vhdl": _spec(".vhd .vhdl", "library use entity is port generic in out inout architecture "
                  "of signal variable constant component process begin end if then elsif else "
                  "case when others loop for generate map wait rising_edge downto to",
                  "std_logic std_logic_vector integer boolean bit signed unsigned",
                  insensitive=True, comment=r"--.*",
                  indent=(r"(?i)\b(?:is|begin|then|else|loop|generate)$|\($", r"(?i)(?:end|else|elsif)\b|\)")),
    "verilog": _spec(".v .vh", _VERILOG, "integer real time", indent=_HDL, string=_DOUBLE,
                     number=_HDL_NUMBER),
    "systemverilog": _spec(".sv .svh", _VERILOG + " always_ff always_comb always_latch "
                           "interface endinterface modport class endclass package endpackage "
                           "typedef struct enum assert property import virtual unique constraint",
                           "logic bit int byte shortint longint integer string time", indent=_HDL,
                           string=_DOUBLE, number=_HDL_NUMBER),
    "cuda": _spec(".cu .cuh", "__global__ __device__ __host__ __shared__ __constant__ "
                  "__managed__ __syncthreads threadIdx blockIdx blockDim gridDim warpSize "
                  "const static extern struct class template typename auto namespace if else "
                  "for while switch case break continue return true false",
                  "void bool char int unsigned long float double size_t dim3 float4", size=4),
    "wat": _spec(".wat .wast", "module func param result local global import export start "
                 "memory data table elem type mut block loop if then else end br br_if call "
                 "return drop select unreachable const get set add sub mul load store",
                 "i32 i64 f32 f64 v128 funcref externref", comment=r";;.*|\(;.*?;\)",
                 string=_DOUBLE, indent=_PARENS),
})
