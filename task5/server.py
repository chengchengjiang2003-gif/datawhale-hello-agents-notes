"""第一个 MCP Server：查询样例订单、画图、生成报告。"""

import sqlite3
from html import escape
from pathlib import Path
from typing import Literal

from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel
from typing_extensions import TypedDict

mcp = FastMCP("study-sales")
REGIONS = ("East", "North", "South")
ORDERS = (
    ("East", 120), ("East", 80), ("East", 100),
    ("North", 200), ("North", 150), ("South", 90),
)


class SalesRow(BaseModel):
    region: Literal["East", "North", "South"]
    orders: int
    units: int


class QueryResult(TypedDict):
    rows: list[SalesRow]


class ChartResult(TypedDict):
    svg: str


class ReportResult(TypedDict):
    orders: int
    units: int
    markdown: str


@mcp.resource("study://sales/schema")
def sales_schema() -> str:
    """说明样例数据的口径。"""
    return "虚构订单。orders 是订单数，units 是件数之和。地区为 East、North、South。"


@mcp.prompt()
def summarize_sales() -> str:
    """复用数据分析流程。"""
    return "先调用 query_sales，再把返回的 rows 交给 plot_sales 和 build_report。用虚构数据口径解释结果。"


@mcp.tool()
def query_sales(region: Literal["East", "North", "South", "all"] = "all") -> QueryResult:
    """按地区聚合 SQLite 中的虚构订单，返回供后续工具使用的 rows。"""
    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE TABLE orders (region TEXT, units INTEGER)")
        db.executemany("INSERT INTO orders VALUES (?, ?)", ORDERS)
        rows = db.execute(
            "SELECT region, COUNT(*), SUM(units) FROM orders "
            "WHERE (? = 'all' OR region = ?) GROUP BY region ORDER BY region",
            (region, region),
        ).fetchall()
    return {"rows": [
        SalesRow(region=name, orders=count, units=units)
        for name, count, units in rows
    ]}


def validate_rows(rows: list[SalesRow]) -> None:
    if not rows or len(rows) > len(REGIONS) or len({row.region for row in rows}) != len(rows):
        raise ValueError("需要 1 至 3 个互不重复的地区")
    if any(row.orders <= 0 or row.units <= 0 for row in rows):
        raise ValueError("订单数和件数必须是正整数")


@mcp.tool()
def plot_sales(rows: list[SalesRow]) -> ChartResult:
    """将查询结果绘为 SVG 柱状图，返回 SVG 内容。"""
    validate_rows(rows)
    peak = max(row.units for row in rows)
    bars = []
    for index, row in enumerate(rows):
        y = 60 + 54 * index
        width = 300 * row.units // peak
        label = escape(f"{row.units:,}")
        bars.append(f'<text x="24" y="{y}">{row.region}</text>'
                    f'<rect x="100" y="{y-19}" width="{width}" height="24" fill="#197f78" rx="4"/>'
                    f'<text x="{110+width}" y="{y}">{label}</text>')
    return {"svg": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 560 204">'
            '<rect width="560" height="204" fill="#eef6f4"/>'
            '<g fill="#17342e" font-family="sans-serif" font-size="16">'
            '<text x="24" y="25" font-weight="bold">Sample sales by region (units)</text>'
            + "".join(bars) + '</g></svg>'}


@mcp.tool()
def build_report(rows: list[SalesRow]) -> ReportResult:
    """用与图表相同的行生成 Markdown 报告。"""
    validate_rows(rows)
    orders = sum(row.orders for row in rows)
    units = sum(row.units for row in rows)
    leaders = "、".join(row.region for row in rows if row.units == max(r.units for r in rows))
    detail = "\n".join(f"| {row.region} | {row.orders} | {row.units} |" for row in rows)
    return {"orders": orders, "units": units, "markdown":
            f"# 样例订单地区报告\n\n合计 {orders} 笔订单、{units} 件。件数最高的地区为 {leaders}。\n\n"
            f"| 地区 | 订单数 | 件数 |\n| --- | ---: | ---: |\n{detail}\n\n"
            "数据来自练习用虚构订单。\n"}


if __name__ == "__main__":
    mcp.run(transport="stdio")
