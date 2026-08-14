/*
 =============================================================================
  AI 知识库服务（ai-server）独立起步数据库脚本 init.sql
 =============================================================================

 使用场景：
    - 本脚本用于 ai-server 的"零到一"起步：创建独立数据库 ai_kb_server 及全部 11 张表。
    - ai-server 与 Node 网关服务（server）使用同一个 MySQL 实例，但各用独立库、
      各自维护，互不共享表，保证 ai-server 可独立部署、独立迁移。

 库与表清单：
    - 数据库    : ai_kb_server（字符集 utf8mb4）
    - ai_kb                   知识库表（scope: user-用户级 / shared-共享级，支持多条共享级）
    - ai_kb_document          知识库文档表
    - ai_model_provider       模型服务商字典表（内置 6 家服务商种子数据）
    - ai_model_config         模型配置表（scope: user-用户级 / shared-共享级，共享级不可设默认；API Key AES-GCM 密文存储）
    - ai_chat_config          AI 助手配置表（含长期记忆/检索/联网搜索开关）
    - ai_memory               长期记忆表
    - ai_memory_extract_state 记忆抽取频率状态表
    - ai_web_search_config    联网搜索配置表（scope: user-用户级 / shared-共享级）
    - ai_web_search_user_pref 联网搜索用户偏好表（共享回退开关）
    - ai_oper_log             操作审计日志表
    - ai_stat_daily           统计计数表（事件型指标：对话/联网搜索/知识库检索按日计数）

 与 ORM / Alembic 的关系（重要）：
    - 本脚本为"起步全量结构"，等价于 Alembic 迁移 0001 ~ 0009 升级后的最终表结构。
    - 已在本库执行过迁移（alembic upgrade head）或已由服务自动建表
      （app/db/init_db.py 的 Base.metadata.create_all，幂等）的环境，无需再执行本脚本。
    - 全新环境可直接执行本脚本；之后若走迁移路线，先执行本脚本再
      `alembic stamp head` 标记基线即可（迁移代码与最终结构一致，不会重复变更）。

 执行方式：
    mysql -uroot -p < sql/init.sql
    或在 MySQL 客户端中 source sql/init.sql（脚本含建库语句，全库幂等可重复执行）

 注意：
    - 内置服务商种子数据使用 INSERT IGNORE，以 provider 唯一键保证幂等，
      不会覆盖已存在或已被后台修改的数据。
 =============================================================================
*/

-- 统一字符集，避免中文乱码
SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

-- ----------------------------
-- 1. 建库（幂等），并切换到该库
-- ----------------------------
CREATE DATABASE IF NOT EXISTS `ai_kb_server`
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_0900_ai_ci;
USE `ai_kb_server`;

-- ----------------------------
-- 2. ai_kb 知识库表
-- ----------------------------
DROP TABLE IF EXISTS `ai_kb`;
CREATE TABLE `ai_kb` (
  `id`             BIGINT       NOT NULL AUTO_INCREMENT COMMENT 'ID',
  `user_id`        VARCHAR(50)  NOT NULL COMMENT '归属用户ID（Node网关透传，共享级为创建者/超级管理员）',
  `scope`          VARCHAR(10)  NOT NULL DEFAULT 'user' COMMENT '作用域: user-用户级 / shared-共享级（多条共享级）',
  `name`           VARCHAR(100) NOT NULL COMMENT '知识库名称',
  `description`    VARCHAR(500) NULL COMMENT '知识库描述',
  `vector_backend` VARCHAR(20)  NOT NULL DEFAULT 'auto' COMMENT '向量库后端: auto/milvus/chroma',
  `delete_status`  VARCHAR(1)   NOT NULL DEFAULT '0' COMMENT '删除状态: 0-未删除 1-已删除',
  `disabled`       VARCHAR(1)   NOT NULL DEFAULT '0' COMMENT '禁用状态: 0-启用 1-禁用',
  `created_by`     VARCHAR(50)  NULL COMMENT '创建者',
  `updated_by`     VARCHAR(50)  NULL COMMENT '更新者',
  `created_at`     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  KEY `ix_ai_kb_user_id` (`user_id`)
) ENGINE = InnoDB AUTO_INCREMENT = 1 DEFAULT CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci COMMENT = '知识库表';

-- ----------------------------
-- 3. ai_kb_document 知识库文档表
-- ----------------------------
DROP TABLE IF EXISTS `ai_kb_document`;
CREATE TABLE `ai_kb_document` (
  `id`           BIGINT       NOT NULL AUTO_INCREMENT COMMENT 'ID',
  `kb_id`        BIGINT       NOT NULL COMMENT '所属知识库ID',
  `user_id`      VARCHAR(50)  NOT NULL COMMENT '归属用户ID',
  `file_name`    VARCHAR(255) NOT NULL COMMENT '原始文件名',
  `file_path`    VARCHAR(500) NOT NULL COMMENT '存储相对路径',
  `file_size`    INT          NOT NULL DEFAULT 0 COMMENT '文件大小（字节）',
  `file_type`    VARCHAR(20)  NULL COMMENT '文件类型（小写扩展名）',
  `parse_status` VARCHAR(20)  NOT NULL DEFAULT 'pending' COMMENT '解析状态: pending/parsing/success/failed',
  `parse_detail` VARCHAR(1000) NULL COMMENT '解析阶段明细/失败原因',
  `chunk_count`  INT          NOT NULL DEFAULT 0 COMMENT '分片数量（向量化后填充）',
  `created_at`   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  KEY `ix_ai_kb_document_kb_id` (`kb_id`),
  KEY `ix_ai_kb_document_user_id` (`user_id`)
) ENGINE = InnoDB AUTO_INCREMENT = 1 DEFAULT CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci COMMENT = '知识库文档表';

-- ----------------------------
-- 4. ai_model_provider 模型服务商字典表（全局共享，无用户归属）
-- ----------------------------
DROP TABLE IF EXISTS `ai_model_provider`;
CREATE TABLE `ai_model_provider` (
  `id`               BIGINT       NOT NULL AUTO_INCREMENT COMMENT 'ID',
  `provider`         VARCHAR(50)  NOT NULL COMMENT '服务商标识',
  `label`            VARCHAR(100) NOT NULL COMMENT '显示名称',
  `default_base_url` VARCHAR(500) NULL COMMENT '默认 OpenAI 兼容 Base URL',
  `default_models`   TEXT         NULL COMMENT '推荐模型列表（JSON 数组）',
  `sort`             INT          NOT NULL DEFAULT 0 COMMENT '排序',
  `status`           VARCHAR(1)   NOT NULL DEFAULT '0' COMMENT '状态: 0-启用 1-停用',
  `remark`           VARCHAR(500) NULL COMMENT '备注',
  `delete_status`    VARCHAR(1)   NOT NULL DEFAULT '0' COMMENT '删除状态: 0-未删除 1-已删除',
  `created_by`       VARCHAR(50)  NULL COMMENT '创建者',
  `updated_by`       VARCHAR(50)  NULL COMMENT '更新者',
  `created_at`       DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`       DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_ai_model_provider_provider` (`provider`)
) ENGINE = InnoDB AUTO_INCREMENT = 1 DEFAULT CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci COMMENT = 'AI 服务商字典表';

-- ----------------------------
-- Records of ai_model_provider（内置服务商种子数据，INSERT IGNORE 幂等）
-- 说明：服务启动时 ModelProviderService.ensure_seed() 也会在表空时自动写入，
-- 此处提供 SQL 级兜底，二者幂等互不冲突。
-- ----------------------------
INSERT IGNORE INTO `ai_model_provider`
  (`id`, `provider`, `label`, `default_base_url`, `default_models`, `sort`, `status`, `remark`, `delete_status`, `created_at`, `updated_at`)
VALUES
  (1, 'openai',   'OpenAI',               'https://api.openai.com/v1',                          '["gpt-4o", "gpt-4o-mini", "o3-mini"]',    1, '0', 'OpenAI 官方接口（OpenAI 兼容协议）',           '0', NOW(), NOW()),
  (2, 'deepseek', 'DeepSeek',             'https://api.deepseek.com/v1',                        '["deepseek-chat", "deepseek-reasoner"]',  2, '0', 'DeepSeek 官方接口（OpenAI 兼容协议）',         '0', NOW(), NOW()),
  (3, 'qwen',     '通义千问（DashScope）', 'https://dashscope.aliyuncs.com/compatible-mode/v1',  '["qwen-plus", "qwen-max", "qwen-turbo"]', 3, '0', '阿里云百炼平台（OpenAI 兼容协议）',            '0', NOW(), NOW()),
  (4, 'zhipu',    '智谱 AI（GLM）',        'https://open.bigmodel.cn/api/paas/v4',               '["glm-4-plus", "glm-4-air"]',             4, '0', '智谱开放平台（OpenAI 兼容协议）',              '0', NOW(), NOW()),
  (5, 'ollama',   'Ollama（本地）',        'http://localhost:11434/v1',                         '["qwen2.5", "llama3.1", "deepseek-r1"]',  5, '0', '本地部署 Ollama（OpenAI 兼容协议）',           '0', NOW(), NOW()),
  (6, 'custom',   '自定义（OpenAI 兼容）', '',                                                  '[]',                                      6, '0', '任意 OpenAI 兼容接口（网关/私有化部署）',      '0', NOW(), NOW());

-- ----------------------------
-- 5. ai_model_config 模型配置表（用户自管 API Key）
-- ----------------------------
DROP TABLE IF EXISTS `ai_model_config`;
CREATE TABLE `ai_model_config` (
  `id`            BIGINT       NOT NULL AUTO_INCREMENT COMMENT 'ID',
  `user_id`       VARCHAR(50)  NOT NULL COMMENT '归属用户ID（Node网关透传，共享级为创建者/超级管理员）',
  `scope`         VARCHAR(10)  NOT NULL DEFAULT 'user' COMMENT '作用域: user-用户级 / shared-共享级（多条共享级，共享级不可设为默认）',
  `provider`      VARCHAR(50)  NOT NULL COMMENT '服务商标识',
  `name`          VARCHAR(100) NOT NULL COMMENT '配置别名',
  `model_name`    VARCHAR(100) NOT NULL COMMENT '模型名',
  `api_key`       VARCHAR(500) NOT NULL COMMENT 'API Key（AES-GCM 加密存储）',
  `base_url`      VARCHAR(500) NULL COMMENT 'OpenAI 兼容 Base URL',
  `is_default`    VARCHAR(1)   NOT NULL DEFAULT '0' COMMENT '是否默认: 0-否 1-是',
  `support_image` VARCHAR(1)   NOT NULL DEFAULT '0' COMMENT '是否支持图片输入（多模态）: 0-否 1-是',
  `status`        VARCHAR(1)   NOT NULL DEFAULT '0' COMMENT '状态: 0-启用 1-停用',
  `remark`        VARCHAR(500) NULL COMMENT '备注',
  `delete_status` VARCHAR(1)   NOT NULL DEFAULT '0' COMMENT '删除状态: 0-未删除 1-已删除',
  `created_by`    VARCHAR(50)  NULL COMMENT '创建者',
  `updated_by`    VARCHAR(50)  NULL COMMENT '更新者',
  `created_at`    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  KEY `ix_ai_model_config_user_id` (`user_id`)
) ENGINE = InnoDB AUTO_INCREMENT = 1 DEFAULT CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci COMMENT = 'AI 模型配置表';

-- ----------------------------
-- 6. ai_chat_config AI 助手配置表
-- ----------------------------
DROP TABLE IF EXISTS `ai_chat_config`;
CREATE TABLE `ai_chat_config` (
  `id`                     BIGINT        NOT NULL AUTO_INCREMENT COMMENT 'ID',
  `user_id`                VARCHAR(50)   NOT NULL COMMENT '归属用户ID（Node网关透传）',
  `name`                   VARCHAR(100)  NOT NULL COMMENT 'AI 配置名称',
  `system_prompt`          TEXT          NOT NULL COMMENT '人设/系统提示词',
  `memory_rounds`          INT           NOT NULL DEFAULT 10 COMMENT '记忆上下文轮数',
  `kb_ids`                 TEXT          NULL COMMENT '关联知识库ID列表（JSON 数组）',
  `has_long_memory`        VARCHAR(1)    NOT NULL DEFAULT '0' COMMENT '是否启用长期记忆: 0-否 1-是',
  `memory_extract_interval` INT          NOT NULL DEFAULT 5 COMMENT '记忆抽取频率（每 N 轮对话抽取一次）',
  `memory_isolated`        VARCHAR(1)    NOT NULL DEFAULT '1' COMMENT '记忆是否按用户隔离: 0-共享 1-隔离',
  `memory_retention_days`  INT           NOT NULL DEFAULT 30 COMMENT '记忆保留天数（0=永久保留，默认30天）',
  `memory_vector_backend`  VARCHAR(20)   NOT NULL DEFAULT 'auto' COMMENT '记忆向量库后端: auto/milvus/chroma',
  `kb_top_k`               INT           NOT NULL DEFAULT 3 COMMENT '知识库检索条数（top-k）',
  `kb_expansion`           VARCHAR(1)    NOT NULL DEFAULT '0' COMMENT '知识库检索是否语义扩充: 0-否 1-是',
  `kb_expansion_times`     INT           NOT NULL DEFAULT 2 COMMENT '知识库检索语义扩充次数',
  `kb_citations`           VARCHAR(1)    NOT NULL DEFAULT '0' COMMENT '知识库回答是否返回参考文件: 0-否 1-是',
  `memory_top_k`           INT           NOT NULL DEFAULT 5 COMMENT '记忆召回条数（top-k）',
  `memory_expansion`       VARCHAR(1)    NOT NULL DEFAULT '0' COMMENT '记忆召回是否语义扩充: 0-否 1-是',
  `memory_expansion_times` INT           NOT NULL DEFAULT 2 COMMENT '记忆召回语义扩充次数',
  `web_search`             VARCHAR(1)    NOT NULL DEFAULT '0' COMMENT '对话是否启用联网搜索: 0-否 1-是',
  `web_top_k`              INT           NULL COMMENT '联网搜索返回条数（NULL=取搜索配置 count）',
  `web_providers`          TEXT          NULL COMMENT '联网搜索服务商选择（JSON 数组，含 scope；空=默认逻辑）',
  `show_thinking`          VARCHAR(1)    NOT NULL DEFAULT '0' COMMENT '对话是否返回思考内容: 0-否 1-是',
  `web_citations`          VARCHAR(1)    NOT NULL DEFAULT '0' COMMENT '对话是否返回联网搜索链接: 0-否 1-是',
  `web_error_feedback`     VARCHAR(1)    NOT NULL DEFAULT '0' COMMENT '对话是否返回联网搜索失败: 0-否 1-是',
  `greeting`               VARCHAR(500)  NULL COMMENT '开场白',
  `temperature`            DOUBLE        NOT NULL DEFAULT 0.7 COMMENT '生成温度（0-2）',
  `max_tokens`             INT           NOT NULL DEFAULT 2048 COMMENT '最大输出 token 数',
  `is_default`             VARCHAR(1)    NOT NULL DEFAULT '0' COMMENT '是否默认: 0-否 1-是',
  `status`                 VARCHAR(1)    NOT NULL DEFAULT '0' COMMENT '状态: 0-启用 1-停用',
  `remark`                 VARCHAR(500)  NULL COMMENT '备注',
  `delete_status`          VARCHAR(1)    NOT NULL DEFAULT '0' COMMENT '删除状态: 0-未删除 1-已删除',
  `created_by`             VARCHAR(50)   NULL COMMENT '创建者',
  `updated_by`             VARCHAR(50)   NULL COMMENT '更新者',
  `created_at`             DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`             DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  KEY `ix_ai_chat_config_user_id` (`user_id`)
) ENGINE = InnoDB AUTO_INCREMENT = 1 DEFAULT CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci COMMENT = 'AI 助手配置表';

-- ----------------------------
-- 7. ai_memory 长期记忆表
-- ----------------------------
DROP TABLE IF EXISTS `ai_memory`;
CREATE TABLE `ai_memory` (
  `id`            BIGINT       NOT NULL AUTO_INCREMENT COMMENT 'ID',
  `user_id`       VARCHAR(50)  NOT NULL COMMENT '归属用户ID（Node网关透传）',
  `chat_config_id` BIGINT      NOT NULL COMMENT '归属 AI 配置 ID',
  `content`       TEXT         NOT NULL COMMENT '记忆内容（一条可管理的完整信息）',
  `category`      VARCHAR(50)  NOT NULL DEFAULT 'general' COMMENT '记忆类型',
  `importance`    INT          NOT NULL DEFAULT 50 COMMENT '重要性（0-100）',
  `source`        VARCHAR(20)  NOT NULL DEFAULT 'manual' COMMENT '来源: auto-对话抽取 manual-手动',
  `status`        VARCHAR(1)   NOT NULL DEFAULT '0' COMMENT '状态: 0-启用 1-停用',
  `delete_status` VARCHAR(1)   NOT NULL DEFAULT '0' COMMENT '删除状态: 0-未删除 1-已删除',
  `created_by`    VARCHAR(50)  NULL COMMENT '创建者',
  `updated_by`    VARCHAR(50)  NULL COMMENT '更新者',
  `created_at`    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  KEY `ix_ai_memory_user_id` (`user_id`),
  KEY `ix_ai_memory_chat_config_id` (`chat_config_id`)
) ENGINE = InnoDB AUTO_INCREMENT = 1 DEFAULT CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci COMMENT = '长期记忆表';

-- ----------------------------
-- 8. ai_memory_extract_state 记忆抽取频率状态表
-- ----------------------------
DROP TABLE IF EXISTS `ai_memory_extract_state`;
CREATE TABLE `ai_memory_extract_state` (
  `id`                BIGINT      NOT NULL AUTO_INCREMENT COMMENT 'ID',
  `user_id`           VARCHAR(50) NOT NULL COMMENT '归属用户ID',
  `chat_config_id`    BIGINT      NOT NULL COMMENT '归属 AI 配置 ID',
  `round_count`       INT         NOT NULL DEFAULT 0 COMMENT '累计对话轮数',
  `last_extract_round` INT        NOT NULL DEFAULT 0 COMMENT '上次抽取时的轮数',
  `last_extract_at`   DATETIME    NULL COMMENT '上次抽取时间',
  `created_at`        DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`        DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  KEY `ix_ai_memory_extract_state_user_id` (`user_id`),
  KEY `ix_ai_memory_extract_state_chat_config_id` (`chat_config_id`)
) ENGINE = InnoDB AUTO_INCREMENT = 1 DEFAULT CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci COMMENT = '记忆抽取频率状态表';

-- ----------------------------
-- 9. ai_web_search_config 联网搜索配置表（scope: user-用户级 / shared-共享级）
-- ----------------------------
DROP TABLE IF EXISTS `ai_web_search_config`;
CREATE TABLE `ai_web_search_config` (
  `id`            BIGINT       NOT NULL AUTO_INCREMENT COMMENT 'ID',
  `user_id`       VARCHAR(50)  NULL COMMENT '归属用户ID（Node网关透传，共享级为空）',
  `scope`         VARCHAR(10)  NOT NULL DEFAULT 'user' COMMENT '作用域: user-用户级 / shared-共享级',
  `provider`      VARCHAR(50)  NOT NULL DEFAULT 'bocha' COMMENT '服务商标识（bocha-博查）',
  `api_key`       VARCHAR(500) NOT NULL COMMENT 'API Key（AES-GCM 加密存储）',
  `base_url`      VARCHAR(500) NULL COMMENT '搜索 API 端点（空则用默认）',
  `count`         INT          NOT NULL DEFAULT 5 COMMENT '每次搜索返回条数（1-10）',
  `freshness`     VARCHAR(20)  NOT NULL DEFAULT 'noLimit' COMMENT '时间过滤: noLimit/oneDay/oneWeek/oneMonth/oneYear',
  `status`        VARCHAR(1)   NOT NULL DEFAULT '0' COMMENT '状态: 0-启用 1-停用',
  `remark`        VARCHAR(500) NULL COMMENT '备注',
  `delete_status` VARCHAR(1)   NOT NULL DEFAULT '0' COMMENT '删除状态: 0-未删除 1-已删除',
  `created_by`    VARCHAR(50)  NULL COMMENT '创建者',
  `updated_by`    VARCHAR(50)  NULL COMMENT '更新者',
  `created_at`    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  KEY `ix_ai_web_search_config_user_id` (`user_id`)
) ENGINE = InnoDB AUTO_INCREMENT = 1 DEFAULT CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci COMMENT = '联网搜索配置表';

-- ----------------------------
-- 9.1 ai_web_search_user_pref 联网搜索用户偏好表（共享回退开关）
-- ----------------------------
DROP TABLE IF EXISTS `ai_web_search_user_pref`;
CREATE TABLE `ai_web_search_user_pref` (
  `id`         BIGINT      NOT NULL AUTO_INCREMENT COMMENT 'ID',
  `user_id`    VARCHAR(50) NOT NULL COMMENT '归属用户ID（Node网关透传）',
  `use_shared` VARCHAR(1)  NOT NULL DEFAULT '1' COMMENT '是否回退使用共享配置: 0-否 1-是（默认）',
  `created_at` DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_ai_web_search_user_pref_user_id` (`user_id`),
  KEY `ix_ai_web_search_user_pref_user_id` (`user_id`)
) ENGINE = InnoDB AUTO_INCREMENT = 1 DEFAULT CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci COMMENT = '联网搜索用户偏好表';

-- ----------------------------
-- 10. ai_oper_log 操作审计日志表（无 updated_at，created_at 建索引支撑定时清理）
-- ----------------------------
DROP TABLE IF EXISTS `ai_oper_log`;
CREATE TABLE `ai_oper_log` (
  `id`            BIGINT        NOT NULL AUTO_INCREMENT COMMENT 'ID',
  `user_id`       VARCHAR(50)   NOT NULL COMMENT '操作人ID',
  `username`      VARCHAR(50)   NULL COMMENT '操作人',
  `module`        VARCHAR(50)   NOT NULL COMMENT '模块（知识库/文档/AI配置等）',
  `action`        VARCHAR(50)   NOT NULL COMMENT '操作类型: 新增/更新/删除',
  `method`        VARCHAR(10)   NOT NULL COMMENT 'HTTP 方法',
  `path`          VARCHAR(200)  NOT NULL COMMENT '请求路径',
  `params`        VARCHAR(500)  NULL COMMENT '请求参数（脱敏）',
  `status`        VARCHAR(1)    NOT NULL DEFAULT '0' COMMENT '状态: 0-成功 1-失败',
  `error_message` VARCHAR(1000) NULL COMMENT '失败原因',
  `ip`            VARCHAR(50)   NULL COMMENT '请求IP',
  `duration_ms`   INT           NOT NULL DEFAULT 0 COMMENT '耗时（毫秒）',
  `created_at`    DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '操作时间',
  PRIMARY KEY (`id`),
  KEY `ix_ai_oper_log_user_id` (`user_id`),
  KEY `ix_ai_oper_log_created_at` (`created_at`)
) ENGINE = InnoDB AUTO_INCREMENT = 1 DEFAULT CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci COMMENT = 'AI 服务操作审计日志';

-- ----------------------------
-- 11. ai_stat_daily 统计计数表（事件型指标按日计数）
-- ----------------------------
DROP TABLE IF EXISTS `ai_stat_daily`;
CREATE TABLE `ai_stat_daily` (
  `id`         BIGINT       NOT NULL AUTO_INCREMENT COMMENT 'ID',
  `user_id`    VARCHAR(50)  NOT NULL COMMENT '归属用户ID（Node网关透传）',
  `username`   VARCHAR(50)  NULL COMMENT '用户名（网关透传，冗余便于展示）',
  `metric`     VARCHAR(50)  NOT NULL COMMENT '指标: chat-对话 / web_search-联网搜索 / kb_search-知识库检索',
  `stat_date`  DATE         NOT NULL COMMENT '统计日期',
  `count`      INT          NOT NULL DEFAULT 0 COMMENT '当日累计次数',
  `updated_at` DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_stat_daily_user_metric_date` (`user_id`, `metric`, `stat_date`),
  KEY `ix_ai_stat_daily_user_id` (`user_id`),
  KEY `ix_ai_stat_daily_stat_date` (`stat_date`)
) ENGINE = InnoDB AUTO_INCREMENT = 1 DEFAULT CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci COMMENT = 'AI 统计计数表（用户×指标×日期）';

SET FOREIGN_KEY_CHECKS = 1;
