"""为 ai_chat_config 表补充 web_search 列（幂等）。

用途：Python 服务启动时 create_all 只会建新表，不会给已存在的表加列；
本脚本为 AI 配置补充"联网搜索"开关列，供对话前实时检索网页使用。

用法：python run_add_chat_config_web_search.py
说明：数据库连接信息按 Python 服务配置（见 ai-server/.env 或 app/core/config.py）。
"""
import pymysql

DB = dict(host="localhost", port=3306, user="root", password="123456", db="ai_kb_server", charset="utf8mb4")

COLUMN = "web_search"
DDL = "VARCHAR(1) NOT NULL DEFAULT '0' COMMENT '对话是否启用联网搜索: 0-否 1-是'"

conn = pymysql.connect(**DB)
cur = conn.cursor()

cur.execute(
    "SELECT COUNT(*) FROM information_schema.COLUMNS "
    "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'ai_chat_config' AND COLUMN_NAME = %s",
    (DB["db"], COLUMN),
)
if cur.fetchone()[0] > 0:
    print(f"列已存在，跳过: {COLUMN}")
else:
    cur.execute(f"ALTER TABLE ai_chat_config ADD COLUMN {COLUMN} {DDL}")
    conn.commit()
    print(f"已添加列: {COLUMN}")

# 验证
cur.execute(
    "SELECT COLUMN_NAME, COLUMN_TYPE, COLUMN_DEFAULT FROM information_schema.COLUMNS "
    "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'ai_chat_config' AND COLUMN_NAME = %s",
    (DB["db"], COLUMN),
)
for r in cur.fetchall():
    print(r)
conn.close()
