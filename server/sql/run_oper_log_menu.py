"""执行 AI 操作审计日志菜单初始化（幂等，避免 SQL 会话变量兼容问题）。

用法：python run_oper_log_menu.py
说明：数据库连接信息按 Node 网关配置（见 config/development.yml）。
结构：顶级目录「AI 知识库」→ 子菜单「操作日志」（组件 views/ai/operlog/index.vue）
权限：ai:oper-log:list
"""
import pymysql

DB = dict(host="localhost", port=3306, user="root", password="123456", db="ai_sys_nest_server", charset="utf8mb4")

conn = pymysql.connect(**DB)
cur = conn.cursor()

# 0. 清理旧数据（重复执行安全）
cur.execute("DELETE FROM sys_menu WHERE path = '/ai/oper-log' OR perms LIKE 'ai:oper-log:%'")

# 1. 确保顶级目录「AI 知识库」存在
cur.execute("SELECT id FROM sys_menu WHERE path = '/ai' AND parentId = 0 AND menuType = 'M' LIMIT 1")
row = cur.fetchone()
if row:
    ai_dir_id = row[0]
    print("复用已有 /ai 目录 id =", ai_dir_id)
else:
    cur.execute(
        "INSERT INTO sys_menu "
        "(parentId, path, menuName, orderNum, query, isFrame, isCache, visible, menuType, perms, component, icon, createdBy, updatedBy) "
        "VALUES (0, '/ai', 'AI 知识库', 5, '', '1', '0', '0', 'M', '', NULL, 'Collection', 'admin', 'admin')"
    )
    ai_dir_id = cur.lastrowid
    print("新建 /ai 目录 id =", ai_dir_id)

# 2. 子菜单：操作日志（组件 views/ai/operlog/index.vue）
cur.execute(
    "INSERT INTO sys_menu "
    "(parentId, path, menuName, orderNum, query, isFrame, isCache, visible, menuType, perms, component, icon, createdBy, updatedBy) "
    "VALUES (%s, '/ai/oper-log', '操作日志', 8, '', '1', '0', '0', 'C', 'ai:oper-log:list', 'ai/operlog/index', 'Tickets', 'admin', 'admin')",
    (ai_dir_id,),
)
print("新建操作日志菜单 id =", cur.lastrowid)

conn.commit()

# 验证
cur.execute("SELECT id, menuName, path, menuType, perms FROM sys_menu WHERE path = '/ai/oper-log' OR perms LIKE 'ai:oper-log:%'")
for r in cur.fetchall():
    print(r)
conn.close()
