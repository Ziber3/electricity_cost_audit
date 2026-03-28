# 电费审计背景资料

截至 `2026-03-25` 整理。

这份文档面向一个以“中国大陆电力用户侧电费审计”为主题的多 Agent 项目。重点不是做法规全文摘录，而是把你做系统时真正需要的背景信息整理出来：

- 电费审计一般要遵守哪些规则；
- 常见的违规和不正常情况有哪些；
- 做系统时最少应该采哪些数据字段；
- 哪些规则是全国共性，哪些规则一定要按省份和市场化状态配置。

## 1. 适用范围和一个关键提醒

### 1.1 本文默认的业务范围

默认审计对象是以下几类：

- 工商业用户直供电费；
- 园区、商场、写字楼等场景下的转供电电费；
- 已参与电力市场交易或由电网代理购电的企业用户；
- 需要做月度账单核验、异常识别、违规提示、追退补分析的场景。

### 1.2 一个很重要的建模前提

`电费规则不是全国完全统一的一张表。`

至少要按下面几个维度区分：

1. `省份/地市`
   分时电价时段、峰谷价差、尖峰/深谷政策、转供电分摊口径等，地方差异很大。

2. `用户身份`
   居民、农业、工商业、转供电终端用户、高耗能行业用户、直接参与市场交易用户，规则不同。

3. `结算方式`
   单一制、两部制、按变压器容量计费、按最大需量计费、市场化批发/零售结算，口径不同。

4. `时间`
   规则会变。尤其是 `2026-03-01` 起，直接参与市场交易的经营主体不再人为规定固定分时电价水平和时段，这是当前做系统最容易漏掉的变化。

因此，你的多 Agent 系统最好不要把规则写死在 prompt 里，而要做成：

- `全国基础规则`
- `省级政策配置`
- `合同/用户档案配置`
- `账期生效版本`

四层叠加的规则引擎。

## 2. 电费审计的核心规则框架

## 2.1 电价和电费的基本合法性规则

全国层面的核心共性可以概括为：

1. 用户电费必须以 `国家核准电价 + 合法计量记录 + 合同约定` 为基础计收。
2. 同一电网内、同一电压等级、同一用电类别，执行相同电价标准。
3. 供电企业不得擅自变更电价；任何单位和个人不得在电费中加收其他费用，除非法律法规另有规定。
4. 用户应按合同约定的数量、条件用电，并按规定期限交费。

对系统设计最重要的含义是：

- 账单不能只审“金额对不对”，还要审 `电价类别是否适用`、`计量是否有效`、`合同是否匹配`。

## 2.2 用户分类和电价类别规则

从全国销售电价分类结构看，当前共性框架可以先按三大类理解：

- `居民生活用电`
- `农业生产用电`
- `工商业及其他用电`

在审计里，这个分类非常关键，因为很多问题本质上都是：

- 用电类别错了；
- 该改类没改；
- 低价类别被拿去跑高价用途；
- 生活用电、生产用电、共用设施用电混表。

对你的系统来说，`user_category` 和 `actual_usage_scene` 必须分开存，不能只信档案登记类别。

## 2.3 分时电价规则

全国共性逻辑：

- 分时电价用于反映不同时段电力成本差异，引导削峰填谷。
- 各地应科学划分 `峰 / 平 / 谷`，有些地区还有 `尖峰 / 深谷 / 丰枯 / 季节性时段`。
- 对工商业用户，原则上要扩大执行范围。
- 峰谷价差原则上与当地峰谷差率、系统负荷特性等挂钩。

系统层面的关键点：

1. 分时时段一定要按 `省份 + 生效日期` 存版本。
2. 不能只存 `峰平谷` 三段，字段上要允许 `尖峰/深谷/季节段` 扩展。
3. 账单审计要核对：
   - 分时电量汇总是否等于总电量；
   - 时段边界是否正确；
   - 用户是否属于应执行分时电价的范围；
   - 账期内是否跨政策切换日。

## 2.4 2026 年非常关键的市场化变化

根据 `2025-12-17` 印发、要求各地于 `2026-03-01` 前衔接落实的《电力中长期市场基本规则》，对 `直接参与市场交易的经营主体`：

- `不再人为规定分时电价水平和时段`；
- 分时价格应更多由市场交易形成。

而 `电网代理购电用户` 仍由政府价格主管部门根据现货市场价格水平，统筹优化峰谷时段和浮动比例。

这意味着你的审计系统必须先识别用户属于哪一类：

- `grid_agent_purchase`：继续按政府峰谷政策审；
- `market_direct_purchase`：不能再机械套固定峰平谷单价表；
- `retail_market_user`：还要结合零售合同、电力交易结算依据来审。

这是你项目里最值得单独做一个 `规则识别 Agent` 的地方。

## 2.5 两部制电价、容（需）量电费规则

工商业高压用户经常不是只按电量收费，还会有 `容（需）量电费`。

核心共性规则：

- 容（需）量电费可以按 `变压器容量` 或 `最大需量` 计收；
- 同一计费周期内通常选其中一种；
- 新装、增容、变更、终止用电当月，容（需）量电费按实用天数计算；
- 事故停电、检修停电、有序用电，一般不扣减容（需）量电费；
- 冷备用且已加封的备用变压器不收容（需）量电费，热备用或未加封通常照收。

按最大需量计费时，常见审计关注点：

- 合同最大需量是否有备案；
- 实际最大需量是否超过合同值；
- 超过阈值后是否按规定加收；
- 多路进线是否分别计算后累加；
- 是否错误沿用旧合同需量。

## 2.6 减容、暂停、恢复规则

这类规则与企业电费优化关系非常大，也特别适合做审计和建议生成。

共性关注点：

- 是否按规定提前申请；
- 是否整台或整组设备停用；
- 是否已加封；
- 减容/暂停起止日期是否与账期一致；
- 已办理减容或暂停的容量，是否仍被错误计收基本电费；
- 期满后恢复计费日期是否正确。

很多企业账单异常不是“算错”，而是“业务状态变了，但计费档案没同步”。

## 2.7 功率因数和无功补偿规则

功率因数相关规则在企业侧审计里很常见。

全国共性可先按下面理解：

- 高压供电且容量较大的用户，一般要达到更高的功率因数标准；
- 其他电力用户、农业用户标准不同；
- 功率因数未达标可能引发 `功率因数调整电费` 或其他约束；
- 用户应配置无功补偿设备，并随负荷变化及时投切。

这类规则对应的审计重点是：

- 功率因数长期偏低；
- 补偿装置失效或投切异常；
- 账单已加收力调电费，但现场并未配置或状态异常；
- 功率因数已恢复正常，但账单仍持续按异常口径计费。

## 2.8 计量、抄表、退补电费规则

电费审计的很多“硬错”最终都落在计量。

共性规则包括：

- 电费应以合法有效的电能计量装置记录为基础；
- 供电企业应按周期校验、轮换计费电能表，并可不定期检查；
- 用户对电能表准确性有异议，可申请校验；
- 电能表误差、互感器误差、连接线电压降异常、接线错误、倍率不符、互感器故障等，会触发 `退补电费`。

因此系统里必须保留以下事件：

- 上次校验日期；
- 换表日期；
- 接线错误发现日期；
- 互感器故障发现日期；
- 误差修正日期；
- 退补起止日期；
- 退补计算依据。

否则很多“追补电费”你只能看到结果，看不到依据。

## 2.9 欠费和违约金规则

对于企业侧账单，欠费和违约金也是重要审计项。

常见共性规则：

- 用户未在约定期限内交清电费，要承担电费违约责任；
- 其他用户通常区分 `当年欠费` 和 `跨日历年欠费` 的不同违约金比例；
- 连续催缴后仍未交费，可能触发中止供电。

系统上要区分：

- `billed_amount`
- `paid_amount`
- `outstanding_amount`
- `arrears_days`
- `late_fee_amount`
- `late_fee_rule_version`

## 2.10 违约用电、窃电、转供电规则

### 违约用电

常见类型：

- 擅自改变用电类别；
- 超过合同容量用电；
- 擅自启用已暂停或封存设备；
- 私自迁移、更动计量装置；
- 未经许可引入或供出电源、私自并网。

### 窃电

常见类型：

- 绕越计量装置；
- 破坏或伪造封印；
- 故意使计量失准或失效；
- 私接线路直接用电。

### 转供电

转供电是企业场景里非常高频的风险点。共性原则是：

- 转供电主体不得在电费中违规加收其他费用；
- 向终端用户收取的电费总和，不应超过其向电网企业缴纳的总电费；
- 共用设施运行维护费用一般不应伪装成电费加收；
- 电价、电量、电费构成、分摊方案通常应公示并留痕。

如果你的项目会覆盖园区/物业场景，建议把 `转供电审计` 单独做成一条规则链。

## 3. 常见违规和不正常情况清单

下面的清单更偏“系统可识别”的角度。

## 3.1 价格与分类类异常

1. `用电类别错误`
   例如应执行工商业电价却按居民、农业或其他低价口径结算，或者反过来。

2. `改类未生效`
   用户经营用途已变更，但系统档案未同步更新。

3. `同一受电点混合负荷未分计量`
   生产、办公、宿舍、公共设施等没有分表，导致分类电价失真。

4. `电压等级套错电价`
   低压、高压口径使用错误。

5. `分时电价时段套错`
   峰平谷时段划分错误，或账期跨政策切换日但未分段计费。

6. `市场化用户仍按固定峰谷单价机械计费`
   `2026-03-01` 之后尤其要重点看。

7. `尖峰/深谷/季节性规则漏算`
   地方政策已执行，但账单仍按老规则。

8. `高耗能行业差别/惩罚/阶梯电价适用错误`
   该加价未加、或不该加却加。

9. `转供电违规加价`
   以服务费、线损费、公共照明费等名义变相超收。

## 3.2 容（需）量电费类异常

1. `按变压器容量计费，但减容后仍按原容量收`
2. `按最大需量计费，但合同需量未更新`
3. `实际最大需量超过合同阈值后未按规则处理`
4. `多路进线未分别计量后累加`
5. `备用变压器已冷备用且加封，仍被收费`
6. `设备已暂停/减容，但基本电费未减免`
7. `容（需）量计费方式已变更，但账单未切换`

## 3.3 功率因数与无功类异常

1. `功率因数长期低于标准`
2. `功率因数波动异常，疑似补偿柜未投运`
3. `账单存在力调电费，但功率因数数据缺失`
4. `功率因数已恢复，账单仍持续加收`
5. `无功电量异常升高`

## 3.4 计量与抄表类异常

1. `电能表/互感器/采集终端失常`
2. `CT/PT 倍率档案错误`
3. `接线错误`
4. `互感器故障或保险熔断`
5. `计量点缺数、补采、估抄过多`
6. `抄表日期漂移导致账期异常`
7. `表计回零、跳变、长时间恒定不变`
8. `总表与分表长期差异过大`
9. `采集电量与账单电量不一致`

## 3.5 行为合规类异常

1. `擅自改变用电类别`
2. `超合同容量运行`
3. `已封存设备再次启用`
4. `私自移表、拆封、改接线`
5. `自备电源或备用电源私自并网`
6. `私自转供电`
7. `窃电`

## 3.6 支付与结算类异常

1. `欠费未及时识别`
2. `违约金计算逻辑错误`
3. `重复开票或重复收费`
4. `退补电费缺少依据`
5. `账单科目不完整或未单列`
6. `市场结算结果变更后账单未同步`

## 3.7 用能行为类“非违规但异常”场景

这类情况不一定违法，但对审计和运营都重要。

1. `夜间负荷突然显著升高`
2. `周末/节假日用电模式与工作日高度一致`
3. `峰段电量异常高，谷段基本没有转移`
4. `最大需量集中在极少数时刻，导致需量电费偏高`
5. `月度总电量下降，但电费不降反升`
6. `低负荷运行导致基本电费占比过高`
7. `负荷曲线突然呈现发电反送特征`
8. `线损、公共照明、共用设施电量异常偏高`

## 4. 适合做成规则引擎的审计断言

下面这些规则很适合让多 Agent 系统先做结构化判断，再由解释 Agent 出报告。

1. `分时电量和总电量一致性`
   `peak + flat + valley (+ tip + deep_valley) == total_kwh`

2. `容（需）量超约束`
   `actual_max_demand > contract_max_demand * 1.05`

3. `减容/暂停计费冲突`
   在减容、暂停有效期间，不应继续按原容量全额计收相应基本电费。

4. `倍率一致性`
   `billed_kwh` 应与 `meter_delta * multiplier` 基本一致。

5. `总分表一致性`
   `master_meter_kwh - sum(sub_meter_kwh)` 长期超阈值，需要解释为线损、公共设施、自用或异常。

6. `市场化状态一致性`
   `settlement_mode == market_direct` 时，不应强行套固定峰谷单价模板。

7. `转供电总额约束`
   `sum(charged_to_end_users) <= total_paid_to_grid + 合法可分摊项`

8. `功率因数异常`
   `avg_power_factor < threshold_by_user_type`

9. `计量异常`
   出现长时间零读数、负读数、突变、回零、缺失补采等情况时触发人工复核。

10. `退补依据完整性`
    追补或退补电费必须能关联到 `原因、期间、依据、设备、计算口径`。

## 5. 数据字段设计建议

如果你现在还没有真实数据，下面这一套字段已经足够支撑一个可用的多 Agent 电费审计 MVP。

## 5.1 用户主档表 `customer_account`

建议字段：

- `customer_id`
- `customer_name`
- `customer_type`
  值建议：`resident/agriculture/industrial_commercial/transfer_supply/end_user`
- `industry_code`
- `province_code`
- `city_code`
- `address`
- `voltage_level`
- `market_participation_status`
  值建议：`grid_agent/retail_market/wholesale_market`
- `is_high_energy_industry`
- `billing_mode`
  值建议：`single_part/two_part`
- `basic_charge_mode`
  值建议：`transformer_capacity/max_demand`
- `contract_capacity_kva`
- `contract_max_demand_kw`
- `connected_transformer_capacity_kva`
- `has_backup_transformer`
- `power_factor_threshold`
- `current_tariff_policy_id`
- `effective_from`
- `effective_to`

## 5.2 合同与规则表 `contract_and_tariff`

建议字段：

- `contract_id`
- `customer_id`
- `contract_no`
- `contract_start_date`
- `contract_end_date`
- `electricity_category`
- `tariff_class`
- `tariff_version`
- `tou_policy_id`
- `capacity_price`
- `demand_price`
- `power_factor_adjustment_rule_id`
- `penalty_tariff_rule_id`
- `market_settlement_rule_id`
- `payment_due_days`
- `late_fee_rule_id`
- `reduction_pause_rule_id`

## 5.3 计量资产表 `meter_asset`

建议字段：

- `meter_id`
- `customer_id`
- `meter_point_id`
- `meter_role`
  值建议：`main/sub/check/reference`
- `meter_type`
- `installation_level`
  值建议：`high_voltage/low_voltage`
- `meter_location`
- `ct_ratio`
- `pt_ratio`
- `meter_multiplier`
- `accuracy_class`
- `seal_status`
- `meter_status`
- `last_verification_date`
- `next_verification_date`
- `last_replace_date`
- `communication_status`
- `supports_remote_reading`

## 5.4 抄表与分时电量表 `meter_reading`

建议字段：

- `reading_id`
- `meter_id`
- `reading_time`
- `reading_cycle`
- `reading_source`
  值建议：`manual/remote/estimated/recovered`
- `start_reading`
- `end_reading`
- `delta_kwh`
- `total_kwh`
- `peak_kwh`
- `flat_kwh`
- `valley_kwh`
- `tip_kwh`
- `deep_valley_kwh`
- `forward_kwh`
- `reverse_kwh`
- `reactive_kvarh`
- `max_demand_kw`
- `avg_power_factor`
- `missing_data_flag`
- `estimate_flag`
- `data_quality_score`

## 5.5 负荷曲线表 `load_profile_15m`

如果做异常检测，这张表非常重要。

建议字段：

- `meter_id`
- `ts`
- `active_power_kw`
- `reactive_power_kvar`
- `voltage_a`
- `voltage_b`
- `voltage_c`
- `current_a`
- `current_b`
- `current_c`
- `power_factor`
- `frequency`
- `quality_flag`

## 5.6 电费账单头表 `bill_header`

建议字段：

- `bill_id`
- `customer_id`
- `bill_month`
- `settlement_mode`
- `issue_date`
- `reading_start_date`
- `reading_end_date`
- `currency`
- `total_kwh`
- `total_amount`
- `tax_amount`
- `paid_amount`
- `outstanding_amount`
- `payment_due_date`
- `late_fee_amount`
- `bill_status`
  值建议：`draft/issued/paid/partial_paid/overdue/reversed`

## 5.7 电费账单明细表 `bill_line_item`

建议字段：

- `bill_line_id`
- `bill_id`
- `item_type`
  值建议：
  `energy_charge`
  `capacity_charge`
  `demand_charge`
  `power_factor_adjustment`
  `tou_adjustment`
  `market_contract_settlement`
  `market_deviation_settlement`
  `penalty_tariff`
  `refund`
  `supplementary_charge`
  `late_fee`
  `other_approved_fee`
  `other_unapproved_fee`
- `item_name`
- `quantity`
- `unit`
- `unit_price`
- `amount`
- `calc_basis`
- `rule_version`
- `remark`

## 5.8 事件表 `audit_event`

建议字段：

- `event_id`
- `customer_id`
- `event_type`
  值建议：
  `reduce_capacity`
  `pause`
  `resume`
  `change_tariff_class`
  `meter_replace`
  `meter_fault`
  `ct_fault`
  `pt_fault`
  `rewiring`
  `manual_correction`
  `power_theft_case`
  `transfer_supply_complaint`
- `event_start`
- `event_end`
- `event_status`
- `evidence_id`
- `impact_scope`
- `estimated_amount_impact`

## 5.9 合规检查表 `inspection_case`

建议字段：

- `inspection_id`
- `customer_id`
- `inspection_date`
- `inspection_type`
- `issue_type`
  值建议：
  `wrong_category`
  `over_capacity`
  `illegal_parallel`
  `meter_tampering`
  `theft`
  `transfer_supply_overcharge`
- `legal_basis`
- `case_description`
- `identified_loss_kwh`
- `recovered_amount`
- `penalty_amount`
- `resolution_status`

## 5.10 转供电专用表 `transfer_supply_settlement`

如果你的项目包含园区、物业、商场，一定建议单独建表。

建议字段：

- `transfer_case_id`
- `master_customer_id`
- `end_user_id`
- `billing_month`
- `master_meter_kwh`
- `sub_meter_kwh`
- `shared_facility_kwh`
- `line_loss_kwh`
- `line_loss_ratio`
- `grid_total_amount`
- `allocated_amount`
- `charged_to_end_user_amount`
- `public_disclosure_flag`
- `pricing_notice_url`
- `overcharge_flag`

## 5.11 规则配置表 `policy_version`

这张表决定你的系统是不是“能上线”的系统。

建议字段：

- `policy_id`
- `policy_type`
  值建议：`tou/basic_charge/pf/penalty/market/transfer_supply`
- `province_code`
- `city_code`
- `applicable_user_type`
- `applicable_market_status`
- `effective_from`
- `effective_to`
- `rule_json`
- `source_url`
- `source_title`
- `updated_at`

## 6. 如果只能先做最小可用系统，至少保留哪些字段

如果你现在只想先做 MVP，最少建议保留下面这些字段：

- `customer_id`
- `province_code`
- `customer_type`
- `market_participation_status`
- `voltage_level`
- `billing_mode`
- `basic_charge_mode`
- `contract_capacity_kva`
- `contract_max_demand_kw`
- `power_factor_threshold`
- `meter_multiplier`
- `bill_month`
- `total_kwh`
- `peak_kwh`
- `flat_kwh`
- `valley_kwh`
- `max_demand_kw`
- `avg_power_factor`
- `energy_charge_amount`
- `capacity_or_demand_charge_amount`
- `power_factor_adjustment_amount`
- `late_fee_amount`
- `total_amount`
- `paid_amount`
- `rule_version`

没有这些字段，你的大多数审计判断都会停留在“感觉不对”，很难做到可追溯。

## 7. 给多 Agent 项目的一个实用拆分

如果你真要做多 Agent，我建议至少拆成下面几个角色：

1. `规则识别 Agent`
   先判断用户属于哪省、哪类、是否市场化、用哪套规则。

2. `账单解析 Agent`
   把 PDF/Excel/截图账单抽成结构化字段和明细科目。

3. `计量核验 Agent`
   校验总分表、倍率、抄表、最大需量、功率因数、缺数补采。

4. `异常检测 Agent`
   基于规则和历史曲线识别异常、打分、分级。

5. `法规解释 Agent`
   把异常点翻译成人能看懂的“为什么不正常、依据是什么、可能影响多少钱”。

6. `建议生成 Agent`
   给出减容、暂停、改类、功率因数治理、峰谷优化、转供电整改等建议。

这样比“一个大 Agent 什么都干”更容易调试和评估。

## 8. 对你这个项目最关键的结论

如果只记三件事，我建议记这三件：

1. `先判规则，再审账单。`
   电费审计不是纯异常检测，先确定适用规则才有意义。

2. `市场化用户和代理购电用户一定分开。`
   尤其在 `2026-03-01` 之后，这个区分已经是核心规则分叉点。

3. `计量、合同、账单、政策版本必须能串起来。`
   没有版本化规则和事件数据，审计系统只能做表面比对。

## 主要参考来源

官方法规与规则：

- 国家发展改革委，`供电营业规则`，`2024-02-08` 公布，`2024-06-01` 施行  
  <https://zfxxgk.ndrc.gov.cn/wap/iteminfo.jsp?id=20347>
- 国家发展改革委规章 PDF，`供电营业规则`  
  <https://zfxxgk.ndrc.gov.cn/upload/images/20242/20242188575243.pdf>
- 国家能源局，`电力供应与使用条例`  
  <https://www.nea.gov.cn/2017-11/02/c_136723015.htm>
- 国家能源局西北监管局，`用电检查管理办法`  
  <https://xbj.nea.gov.cn/xxgk/zcfg/bmgz/202311/t20231102_193763.html>
- 国家发展改革委，`关于进一步完善分时电价机制的通知`（发改价格〔2021〕1093号）  
  <https://www.ndrc.gov.cn/xwdt/tzgg/202107/t20210729_1292068_ext.html>
- 国家发展改革委，`关于完善两部制电价用户基本电价执行方式的通知`（发改办价格〔2016〕1583号）  
  <https://www.ndrc.gov.cn/xxgk/zcfb/tz/201607/t20160706_963122.html>
- 国家发展改革委、国家能源局，`电力中长期市场基本规则`（发改能源规〔2025〕1656号）  
  <https://zfxxgk.ndrc.gov.cn/web/iteminfo.jsp?id=20581>
- 国家发展改革委、国家能源局，`电力市场计量结算基本规则`（发改能源规〔2025〕976号）  
  <https://zfxxgk.ndrc.gov.cn/web/iteminfo.jsp?id=20533>
- 国家能源局，`中华人民共和国电力法`  
  <https://www.nea.gov.cn/2021-01/01/c_136723002.htm>

转供电与价格合规参考：

- 国家发展改革委，`浙江省推广“转供电费码”`  
  <https://www.ndrc.gov.cn/fggz/jggl/dfgz/202008/t20200810_1235757.html>
- 国家发展改革委专题转载，`北京市市场监督管理局等八部门关于进一步做好规范转供电环节收费工作的通知`  
  <https://www.ndrc.gov.cn/xwdt/ztzl/jdstjjqycb/dfqk/202101/t20210129_1266132.html>

## 备注

- 本文整理的是 `2026-03-25` 前可公开检索到的全国共性规则与高频审计点。
- 实际落地时，你仍然需要补充 `省级分时电价政策`、`地方转供电规范`、`企业供用电合同`、`售电/零售合同` 等本地化配置。
- 这份文档适合作为多 Agent 系统的背景知识，不应替代正式法律意见或正式财务审计结论。
