"""为 ai_chat_config 表补充长期记忆配置列（幂等）。

用途：Python 服务启动时 create_all 只会建新表，不会给已存在的表加列；
本脚本按需补充 has_long_memory 之后的长期记忆配置字段。

用法：python run_chat_config_memory_columns.py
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

COLUMNS = [
    (
        "memory_extract_interval",
        "ALTER TABLE ai_chat_config ADD COLUMN memory_extract_interval INT NOT NULL DEFAULT 5 "
        "COMMENT '记忆抽取频率（每 N 轮对话抽取一次）'",
    ),
    (
        "memory_isolated",
        "ALTER TABLE ai_chat_config ADD COLUMN memory_isolated VARCHAR(1) NOT NULL DEFAULT '1' "
        "COMMENT '记忆是否按用户隔离: 0-共享 1-隔离'",
    ),
]
for name, ddl in COLUMNS:
    if name in existing:
        print(f"列已存在，跳过: {name}")
        continue
    cur.execute(ddl)
    print(f"已添加列: {name}")

conn.commit()

# 验证
cur.execute(
    "SELECT COLUMN_NAME, COLUMN_TYPE, COLUMN_DEFAULT FROM information_schema.COLUMNS "
    "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'ai_chat_config' AND COLUMN_NAME IN ('memory_extract_interval','memory_isolated')",
    (DB["db"],),
)
for r in cur.fetchall():
    print(r)
conn.close()
