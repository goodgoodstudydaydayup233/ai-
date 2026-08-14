"""为 ai_chat_config 表补充 show_thinking / web_citations 列（幂等）。

用途：AI 配置新增两个输出开关：
    - show_thinking    是否返回模型思考内容（reasoning_content，SSE thinking 事件）
    - web_citations    是否返回联网搜索来源链接（SSE sources 事件）

用法：python run_add_chat_config_show_columns.py
说明：数据库连接信息按 Python 服务配置（见 ai-server/.env 或 app/core/config.py）。
"""
import pymysql

DB = dict(host="localhost", port=3306, user="root", password="123456", db="ai_kb_server", charset="utf8mb4")

COLUMNS = [
    (
        "show_thinking",
        "VARCHAR(1) NOT NULL DEFAULT '0' COMMENT '对话是否返回思考内容: 0-否 1-是'",
    ),
    (
        "web_citations",
        "VARCHAR(1) NOT NULL DEFAULT '0' COMMENT '对话是否返回联网搜索链接: 0-否 1-是'",
    ),
]

conn = pymysql.connect(**DB)
cur = conn.cursor()

for column, ddl in COLUMNS:
    cur.execute(
        "SELECT COUNT(*) FROM information_schema.COLUMNS "
        "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'ai_chat_config' AND COLUMN_NAME = %s",
        (DB["db"], column),
    )
    if cur.fetchone()[0] > 0:
        print(f"列已存在，跳过: {column}")
    else:
        cur.execute(f"ALTER TABLE ai_chat_config ADD COLUMN {column} {ddl}")
        conn.commit()
        print(f"已添加列: {column}")

# 验证
cur.execute(
    "SELECT COLUMN_NAME, COLUMN_TYPE, COLUMN_DEFAULT FROM information_schema.COLUMNS "
    "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'ai_chat_config' AND COLUMN_NAME IN ('show_thinking', 'web_citations')",
    (DB["db"],),
)
for r in cur.fetchall():
    print(r)
conn.close()
