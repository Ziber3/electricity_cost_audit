# 实习项目版规则库设计

更新日期：2026-03-27

## 1. 定位

这份规则库不是面向真实生产电费审计，而是面向：

- 研究型多 agent 原型
- 面试可讲清楚的规则链路
- 后续 demo 场景设计与回放

设计原则：

- 以当前项目已经有的 `StandardizedBillInput` 字段为准
- 先做能确定计算和核验的规则
- 只保留少量政策/时效特例，体现“规则识别”价值
- 不追求全国、全省、全用户类型全覆盖

当前可直接使用的字段范围：

- `customer`
- `contract`
- `meter_reading`
- `bill_header`
- `bill_line_items`
- `audit_events`

暂不作为第一批主规则的内容：

- 15 分钟负荷曲线
- 主表/分表/公共设施分摊
- 历史趋势分析
- 非结构化合同条款全文理解

这些内容可以作为后续扩展，但不应该进入第一版实习项目规则库。

## 2. 规则分层

建议规则库只保留三层：

### 2.1 路由维度

先判断账单属于哪一条规则链：

- `province_code`
- `bill_month`
- `customer.customer_type`
- `customer.market_participation_status`
- `customer.billing_mode`
- `customer.basic_charge_mode`
- `bill_header.settlement_mode`

### 2.2 基础规则

特点：

- 长期稳定
- 可以确定性执行
- 主要靠现有结构化字段即可判断

### 2.3 时效/政策规则

特点：

- 与省份、日期、市场化状态强相关
- 数量控制在少量典型案例
- 用来体现“规则识别”和“政策版本命中”

## 3. 第一版基础规则库

这一版建议只保留 8 条基础规则。

### R1 `BILL_LINE_SUM_MATCH`

- 类型：金额一致性
- 当前优先级：`P0`
- 需要字段：`bill_header.total_amount`、`bill_line_items[].amount`
- 简化逻辑：
  - `sum(line_items.amount)` 与 `bill_header.total_amount` 应在容差内一致
- 失败含义：
  - 账单金额构成与总额不一致
- 是否需要 agent：
  - 否
- 适合 demo：
  - 非常适合，结果稳定且直观

### R2 `TOU_TOTAL_MATCH`

- 类型：分时电量一致性
- 当前优先级：`P0`
- 需要字段：
  - `meter_reading.total_kwh`
  - `peak_kwh`
  - `flat_kwh`
  - `valley_kwh`
  - `tip_kwh`
  - `deep_valley_kwh`
- 简化逻辑：
  - 各分时电量之和应等于总电量
- 失败含义：
  - 分时结构或采集结果异常
- 是否需要 agent：
  - 否

### R3 `OUTSTANDING_AMOUNT_MATCH`

- 类型：账务一致性
- 当前优先级：`P0`
- 需要字段：
  - `bill_header.total_amount`
  - `paid_amount`
  - `outstanding_amount`
- 简化逻辑：
  - `total_amount - paid_amount` 应与 `outstanding_amount` 一致
- 特别约束：
  - 若后续把违约金并入总额口径，需要把这条规则改为可配置公式
- 是否需要 agent：
  - 否

### R4 `BASIC_CHARGE_MODE_MATCH`

- 类型：计费方式一致性
- 当前优先级：`P0`
- 需要字段：
  - `customer.billing_mode`
  - `customer.basic_charge_mode`
  - `contract.capacity_price`
  - `contract.demand_price`
  - `bill_line_items[].item_type`
- 简化逻辑：
  - 两部制用户必须有 `basic_charge_mode`
  - `max_demand` 模式应能对应到 `demand_charge`
  - `transformer_capacity` 模式应能对应到 `capacity_charge`
- 失败含义：
  - 计费方式、合同和账单行项目不一致
- 是否需要 agent：
  - 否

### R5 `MAX_DEMAND_OVER_CONTRACT`

- 类型：需量阈值规则
- 当前优先级：`P0`
- 需要字段：
  - `customer.contract_max_demand_kw`
  - `meter_reading.max_demand_kw`
- 简化逻辑：
  - `actual_max_demand_kw` 不应明显高于合同需量
  - demo 默认阈值可设为 `1.05`
- 说明：
  - 这里的 `1.05` 建议在实习版中作为可配置参数，不要写死成全国统一法定值
- 失败含义：
  - 可能存在合同需量未更新、实际超约运行或计费口径需复核
- 是否需要 agent：
  - 是

### R6 `POWER_FACTOR_THRESHOLD`

- 类型：功率因数规则
- 当前优先级：`P0`
- 需要字段：
  - `customer.power_factor_threshold`
  - `meter_reading.avg_power_factor`
  - 可选：`bill_line_items[].item_type == power_factor_adjustment`
- 简化逻辑：
  - 若存在功率因数阈值，则平均功率因数不应低于阈值
  - 若账单存在 `power_factor_adjustment`，但功率因数数据缺失，也应报警
- 失败含义：
  - 功率因数偏低，或力调电费缺乏支撑数据
- 是否需要 agent：
  - 低优先级可直接出结论；高优先级可交 agent 解释

### R7 `SETTLEMENT_MODE_MARKET_STATUS_MATCH`

- 类型：规则路由一致性
- 当前优先级：`P0`
- 需要字段：
  - `customer.market_participation_status`
  - `bill_header.settlement_mode`
- 简化逻辑：
  - `grid_agent` 应对应 `grid_agent_purchase`
  - `retail_market` / `wholesale_market` 不应继续按 `grid_agent_purchase` 口径审计
- 失败含义：
  - 用户市场化状态与账单结算模式不一致
- 是否需要 agent：
  - 是
- 说明：
  - 这是后面政策规则分叉的入口规则

### R8 `METER_DATA_QUALITY_LOW`

- 类型：数据质量规则
- 当前优先级：`P0`
- 需要字段：
  - `meter_reading.data_quality_score`
  - `meter_reading.estimate_flag`
  - `meter_reading.reading_start_date`
  - `meter_reading.reading_end_date`
- 简化逻辑：
  - `estimate_flag == true` 直接告警
  - `data_quality_score < 0.85` 告警
  - 关键抄表日期缺失时告警
- 失败含义：
  - 审计输入可信度不足
- 是否需要 agent：
  - 是

## 4. 第一版特例规则库

这一层不求全，只做 3 条能体现“政策识别”的规则。

### T1 `GRID_AGENT_TOU_POLICY_REQUIRED`

- 类型：政府分时政策命中
- 当前优先级：`P1`
- 适用场景：
  - `market_participation_status == grid_agent`
  - `settlement_mode == grid_agent_purchase`
- 简化逻辑：
  - 必须命中一条有效的省级分时政策版本
  - 若账单存在 `tip_kwh` / `deep_valley_kwh`，政策也必须支持对应时段
- 失败含义：
  - 账单使用了分时结构，但政策版本不清楚或不匹配
- 说明：
  - 这条规则体现“先识别政策，再跑金额规则”

### T2 `MARKET_USER_NO_FIXED_TOU_AFTER_2026_03_01`

- 类型：市场化用户政策分叉
- 当前优先级：`P1`
- 性质：`demo 特例推断规则`
- 适用场景：
  - `market_participation_status in ('retail_market', 'wholesale_market')`
  - `bill_month >= 2026-03`
- 简化逻辑：
  - 直接参与市场交易的经营主体，不再沿用政府固定分时电价模板
  - 如果系统仍命中 `grid_agent` 型固定分时政策，应报规则适用异常
- 失败含义：
  - 审计系统仍沿用旧的固定峰谷逻辑
- 是否需要 agent：
  - 是
- 说明：
  - 这是实习项目里最值得单独做 demo 的政策分叉点
  - 该规则是结合项目背景材料和 2026-03-01 的市场规则衔接节点做的工程化简化，不应表述为“完整法条实现”

### T3 `ZJ_TIP_SEASONAL_POLICY_DEMO`

- 类型：省级分时特例
- 当前优先级：`P1`
- 适用场景：
  - `province_code == 'zj'`
  - `customer_type == 'industrial_commercial'`
  - `bill_month >= 2021-10`
- 简化逻辑：
  - 浙江工商业分时政策应支持尖峰时段
  - 若账单使用 `tip_kwh` 或 `tou_policy_code`，应与浙江政策版本一致
- 失败含义：
  - 省级分时特征未命中或账单仍套旧规则
- 说明：
  - 这条规则不做小时级时段复算，只做版本识别和字段级校验

## 5. 事件类规则

当前 schema 里有 `audit_events`，这一层很适合做“需要 agent 复核”的特殊案例。

建议先保留 1 条。

### E1 `ACTIVE_REDUCE_CAPACITY_EVENT_CONFLICT`

- 类型：业务事件冲突
- 当前优先级：`P1`
- 需要字段：
  - `audit_events`
  - `customer.basic_charge_mode`
  - `bill_line_items`
- 简化逻辑：
  - 若存在 `reduce_capacity` / `suspend` 且状态为 `active`
  - 同时账单仍按原需量或原容量持续计收
  - 则进入异常复核
- 失败含义：
  - 业务状态已变更，但计费口径未同步
- 是否需要 agent：
  - 是
- 说明：
  - 这是非常适合 demo 的“业务变化导致计费异常”场景

## 6. 暂缓纳入第一版的规则

这些规则很有价值，但不适合现在就作为主线。

- `转供电总额不超过主表总额`
  - 原因：当前 schema 没有主表/分表/分摊结构
- `CT/PT 倍率档案一致性`
  - 原因：当前 schema 只有 `meter_multiplier`，缺少档案对照表
- `违约金精确计费规则`
  - 原因：缺少违约金规则版本和账龄明细
- `跨账期政策切换分段复算`
  - 原因：当前没有分日/分时明细，仅有账期汇总
- `15 分钟负荷曲线峰谷/需量趋势分析`
  - 原因：当前没有负荷曲线表

## 7. 推荐的 demo 套件

建议后续 demo 只设计 6 个典型案例。

### Demo 1 正常账单

- 目标：
  - 展示规则识别成功
  - 全部基础规则通过

### Demo 2 金额不一致

- 主要命中：
  - `BILL_LINE_SUM_MATCH`

### Demo 3 最大需量超合同

- 主要命中：
  - `MAX_DEMAND_OVER_CONTRACT`
- 预期：
  - 进入 agent 复核

### Demo 4 功率因数偏低

- 主要命中：
  - `POWER_FACTOR_THRESHOLD`
- 预期：
  - 输出优化建议而不是只报错

### Demo 5 已减容但仍按原需量计费

- 主要命中：
  - `ACTIVE_REDUCE_CAPACITY_EVENT_CONFLICT`
- 预期：
  - 展示“规则 + 事件 + agent 解释”

### Demo 6 2026-03 后市场化用户仍套固定峰谷规则

- 主要命中：
  - `SETTLEMENT_MODE_MARKET_STATUS_MATCH`
  - `MARKET_USER_NO_FIXED_TOU_AFTER_2026_03_01`
- 预期：
  - 展示政策分叉和规则识别价值

## 8. 实施顺序建议

如果从“最值钱、最稳妥”的角度推进，建议顺序如下：

1. 先把 8 条基础规则落成真正配置化规则库
2. 再补 3 条特例规则
3. 再给每条规则补 demo case
4. 最后才扩更多行业化规则

## 9. 这版规则库的边界

这版规则库故意做了收敛：

- 不追求真实业务全覆盖
- 不追求全国政策全收录
- 不把大量地方细则硬塞进第一版

它的目标只有一个：

- 让这个项目从“链路 demo”升级成“有明确规则底盘的研究型审计原型”

## 10. 可作为特例依据的公开政策

以下政策适合在 demo 中作为“来源依据”，但只建议提取少量字段进入规则库：

- 《供电营业规则》，国家发展改革委令第14号，2024-02-08 公布，2024-06-01 施行
- 《关于进一步完善分时电价机制的通知》（发改价格〔2021〕1093号），2021-07-26 成文
- 《关于完善两部制电价用户基本电价执行方式的通知》（发改办价格〔2016〕1583号），2016-07-06 发布
- 《电力中长期市场基本规则》（发改能源规〔2025〕1656号），2025-12-17 印发，要求各地于 2026-03-01 前衔接落实
- 《电力市场计量结算基本规则》，2025-07-18 印发

建议做法：

- 全国性文件只抽“规则骨架”
- 省级文件只挑 1 个省做 demo 特例
- 其余地方差异一律留到第二阶段
