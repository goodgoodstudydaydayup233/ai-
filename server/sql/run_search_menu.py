"""执行 AI 检索菜单初始化（幂等，避免 SQL 会话变量兼容问题）。"""
import pymysql

DB = dict(host="localhost", port=3306, user="root", password="123456", db="ai_sys_nest_server", charset="utf8mb4")

conn = pymysql.connect(**DB)
cur = conn.cursor()

# 0. 清理旧数据（重复执行安全）
cur.execute("DELETE FROM sys_menu WHERE path = '/ai/search' OR perms = 'ai:kb:search'")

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

# 2. 子菜单：知识库检索
cur.execute(
    "INSERT INTO sys_menu "
    "(parentId, path, menuName, orderNum, query, isFrame, isCache, visible, menuType, perms, component, icon, createdBy, updatedBy) "
    "VALUES (%s, '/ai/search', '知识库检索', 2, '', '1', '0', '0', 'C', 'ai:kb:search', 'ai/search/index', 'Search', 'admin', 'admin')",
    (ai_dir_id,),
)
search_menu_id = cur.lastrowid
print("新建检索菜单 id =", search_menu_id)

# 3. 按钮权限
cur.execute(
    "INSERT INTO sys_menu "
    "(parentId, path, menuName, orderNum, query, isFrame, isCache, visible, menuType, perms, component, icon, createdBy, updatedBy) "
    "VALUES (%s, '', '知识库检索', 1, '', '1', '0', '0', 'F', 'ai:kb:search', NULL, '#', 'admin', 'admin')",
    (search_menu_id,),
)
print("新建按钮权限 id =", cur.lastrowid)

conn.commit()

# 验证
cur.execute("SELECT id, menuName, path, menuType, perms FROM sys_menu WHERE path = '/ai/search' OR perms = 'ai:kb:search'")
for r in cur.fetchall():
    print(r)
conn.close()
