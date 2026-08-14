"""为 ai_chat_config 表补充 web_error_feedback 列（幂等）。

用途：AI 配置新增开关「返回联网搜索失败」——联网搜索失败（如余额不足 403）时
是否把原始错误与 AI 解释经 SSE web_error 事件下推给前端（默认 0 不返回）。

用法：python run_add_chat_config_web_error_feedback.py
"""
import pymysql

DB = dict(host="localhost", port=3306, user="root", password="123456", db="ai_kb_server", charset="utf8mb4")

COLUMN = "web_error_feedback"
DDL = "VARCHAR(1) NOT NULL DEFAULT '0' COMMENT '对话是否返回联网搜索失败: 0-否 1-是'"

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

cur.execute(
    "SELECT COLUMN_NAME, COLUMN_TYPE, COLUMN_DEFAULT FROM information_schema.COLUMNS "
    "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'ai_chat_config' AND COLUMN_NAME = %s",
    (DB["db"], COLUMN),
)
print(cur.fetchone())
conn.close()
