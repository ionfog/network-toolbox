# Network Toolbox

[English version](README.md)

Network Toolbox 是一个基于 Python 标准库的 Windows 网络观测命令行工具。它将 Windows 网络配置摘要、DNS 解析、ICMP 往返时间和可选 TCP 连接检查整理为 Markdown、JSON、CSV 报告，适合做同一环境下的前后对照。默认演示使用合成数据，运行本机观测需要显式指定 --local。

## 能力与边界

- 离线演示提供 normal、latency、loss、dns、congestion 五种合成场景。
- 本机只读摘要读取适配器、IPv4、默认路由、DNS 配置和无线接口状态。
- 指定 --target 后可对单个 DNS 名称或 IPv4 地址做解析和 ICMP 采样。
- 指定 --port 后只尝试连接该目标的一个 TCP 端口。
- --ab 可在用户确认改变一个条件后再采第二阶段。
- 报告不记录目标名称或解析出的地址。输出目录中的同名报告会被覆盖。

真实观测仅支持 Windows IPv4。ICMP 无响应可能由防火墙或目标策略过滤，不能单独证明网络中断。无线信号及协商速率是接口观测值，不等同于吞吐量，也不一定对应访问目标时使用的路由。

## 技术栈与架构

Python 负责参数校验、指标计算和报告生成。PowerShell 读取 Windows 网络状态并执行 ICMP 采样，Python socket 执行 DNS 与 TCP 检查。选择标准库可减少安装依赖，代价是实时观测依赖 Windows 提供的 PowerShell 与网络 API；其他平台仍可运行离线演示与测试。

```mermaid
flowchart LR
    U[操作者] --> CLI[toolbox.py 参数与流程]
    CLI --> DEMO[合成场景]
    CLI --> SNAP[snapshot.ps1 Windows 状态摘要]
    CLI --> DNS[系统 DNS 解析]
    CLI --> ICMP[PowerShell ICMP 采样]
    CLI --> TCP[可选 TCP 连接检查]
    DEMO --> MET[指标与诊断]
    SNAP --> MET
    DNS --> MET
    ICMP --> MET
    TCP --> MET
    MET --> OUT[reports Markdown JSON CSV]
```

## 目录与关键逻辑

- toolbox.py 是 CLI 入口，负责参数校验、场景选择和报告生成。
- snapshot.ps1 提供 Windows 网络配置摘要，供 Python 子进程调用。
- docs/measurement.md 定义缺失值、p95、jitter 和对照实验的解释方式。
- tests/test_toolbox.py 覆盖指标边界、输入约束、脱机报告及失败脱敏。
- examples/ 保存合成报告样例，不代表真实网络测量。

一次运行先形成观测行，再由 metrics 统计样本，diagnose 根据有限规则写入提示，report 输出三种格式。metrics 将 None 视为未收到样本，计算丢包率时保留其含义；计算 jitter 时不会跨过缺失样本拼接时间间隔。p95 使用 nearest-rank 方法。阈值只是提示，不是根因判定。

```mermaid
sequenceDiagram
    participant U as 操作者
    participant C as toolbox.py
    participant W as Windows 网络工具
    participant R as 报告目录
    U->>C: 选择演示或本机观测参数
    C->>C: 校验目标、端口与样本数量
    opt 本机观测
        C->>W: 读取配置、解析名称、采样 ICMP
        W-->>C: 返回摘要与样本
    end
    C->>C: 计算指标和诊断提示
    C->>R: 写入 Markdown、JSON、CSV
    C-->>U: 打印 Markdown 摘要
```

## 从零安装与运行

先安装 Git 和 Python 3.11 或更新版本。离线演示和测试只依赖 Python 标准库。本机模式使用 Windows PowerShell，已有运行记录来自 Windows 和 Python 3.13。先在存放项目的目录获取源码，进入仓库根目录后运行演示。报告默认写入 reports。

    git clone https://github.com/ionfog/network-toolbox.git
    cd network-toolbox
    python --version
    python toolbox.py --demo normal --compare congestion

正常时终端打印 Markdown 摘要，reports 生成 report.md、report.json 和 report.csv。重复执行会替换这三个同名文件。若要保留不同结果，请为每次运行指定新的 --out 目录。

下面的回环示例发出两次 ICMP 探测，并尝试连接本机 80 端口。服务未监听时，TCP 结果会显示失败。外部目标需要由操作者确认授权。

    python toolbox.py --local --target 127.0.0.1 --port 80 --count 2 --out reports-local

只读取 Windows 配置而不探测目标时运行：

    python toolbox.py --local --out reports-local

每个命令从仓库根目录执行。--count 接受 1 到 10，--port 必须与 --target 同时使用。不要将实时输出目录设为 examples。

## 测试与日常维护

    python -B -m unittest discover -s tests

在仓库根目录运行，成功时 unittest 显示测试数量及 OK。-B 避免生成 Python 字节码缓存。项目不创建后台服务，也没有数据库或备份流程。停止运行 CLI 即结束；无需执行服务重启或恢复操作。

## 常见问题

| 现象 | 判断依据 | 处理 |
|---|---|---|
| --local 不可用 | 提示本机模式只支持 Windows | 在 Windows 上运行，或仅使用离线 --demo |
| DNS 或 TCP 显示失败 | 解析超时、服务未监听、策略拒绝或目标不可达均可能导致 | 对照本机解析与服务状态，不要只凭一次失败判断根因 |
| ICMP 样本为空 | 防火墙可能过滤回显，PowerShell 也可能不可用 | 检查授权范围与本机策略，必要时只参考 TCP 检查 |
| 无线字段为空 | 系统未提供无线接口数据或当前接口信息有限 | 将其视为未知，不要填成零 |
| 报告写入失败 | 输出目录无权限、被占用或路径不可写 | 指定一个有写权限的新目录 |

## 二次开发入口

- 增加离线场景时，扩展 toolbox.py 中的合成场景并补充对应 unittest。
- 调整指标定义时，先修改 metrics 和 docs/measurement.md，再更新边界测试。
- 增加报告字段时，检查 Markdown、JSON、CSV 是否保持一致，并更新示例。
- 增加新的本机观测时，保持目标范围单一、参数有界、超时明确，并避免把目标地址写入报告。

## 技术问答

1. 为什么区分合成数据和本机观测？合成数据便于可重复测试，本机观测则受操作系统、网络和策略影响，两者不能混作真实证据。
2. 为什么缺失值不能写成零？零是有效测量值，缺失表示没有可用观测，混淆后会扭曲均值、丢包和抖动。
3. 为什么增加 TCP 检查仍保留 ICMP？TCP 检查针对一个服务端口，ICMP 检查网络往返，两者回答的问题不同。
4. p95 能说明什么？它表示排序后接近尾部的观测延迟，适合观察高延迟样本，不能单独解释产生原因。
5. 为什么重复做 A/B 对照？前后比较会受时间和负载影响。保持设备、目标和位置一致，并反向重复，有助于识别测量波动。

本项目的作品集增量使用 AI 辅助开发。许可证尚未指定。Python 和 Windows 系统工具适用各自条款。详见 [安全说明](SECURITY.md)。
