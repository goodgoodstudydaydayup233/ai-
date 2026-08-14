"""为 ai_chat_config 表补充 RAG 检索配置 8 列（幂等）。

用途：Python 服务启动时 create_all 只会建新表，不会给已存在的表加列；
本脚本补充检索召回模式相关列：
    - match_algorithm       匹配算法（vector-向量语义检索，预留 hybrid）
    - kb_top_k              知识库检索条数（默认 3）
    - kb_expansion          知识库检索是否语义扩充（默认 0）
    - kb_expansion_times    知识库检索语义扩充次数（默认 2）
    - kb_citations          知识库回答是否返回参考文件（默认 0）
    - memory_top_k          记忆召回条数（默认 5）
    - memory_expansion      记忆召回是否语义扩充（默认 0）
    - memory_expansion_times 记忆召回语义扩充次数（默认 2）

用法：python run_chat_config_retrieval_columns.py
说明：数据库连接信息按 Python 服务配置（见 ai-server/.env 或 app/core/config.py）。
"""
import pymysql

DB = dict(host="localhost", port=3306, user="root", password="123456", db="ai_kb_server", charset="utf8mb4")

# (列名, DDL 片段)
COLUMNS = [
    ("match_algorithm", "VARCHAR(20) NOT NULL DEFAULT 'vector' COMMENT '匹配算法: vector-向量语义检索(预留 hybrid-混合检索)'"),
    ("kb_top_k", "INT NOT NULL DEFAULT 3 COMMENT '知识库检索条数（top-k）'"),
    ("kb_expansion", "VARCHAR(1) NOT NULL DEFAULT '0' COMMENT '知识库检索是否语义扩充: 0-否 1-是'"),
    ("kb_expansion_times", "INT NOT NULL DEFAULT 2 COMMENT '知识库检索语义扩充次数'"),
    ("kb_citations", "VARCHAR(1) NOT NULL DEFAULT '0' COMMENT '知识库回答是否返回参考文件: 0-否 1-是'"),
    ("memory_top_k", "INT NOT NULL DEFAULT 5 COMMENT '记忆召回条数（top-k）'"),
    ("memory_expansion", "VARCHAR(1) NOT NULL DEFAULT '0' COMMENT '记忆召回是否语义扩充: 0-否 1-是'"),
    ("memory_expansion_times", "INT NOT NULL DEFAULT 2 COMMENT '记忆召回语义扩充次数'"),
]

conn = pymysql.connect(**DB)
cur = conn.cursor()

cur.execute(
    "SELECT COLUMN_NAME FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'ai_chat_config'",
    (DB["db"],),
)
existing = {r[0] for r in cur.fetchall()}

for name, ddl in COLUMNS:
    if name in existing:
        print(f"列已存在，跳过: {name}")
        continue
    cur.execute(f"ALTER TABLE ai_chat_config ADD COLUMN {name} {ddl}")
    print(f"已添加列: {name}")

conn.commit()

# 验证
placeholders = ",".join(["%s"] * len(COLUMNS))
cur.execute(
    "SELECT COLUMN_NAME, COLUMN_TYPE, COLUMN_DEFAULT FROM information_schema.COLUMNS "
    f"WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'ai_chat_config' AND COLUMN_NAME IN ({placeholders})",
    [DB["db"], *[c[0] for c in COLUMNS]],
)
for r in cur.fetchall():
    print(r)
conn.close()
