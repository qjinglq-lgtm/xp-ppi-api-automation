# API 自动化生成 Agent

这个目录用于沉淀“从需求/概设/测试用例/代码/数据库到 pytest 自动化代码”的 agent 工作流。

第一版先解决三件事：

- 让 agent 能稳定判断哪些功能适合 API 自动化。
- 每次先输出功能列表和数据缺口，给人工 review。
- review 后再生成业务链路 YAML，并逐步生成测试代码。

## 文件说明

```text
agents
|-- README.md
|-- api_automation_agent.md
`-- templates
    |-- api_manifest.template.yaml
    |-- business_flow.template.yaml
    |-- data_gap_report.template.yaml
    |-- feature_review_list.template.yaml
    `-- implementation_plan.template.md
```

## 推荐使用方式

把下面这些资料交给 agent：

- 产品需求文档
- 概要设计文档
- 测试用例
- 前端代码目录或本期前端 diff，例如 `D:\XPeng\xp-ppi-web`
- 后端代码目录或本期后端 diff，例如 `D:\XPeng\xp-ppi`
- 数据库表结构或可查询测试库

注意：前端代码用于确认页面真实调用的接口，后端代码用于确认接口实现、DTO、VO 和数据库表。测试预期必须来自测试用例/需求/概设/人工 review，不能因为代码当前怎么实现就把它写成预期。

然后让 agent 先执行阶段 1：

```text
请按 agents/api_automation_agent.md 的流程，先只输出 feature_review_list 和 data_gap_report，不要生成测试代码。
```

人工确认功能列表和数据准备方式后，再进入阶段 2：

```text
基于已确认的功能列表，生成 business_flow YAML，并标注每个步骤对应接口、入参来源、输出变量和断言点。
```

最后进入阶段 3：

```text
根据 business_flow YAML + api_manifest + 当前 pytest 框架，生成 apis/services/assertions/fixtures/tests 代码。
```
