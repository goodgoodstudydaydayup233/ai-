"""为 ai_chat_config 表补充记忆保留天数列（幂等）。

用途：Python 服务启动时 create_all 只会建新表，不会给已存在的表加列；
本脚本补充长期记忆保留天数（memory_retention_days，0=永久保留，默认30天）。

用法：python run_chat_config_memory_retention.py
说明：数据库连接信息按 Python 服务配置（见 ai-server/.env 或 app/core/config.py）。
"""
import pymysql

DB = dict(host="localhost", port=3306, user="root", password="123456", db="ai_kb_server", charset="utf8mb4")

conn = pymysql.connect(**DB)
cur = conn.cursor()

# 查询表当前已有列（幂等判断）
cur.execute(
    "SELECT COLUMN_NAME FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'ai_chat_config'",
    (DB["db"],),
)
existing = {r[0] for r in cur.fetchall()}

if "memory_retention_days" not in existing:
    cur.execute(
        "ALTER TABLE ai_chat_config ADD COLUMN memory_retention_days INT NOT NULL DEFAULT 30 "
        "COMMENT '记忆保留天数（0=永久保留，默认30天）' AFTER memory_isolated"
    )
    print("已添加列: memory_retention_days")
else:
    print("列已存在，跳过: memory_retention_days")

conn.commit()

# 验证
cur.execute(
    "SELECT COLUMN_NAME, COLUMN_TYPE, COLUMN_DEFAULT FROM information_schema.COLUMNS "
    "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'ai_chat_config' AND COLUMN_NAME = 'memory_retention_days'",
    (DB["db"],),
)
for r in cur.fetchall():
    print(r)
conn.close()
