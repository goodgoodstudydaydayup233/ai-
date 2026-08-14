"""执行长期记忆菜单初始化（幂等，避免 SQL 会话变量兼容问题）。

用法：python run_memory_menu.py
说明：数据库连接信息按 Node 网关配置（见 config/development.yml）。
"""
import pymysql

DB = dict(host="localhost", port=3306, user="root", password="123456", db="ai_sys_nest_server", charset="utf8mb4")

# 菜单字段模板
MENU_COLUMNS = (
    "(parentId, path, menuName, orderNum, query, isFrame, isCache, visible, menuType, perms, component, icon, createdBy, updatedBy) "
)
MENU_VALUES = "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"

conn = pymysql.connect(**DB)
cur = conn.cursor()

# 0. 清理旧数据（重复执行安全）
cur.execute("DELETE FROM sys_menu WHERE path = '/ai/memory' OR perms LIKE 'ai:memory:%'")

# 1. 确保顶级目录「AI 知识库」存在
cur.execute("SELECT id FROM sys_menu WHERE path = '/ai' AND parentId = 0 AND menuType = 'M' LIMIT 1")
row = cur.fetchone()
if row:
    ai_dir_id = row[0]
    print("复用已有 /ai 目录 id =", ai_dir_id)
else:
    cur.execute(
        "INSERT INTO sys_menu " + MENU_COLUMNS + MENU_VALUES,
        (0, "/ai", "AI 知识库", 5, "", "1", "0", "0", "M", "", None, "Collection", "admin", "admin"),
    )
    ai_dir_id = cur.lastrowid
    print("新建 /ai 目录 id =", ai_dir_id)

# 2. 子菜单：长期记忆
cur.execute(
    "INSERT INTO sys_menu " + MENU_COLUMNS + MENU_VALUES,
    (
        ai_dir_id,
        "/ai/memory",
        "长期记忆",
        6,
        "",
        "1",
        "0",
        "0",
        "C",
        "ai:memory:list",
        "ai/memory/index",
        "Memo",
        "admin",
        "admin",
    ),
)
memory_menu_id = cur.lastrowid
print("新建长期记忆菜单 id =", memory_menu_id)

# 3. 按钮权限
BUTTONS = [
    (memory_menu_id, "", "记忆查询", 1, "ai:memory:query"),
    (memory_menu_id, "", "记忆新增", 2, "ai:memory:add"),
    (memory_menu_id, "", "记忆编辑", 3, "ai:memory:edit"),
    (memory_menu_id, "", "记忆删除", 4, "ai:memory:remove"),
    (memory_menu_id, "", "记忆清理", 5, "ai:memory:cleanup"),
]
for parent_id, path, name, order_num, perms in BUTTONS:
    cur.execute(
        "INSERT INTO sys_menu " + MENU_COLUMNS + MENU_VALUES,
        (parent_id, path, name, order_num, "", "1", "0", "0", "F", perms, None, "#", "admin", "admin"),
    )
    print("新建按钮权限 id =", cur.lastrowid, f"({name})")

conn.commit()

# 验证
cur.execute("SELECT id, menuName, path, menuType, perms FROM sys_menu WHERE path = '/ai/memory' OR perms LIKE 'ai:memory:%'")
for r in cur.fetchall():
    print(r)
conn.close()
