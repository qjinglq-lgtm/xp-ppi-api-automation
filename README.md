# API Automation Framework

基于 `pytest` 的 API 自动化测试项目骨架，适用于：

- 多环境切换
- 登录认证与 token 复用
- 公共请求封装
- 业务接口分层
- 测试数据与 fixture 管理
- HTML / JUnit 报告生成

## 目录结构

```text
api-automation
|-- apis
|   |-- auth_api.py
|   `-- demo_api.py
|-- agents
|   |-- api_automation_agent.md
|   `-- templates
|-- auth
|   |-- playwright_login.py
|   `-- session_manager.py
|-- assertions
|   |-- response_assert.py
|   `-- schema_assert.py
|-- commons
|   |-- constants.py
|   `-- logger.py
|-- configs
|   |-- config.dev.yaml
|   |-- config.test.yaml
|   `-- users.example.yaml
|-- core
|   |-- auth.py
|   |-- client.py
|   |-- config.py
|   `-- context.py
|-- fixtures
|   `-- common_fixtures.py
|-- models
|   |-- auth_models.py
|   `-- response_models.py
|-- reports
|   `-- .gitkeep
|-- scripts
|   |-- open_playwright_codegen.ps1
|   `-- run_tests.ps1
|-- states
|   `-- .gitkeep
|-- testdata
|   `-- auth_cases.yaml
|-- tests
|   |-- conftest.py
|   |-- smoke
|   |   `-- test_login_demo.py
|   `-- api
|       `-- test_demo_get_profile.py
|-- utils
|   |-- file_loader.py
|   `-- report.py
|-- .gitignore
|-- pytest.ini
|-- README.md
`-- requirements.txt
```

## 快速开始

1. 安装依赖

```powershell
cd D:\XPeng\xp-ppi\api-automation
pip install -r requirements.txt
```

2. 复制账号配置

```powershell
Copy-Item .\configs\users.example.yaml .\configs\users.yaml
```

3. 安装 Playwright 浏览器

```powershell
python -m playwright install chromium
```

4. 按实际接口修改环境配置

- `configs/config.dev.yaml`
- `configs/config.test.yaml`

5. 如果是 SSO / Cookie 系统，先打开录制器录制登录步骤

```powershell
.\scripts\open_playwright_codegen.ps1
```

录制完成后，把关键步骤或生成代码发给我，我会把它整理进 `auth/playwright_login.py`。

6. 单独生成登录态

```powershell
python .\scripts\generate_login_state.py --env test
```

7. 执行用例

```powershell
pytest --env=test
```

或使用脚本生成带时间戳的报告：

```powershell
.\scripts\run_tests.ps1 -Env test
```

## 分层说明

- `configs/`: 多环境与账号配置
- `core/`: 配置加载、上下文、认证、HTTP 客户端
- `auth/`: Playwright 登录、storage state、session 复用
- `agents/`: API 自动化生成 agent 的流程、规则和输出模板
- `apis/`: 按业务域封装接口调用
- `models/`: 请求体、响应体、数据模型
- `assertions/`: 响应断言、结构断言
- `core/db.py`: MySQL 查询客户端
- `fixtures/`: 可复用的 pytest fixture
- `testdata/`: 用例数据文件
- `tests/`: 按模块组织测试用例
- `commons/`: 常量、日志等公共能力
- `reports/`: HTML / XML 报告输出目录

## 推荐演进方向

- 接入 YApi / OpenAPI 导出
- 接入源码扫描生成接口元数据
- 增加数据库断言模块
- 接入 Allure 报告
- 增加 CI 执行脚本

## 数据库断言

测试环境数据库密码不写入配置文件，运行 DB 断言前先设置环境变量：

```powershell
$env:PPI_DB_PASSWORD="your_password"
pytest --env=test -m db
```

`db_client` fixture 提供 `fetch_one`、`fetch_all`、`execute`。默认禁止写 SQL，避免误改测试库；如果确实要做清理 SQL，需要在环境配置中显式打开 `database.allow_write_queries`。

### Write tests

Tests marked with `@pytest.mark.write` can mutate test data. They are skipped by default.

Run safe read-only tests:
```powershell
python -m pytest tests/api/test_product_shelf_statistics.py --env=test -q
```

Run product shelf realtime mutation tests:
```powershell
python -m pytest tests/api/test_product_shelf_statistics_realtime.py --env=test --enable-write-tests -q
```

You can also enable them with an environment variable:
```powershell
$env:PPI_ENABLE_WRITE_TESTS="true"
python -m pytest tests/api/test_product_shelf_statistics_realtime.py --env=test -q
Remove-Item Env:\PPI_ENABLE_WRITE_TESTS
```
