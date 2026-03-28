# Electricity Cost Audit V2 重构蓝图

更新时间: 2026-03-27

## 1. 文档目标

这份文档用于指导当前 `electricity_cost_audit_v1` 从“主链路可跑通的 MVP”演进为“可追踪、可复现、规则驱动、支持人工复核的审计 Agent 框架”。

当前版本的定位没有问题:

- 先验证 `文件/JSON -> 标准化 -> 规则审计 -> Agent 复核 -> 报告` 主链路。
- 先把最小系统搭起来，再补持久化、规则驱动和工程化能力。

下一阶段的目标也很明确:

- 保留现有 API 主路，不推倒重来。
- 强化过程持久化，而不是只存最终结果。
- 让政策版本真正驱动规则选择和规则参数。
- 让 Agent 节点从“命名上的 agent”升级为“可解释的处理单元”。

## 2. 目标架构总览

```text
[Frontend / API / Batch]
  |
  v
[Application Layer]
  |- IngestionService
  |- AuditRunService
  |- ReviewService
  |
  v
+--------------------------------------+
| Parse Domain                         |
| load -> detect -> extract            |
|      -> normalize -> validate        |
|      -> score / review flag          |
+--------------------------------------+
  |
  v
+--------------------------------------+
| Audit Orchestrator                   |
| create_task / create_run             |
| load_policy_candidates               |
| build_policy_snapshot                |
| compile_rule_set                     |
| run_rule_checks                      |
| triage                               |
| agent_reasoning / evidence           |
| review_gate                          |
| report_builder                       |
+--------------------------------------+
  |
  +-------------------------------+
  |                               |
  v                               v
[Rule Engine]                 [Agent Runtime]
  |- base rule pack             |- anomaly reasoner
  |- temporal rule pack         |- evidence collector
  |- rule registry              |- report composer
  |- deterministic executors    |- future LLM/tool runtime
  |- threshold config
  |- severity policy
  |
  v
[Persistence]
  |- audit_tasks
  |- audit_runs
  |- audit_run_steps
  |- parser_jobs
  |- policy_versions
  |- rule_definitions
  |- policy_rule_bindings
  |- policy_source_materials
  |- rule_publications
  |- rule_check_results
  |- evidence_items
  |- review_tasks
```

这里补充一个关键设计原则:

- 审计运行时只使用“已发布”的规则快照，不直接依赖实时 web 检索。
- web 检索用于更新时效性规则，但应走单独的“规则刷新流程”。
- 这样可以兼顾时效性、稳定性和可复现性。

## 3. 数据库表设计

设计原则:

- `task` 和 `run` 分离: 一个业务审计任务可以有多次执行 run。
- `step` 单独持久化: 每个工作流节点都可回放。
- `policy` 和 `rule` 分离: 政策负责适用范围，规则负责执行逻辑。
- `snapshot` 固化在 run 上: 历史审计结果可复现。
- 先以增量改造为主，尽量兼容现有表和现有接口。

### 3.1 建议保留并增强的现有表

#### `audit_tasks`

用途:

- 表示一个业务审计任务，强调“业务对象”而不是“执行过程”。

建议保留字段:

- `id`
- `audit_task_code`
- `customer_id`
- `bill_month`
- `province_code`
- `market_participation_status`
- `status`
- `overall_result`
- `risk_level`
- `standardized_payload`
- `final_report_json`
- `report_markdown`
- `created_at`
- `updated_at`

建议新增字段:

- `latest_run_id`: 指向最后一次执行。
- `source_type`: `json_upload/file_upload/demo/batch`。
- `source_ref`: 原始文件或外部任务引用。
- `current_review_status`: `not_required/pending/in_review/completed`。

说明:

- 当前 `audit_tasks` 已经可作为业务主表，不必删除。
- 后续把“每次执行”的状态拆到 `audit_runs`，这里保留聚合结果即可。

#### `parser_jobs`

用途:

- 记录一次解析过程和解析结果。

建议保留字段:

- `id`
- `task_code`
- `source_type`
- `document_type`
- `extractor_name`
- `file_path`
- `filename`
- `parse_status`
- `raw_extraction_json`
- `standardized_json`
- `validation_errors`
- `warnings`
- `trace_json`
- `audit_task_id`
- `created_at`
- `updated_at`

建议新增字段:

- `parser_version`
- `normalizer_name`
- `schema_version`
- `confidence_score`
- `requires_review`
- `missing_fields_json`
- `review_reason`

说明:

- 当前 `parser_jobs` 已经有 trace 雏形，非常适合增强成“可回看”的解析记录。
- 不建议再用大量默认值掩盖缺失字段，应该把缺失和置信度显式落库。

#### `policy_versions`

用途:

- 记录政策版本和适用范围。

建议保留字段:

- `id`
- `policy_code`
- `policy_type`
- `province_code`
- `city_code`
- `applicable_user_type`
- `applicable_market_status`
- `effective_from`
- `effective_to`
- `rule_json`
- `source_title`
- `source_url`
- `created_at`
- `updated_at`

建议新增字段:

- `version_no`
- `policy_status`: `draft/active/deprecated`
- `source_hash`
- `scope_json`
- `compiled_rule_profile_json`

说明:

- `rule_json` 在过渡期可继续保留。
- 长期目标是让 `rule_json` 逐步退化为兼容字段，真正执行逻辑迁到 `rule_definitions + policy_rule_bindings`。

### 3.2 建议新增的核心表

#### `audit_runs`

用途:

- 记录一次实际执行 run。
- 一个 `audit_task` 可以对应多次 `audit_run`，支持重跑、重试、规则版本升级后的复算。

核心字段建议:

| 字段 | 含义 |
| --- | --- |
| `id` | 主键 |
| `audit_task_id` | 关联业务任务 |
| `run_no` | 第几次运行 |
| `trigger_type` | `api/manual/retry/batch` |
| `workflow_version` | 工作流版本 |
| `state_schema_version` | 状态结构版本 |
| `parser_job_id` | 输入来源的解析记录 |
| `status` | `created/running/failed/completed` |
| `overall_result` | 审计结论 |
| `risk_level` | 风险等级 |
| `needs_agent_review` | 是否进入 Agent 复核 |
| `needs_human_review` | 是否进入人工复核 |
| `policy_snapshot_json` | 本次 run 固化的政策快照 |
| `compiled_rule_set_json` | 本次 run 实际执行的规则集合快照 |
| `report_payload_json` | 最终报告结构化结果 |
| `error_code` | 失败码 |
| `error_message` | 失败原因 |
| `started_at` | 开始时间 |
| `finished_at` | 结束时间 |
| `created_at` | 创建时间 |
| `updated_at` | 更新时间 |

索引建议:

- `(audit_task_id, run_no)` 唯一索引
- `status`
- `created_at`

#### `audit_run_steps`

用途:

- 记录每个工作流节点或 agent step 的执行明细。
- 这是后续“可解释性”和“面试可讲性”的关键表。

核心字段建议:

| 字段 | 含义 |
| --- | --- |
| `id` | 主键 |
| `audit_run_id` | 关联执行 run |
| `step_seq` | 顺序号 |
| `step_name` | 节点名，如 `compile_rule_set` |
| `step_type` | `system/rule/agent/review/report` |
| `actor_type` | `workflow_node/rule_executor/agent/human` |
| `actor_name` | 执行者标识 |
| `status` | `created/running/succeeded/failed/skipped` |
| `input_summary_json` | 输入摘要 |
| `output_summary_json` | 输出摘要 |
| `decision_json` | 决策摘要，如 triage 决策 |
| `error_code` | 失败码 |
| `error_message` | 失败信息 |
| `duration_ms` | 耗时 |
| `started_at` | 开始时间 |
| `finished_at` | 结束时间 |
| `created_at` | 创建时间 |

索引建议:

- `(audit_run_id, step_seq)` 唯一索引
- `step_name`
- `status`

#### `rule_definitions`

用途:

- 维护规则元数据和执行器入口。

核心字段建议:

| 字段 | 含义 |
| --- | --- |
| `id` | 主键 |
| `rule_code` | 规则编码，例如 `TOU_TOTAL_MATCH` |
| `rule_name` | 规则名称 |
| `rule_layer` | `base/temporal` |
| `rule_type` | `consistency/threshold/policy_gate/calculation` |
| `description` | 规则说明 |
| `executor_key` | 对应代码执行器，例如 `tou_total_match` |
| `input_contract_json` | 所需输入字段声明 |
| `config_schema_json` | 配置结构定义 |
| `default_severity` | 默认严重程度 |
| `maintenance_mode` | `manual/web_refresh/mixed` |
| `enabled` | 是否启用 |
| `created_at` | 创建时间 |
| `updated_at` | 更新时间 |

说明:

- 当前 3 条硬编码规则应该优先迁入这个表。
- 代码层保留执行器 registry，通过 `executor_key` 查找具体函数。
- `base` 规则表示长期稳定、很少变化的规则。
- `temporal` 规则表示受地区、政策、时间窗口影响的规则。

#### `policy_rule_bindings`

用途:

- 定义某个政策版本实际启用哪些规则，以及这些规则的参数。

核心字段建议:

| 字段 | 含义 |
| --- | --- |
| `id` | 主键 |
| `policy_version_id` | 关联政策版本 |
| `rule_definition_id` | 关联规则定义 |
| `rule_order` | 执行顺序 |
| `enabled` | 是否启用 |
| `threshold_params_json` | 阈值参数 |
| `severity_override` | 覆盖严重级别 |
| `evidence_requirements_json` | 所需证据声明 |
| `created_at` | 创建时间 |
| `updated_at` | 更新时间 |

说明:

- 这是把“政策版本”和“规则执行”真正接起来的关键表。
- 后续 `compile_rule_set` 节点的职责就是把这里的内容编译成本次 run 的 `compiled_rule_set_json`。

#### `policy_source_materials`

用途:

- 保存通过 web 检索、人工录入、政策导入等方式收集到的原始政策材料。
- 它不是直接可执行规则，而是“时效规则的原料层”。

核心字段建议:

| 字段 | 含义 |
| --- | --- |
| `id` | 主键 |
| `source_type` | `web/manual/file/api` |
| `source_url` | 来源链接 |
| `source_title` | 标题 |
| `jurisdiction_code` | 区域编码 |
| `effective_from` | 生效时间 |
| `effective_to` | 失效时间 |
| `raw_content_json` | 原始内容 |
| `normalized_summary_json` | 归一化摘要 |
| `extract_status` | `raw/normalized/reviewed/rejected` |
| `confidence_score` | 提取置信度 |
| `created_at` | 创建时间 |
| `updated_at` | 更新时间 |

说明:

- web 检索结果不要直接进入 `policy_rule_bindings`。
- 应先进入材料层，再经过整理、审核、发布，最后才成为可执行规则。

#### `rule_publications`

用途:

- 记录一批规则快照的发布结果，供运行时直接使用。

核心字段建议:

| 字段 | 含义 |
| --- | --- |
| `id` | 主键 |
| `publication_code` | 发布编号 |
| `publication_type` | `base_only/temporal_only/mixed` |
| `scope_json` | 生效范围 |
| `snapshot_json` | 已发布规则快照 |
| `status` | `draft/published/rolled_back` |
| `published_by` | 发布人 |
| `published_at` | 发布时间 |
| `created_at` | 创建时间 |
| `updated_at` | 更新时间 |

说明:

- 审计运行时优先读取 `rule_publications.snapshot_json`，而不是临时拼接所有原始规则。
- 这样能保证同一批次审计使用的是同一套规则快照。

#### `rule_check_results`

用途:

- 记录每条规则在某次 run 中的执行结果。

建议从当前表增强为:

| 字段 | 含义 |
| --- | --- |
| `id` | 主键 |
| `audit_run_id` | 关联执行 run |
| `audit_task_id` | 兼容查询和汇总 |
| `rule_id` | 规则编码 |
| `rule_version` | 规则版本或执行器版本 |
| `policy_code` | 来源政策 |
| `status` | `pass/warning/fail/skipped` |
| `severity` | 严重程度 |
| `needs_agent` | 是否建议进入 agent |
| `expected_value` | 期望值 |
| `actual_value` | 实际值 |
| `deviation_value` | 偏差值 |
| `confidence_score` | 判定置信度 |
| `evidence_bundle_json` | 命中的证据引用 |
| `message` | 说明 |
| `created_at` | 创建时间 |

说明:

- 当前表已经很好用，不建议废弃，只建议补 `audit_run_id` 和更多上下文字段。

#### `evidence_items`

用途:

- 将现在字符串级的 `evidence_refs` 升级为结构化证据。

核心字段建议:

| 字段 | 含义 |
| --- | --- |
| `id` | 主键 |
| `audit_run_id` | 关联执行 run |
| `audit_run_step_id` | 来源 step |
| `evidence_type` | `policy/bill_field/line_item/event/parser_warning` |
| `evidence_key` | 证据标识 |
| `source_kind` | `policy_db/parser_json/standardized_bill/manual_review` |
| `source_ref` | 来源引用 |
| `snippet_text` | 文本证据摘要 |
| `structured_payload_json` | 结构化证据内容 |
| `confidence_score` | 证据可信度 |
| `created_at` | 创建时间 |

说明:

- 这张表能直接提升报告生成、Agent 推理和人工复核体验。

#### `review_tasks`

用途:

- 承接需要人工复核的案件。

核心字段建议:

| 字段 | 含义 |
| --- | --- |
| `id` | 主键 |
| `audit_run_id` | 关联执行 run |
| `audit_run_step_id` | 来源 step |
| `review_type` | `parser/audit/policy/evidence` |
| `queue_reason` | 入队原因 |
| `status` | `pending/in_review/resolved/rejected` |
| `assignee` | 处理人 |
| `review_payload_json` | 复核上下文 |
| `resolution_json` | 处理结果 |
| `created_at` | 创建时间 |
| `updated_at` | 更新时间 |

### 3.3 表关系草图

```text
audit_tasks
  |
  +--< audit_runs
          |
          +--< audit_run_steps
          |
          +--< rule_check_results
          |
          +--< evidence_items
          |
          +--< review_tasks
          |
          +--> parser_jobs

policy_versions
  |
  +--< policy_rule_bindings >-- rule_definitions

policy_source_materials
  |
  +--> rule_publications
```

### 3.4 迁移策略建议

第一阶段只做增量表，不破坏现有接口:

- 保留 `audit_tasks`
- 保留 `parser_jobs`
- 保留 `policy_versions`
- 保留 `rule_check_results`
- 新增 `audit_runs`
- 新增 `audit_run_steps`
- 新增 `rule_definitions`
- 新增 `policy_rule_bindings`
- 新增 `policy_source_materials`
- 新增 `rule_publications`
- 新增 `evidence_items`
- 新增 `review_tasks`

第二阶段再做字段迁移:

- 为 `rule_check_results` 增加 `audit_run_id`
- 为 `audit_tasks` 增加 `latest_run_id`
- 为 `parser_jobs` 增加 `confidence_score` 和 `requires_review`

### 3.5 状态模型约定

为了避免把“系统失败”“审计异常”“人工复核”混成一个状态，建议明确拆成三层:

#### `execution_status`

表示系统执行状态:

- `created`
- `running`
- `succeeded`
- `failed`
- `partial_success`

#### `outcome_status`

表示审计结果状态:

- `normal`
- `abnormal`
- `need_agent_review`
- `need_human_review`
- `system_failed`

#### `review_status`

表示复核状态:

- `not_required`
- `pending`
- `in_review`
- `resolved`
- `rejected`

补充说明:

- 规则命中异常不等于系统失败。
- 解析低置信度不等于执行失败，但应进入复核或质量告警。
- `audit_runs` 记录 run 级状态。
- `audit_run_steps` 记录 step 级状态和错误上下文。

## 4. 目录重构建议

重构目标:

- 让“业务逻辑”和“基础设施”解耦。
- 让 workflow、rules、parser、agent 各自独立。
- 保持迁移过程可分阶段完成。

### 4.1 目标目录结构

```text
electricity_cost_audit_v1/
  api/
    routes/
    dto/
    dependencies/
  application/
    services/
    orchestrators/
    commands/
  domain/
    audit/
      entities/
      workflow/
      policies/
      reports/
    parser/
      extractors/
      normalizers/
      validators/
    rules/
      registry/
      executors/
      compiler/
    agents/
      anomaly_reasoner/
      evidence_collector/
      report_composer/
  infrastructure/
    db/
      models/
      repositories/
      sql/
    llm/
    ocr/
    storage/
  frontend/
  docs/
  scripts/
```

### 4.2 当前目录到目标目录的映射建议

| 当前目录 | 目标目录 | 说明 |
| --- | --- | --- |
| `app/` | `api/` + `infrastructure/db/` | 路由和底层配置拆开 |
| `services/` | `application/services/` | service 保持应用层角色 |
| `graph/` | `domain/audit/workflow/` | workflow 归入审计领域 |
| `nodes/` | `domain/audit/workflow/nodes/` | 节点与 workflow 放一起 |
| `parser/` | `domain/parser/` | 解析能力收敛到 parser 领域 |
| `rules/` | `domain/rules/` | 规则注册、编译、执行统一 |
| `models/` | `infrastructure/db/models/` | ORM 属于基础设施 |
| `schemas/` | `api/dto/` | API 入参与出参模型 |
| `sql/` | `infrastructure/db/sql/` | SQL 脚本下沉 |

### 4.3 建议的分阶段迁移顺序

阶段 A:

- 不改 import 大结构。
- 先新增 `docs/` 和 `infrastructure/db/sql/`。
- 新表和 SQL 先落好。

阶段 B:

- 新增 `application/` 和 `domain/` 目录。
- 新逻辑优先写入新目录。
- 旧目录中的 `services/graph/nodes/rules` 逐步代理到新实现。

阶段 C:

- API 层只保留 controller 和 DTO。
- 业务逻辑完全迁到 `application + domain`。

## 5. Workflow 改造草图

### 5.1 当前流程

```text
ingest
  -> rule_identifier
  -> rule_engine
  -> triage
  -> anomaly_reasoner?
  -> evidence_agent?
  -> report
```

当前流程的优点:

- 足够简单，验证主路很快。

当前流程的不足:

- `task` 与 `run` 没拆开。
- `policy` 和 `rule` 还没有真正联动。
- 节点没有 step 级持久化。
- Agent 节点没有明确的输入输出契约。
- 没有区分“长期稳定规则”和“时效性规则”的来源和更新机制。

### 5.2 目标流程

```text
receive_request
  -> create_or_load_task
  -> create_run
  -> parse_input?                  # 文件审计时进入
  -> validate_standardized_bill
  -> load_base_rules
  -> load_policy_candidates
  -> load_published_temporal_rules
  -> build_policy_snapshot
  -> compile_rule_set
  -> run_rule_checks
  -> persist_rule_results
  -> triage
  -> anomaly_reasoner?             # 高风险或复杂异常进入
  -> evidence_collector?
  -> review_gate?
  -> build_report
  -> finalize_run
  -> update_task_summary
```

### 5.3 建议的节点职责

| 节点 | 输入 | 输出 | 必须持久化 |
| --- | --- | --- | --- |
| `create_or_load_task` | 请求上下文 | `audit_task_id` | `audit_tasks` |
| `create_run` | `audit_task_id` | `audit_run_id` | `audit_runs` |
| `parse_input` | 文件 | `parser_job_id`, `standardized_bill` | `parser_jobs`, `audit_run_steps` |
| `validate_standardized_bill` | 标准化账单 | `validation_result` | `audit_run_steps` |
| `load_policy_candidates` | 标准化账单 | 候选政策集 | `audit_run_steps` |
| `load_base_rules` | 标准化账单 | 基础规则集 | `audit_run_steps` |
| `load_published_temporal_rules` | 标准化账单, 政策候选 | 已发布时效规则集 | `audit_run_steps` |
| `build_policy_snapshot` | 候选政策集 | 固化政策快照 | `audit_runs`, `audit_run_steps` |
| `compile_rule_set` | 基础规则集, 时效规则集, 政策快照 | 可执行规则集 | `audit_runs`, `audit_run_steps` |
| `run_rule_checks` | 规则集, 账单 | 规则结果列表 | `rule_check_results`, `audit_run_steps` |
| `triage` | 规则结果 | 风险等级, 分流结果 | `audit_run_steps` |
| `anomaly_reasoner` | 异常规则, 证据 | 根因假设 | `audit_run_steps` |
| `evidence_collector` | 规则结果, 政策快照 | 结构化证据 | `evidence_items`, `audit_run_steps` |
| `review_gate` | 风险结论 | 是否转人工 | `review_tasks`, `audit_run_steps` |
| `build_report` | 全部上下文 | 报告 | `audit_runs`, `audit_run_steps` |
| `finalize_run` | 报告, 状态 | run 完结 | `audit_runs` |
| `update_task_summary` | run 结果 | task 聚合结果 | `audit_tasks` |

### 5.4 状态对象建议

建议把当前 `AuditState` 拆为 4 类信息:

```text
RunContext
  - audit_task_id
  - audit_run_id
  - workflow_version
  - parser_job_id

InputContext
  - standardized_bill
  - parser_warnings
  - parser_confidence

DecisionContext
  - policy_snapshot
  - compiled_rule_set
  - rule_check_results
  - risk_level
  - needs_agent_review
  - needs_human_review

OutputContext
  - issues
  - evidence_items
  - next_actions
  - report_payload
```

这样做的好处:

- 节点边界更清楚。
- 更容易做 step 持久化。
- 后续接 LLM、工具调用和人工复核时不容易把 state 搞乱。

### 5.5 规则驱动的执行方式

规则执行建议改成两层:

1. 编译层

- 输入: `base_rules + published_temporal_rules + policy_snapshot`
- 输出: `compiled_rule_set`

2. 执行层

- 输入: `compiled_rule_set + standardized_bill`
- 输出: `rule_check_results`

示意:

```text
policy_versions
  + policy_rule_bindings
  + rule_definitions
  + published temporal rules
    -> compile_rule_set()
    -> [
         {
           "rule_code": "MAX_DEMAND_OVER_CONTRACT",
           "executor_key": "max_demand_over_contract",
           "params": {"over_limit_ratio": 1.05},
           "severity": "high",
           "rule_layer": "base",
           "evidence_requirements": [...]
         }
       ]
    -> execute_rule_set()
```

代码层建议:

- `domain/rules/registry/` 维护执行器注册表
- `domain/rules/compiler/` 负责把政策配置编译成运行时规则
- `domain/rules/executors/` 放具体执行函数

### 5.6 基础规则与时效规则的分层策略

建议明确拆成两类规则:

#### 基础规则 `base rules`

特征:

- 长期稳定
- 口径相对固定
- 不依赖频繁政策变更
- 适合直接沉淀为代码执行器和常驻规则定义

典型例子:

- 分时电量合计是否等于总电量
- 账单行项目合计是否等于表头金额
- 最大需量是否超过合同需量
- 字段完整性校验

处理方式:

- 常驻规则库
- 由开发或规则管理员人工维护
- 变更频率低
- 每次变更做版本升级

#### 时效规则 `temporal rules`

特征:

- 与地区、时间、市场化政策、监管文件强相关
- 需要基于外部材料更新
- 容易出现新旧政策并存和时间切片

典型例子:

- 某省某月尖峰/深谷分时口径调整
- 市场化用户结算规则变化
- 功率因数考核阈值变化
- 代理购电用户政策过渡规则

处理方式:

- 先通过 web 检索或政策文件采集到 `policy_source_materials`
- 再做结构化提取和人工确认
- 最后发布到 `rule_publications`
- 审计运行时只使用“已发布”的 temporal rules

关键结论:

- 不建议让审计请求在运行时直接联网搜索并即时改规则。
- 正确做法是“离线刷新规则，在线消费快照”。

### 5.7 双工作流设计

为了兼顾稳定性和时效性，建议系统内部长期保留两条工作流:

#### A. 审计执行工作流

用途:

- 接收账单并给出审计结果

特点:

- 低延迟
- 高稳定性
- 可复现
- 只消费已发布规则

```text
receive_request
  -> create_run
  -> parse/validate
  -> load_base_rules
  -> load_published_temporal_rules
  -> compile_rule_set
  -> run_rule_checks
  -> triage
  -> agent reasoning?
  -> review gate?
  -> report
```

#### B. 规则刷新工作流

用途:

- 更新 temporal rules

特点:

- 可以异步执行
- 可以引入 web 检索、网页抽取、政策文件解析
- 允许人工审核
- 发布后才影响审计主流程

```text
collect_sources
  -> fetch_web_materials
  -> normalize_policy_materials
  -> extract_candidate_rules
  -> compare_with_current_publication
  -> review_and_approve
  -> publish_rule_snapshot
```

这两条工作流分开后，系统会有几个明显好处:

- 审计主链路不会被网络波动拖垮
- 历史审计结果可以复现
- 时效性规则更新有审核边界
- 后续接 web 检索和 LLM 提取也更安全

## 6. 推荐实施路线

### Phase 1: 先补持久化骨架

目标:

- 主链路保持可跑
- 每次审计都有 run
- 每个节点都有 step 记录

动作:

- 新增 `audit_runs`
- 新增 `audit_run_steps`
- 新增 `evidence_items`
- 在现有 workflow 每个节点进入和退出时写 step

验收标准:

- 任意一次审计都能看到 run 和 step 明细
- 失败时能定位到哪一步失败

### Phase 2: 把 3 条现有规则迁成规则注册表

目标:

- 不改变当前业务效果
- 把硬编码规则迁成“定义 + 绑定 + 执行器”模式

动作:

- 新增 `rule_definitions`
- 新增 `policy_rule_bindings`
- 把 `TOU_TOTAL_MATCH`
- 把 `BILL_LINE_SUM_MATCH`
- 把 `MAX_DEMAND_OVER_CONTRACT`
- 迁成 registry 驱动

验收标准:

- 当前 smoke case 结果不变
- 代码中不再直接写死“本次执行哪些规则”

### Phase 3: 补快照和 review gate

目标:

- 审计结果可复现
- 解析低置信度和复杂异常能进人工复核

动作:

- 在 `audit_runs` 保存 `policy_snapshot_json`
- 在 `parser_jobs` 增加 `confidence_score`
- 新增 `review_tasks`
- triage 后新增 `review_gate`

验收标准:

- 历史 run 可以回放本次用了哪些政策和规则
- 低置信度解析不会被当成正常成功直接审计

### Phase 4: 让 Agent 节点具备真正契约

目标:

- Agent 输入输出结构稳定
- 后续可以接 LLM 或工具调用而不推翻流程

动作:

- 给 `anomaly_reasoner` 定义结构化输出
- 给 `evidence_collector` 定义证据对象
- 给 `report_builder` 定义报告 DTO

验收标准:

- Agent 节点不仅有名字，还有清晰的契约和结果落库

## 7. 对当前代码的落地建议

如果按最小风险方式推进，建议先从下面几个点开始:

1. 保留现有 API 不变，只改 `services/audit_service.py` 内部调度方式。
2. 保留现有 LangGraph 主流程，但在每个节点前后写 `audit_run_steps`。
3. 保留现有 3 条规则逻辑，把它们先迁成 registry executor，不立刻追求所有规则动态化。
4. 保留 `policy_versions.rule_json` 作为过渡配置，同时引入 `policy_rule_bindings`。
5. 保留 `parser_jobs` 现有字段，在其上补 `confidence_score/requires_review/missing_fields_json`。

## 8. 本文档对应的第一批实施任务

建议后续优先按以下顺序开工:

1. 先改 workflow 骨架，明确 `task/run` 分离和 step persistence 接口。
2. 在不大动数据库的前提下，让现有节点先跑通新的流程骨架。
3. 建 `audit_runs`、`audit_run_steps`、`evidence_items` 表。
4. 引入 `base rules + temporal rules` 的编译接口，但先只接基础规则。
5. 把现有 3 条规则迁入 registry + compiler，作为第一批基础规则。
6. 给 parser 增加 `confidence_score` 和 `requires_review`。
7. 引入 `policy_source_materials` 和 `rule_publications`，再接入 temporal rules 刷新流程。
8. 在 triage 后加入 `review_gate`。

---

这份文档是后续 V2 重构的基线说明书。后续每做一轮改造，都建议先对照本文确认:

- 是不是增强了过程持久化
- 是不是增强了规则驱动能力
- 是不是增强了可解释性和可复现性
- 是不是没有破坏当前已经跑通的主链路
