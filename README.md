# 文物修复保护档案系统

文物修复师、检测分析师和保护规划师共同管理可移动文物的检测评估、修复方案和预防性保护记录，核验修复效果后按年度汇总保护成果报告。

界面使用 Vue 3 + Vite + TypeScript，服务使用 FastAPI（Python）。
两边各自独立启动，前端 dev server 已关掉自动打开页面，启动后按终端打印的地址手工打开。

## 目录结构

```text
.
├── frontend/                 Vue 3 + Vite + TypeScript 前端
│   ├── src/views/WorkbenchView.vue|tsx  全部模块共享工作台
│   ├── src/data/modules.ts              18个业务模块配置
│   ├── src/api/              统一请求封装
│   └── vite.config.ts        dev server 配置（open: false）
├── backend/                  FastAPI（Python） 后端
│   ├── app/routers/resource.py  通用查询/导出/登记/动作接口
│   ├── app/routers/authorization.py  科研授权工作台固定路由
│   ├── app/services/<key>.py    每个模块独立领域逻辑
│   ├── app/services/authorization/  母版/衍生件分开授权规则引擎与台账
│   ├── app/services/base.py     共享服务骨架
│   └── app/store.py          内存/SQLite 数据仓库、单模块与多模块事务
├── .gitignore
└── docker-compose.yml
```

## 启动

### 后端

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./run.sh
```

健康检查：`curl http://127.0.0.1:8000/api/health`

### 前端

```bash
cd frontend
npm ci
npm run dev
```

前端默认监听 `http://127.0.0.1:5173/`，dev server 不会自动打开浏览器，
需要自己访问。`/api` 由 vite 代理到后端 `http://127.0.0.1:8000`。

## 业务模块

| 模块 | 目录 | 业务对象 | 主要字段 |
| --- | --- | --- | --- |
| 文物登记 | `artifact_register` | 藏品档案 | 藏品编号、藏品名称、年代 |
| 病害评估 | `damage_assess` | 评估记录 | 关联藏品、病害类型、病害程度 |
| 材料分析 | `material_analysis` | 分析报告 | 分析样品、分析方法、成分结果 |
| 修复方案 | `restore_plan` | 方案文档 | 关联藏品、修复目标、修复工艺 |
| 修复实施 | `restore_process` | 实施记录 | 关联方案、操作步骤、使用材料 |
| 修复验收 | `restore_accept` | 验收记录 | 关联方案、验收项目、验收标准 |
| 环境监控 | `env_monitor` | 环境记录 | 监测区域、温度、湿度 |
| 虫霉防治 | `pest_control` | 防治记录 | 监测区域、虫害种类、霉变程度 |
| 展览筹划 | `exhibit_plan` | 展览项目 | 展览名称、展览主题、借展文物 |
| 外借管理 | `loan_out` | 借展档案 | 藏品编号、借用单位、借展项目 |
| 运输记录 | `transport_record` | 运输档案 | 运输任务、文物清单、运输方式 |
| 保险管理 | `insurance_policy` | 保单档案 | 关联文物、保险公司、保险金额 |
| 数字化项目 | `digitize_project` | 采集任务 | 关联藏品、采集方式、分辨率 |
| 技艺培训 | `skill_training` | 培训记录 | 培训主题、培训对象、培训讲师 |
| 学术成果 | `research_pub` | 研究成果 | 成果标题、研究领域、作者 |
| 年度报告 | `annual_report` | 保护年报 | 报告年份、保护项目、完成数量 |
| 设备校准 | `equipment_calib` | 计量档案 | 设备名称、设备型号、校准参数 |
| 标准管理 | `standard_reg` | 标准文献 | 标准编号、标准名称、发布机构 |

## 数字化素材科研授权工作台

入口：前端导航「科研授权工作台」（路由 `/authorization`），后端固定前缀 `/api/authorization`，
领域逻辑位于 `backend/app/services/authorization/`，与通用资源路由相互独立。

规则要点（对应业务约定）：

- **母版/衍生件分开授权**：科研授权单逐项标明具体素材范围，母版仅限馆内科研、不向外开放；
  低清衍生件凭独立授权书使用，且仅限授权书列明的用途、内容与许可刊物（主刊、副刊均在名单内）。
- **撤回只影响覆盖范围**：母版撤回后，范围外低清授权继续有效；撤回覆盖所选衍生素材时，
  对应授权书失效，待确认稿不得在无有效授权时办成已发表。
- **唯一首发位**：同一素材只允许在主刊、副刊中的一期首次亮相；主刊回传清样与副刊确认
  同时提交时按批次处理，持馆方已发出有效取件凭据一方仲裁胜出，同刊重复申请合并去重。
- **三态可分辨**：每件稿件的后续结果明确为「可发表 / 等待 / 本次不能用图」，
  确认发表时凭科研授权单与授权书核对，并固化当时的独立授权依据；旧稿保留原授权，撤回不溯及既往。
- **凭据与回执可查证**：已发取件凭据始终保留查回；不可继续办理时停用并出具明确回执，
  副刊那一期的实际决定可按期号查询。

### 测试

```bash
# 领域规则单元测试（20 项，标准库 unittest，无需第三方依赖）
cd backend && PYTHONPATH=. .venv/bin/python /workspace/tests/test_authorization.py

# 端到端 HTTP 场景（需先启动后端，27 项检查）
.venv/bin/python -I /workspace/tests/e2e_authorization.py
```

## 约定

- 全部模块共享`frontend/src/views/WorkbenchView.vue|tsx`和一套资源路由。
- 各模块的校验和状态流转位于对应的服务文件中。
- 列表接口统一返回 `{ items, total, page, size }`，动作接口统一返回 `{ ok, message }`。
- 状态流转只允许在 `app/services` 里改，路由层不做业务判断。
