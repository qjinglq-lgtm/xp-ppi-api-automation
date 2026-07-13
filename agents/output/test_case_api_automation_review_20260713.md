# 海外货架选用全流程 API 自动化测试用例 Review 清单

生成时间：2026-07-13  
来源用例：`C:\Users\XPENG\Downloads\海外货架选用全流程-20260615 (5).md`  
当前代码库：`D:\XPeng\xp-ppi`  
自动化工程：`D:\XPeng\xp-ppi-api-automation`

## 1. 总体结论

本测试用例文档共识别到 **245 条 P0/P1/P2 用例**：

| 优先级 | 数量 |
| --- | ---: |
| P0 | 61 |
| P1 | 128 |
| P2 | 56 |

按 API 自动化可行性评估：

| 分类 | 说明 | 建议 |
| --- | --- | --- |
| A. 可直接 API 自动化 | 已有明确接口、当前框架已具备登录/DB/报告能力，可用稳定 fixture 或只读 DB 校验 | 第一批优先 |
| B. 可 API 自动化，但需要专用数据或真实 payload | 接口存在，但需要可反复写入的海外配置表、冲突数据、真实 chooseData 等 | 第二批推进 |
| C. 可做“接口层部分自动化” | 用例含 UI 展示/跳转/置灰，但核心数据规则可通过 API+DB 验证 | 拆分验证 |
| D. 不建议纯 API 自动化 | 主要验证前端交互、缓存、浏览器行为、tooltip、弹窗布局等 | 用 Playwright/UI 自动化或人工 |
| E. 暂缓 | 依赖飞书送达、真实审批流、多角色权限矩阵、性能压测、大规模并发等 | 独立专项 |

当前最适合落地的第一批是：

1. 悬浮球三页签剩余必选统计。
2. 货架列表 apply_scope 过滤。
3. 货架详情查询与已引用关系。
4. 提交前预览、提交后查看、规则检查。
5. 应用率/破坏率统计。
6. 发布前二次确认检查。
7. 符合性分析只读接口。
8. 国家/分组只读查询与分组变更预览。

## 2. 评估口径

### 2.1 可自动化判定标准

| 维度 | 可自动化条件 |
| --- | --- |
| 接口可达 | 代码中存在 Controller 接口，或可通过 YApi/抓包确认 |
| 断言明确 | 能从接口返回、数据库、或两者对比得到确定结果 |
| 数据可控 | 可以使用稳定只读 fixture，或能通过 API/受控 DB 准备并恢复 |
| 外部依赖低 | 不依赖真实飞书、真实审批人工流转、浏览器缓存等 |
| 风险可控 | 写数据用例可加 `@pytest.mark.write`，默认跳过，执行后恢复 |

### 2.2 当前可复用能力

| 能力 | 当前状态 |
| --- | --- |
| 自动登录 | 已支持 Playwright SSO 登录获取 cookie |
| 多环境配置 | 已支持 `--env=test` |
| 数据库断言 | 已支持 MySQL 查询与受控写入 |
| 写用例保护 | 已支持 `@pytest.mark.write` + `--enable-write-tests` |
| 中文报告 | 已支持执行后输出 Markdown 风格中文测试报告 |
| 已落地样例 | `/productConfig/shelfStatistics` 接口返回与 DB 一致、必选/选用实时刷新 |

### 2.3 已确认关键接口

| 业务能力 | 接口 |
| --- | --- |
| 悬浮球统计 | `POST /productConfig/shelfStatistics` |
| 分组只读视图 | `GET /productConfig/groupView` |
| 货架列表 | `POST /productshelf/choose/getShelfList` |
| 货架详情含配置表关联 | `POST /productshelf/choose/productShelfDetailQueryWithConfig` |
| SKU 与配置列对比 | `POST /productshelf/choose/compareSkuWithConfigCol` |
| 已选货架暂存信息 | `GET /productshelf/choose/getChosenShelf/{configContentId}` |
| 一键匹配 | `POST /configContent/shelfChoose/autoMatch` |
| 跨页签冲突检测 | `POST /configContent/shelfChoose/conflictCheck`、`POST /productshelf/choose/detectCrossTabMove` |
| 暂存选用 | `POST /configContent/shelfChoose/save` |
| 提交选用 | `POST /configContent/shelfChoose/submit`、`POST /productshelf/choose/submitChooseV2` |
| 取消选用 | `POST /configContent/shelfChoose/cancel` |
| 提交前预览 | `POST /configContent/preview`、`POST /productshelf/choose/getShelfPreview`、`POST /productshelf/choose/getConfigPreview` |
| 提交后查看 | `POST /configContent/chooseRecord`、`POST /productshelf/choose/getShelfPreviewFromRecord`、`POST /productshelf/choose/getConfigPreviewFromRecord` |
| 规则检查 | `POST /configContent/ruleCheckByScope`、`POST /productshelf/choose/checkRule`、`POST /productshelf/choose/checkRulePreview` |
| 应用率/破坏率 | `POST /configContent/statistics` |
| 发布前二次确认 | `POST /configContent/preReleaseCheck` |
| 复制列同步选用 | `POST /configContent/copyColSync` |
| 国家范围 | `GET /colCountry/query`、`POST /colCountry/operate` |
| 国家分组 | `POST /config/group/query`、`POST /config/group/page` |
| 配置表内国家分组变更 | `POST /configCol/groupChange/preview`、`/submit`、`/compareByBatch`、`/compareByNotification`、`/query`、`/countryChangeStatus` |
| 通知覆盖/对比 | `/notification/*`、`/productShelf/groupChangeDiff`、`/productShelf/coverGroup*`、`/notification/coverShelfChange*` |
| 符合性分析 | `GET /productShelf/analysis/detailRate`、`/overview`、`/dataCompare` |

## 3. 第一批建议直接实现的 API 自动化清单

这些用例以只读或低风险可恢复写入为主，收益高、稳定性好。

| ID | 模块 | 关联用例 | 优先级 | 自动化方式 | 主要断言 | 数据依赖 | 建议 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A001 | 悬浮球统计 | 验证海外配置表启用悬浮球并展示三页签剩余必选总和 | P0 | API + DB | `totalRemainingRequired` 等于三页签剩余必选总和；三页签 `tabStats` 与 DB 一致 | 可用 `P00001594` 已提交关系 | 已有用例，继续完善覆盖硬件/软件 |
| A002 | 悬浮球统计 | 验证海外必选货架状态按页签维度实时变化 | P1 | API + 受控 DB 写入恢复 | 临时改必选后总数 +1，恢复后回到基线 | 已实现受控写入模式 | 已有写用例，可作为模板 |
| A003 | 配置表选用统计 | 在配置表完成货架选用或删除选用后统计实时刷新 | P1 | API + DB 造数 + cancel API | 完整选用后剩余 -1、已选 +1；取消后回基线 | 已实现受控临时关系数据 | 已有写用例，可扩展硬件/软件 |
| A004 | 货架列表过滤 | 验证三页签货架列表分别按 apply_scope 过滤 | P0 | API | STANDARD 仅 COMMON；HARDWARE_DIFF 仅硬件；SOFTWARE_DIFF 仅软件 | 需三页签 configContentId | 第一批新增 |
| A005 | 货架列表筛选 | 验证海外货架列表保留国内筛选能力 | P1 | API | 必选/已选/剩余/全部/搜索/只看冲突返回集合符合筛选条件 | 需稳定已选关系 fixture | 第一批新增，只做接口数据筛选 |
| A006 | 货架详情 | 验证海外货架详情页基础展示且已引用区域显示款型 | P0 | API + DB | 返回货架名称、SKU、rowInfo；已引用区域能对应已选关系 | `P00001594` 可做提交后只读 | 第一批新增 |
| A007 | 货架详情 | 验证硬件差异货架不同 SKU 的已引用款型数据隔离 | P1 | API + DB | 不同 SKU 返回的已引用款型集合互不串 | 需一个多 SKU 已选关系货架 | 第一批或第二批 |
| A008 | SKU 对比 | 验证选用界面对比 SKU 与配置列差异且按状态筛选 | P1 | API | `compareStatus=ALL/UPDATE/NEW/CHANGE` 返回集合符合条件 | 需 SKU row_list 与配置列差异数据 | 第一批只读可做 |
| A009 | SKU 对比 | 验证选用界面仅展示 SKU 中存在的配置项 | P1 | API | 返回行仅来自 SKU row_list，顺序一致 | 需稳定货架 SKU | 第一批只读可做 |
| A010 | 提交前预览 | 验证海外预览配置三视图、各视图页签构成及固定显示方式 | P0 | API | preview 返回视图/页签结构正确 | 需暂存样例或已提交回退口径 | 第一批可做结构断言 |
| A011 | 提交后查看 | 验证查看选用信息数据源仅为已提交关系记录 | P0 | API + DB | chooseRecord 只包含 rel_record，不包含 choose_temp | `P00001594` 适合只读 | 第一批新增 |
| A012 | 规则检查 | 验证海外查看选用信息规则检查提交后含三类规则 | P1 | API + DB | 返回搭载建议不符、配置被修改、必选未选三类统计 | 已提交关系 fixture | 第一批只读 |
| A013 | 应用率/破坏率 | 验证配置表详情页展示配置货架应用率与货架破坏率 | P0 | API + DB | `applicationRate`、`breakRate` 与 DB 快照/当前值计算一致 | 需已提交关系和快照值 | 第一批只读 |
| A014 | 发布前二次确认 | 验证提交阀点审批存在三类问题时弹出二次确认 | P0 | API | preReleaseCheck 返回未选必选/规则问题/通知问题 | 需对应问题数据 | 第一批做只读检查 |
| A015 | 符合性分析 | 验证按单元格/SKU 维度符合率计算准确性 | P0/P1 | API + DB | detailRate/overview/dataCompare 计算口径与 DB 一致 | 需已选货架和车型配置值 | 第一批先做只读样例 |
| A016 | 国家/分组只读 | 验证分组页面同步国家地区分组已发布内容且仅展示已选国家 | P0 | API | groupView 或 group query 返回国家/分组关系正确 | 已有国家/分组数据 | 第一批只读 |

## 4. 第二批可实现，但需要准备数据或真实 payload

这些用例接口基本存在，但要稳定自动化需要专用数据、真实请求样例或写数据恢复策略。

| ID | 模块 | 关联用例 | 优先级 | 阻塞点 | 需要准备的数据/资料 | 建议实现方式 |
| --- | --- | --- | --- | --- | --- | --- |
| B001 | 标准/硬件/软件选用 | 标准配置按款型、硬件按款型+分组、软件按款型+国家建立选用关系 | P0 | `chooseData` 入参复杂 | `/configContent/shelfChoose/save` 真实 payload，三页签各一份 | API 暂存 + 预览断言，提交默认关闭 |
| B002 | 同款型跨维度 | 同一款型可在不同分组下分别建立选用关系 | P0 | 需要 A款 同时存在分组A/分组B | 专用海外配置表列结构 | 先 API 暂存断言，再提交落库 |
| B003 | 一键匹配 | 一键匹配 SKU 按钮批量建立选用且与手动一致 | P1 | 需要分组/国家和 SKU 可选范围精准匹配 | 硬件分组、软件国家 SKU 样例 | `autoMatch` 返回 + DB/预览断言 |
| B004 | 置灰/绑定边界 | 国家未归入分组、无对应列、部分交集、互斥置灰 | P1/P2 | 前端置灰是 UI，但规则可用接口验证 | 多国家/多分组/部分交集配置列 | API 验证可选列/匹配结果，不验证颜色 |
| B005 | 三页签暂存隔离 | 海外选用实时保存且三页签暂存隔离 | P1 | 需要写 `product_shelf_choose_temp` | 专用可写 configContent 三页签 | save 后查 temp 和 preview |
| B006 | 快照锁定 | 建立选用关系锁定货架版本快照、发布新版本不更新快照 | P1 | 需要货架发布新版本或 DB 构造版本 | 专用货架/可发布流程 | 若发布成本高，先 DB 构造只读验证 |
| B007 | 删除选用/一键清空 | 删除按款型+分组/国家维度、一键清空清除当前货架全部 SKU | P0/P1 | 需要可恢复已选关系 | 专用已提交关系 | API cancel + DB 恢复 |
| B008 | 冲突检测 | 同维度多 SKU 值不一致触发冲突 | P0 | 需要两个 SKU 同配置项不同值 | 冲突专用货架和配置列 | `detectConflict` / `batchCheckSkuConfigConflict` |
| B009 | 跨页签移动 | 跨页签配置项占用、确认移动、暂存层逻辑删除 | P0 | 需要同配置项跨页签可移动数据 | 跨页签冲突 fixture | `detectCrossTabMove` + save + temp/DB 断言 |
| B010 | 提交落库 | 三页签统一提交并落库、data_by_row 写入、rel_record 写入 | P0 | 写库风险高 | API_AUTO 专用配置表 | `submitChooseV2`，执行后清理或重建 |
| B011 | 复制列同步 | 复制有选用关系列弹出同步复制提示、复制后关系独立 | P0/P1 | 需要可复制列和写配置表 | 专用配置表列 | `copyColSync` + DB 断言 |
| B012 | 国家范围设置 | 按分组全选国家、保存后配置列生成 | P0/P1 | `colCountry/operate` 改配置列 | 专用配置表，允许增删国家 | API 写入 + query 断言 |
| B013 | 国家分组变更审批 | 移动国家、变更预览、提交审批字段带出 | P0 | 提交审批依赖审批流 | 可移动国家 + 审批测试账号 | 第一阶段只做 preview/query，submit 暂缓 |
| B014 | 通知覆盖 | 覆盖最新货架、分组通知覆盖、覆盖后统计重算 | P0/P1 | 覆盖会改业务数据 | 未处理通知 + 可改配置表 | 先做 diff/compare，只读；覆盖需人工确认 |

## 5. 可做接口层部分自动化的用例

这些用例包含 UI 展示、按钮、跳转、置灰等，但可以拆出“后端规则”做 API 自动化。

| 模块 | 原用例方向 | API 可验证部分 | 不建议 API 验证部分 |
| --- | --- | --- | --- |
| 悬浮球入口 | 点击悬浮球默认跳标准页签、G7 跳第一个有剩余必选页签 | `/productConfig/shelfStatistics` 返回各页签剩余值；第一个非 0 页签可由测试逻辑计算 | 点击动作、路由 query、弹窗展示 |
| 列表切换 | 切换页签后列表与显示方式刷新不串数据 | `getShelfList` 按 applyScope 返回正确集合 | 前端显示方式切换、筛选控件状态 |
| 详情只读 | 详情页只读、只看差异项可用 | 详情接口返回数据；差异数据可由 compare 接口验证 | 输入框不可编辑、按钮状态 |
| SKU 单选/置灰 | SKU 单选、未选 SKU 时全部置灰、互斥置灰 | 可通过 save/autoMatch 结果验证同维度唯一键约束 | UI checkbox 置灰颜色和交互 |
| 冲突页面 | 冲突标识点击进入只读冲突页 | 冲突检测接口返回冲突列表与只读数据 | 点击跳转和页面只读状态 |
| 预览筛选 | 筛选/搜索/显示方式作用于当前视图 | preview 请求参数过滤后的返回集合 | 浏览器前进后退、面包屑状态 |
| 查看选用信息 | 非编辑态/历史版本只读正常 | chooseRecord 返回历史版本数据 | 页面按钮不可编辑 |
| 二次确认 | 查看货架详情跳转规则检查页 | preReleaseCheck 返回问题类型和目标信息 | 弹窗三按钮、跳转 |
| 通知中心 | 通知分类、状态、覆盖前置校验 | notification 查询、compare、cover 前置接口 | 飞书消息实际送达、页面通知展开 |
| 符合性分析 | 分析模式、点击符合率、弹窗对比 | detailRate/overview/dataCompare 返回率和列表 | 按钮高亮、弹窗布局 |
| 分组变更审批 | 审批中置灰、打回/通过展示 | query/countryChangeStatus 返回状态和分组数据 | 页面置灰、人工审批节点点击 |

## 6. 不建议纯 API 自动化的用例

这些建议保留人工/UI 自动化，不作为 API 自动化主目标。

| 模块 | 用例示例 | 原因 | 建议 |
| --- | --- | --- | --- |
| 前端缓存 | 海外悬浮球切换页签不重复请求统计接口 | 验证的是前端是否复用缓存，不是后端规则 | Playwright 监听 network |
| 路由/跳转 | 点击悬浮球默认跳标准页签、点击查看货架详情跳转规则检查页 | API 不关心浏览器路由 | UI 自动化 |
| 浏览器历史 | 搜索条件在面包屑/前进后退保留刷新清空 | 浏览器状态行为 | UI 自动化 |
| UI 状态 | 置灰、高亮、只读、按钮显示、tooltip、弹窗高度 | 纯前端展示 | UI 自动化或人工 |
| 导出文件 | 符合性分析数据导出 Excel | 需要文件下载、Excel 内容校验 | 可单独做下载自动化，不纳入 API 主链路 |
| 性能 | 大数据量页面加载 ≤3s、高频操作 ≤1s | 性能压测口径，不是功能 API 断言 | 独立性能测试 |
| 飞书送达 | 飞书通知到达、卡片展示 | 外部依赖强，易波动 | 只做内部通知记录，飞书做少量人工 |
| 真实审批流 | 审批节点联签、任一拒绝、主审批链完整节点 | 依赖审批系统、多人账号和状态流转 | 独立审批专项 |

## 7. 按章节的 API 自动化建议

| 章节 | 用例数 | API 自动化建议 |
| --- | ---: | --- |
| 一、悬浮球入口 | 5 | 统计数字强烈建议 API 自动化；缓存/点击跳转走 UI |
| 二、货架列表 | 6 | 列表过滤/搜索建议 API 自动化；面包屑/前进后退走 UI |
| 三、货架详情 | 10 | 详情数据、已引用、SKU 对比建议 API；只读按钮/应用车型展示可部分 API |
| 四、货架选用 | 31 | 核心选用规则建议 API 自动化，但需要真实 payload 和专用写入数据 |
| 五、冲突检测 | 25 | 冲突检测非常适合 API 自动化，但强依赖冲突 fixture |
| 六、提交前预览 | 13 | preview/ruleCheck 适合 API 自动化，筛选刷新类走 UI |
| 七、提交后落库 | 12 | 适合 API+DB 自动化，但必须使用专用配置表和写用例保护 |
| 八、提交后查看 | 13 | chooseRecord/ruleCheck 很适合只读 API 自动化 |
| 九、应用率/破坏率 | 8 | 强烈建议 API+DB 自动化，是高价值断言 |
| 十、阀点审批加签 | 13 | 表单统计/preReleaseCheck 可 API；完整审批流暂缓 |
| 十一、发布前二次确认 | 6 | preReleaseCheck 可 API；弹窗按钮走 UI |
| 十二、国内兼容回归 | 9 | 选一批 P0/P1 接口回归即可，不建议全量 |
| 十三、国家范围设置 | 10 | query 可直接做；operate/save 需要专用表 |
| 十四、配置引用同步选用关系 | 7 | 可做 API+DB，但涉及复制配置表，建议第二批 |
| 十五、复制列引用选用/冲突关系 | 5 | 可做 API+DB，建议第二批 |
| 十六、通知 | 34 | 查询/对比/前置校验可 API；飞书送达/覆盖执行需谨慎 |
| 十七、符合性分析 | 17 | detailRate/overview/dataCompare 很适合 API 自动化 |
| 十八、国家分组变更审批 | 13 | preview/query/status 可 API；审批提交和流转暂缓 |
| 十九、边界与性能 | 8 | 搜索/权限/并发可部分 API；UI/性能专项处理 |

## 8. 第一批落地顺序建议

### 第一阶段：只读、高稳定、高收益

| 顺序 | 用例组 | 建议原因 |
| ---: | --- | --- |
| 1 | 悬浮球三页签统计 | 已有自动化基础，能快速形成模板 |
| 2 | 货架列表 apply_scope 过滤 | 接口明确，断言简单 |
| 3 | 货架详情 + 已引用 | 可复用提交后关系数据 |
| 4 | 提交后查看 chooseRecord | 只读，能覆盖核心落库结构 |
| 5 | 规则检查 ruleCheckByScope/checkRule | 业务价值高 |
| 6 | 应用率/破坏率 statistics | 高价值，适合 DB 计算断言 |
| 7 | 符合性分析 detailRate/overview/dataCompare | 接口完整，适合做计算类断言 |

### 第二阶段：低风险写入，可恢复

| 顺序 | 用例组 | 前置条件 |
| ---: | --- | --- |
| 1 | 必选货架新增/删除后统计刷新 | 已有受控写入模式 |
| 2 | 选用/取消选用后统计刷新 | 已有临时关系行清理模式 |
| 3 | 暂存 save + preview | 需要真实 chooseData |
| 4 | 一键匹配 autoMatch | 需要分组/国家/SKU fixture |
| 5 | 冲突检测 detectConflict | 需要冲突专用数据 |

### 第三阶段：完整写入链路

| 顺序 | 用例组 | 风险控制 |
| ---: | --- | --- |
| 1 | 三页签 submitChooseV2 落库 | 仅在 API_AUTO 专用配置表执行 |
| 2 | 复制列同步选用关系 | 执行前备份目标列关系 |
| 3 | 国家范围设置 operate | 使用专用配置表，执行后恢复 |
| 4 | 通知覆盖 cover | 人工确认通知目标可改 |

## 9. 数据缺口与人工确认项

| ID | 缺口 | 影响用例 | 建议处理 |
| --- | --- | --- | --- |
| D001 | 专用可写海外配置表 | 选用、提交、取消、复制、国家范围设置 | 优先确认 `P00001610 / G4 / V6.2` 是否可作为 API_AUTO 专用表 |
| D002 | 真实 `chooseData` payload | save/submit/preview/冲突 | 从 YApi 或浏览器抓包提供标准/硬件/软件各一份 |
| D003 | 冲突专用货架和 SKU | 冲突检测、冲突消除、提交阻断 | 准备同维度多个 SKU 对同配置项不同值 |
| D004 | 应用率/破坏率专用样本 | statistics 计算断言 | 准备有已提交快照且部分配置表值被改的配置表 |
| D005 | 符合性分析样本 | detailRate/overview/dataCompare | 准备至少 2 个车型选用同一货架，且有符合/不符合混合 |
| D006 | 未处理通知样本 | 通知对比/覆盖/preReleaseCheck | 优先只读查询；覆盖前人工确认 |
| D007 | 审批测试账号和审批流 | 阀点加签、国家分组审批 | 建议作为独立专项，不阻塞第一批 API |

## 10. 建议本次人工 Review 决策

请人工确认以下勾选项：

| 决策项 | 推荐值 | 说明 |
| --- | --- | --- |
| 第一批是否只做只读 + 可恢复写入 | 是 | 风险最低，最容易稳定产出 |
| `P00001594` 是否继续作为只读 fixture | 是 | 已验证统计接口和 DB 断言稳定 |
| `P00001610` 是否可作为写入候选 | 待确认 | 若可用，可推进 save/submit/冲突/复制 |
| 是否要求开发补 YApi payload | 是 | save/submit/chooseData 没有真实样例会很脆 |
| 飞书/审批是否纳入 API 第一批 | 否 | 外部依赖重，建议单独专项 |
| UI 置灰/跳转/缓存是否纳入 API 自动化 | 否 | 应交给 UI 自动化或人工 |

## 11. 推荐优先转换为代码的具体用例

第一批建议先从以下 12 条开始生成 API 自动化代码：

1. 【P0】验证海外配置表启用悬浮球并展示三页签剩余必选总和。
2. 【P0】验证三页签货架列表分别按 apply_scope 过滤。
3. 【P0】验证海外货架详情页基础展示且已引用区域显示款型。
4. 【P1】验证选用界面对比 SKU 与配置列差异且按状态筛选。
5. 【P0】验证海外预览配置三视图、各视图页签构成及固定显示方式。
6. 【P1】验证海外预览规则检查仅含两类规则且数据源为已提交+暂存合并。
7. 【P0】验证查看选用信息数据源仅为已提交关系记录。
8. 【P1】验证海外查看选用信息规则检查提交后含三类规则。
9. 【P0】验证配置表详情页展示配置货架应用率与货架破坏率。
10. 【P0】验证提交阀点审批存在三类问题时弹出二次确认。
11. 【P1】验证按单元格维度符合率计算准确性。
12. 【P1】验证按 SKU 维度符合率计算准确性。

第二批在拿到专用写入数据和 payload 后，再转换：

1. 【P0】验证标准配置按款型建立选用关系。
2. 【P0】验证硬件差异按款型+分组建立选用关系。
3. 【P0】验证软件差异按款型+国家建立选用关系。
4. 【P0】验证同一款型可在不同分组下分别建立选用关系。
5. 【P1】验证一键匹配 SKU 按钮批量建立选用且与手动一致。
6. 【P0】验证硬件差异/软件差异同维度多 SKU 值不一致触发冲突。
7. 【P0】验证海外三页签选用统一提交并落库。
8. 【P1】验证海外取消选用提交后删除展开关联记录。
9. 【P0】验证保存国家范围生效配置列按选定国家生成。
10. 【P0】验证复制有选用关系的列弹出是否同步复制提示。

