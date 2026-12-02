"""启动真实 stdio 子进程，验证 MCP 握手、发现、调用及产物。"""

import asyncio
import json
import os
import sys
from pathlib import Path
from xml.etree import ElementTree

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from pydantic import AnyUrl

BASE = Path(__file__).resolve().parent


async def demo():
    pythonpath = os.environ.get("PYTHONPATH")
    params = StdioServerParameters(
        command=sys.executable, args=[str(BASE / "server.py")],
        env={"PYTHONPATH": pythonpath} if pythonpath else None,
    )
    async with stdio_client(params) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            init = await session.initialize()
            print(f"initialize → {init.serverInfo.name} / {init.protocolVersion}")
            names = {tool.name for tool in (await session.list_tools()).tools}
            assert names == {"query_sales", "plot_sales", "build_report"}
            print("tools/list → " + ", ".join(sorted(names)))
            assert len((await session.list_resources()).resources) == 1
            resource = await session.read_resource(AnyUrl("study://sales/schema"))
            assert "虚构订单" in resource.contents[0].text
            assert len((await session.list_prompts()).prompts) == 1
            prompt = await session.get_prompt("summarize_sales")
            assert "query_sales" in prompt.messages[0].content.text
            print("resources/read → study://sales/schema")
            print("prompts/get → summarize_sales")

            async def call(name, arguments):
                result = await session.call_tool(name, arguments)
                if result.isError or not isinstance(result.structuredContent, dict):
                    raise RuntimeError(f"{name} 调用失败: {result.content}")
                return result.structuredContent

            rows = (await call("query_sales", {"region": "all"}))["rows"]
            assert [(r["region"], r["orders"], r["units"]) for r in rows] == [
                ("East", 3, 300), ("North", 2, 350), ("South", 1, 90)]
            assert (await call("query_sales", {"region": "North"}))["rows"] == [rows[1]]
            print(f"tools/call query_sales → {json.dumps(rows)}")
            chart = (await call("plot_sales", {"rows": rows}))["svg"]
            assert ElementTree.fromstring(chart).tag.endswith("}svg")
            report = await call("build_report", {"rows": rows})
            assert (report["orders"], report["units"]) == (6, 740)
            for bad_call in (("query_sales", {"region": "West"}), ("plot_sales", {"rows": []})):
                result = await session.call_tool(*bad_call)
                assert result.isError, bad_call
                print(f"tools/call {bad_call[0]} → invalid input rejected")
    output = BASE / "outputs"
    output.mkdir(exist_ok=True)
    (output / "sales.svg").write_text(chart, encoding="utf-8")
    (output / "sales-report.md").write_text(report["markdown"], encoding="utf-8")
    print("tools/call plot_sales → outputs/sales.svg")
    print("tools/call build_report → outputs/sales-report.md (6 orders, 740 units)")
    print("PASS: MCP end-to-end checks")


if __name__ == "__main__":
    asyncio.run(demo())
