# 文书查 · AI 类案研究顾问

**免费 Agent Skill，支持中国大陆裁判文书检索、案情对照及判词复核。** 适用于律师、企业法务及法律研究人员。中英文提问均可，检索词会转成简体中文。

> 有欠条，买方只还了一部分。帮我找证据接近的买卖合同判决，区分欠条金额与判付本金，把法院理由和不利差异列出来。

一次研究可以得到一张带案号、法院、裁判日、证据差异、主文和可定位引文的对照表。资料不足的地方会标为待复核。检索结果取决于库内覆盖与可用正文。

## 安装和体验

在支持 Agent Skills 的客户端里导入 [wenshucha-case-research](skills/wenshucha-case-research) 目录，或用 Skills CLI 选择自己的客户端。

```sh
npx skills add jack0752168/wenshucha-legal-skills --skill wenshucha-case-research
```

首次体验可以直接说「用文书查演示一次类案研究，核对公开样例中的判付本金和判词」。若已连接文书查 MCP，请使用已授权的工具。没有连接器时，支持脚本和联网的客户端可以直接运行自带的 Python 3.9+ 客户端，不需要填入私人密钥。只想核对安装是否可用，也可以在本仓库根目录运行：

```sh
python3 skills/wenshucha-case-research/scripts/wsc.py --demo
```

公开样例会实时搜索浙江省文成县人民法院的眼镜配件货款案，核对案号、读取正文、核对同案引文。每次演示用 4 次工具调用，包含 1 次正文。样例结果只用于确认接入。

## 试试这三种提问

- 「找广东买卖合同纠纷中有送货单、没有书面合同的案例。把双方争点、关键证据和法院结论并排列出来。」
- 「请核对（2024）浙0328民初3379号，欠条金额和判决主文支持的本金分别是多少？」
- 「我有一段判词和案号，帮我检查这句话能不能在同一份文书里找到，标出上下文和疑点。」

## 服务、数据与限额

技能免费使用。内置客户端只向 https://mcp.wenshucha.com/mcp 发起只读查询，使用专供本技能的公开测试标识。每 IP 每日最多 15 次调用，其中最多 5 次正文。全渠道共享的技能测试池每月 3,000 次调用、其中 300 次正文，每分钟最多 12 次。额度耗尽后暂停对应能力，不会自动收费。已连接账号按该账号额度执行，模型或客户端可能另行收费。

仅提交获授权的脱敏词组、公开案号、过滤条件和短引文。服务端可记录时间、IP、客户端、工具和额度等运行信息。不要提交客户身份、完整卷宗或商业秘密。客户端自身的处理与保留规则请另行核实。

检索以词汇匹配为主。案号未命中不能证明案件不存在。引用匹配不代表该观点获法院支持。库内记录不等于法院官方原件，可能缺失、截断或重号，无法保证完整或实时覆盖。由办案人复核原件、法律时效及法律适用。此工具提供研究辅助，不承接诉讼代理，也不出具正式法律意见。

[文书查官网](https://www.wenshucha.com/?utm_source=github&utm_medium=case_skill) · [MCP 接入说明](https://www.wenshucha.com/mcp/quickstart/?utm_source=github&utm_medium=case_skill) · [免费额度与团队方案](https://www.wenshucha.com/pricing/?utm_source=github&utm_medium=case_skill)

## English

Research published mainland Chinese judgments with Wenshucha MCP. Compare evidence and outcomes, check case references, and locate quoted passages. Install this skill, then ask “Compare two Chinese judgments about partial repayment of a trade debt and identify the evidence that mattered.” For a live public sample, run the demo above. The bundled Python client uses a capped public trial and sends only the supplied search parameters to the service. Use anonymized inputs only. Results require human review and do not constitute legal advice. No subscription is started by the skill.

文书查 · 深圳星谱网络科技有限公司  
本技能可免费安装使用。技能包不含裁判文书库，不授予批量采集、训练或转售数据的权限。
