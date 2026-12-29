"""Exercise all five Trilingual tools via the official MCP client over stdio.

Use the interpreter with the optional MCP extra installed. By default we use
the bundled script, or pass --wheel to start the installed package with -I.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
import tempfile
from pathlib import Path
from xml.etree import ElementTree


async def exercise(command: list[str]) -> None:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    with tempfile.TemporaryDirectory(prefix="skill smoke ") as work:
        # Any attempt to parse the caller's unrelated dotenv will fail before the handshake.
        (Path(work) / ".env").write_bytes(b"FASTMCP_DEPENDENCIES=sample-pkg\nSAMPLE=caf\xe9\n")
        params = StdioServerParameters(command=sys.executable, args=command, cwd=work)
        async with stdio_client(params) as (reader, writer), ClientSession(reader, writer) as session:
            await session.initialize()
            tools = (await session.list_tools()).tools
            assert {t.name for t in tools} == {
                "trilingual_convert", "trilingual_lint", "trilingual_lookup",
                "trilingual_speech", "trilingual_drill",
            }
            for tool in tools:
                assert tool.annotations.readOnlyHint and not tool.annotations.openWorldHint
                assert not {"path", "file", "lexicon", "command"} & tool.inputSchema["properties"].keys()

            async def call(name, **arguments):
                result = await session.call_tool("trilingual_" + name, arguments)
                assert not result.isError and result.structuredContent is not None, result
                return result.structuredContent

            sample = "今日のミーティングで確認します。"
            natural = "今日の meeting で确认します。"
            result = await call("convert", text=sample)
            assert result["natural"] == natural
            assert result["spoken"] == "きょうの meeting で quèrèn します。"
            assert result["ruby"] == "今日の **meeting** で确认[quèrèn]します。"
            assert "tokens" not in result
            assert "ついたち" in (await call("convert", text="四月一日中に確認します。"))["spoken"]
            assert (await call("convert", text="一日中"))["spoken"] == "yīrìzhōng"
            assert (await call("speech", text="一日中"))["segments"][0]["lang"] == "zh-CN"
            result = await call("convert", text="職場で勉強する。", mixed="keep-ja",
                                false_friends="semantic", include_tokens=True)
            assert result["spoken"] == "しょくばで xuéxí する。"
            assert result["tokens"][0]["language"] == "ja"
            assert (await call("lint", text=natural))["passed"]
            assert not (await call("lint", text="今日(jīnrì)です。"))["passed"]
            assert (await call("lookup", word="手紙"))["entry"]["reading"] == "てがみ"
            assert not (await call("lookup", word="Unknown123"))["found"]
            plan = await call("speech", text=sample, rate="95%")
            assert [s["lang"] for s in plan["segments"]] == ["ja-JP", "en-US", "ja-JP", "zh-CN", "ja-JP"]
            assert ElementTree.fromstring(plan["ssml"])[0].attrib["rate"] == "95%"
            unknown = "モフモフズです。"
            assert (await call("convert", text=unknown))["unresolved"] == ["モフモフズ"]
            fallback = await call("speech", text=unknown)
            assert fallback["segments"] == [{"lang": "ja-JP", "text": unknown, "bucket": "ja"}]
            assert 'xml:lang="ja-JP">モフモフズです。</lang>' in fallback["ssml"]
            cue = await call("drill", exercise="T1")
            assert not {"answer", "focus"} & cue.keys()
            answer = await call("drill", exercise="T1", reveal=True)
            assert answer["source"] == cue["source"] and answer["answer"]["spoken"].startswith("へやで")
            for name, args in [
                ("trilingual_speech", {"text": sample, "rate": "bad"}),
                ("trilingual_convert", {"text": sample, "mixed": "unknown"}),
                ("trilingual_convert", {"text": "  "}),
            ]:
                assert (await session.call_tool(name, args)).isError
            assert (await call("convert", text=sample))["natural"] == natural
            print("MCP stdio: 5 tools discovered, conversion, review, lookup, speech, drills and recovery passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--wheel", action="store_true", help="use the installed package")
    group.add_argument("--skill", type=Path, default=Path(__file__).resolve().parents[2] / "skills" / "trilingual")
    options = parser.parse_args()
    entry = ["-m", "trilingual"] if options.wheel else [str(options.skill.resolve() / "scripts" / "trilingual_tool.py")]
    asyncio.run(asyncio.wait_for(exercise(["-I", "-B", "-X", "utf8", *entry, "mcp"]), timeout=60))
