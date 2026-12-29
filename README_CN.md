# Network Toolbox

[English](README.md)

使用小规模、可重复的观测比较 Windows 网络状态。

## 快速开始

进入仓库根目录。需要 Python 3.11+. Windows 上使用 Python 3.13 验证。标准库即可。

```sh
python toolbox.py --demo normal --compare congestion
```

示例平均往返延迟从 12 增至 125 毫秒，模拟丢包率 20%。[查看报告](examples/report.md)。

## 使用与配置

内置 normal、latency、loss、dns、congestion 五种场景。--local 读取适配器、IPv4、默认路由、网关、DNS 及无线状态摘要。加 --target 127.0.0.1 --count 2 测回环，--port 检验单个已授权 TCP 服务，--ab 提示开始第二阶段。默认不主动探测。系统解析器可能使用缓存。

## 架构、限制与计划

Python 汇总 Windows PowerShell 读取结果，默认覆盖 reports 下同名 Markdown、JSON、CSV 报告。--out 可换目录。[统计定义](docs/measurement.md)。实测模式限 Windows IPv4，无线字段识别中英文，权限不足时可能缺失。后续扩展语言支持。

## 测试

```sh
python -B -m unittest discover -s tests
```

请参阅 [安全说明](SECURITY.md)。本次增量使用 AI 辅助开发。尚未指定开源许可证，Python 及系统工具遵循各自条款。
