# Task5｜第十章：智能体通信协议

学习日期：2026年12月2日  
学习范围：10.1 智能体通信协议基础、10.2 MCP 协议实战、10.5 构建自定义 MCP 服务器

这一章我最想弄清楚的是，Agent 为什么能发现一个事先没写进代码的工具，又怎么知道应该传什么参数。实际跑了一次 MCP 之后，这个过程就具体了。客户端先初始化连接，再读取工具清单和输入结构，最后按清单调用。查询工具返回的同一组数据还可以交给画图和报告工具，调用顺序由客户端安排。

| 学习材料 | 内容 |
| --- | --- |
| [章末习题](exercises.md) | 5 道题逐项作答，第 3、4 题为 A2A、ANP 延伸 |
| [第一个 MCP Server](server.py) | 查 SQLite 样例订单、画柱状图、生成 Markdown 报告 |
| [验证客户端](demo_client.py) | 启动服务并验证握手、发现、调用和错误处理 |
| [演示视频](chapter10-demo.mp4) | 约 1 分 32 秒，含中文旁白、字幕及实际运行结果 |
| [样例图表](outputs/sales.svg) · [样例报告](outputs/sales-report.md) | 同一次 MCP 调用链生成的产物 |
| [A2A 三角色演示](a2a_team.py) | 研究、撰写、审稿和修改后复审 |

## 10.1 三种协议分别管什么

| 协议 | 主要解决的问题 | 在应用中的例子 |
| --- | --- | --- |
| MCP | 客户端如何发现和使用服务器提供的工具、资源与提示模板 | 客服助手通过 MCP 查询订单 |
| A2A | 独立 Agent 如何交换消息、交付任务产物、跟踪任务 | 客服协调器向售后 Agent 发起审核任务 |
| ANP | 跨域的 Agent 如何识别彼此、发布能力描述并被发现 | 从多个合作机构中找到提供合规审查的 Agent |

我会先问“对面是工具服务，还是能独立完成任务的 Agent”。这个问题通常能帮我区分 MCP 和 A2A。等到服务由不同团队或机构运营、需要跨域发现和身份校验时，再引入 ANP 的思路。并发调度、容量和故障切换仍需要系统自己设计。相关协议见 [MCP 架构](https://modelcontextprotocol.io/docs/learn/architecture)、[A2A 规范](https://a2a-protocol.org/latest/specification/)和 [ANP 指南](https://agent-network-protocol.com/guide/)。

## 10.2 MCP 的调用顺序

宿主应用管理 MCP 客户端，客户端和服务器建立协议连接。以这次锁定的 SDK 为例，握手会协商协议版本并交换能力。此后客户端可以用 `tools/list` 发现工具，用 `tools/call` 传入参数，也可以读资源或拿提示模板。工具发现成功只说明它存在，调用前仍需要检查参数和权限。

这次分别实现了三项能力。工具负责实际查询、计算和生成产物。资源 `study://sales/schema` 负责解释数据口径。提示 `summarize_sales` 负责复用分析步骤。提示文字由客户端选用，具体工具调用仍由客户端发起。见 [MCP Server 开发指南](https://modelcontextprotocol.io/docs/develop/build-server)。

本地使用 stdio 时，客户端负责启动子进程，stdin 和 stdout 传输协议消息，日志走 stderr。远程场景可采用 SDK 支持的 Streamable HTTP。两种传输可以复用业务工具，远程入口还需配置身份验证、授权和限流。见 [MCP 传输规范](https://modelcontextprotocol.io/specification/latest/basic/transports)。

## 10.5 第一个 MCP Server

我把教材的天气案例换成了虚构订单分析，一次练完第一个 Server 和习题 2 的三个工具。它使用 Python MCP SDK 和进程内 SQLite，无需模型密钥。每次查询装入固定的 6 条样例记录，再按地区聚合。工具只接收规定的地区值，SQL 固定并使用绑定参数。

```mermaid
flowchart LR
    A[本地客户端] -->|stdio| B[FastMCP Server]
    B --> C[query_sales 查询 SQLite]
    C -->|结构化 rows| A
    A --> D[plot_sales 生成 SVG]
    A --> E[build_report 生成 Markdown]
```

进入当前目录后，在 PowerShell 中运行：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -X utf8 demo_client.py
python -X utf8 a2a_team.py
```

客户端会自己启动 `server.py`。若接入已有 stdio 宿主，把启动命令配置为虚拟环境的 Python 绝对路径，参数填写 `server.py` 的绝对路径。Smithery 上架属于后续部署。部署前应按目标平台的现行接入方式验证入口、权限和健康检查。

本地实测协商到的 MCP 协议版本为 `2025-11-25`。客户端发现 3 个工具，读取了 1 个资源并获取了 1 个提示模板。全地区查询返回 East 300 件、North 350 件、South 90 件，合计 6 笔订单、740 件。另测了 North 单地区查询，同时验证了非法地区和空图表数据会返回工具错误。A2A 演示第一轮要求补上样本量和适用范围，修改后第二轮通过。

做完这次以后，我会先写一个独立客户端确认协议和数据结构都能走通，再接入模型。握手、工具发现、入参校验和模型选错工具发生在不同环节，拆开验证更容易定位问题。
