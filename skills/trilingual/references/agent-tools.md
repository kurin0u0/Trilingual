# Calling Trilingual

## Local Skill

Resolve the absolute parent of the active `SKILL.md` as `skill_dir`. The
following Python example works from any directory. Supply the source as data
on stdin and keep it out of shell syntax and the process argument list.

```python
import json
from pathlib import Path
import subprocess
import sys

def convert_sentence(skill_dir, source):
    tool = Path(skill_dir).resolve() / "scripts" / "trilingual_tool.py"
    child = subprocess.run(
        [sys.executable, "-I", "-X", "utf8", str(tool), "convert", "--format", "json"],
        input=source, encoding="utf-8", capture_output=True, check=True,
    )
    return json.loads(child.stdout)
```

Run `doctor` with no source to test the installed runtime. A successful check
returns JSON with `passed: true`. No audio is played. The five language commands
work offline with Python 3.10+ and the standard library.

- `convert --format json` includes `natural`, `ruby`, `spoken`, `tokens`, `warnings`,
  `html` and statistics. Inspect the tokens' notes for readings such as 一日.
  Use `--format natural`, `ruby`, `spoken`, `breakdown` or `html` for a single view.
- `lint --json` checks the **draft**. Exit 1 with `passed: false` means it found
  an error. Address the issues and check again. Warnings may be contextual.
- `lookup -- 今日` takes a literal word as one argument. A miss returns exit 1
  and `found: false`. Treat a miss as an invitation to use context.
- `ssml --segments` returns ordered language spans. Plain `ssml` returns XML.
  `--rate 95%` controls SSML prosody only. Use the Japanese source for both.
- `drill --level tricky --count 1` contains the solution in the output.
  Reveal the Japanese source first. Choose another item for the next turn.

Exit 2 means invalid arguments or a runtime problem. Do not present partial
output as a successful tool call. Preserve source line breaks by processing
prose separately from code, markup or identifiers.

## Optional MCP connection

When the user wants to connect an MCP client, install the Python MCP SDK
(`mcp>=1.26,<2`) into a dedicated virtual environment, or install the full
wheel with its `mcp` extra. Use the interpreter from that environment.
For clients that take `mcpServers` JSON, replace both paths with absolute
paths on that computer. Use separate arguments even for paths with spaces.

```json
{
  "mcpServers": {
    "trilingual": {
      "command": "/absolute/path/to/venv/bin/python",
      "args": ["-I", "-X", "utf8", "/absolute/path/to/trilingual/scripts/trilingual_tool.py", "mcp"]
    }
  }
}
```

With the full wheel, the simpler equivalent is the installed `trilingual`
executable and one argument, `mcp`. The server uses stdio only. It has no
tool for reading paths, executing commands, installing software or playing sound.
The AI host may process prompts and results under its own privacy settings.

| Tool | Example arguments | Use the result |
| --- | --- | --- |
| `trilingual_convert` | `{"text":"今日のミーティングで確認します。","include_tokens":true}` | Select the requested view, review warnings and unresolved terms. |
| `trilingual_lint` | `{"text":"今日(jīnrì)です。"}` | A negative check is a valid result. 今日 reads きょう. |
| `trilingual_lookup` | `{"word":"手紙"}` | Verify Japanese てがみ. |
| `trilingual_speech` | `{"text":"今日のミーティングで確認します。","rate":"95%"}` | Use `segments` or `ssml` with a compatible local player. |
| `trilingual_drill` | `{"exercise":"T1"}` | B1–B3, I1–I3, T1–T4. Repeat with `"reveal":true` after the user attempts it. |

## Reading choices

| Meaning | Script flag | MCP field | Choices (default first) |
| --- | --- | --- | --- |
| False friends | `--false-friends` | `false_friends` | `literal`, `semantic` |
| Mixed readings | `--mixed` | `mixed` | `split`, `keep-ja`, `literal-on` |
| Wasei-eigo | `--wasei` | `wasei` | `natural`, `literal` |
| Display script | `--script` | `script` | `simplified`, `shinjitai` |

Conversion supports all four choices. The speech tool takes the first three.
Drills accept only the false-friend choice. With `literal-on`, 職場 reads
zhí chǎng. With `keep-ja`, it reads しょくば. Kana remain Japanese.
