---
name: api-automation
description: PPI API 自动化测试用例评估与生成。用于基于产品需求文档、概要设计文档、测试用例、前端代码、后端代码和数据库，识别真实页面接口链路、评估可自动化功能、生成业务链路 YAML 和 pytest 自动化用例；尤其适用于需要避免“只按代码实现写预期”或需要联合前后端源码确认真实接口的场景。
---

# PPI API 自动化用例生成 Skill

## 目标

不要把代码里的接口机械地测一遍。每次生成或评估 API 自动化用例时，必须同时做到：

1. 从前端 + 后端代码确认“页面真实调用哪个接口、如何传参、依赖哪些数据”。
2. 从测试用例、产品需求、概要设计或人工 review 确认“业务上应该是什么结果”。
3. 把接口事实、业务预期、数据缺口和冲突风险分开输出，让测试同学能 review。

## 核心规则

### 1. 接口事实来自前后端联合追踪

前端代码用于确认：

- 页面路由、页面组件和用户入口。
- 用户触发动作，例如页面加载、页签切换、按钮点击、弹窗确认、表单提交。
- API 封装、HTTP method、path、query、body。
- 参数来源，例如 URL query、组件状态、上一步接口返回、用户输入、固定枚举。
- 当前页面是否真的调用该接口。

后端代码用于确认：

- Controller 路径和 HTTP method。
- Request DTO、query、path variable、Response VO。
- Service/Execute/Mapper 的关键数据流。
- 数据库表、鉴权、状态流转、异常和副作用。

禁止只因为后端存在接口，就把它当作当前页面功能接口。页面源码或 HAR/Network 都找不到调用证据时，只能标记为 `backend_only`、`interface_unused` 或 `unconfirmed`。

### 2. 测试预期来自用例和需求，不来自代码实现

测试逻辑和断言只能来自：

- 用户提供的测试用例。
- 产品需求文档。
- 概要设计文档。
- 用户人工 review 结论。

代码只能作为辅助证据，用于理解字段、参数、数据依赖和风险。若代码行为与需求/用例冲突，不要为了让用例通过而降低断言，也不要把代码当前行为改写成“预期”。后端返回 9999、SQL 异常、字段缺失、状态错误时，应判定为失败或待确认，不能写成“预期失败”。

### 3. 先评估，再写业务链路，最后写代码

默认流程：

1. 阶段 1：输出 `feature_review_list.yaml` 和 `data_gap_report.yaml`，不生成测试代码。
2. 阶段 2：人工 review 后生成 `business_flow.yaml`。
3. 阶段 3：基于已确认的业务链路生成 pytest 代码。
4. 阶段 4：执行、定位失败、更新数据缺口或缺陷归因。

没有 review 过的功能，不要直接生成测试代码。

## 必查证据链

每个候选 API 至少输出：

```yaml
page_route: ""
page_component: ""
trigger: ""
frontend_api_wrapper: ""
frontend_call_sites:
  - file: ""
    line: 0
    evidence: ""
method: ""
path: ""
request_param_sources:
  - field: ""
    source: ""
    evidence: ""
backend_controller: ""
backend_service: ""
backend_call_sites:
  - file: ""
    line: 0
    evidence: ""
confidence: "confirmed_by_frontend_and_backend"
usage_type: "current_page_chain"
```

`confidence` 可选值：

- `confirmed_by_frontend_and_backend`：前端调用和后端实现都确认。
- `confirmed_by_har`：浏览器 HAR/Network 已确认真实调用。
- `backend_only`：后端存在但前端未调用，不能作为页面用例。
- `frontend_only`：前端调用但后端未找到，属于联调风险。
- `unconfirmed`：证据不足，必须人工 review。

## 输出门禁

满足以下条件才可以生成页面业务 API 自动化：

- 真实接口链路已确认，且 `usage_type` 是 `current_page_chain`。
- 测试预期有明确来源，且不是代码实现本身。
- 前置数据可通过 API、稳定 fixture、数据库或人工一次性准备。
- 断言可以通过接口返回或数据库验证。

以下情况不得直接生成页面业务用例：

- 只有后端接口，没有前端调用证据。
- 页面抓包和源码都未发现该接口调用。
- 断言来源只有代码实现，没有需求/用例依据。
- 测试数据无法准备且没有人工确认方案。
- 外部依赖无法隔离且会导致不稳定。

## 报告要求

报告必须让人看懂“测的是什么”，至少包含：

- 业务场景：用例在业务上验证什么。
- 页面入口：从哪个页面/操作触发。
- 接口链路：真实接口、method、path、参数来源。
- 测试数据：用了哪个项目、配置表、账号、货架或数据库记录。
- 预期结果：来自哪个测试用例/需求/概设/人工 review。
- 实际结果：接口返回、关键字段、数据库查询结果。
- 结论归因：通过、失败、跳过、待确认，以及失败原因。

禁止只输出函数名、接口名和断言错误。禁止使用 `pytest.xfail` 包装产品缺陷；已知缺陷仍然计入失败，报告中可标注“已知缺陷”。

## 典型反例

后端存在：

```text
POST /configContent/chooseRecord
```

但当前页面实际调用：

```text
POST /productshelf/choose/getShelfPreviewFromRecord
POST /productshelf/choose/getConfigPreviewFromRecord
GET  /productshelf/choose/getChosenShelf/{configContentId}
POST /productshelf/choose/checkRule
```

此时不能把 `POST /configContent/chooseRecord` 当作当前页面“查看货架选用信息”的自动化用例。它只能作为后端历史接口或孤立接口风险记录。
