"""执行联网搜索配置菜单初始化（幂等，避免 SQL 会话变量兼容问题）。

用法：python run_web_search_config_menu.py
说明：数据库连接信息按 Node 网关配置（见 config/development.yml）。
结构：顶级目录「AI 知识库」→ 子菜单「联网搜索配置」（组件 views/ai/web-search-config/index.vue）
权限：ai:web-search:list / query / add / edit / remove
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
cur.execute("DELETE FROM sys_menu WHERE path = '/ai/web-search-config' OR perms LIKE 'ai:web-search:%'")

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

# 2. 子菜单：联网搜索配置
cur.execute(
    "INSERT INTO sys_menu " + MENU_COLUMNS + MENU_VALUES,
    (
        ai_dir_id,
        "/ai/web-search-config",
        "联网搜索配置",
        7,
        "",
        "1",
        "0",
        "0",
        "C",
        "ai:web-search:list",
        "ai/web-search-config/index",
        "Link",
        "admin",
        "admin",
    ),
)
search_menu_id = cur.lastrowid
print("新建联网搜索配置菜单 id =", search_menu_id)

# 3. 按钮权限
BUTTONS = [
    (search_menu_id, "", "搜索配置查询", 1, "ai:web-search:query"),
    (search_menu_id, "", "搜索配置新增", 2, "ai:web-search:add"),
    (search_menu_id, "", "搜索配置编辑", 3, "ai:web-search:edit"),
    (search_menu_id, "", "搜索配置删除", 4, "ai:web-search:remove"),
]
for parent_id, path, name, order_num, perms in BUTTONS:
    cur.execute(
        "INSERT INTO sys_menu " + MENU_COLUMNS + MENU_VALUES,
        (parent_id, path, name, order_num, "", "1", "0", "0", "F", perms, None, "#", "admin", "admin"),
    )
    print("新建按钮权限 id =", cur.lastrowid, f"({name})")

conn.commit()

# 验证
cur.execute(
    "SELECT id, menuName, path, menuType, perms FROM sys_menu WHERE path = '/ai/web-search-config' OR perms LIKE 'ai:web-search:%'"
)
for r in cur.fetchall():
    print(r)
conn.close()
