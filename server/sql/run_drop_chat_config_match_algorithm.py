"""删除 ai_chat_config 表的 match_algorithm 列（幂等）。

背景：匹配算法不再可配置（底层固定按余弦相似度向量检索），
前端已移除该表单项，后端模型/Schema/Service 已同步删除字段，
本脚本仅负责清理数据库中的残留列。

用法：python run_drop_chat_config_match_algorithm.py
说明：数据库连接信息按 Python 服务配置（见 ai-server/.env 或 app/core/config.py）。
"""
import pymysql

DB = dict(host="localhost", port=3306, user="root", password="123456", db="ai_kb_server", charset="utf8mb4")

COLUMN = "match_algorithm"

conn = pymysql.connect(**DB)
cur = conn.cursor()

cur.execute(
    "SELECT COUNT(*) FROM information_schema.COLUMNS "
    "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'ai_chat_config' AND COLUMN_NAME = %s",
    (DB["db"], COLUMN),
)
exists = cur.fetchone()[0] > 0

if exists:
    cur.execute(f"ALTER TABLE ai_chat_config DROP COLUMN {COLUMN}")
    conn.commit()
    print(f"已删除列: {COLUMN}")
else:
    print(f"列不存在，跳过: {COLUMN}")

# 验证
cur.execute(
    "SELECT COUNT(*) FROM information_schema.COLUMNS "
    "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'ai_chat_config' AND COLUMN_NAME = %s",
    (DB["db"], COLUMN),
)
remaining = cur.fetchone()[0]
print(f"验证：match_algorithm 列剩余数量 = {remaining}")
conn.close()
