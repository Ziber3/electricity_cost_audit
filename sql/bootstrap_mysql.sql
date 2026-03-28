CREATE DATABASE IF NOT EXISTS electricity_cost_audit_v1
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_unicode_ci;

USE electricity_cost_audit_v1;

CREATE TABLE IF NOT EXISTS audit_tasks (
    id INT PRIMARY KEY AUTO_INCREMENT,
    audit_task_code VARCHAR(64) NOT NULL UNIQUE,
    customer_id VARCHAR(64) NOT NULL,
    bill_month VARCHAR(16) NOT NULL,
    province_code VARCHAR(32) NOT NULL,
    market_participation_status VARCHAR(32) NOT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'created',
    overall_result VARCHAR(32) NULL,
    risk_level VARCHAR(32) NULL,
    standardized_payload JSON NOT NULL,
    final_report_json JSON NULL,
    report_markdown LONGTEXT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_audit_tasks_customer_month (customer_id, bill_month),
    INDEX idx_audit_tasks_status (status)
);

CREATE TABLE IF NOT EXISTS parser_jobs (
    id INT PRIMARY KEY AUTO_INCREMENT,
    task_code VARCHAR(64) NULL,
    source_type VARCHAR(32) NOT NULL,
    document_type VARCHAR(32) NOT NULL,
    extractor_name VARCHAR(128) NOT NULL,
    file_path LONGTEXT NOT NULL,
    filename VARCHAR(255) NULL,
    parse_status VARCHAR(32) NOT NULL,
    raw_extraction_json JSON NULL,
    standardized_json JSON NULL,
    validation_errors JSON NULL,
    warnings JSON NULL,
    trace_json JSON NULL,
    confidence_score FLOAT NULL,
    requires_review TINYINT(1) NOT NULL DEFAULT 0,
    review_reason TEXT NULL,
    missing_fields_json JSON NULL,
    parse_issue_count INT NOT NULL DEFAULT 0,
    parse_issue_level VARCHAR(16) NOT NULL DEFAULT 'low',
    error_code VARCHAR(64) NULL,
    error_message TEXT NULL,
    audit_task_id INT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_parser_jobs_task_code (task_code),
    INDEX idx_parser_jobs_source_type (source_type),
    INDEX idx_parser_jobs_document_type (document_type),
    INDEX idx_parser_jobs_parse_status (parse_status),
    INDEX idx_parser_jobs_audit_task_id (audit_task_id),
    CONSTRAINT fk_parser_jobs_audit_task
      FOREIGN KEY (audit_task_id) REFERENCES audit_tasks(id)
);

CREATE TABLE IF NOT EXISTS audit_runs (
    id INT PRIMARY KEY AUTO_INCREMENT,
    audit_task_id INT NOT NULL,
    parser_job_id INT NULL,
    run_no INT NOT NULL,
    workflow_version VARCHAR(64) NOT NULL DEFAULT 'audit_workflow_v2_skeleton',
    status VARCHAR(32) NOT NULL DEFAULT 'created',
    execution_status VARCHAR(32) NOT NULL DEFAULT 'created',
    outcome_status VARCHAR(32) NULL,
    review_status VARCHAR(32) NOT NULL DEFAULT 'not_required',
    current_step_name VARCHAR(128) NULL,
    latest_error_step_seq INT NULL,
    overall_result VARCHAR(32) NULL,
    risk_level VARCHAR(32) NULL,
    needs_agent_review TINYINT(1) NOT NULL DEFAULT 0,
    needs_human_review TINYINT(1) NOT NULL DEFAULT 0,
    source_quality_status VARCHAR(32) NOT NULL DEFAULT 'trusted',
    parser_confidence_score FLOAT NULL,
    retry_count INT NOT NULL DEFAULT 0,
    is_retriable TINYINT(1) NOT NULL DEFAULT 0,
    policy_snapshot_json JSON NULL,
    compiled_rule_set_json JSON NULL,
    report_payload_json JSON NULL,
    error_category VARCHAR(64) NULL,
    error_source VARCHAR(64) NULL,
    error_code VARCHAR(64) NULL,
    error_message TEXT NULL,
    started_at DATETIME NULL,
    finished_at DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_audit_runs_task
      FOREIGN KEY (audit_task_id) REFERENCES audit_tasks(id),
    CONSTRAINT fk_audit_runs_parser_job
      FOREIGN KEY (parser_job_id) REFERENCES parser_jobs(id),
    UNIQUE KEY uq_audit_runs_task_run_no (audit_task_id, run_no),
    INDEX idx_audit_runs_task (audit_task_id),
    INDEX idx_audit_runs_status (status),
    INDEX idx_audit_runs_parser_job (parser_job_id)
);

CREATE TABLE IF NOT EXISTS audit_run_steps (
    id INT PRIMARY KEY AUTO_INCREMENT,
    audit_run_id INT NOT NULL,
    step_seq INT NOT NULL,
    step_name VARCHAR(128) NOT NULL,
    step_type VARCHAR(32) NOT NULL DEFAULT 'system',
    status VARCHAR(32) NOT NULL DEFAULT 'succeeded',
    summary TEXT NULL,
    input_summary_json JSON NULL,
    output_summary_json JSON NULL,
    decision_json JSON NULL,
    step_payload_json JSON NULL,
    error_category VARCHAR(64) NULL,
    error_code VARCHAR(64) NULL,
    error_message TEXT NULL,
    exception_class VARCHAR(128) NULL,
    is_retriable TINYINT(1) NOT NULL DEFAULT 0,
    attempt_no INT NOT NULL DEFAULT 1,
    duration_ms INT NULL,
    started_at DATETIME NULL,
    finished_at DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_audit_run_steps_run
      FOREIGN KEY (audit_run_id) REFERENCES audit_runs(id),
    UNIQUE KEY uq_audit_run_steps_run_seq (audit_run_id, step_seq),
    INDEX idx_audit_run_steps_run (audit_run_id),
    INDEX idx_audit_run_steps_name (step_name),
    INDEX idx_audit_run_steps_status (status)
);

CREATE TABLE IF NOT EXISTS audit_findings (
    id INT PRIMARY KEY AUTO_INCREMENT,
    audit_task_id INT NOT NULL,
    audit_run_id INT NOT NULL,
    finding_code VARCHAR(128) NOT NULL,
    rule_id VARCHAR(128) NULL,
    finding_type VARCHAR(32) NOT NULL DEFAULT 'rule_violation',
    source_type VARCHAR(32) NOT NULL DEFAULT 'rule_result',
    source_step_name VARCHAR(128) NULL,
    severity VARCHAR(16) NOT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'open',
    rule_status VARCHAR(32) NULL,
    rule_layer VARCHAR(32) NULL,
    needs_agent_review TINYINT(1) NOT NULL DEFAULT 0,
    needs_human_review TINYINT(1) NOT NULL DEFAULT 0,
    estimated_amount_impact FLOAT NULL,
    summary TEXT NULL,
    root_cause VARCHAR(128) NULL,
    recommendation_text TEXT NULL,
    expected_value JSON NULL,
    actual_value JSON NULL,
    deviation_value JSON NULL,
    evidence_refs_json JSON NULL,
    details_json JSON NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_audit_findings_task
      FOREIGN KEY (audit_task_id) REFERENCES audit_tasks(id),
    CONSTRAINT fk_audit_findings_run
      FOREIGN KEY (audit_run_id) REFERENCES audit_runs(id),
    INDEX idx_audit_findings_task (audit_task_id),
    INDEX idx_audit_findings_run (audit_run_id),
    INDEX idx_audit_findings_code (finding_code),
    INDEX idx_audit_findings_rule (rule_id),
    INDEX idx_audit_findings_type (finding_type),
    INDEX idx_audit_findings_status (status)
);

CREATE TABLE IF NOT EXISTS policy_versions (
    id INT PRIMARY KEY AUTO_INCREMENT,
    policy_code VARCHAR(128) NOT NULL UNIQUE,
    policy_type VARCHAR(32) NOT NULL,
    province_code VARCHAR(32) NOT NULL,
    city_code VARCHAR(32) NULL,
    applicable_user_type VARCHAR(64) NULL,
    applicable_market_status VARCHAR(32) NULL,
    effective_from DATE NOT NULL,
    effective_to DATE NULL,
    rule_json JSON NOT NULL,
    source_title VARCHAR(255) NULL,
    source_url TEXT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_policy_versions_scope (province_code, applicable_user_type, applicable_market_status),
    INDEX idx_policy_versions_effective (effective_from, effective_to)
);

CREATE TABLE IF NOT EXISTS rule_definitions (
    id INT PRIMARY KEY AUTO_INCREMENT,
    rule_code VARCHAR(128) NOT NULL UNIQUE,
    rule_name VARCHAR(255) NULL,
    rule_layer VARCHAR(32) NOT NULL,
    category VARCHAR(64) NOT NULL,
    priority VARCHAR(16) NOT NULL,
    rule_nature VARCHAR(32) NULL,
    executor_key VARCHAR(128) NULL,
    required_fields_json JSON NULL,
    default_params_json JSON NULL,
    severity_on_fail VARCHAR(16) NOT NULL,
    needs_agent_on_fail TINYINT(1) NOT NULL DEFAULT 0,
    demo_logic TEXT NULL,
    enabled TINYINT(1) NOT NULL DEFAULT 1,
    source_version VARCHAR(64) NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_rule_definitions_layer (rule_layer),
    INDEX idx_rule_definitions_category (category),
    INDEX idx_rule_definitions_enabled (enabled),
    INDEX idx_rule_definitions_source_version (source_version)
);

CREATE TABLE IF NOT EXISTS policy_rule_bindings (
    id INT PRIMARY KEY AUTO_INCREMENT,
    binding_key VARCHAR(191) NOT NULL,
    policy_version_id INT NULL,
    rule_definition_id INT NOT NULL,
    binding_scope VARCHAR(32) NOT NULL DEFAULT 'global',
    rule_order INT NOT NULL DEFAULT 1,
    enabled TINYINT(1) NOT NULL DEFAULT 1,
    threshold_params_json JSON NULL,
    severity_override VARCHAR(16) NULL,
    evidence_requirements_json JSON NULL,
    condition_json JSON NULL,
    source_version VARCHAR(64) NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_policy_rule_bindings_policy
      FOREIGN KEY (policy_version_id) REFERENCES policy_versions(id),
    CONSTRAINT fk_policy_rule_bindings_rule
      FOREIGN KEY (rule_definition_id) REFERENCES rule_definitions(id),
    UNIQUE KEY uq_policy_rule_bindings_binding_key (binding_key),
    INDEX idx_policy_rule_bindings_policy (policy_version_id),
    INDEX idx_policy_rule_bindings_rule (rule_definition_id),
    INDEX idx_policy_rule_bindings_scope (binding_scope),
    INDEX idx_policy_rule_bindings_enabled (enabled)
);

CREATE TABLE IF NOT EXISTS rule_check_results (
    id INT PRIMARY KEY AUTO_INCREMENT,
    audit_task_id INT NOT NULL,
    rule_id VARCHAR(128) NOT NULL,
    status VARCHAR(32) NOT NULL,
    severity VARCHAR(16) NOT NULL,
    needs_agent TINYINT(1) NOT NULL DEFAULT 0,
    expected_value JSON NULL,
    actual_value JSON NULL,
    deviation_value JSON NULL,
    evidence_ref VARCHAR(255) NULL,
    message TEXT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_rule_check_results_task
      FOREIGN KEY (audit_task_id) REFERENCES audit_tasks(id),
    INDEX idx_rule_check_results_task (audit_task_id),
    INDEX idx_rule_check_results_rule (rule_id)
);

INSERT INTO policy_versions (
    policy_code,
    policy_type,
    province_code,
    city_code,
    applicable_user_type,
    applicable_market_status,
    effective_from,
    effective_to,
    rule_json,
    source_title,
    source_url
)
SELECT
    'zj_grid_tou_2025_v2',
    'tou',
    'zj',
    NULL,
    'industrial_commercial',
    'grid_agent',
    '2025-01-01',
    NULL,
    JSON_OBJECT(
        'tou_expected_for_grid_agent', TRUE,
        'supports_tip', TRUE,
        'supports_deep_valley', TRUE
    ),
    '浙江工商业代理购电分时政策示例',
    'https://example.com/policies/zj_grid_tou_2025_v2'
WHERE NOT EXISTS (
    SELECT 1 FROM policy_versions WHERE policy_code = 'zj_grid_tou_2025_v2'
);

INSERT INTO policy_versions (
    policy_code,
    policy_type,
    province_code,
    city_code,
    applicable_user_type,
    applicable_market_status,
    effective_from,
    effective_to,
    rule_json,
    source_title,
    source_url
)
SELECT
    'national_two_part_basic_2016_1583',
    'basic_charge',
    'zj',
    NULL,
    'industrial_commercial',
    'grid_agent',
    '2016-07-06',
    NULL,
    JSON_OBJECT(
        'billing_mode', 'two_part',
        'allowed_basic_charge_modes', JSON_ARRAY('transformer_capacity', 'max_demand')
    ),
    '两部制电价用户基本电价执行方式示例',
    'https://www.ndrc.gov.cn/xxgk/zcfb/tz/201607/t20160706_963122.html'
WHERE NOT EXISTS (
    SELECT 1 FROM policy_versions WHERE policy_code = 'national_two_part_basic_2016_1583'
);
