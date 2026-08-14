"""创建 ai_web_search_config 表（幂等，与 SQLAlchemy 模型定义一致）。

用途：Python 服务启动时 create_all 会自动创建该表，本脚本用于提前建表，
避免服务重启前页面访问报"表不存在"。
用法：python run_create_web_search_config_table.py
"""
import pymysql

DB = dict(host="localhost", port=3306, user="root", password="123456", db="ai_kb_server", charset="utf8mb4")

DDL = """
CREATE TABLE IF NOT EXISTS `ai_web_search_config` (
  `id` bigint NOT NULL AUTO_INCREMENT COMMENT 'ID',
  `user_id` varchar(50) NOT NULL COMMENT '归属用户ID（Node网关透传）',
  `provider` varchar(50) NOT NULL DEFAULT 'bocha' COMMENT '服务商标识（bocha-博查）',
  `api_key` varchar(500) NOT NULL COMMENT 'API Key（AES-GCM 加密存储）',
  `base_url` varchar(500) DEFAULT NULL COMMENT '搜索 API 端点（空则用默认）',
  `count` int NOT NULL DEFAULT 5 COMMENT '每次搜索返回条数（1-10）',
  `freshness` varchar(20) NOT NULL DEFAULT 'noLimit' COMMENT '时间过滤: noLimit/oneDay/oneWeek/oneMonth/oneYear',
  `status` varchar(1) NOT NULL DEFAULT '0' COMMENT '状态: 0-启用 1-停用',
  `remark` varchar(500) DEFAULT NULL COMMENT '备注',
  `delete_status` varchar(1) NOT NULL DEFAULT '0' COMMENT '删除状态: 0-未删除 1-已删除',
  `created_by` varchar(50) DEFAULT NULL COMMENT '创建者',
  `updated_by` varchar(50) DEFAULT NULL COMMENT '更新者',
  `created_at` datetime NOT NULL COMMENT '创建时间',
  `updated_at` datetime NOT NULL COMMENT '更新时间',
  PRIMARY KEY (`id`),
  KEY `idx_user_id` (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci COMMENT='联网搜索配置表'
"""

conn = pymysql.connect(**DB)
cur = conn.cursor()
cur.execute(DDL)
conn.commit()

# 验证
cur.execute(
    "SELECT TABLE_NAME FROM information_schema.TABLES WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'ai_web_search_config'",
    (DB["db"],),
)
print("建表结果:", cur.fetchone())
conn.close()
