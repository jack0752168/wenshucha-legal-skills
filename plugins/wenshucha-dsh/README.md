# 文书查 · DeepSeek Harness 裁判文书研究技能

安装一个插件，注册五项中文技能。需要支持技能提供器的 DeepSeek Harness。安装不会修改账号或自动查询数据库。若已单独安装同名技能，优先使用上层配置已有的版本。

## 安装

从[本仓库的发布页](https://github.com/jack0752168/wenshucha-legal-skills/releases/tag/dsh-v1.0.0)下载 `wenshucha-dsh-1.0.0.tgz`，核对来源，在下载目录执行：

```sh
dsh plugin --profile web add ./wenshucha-dsh-1.0.0.tgz
```

请按实际环境选择配置，重启对应的 Harness 后查看技能列表。也可以从本目录运行 `npm pack --ignore-scripts` 构建，不需要编译或额外依赖。本插件没有自动安装脚本。

## 可用技能

| 技能 | 可以这样问 |
|---|---|
| wenshucha-case-research | 如何查找买卖合同中有关验收单缺失的裁判？先列关键词。 |
| wenshucha-citation-check | 只用我给的两段脱敏材料，核对引文和法院的表述是否一致。 |
| wenshucha-case-batch | 用离线示例检查重复案号、日期缺失和正文定位问题。 |
| wenshucha-case-ledger | 用内置模拟台账演示如何核对案号及标记冲突。 |
| wenshucha-contract-evidence | 买方不认可签收，请列出合同履行证据和需补材料。 |

## 权限、数据和服务

插件本身只登记技能，在选用时加载包内说明。可选脚本需要 Python 3.9+ 和明确授权。离线示例使用模拟材料。台账和校对只读用户指定的脱敏数据。只有按用户要求联网时，才向文书查 https://mcp.wenshucha.com/mcp 发送必要的公开检索词、案号或短引文，脚本使用受限的公开试用标识。不要提供未脱敏案件、客户资料、文件全文或个人密钥。请在使用前核对输入及执行命令。

本插件免费安装，联网试用有额度限制，持续使用需按文书查套餐付费。已有文书查 MCP 的用户可使用本人已授权的连接。密钥只在可信的连接器配置界面中输入。此插件不代管账号，不提供原生 OAuth 授权。查不到不代表案件不存在，结果仅供人工复核。

[官网与服务开通](https://www.wenshucha.com/mcp/apply/?utm_source=deepseek_harness&utm_medium=plugin) · [反馈问题](https://github.com/jack0752168/wenshucha-legal-skills/issues)

## English

A DeepSeek Harness skill provider with five workflows for Chinese judgment research, quotation checks, grouped case searches, ledger reconciliation and contract evidence. The bundle registers guidance and includes optional Python helpers. Read-only online lookups require user direction and use Wenshucha's limited public trial or a separately configured account. Ongoing service use requires a paid account. Do not provide private files or identifiers. Review source decisions before relying on results.
