"""执行 AI 知识库菜单初始化（幂等，重复执行安全）。

用法：python run_kb_menu.py
说明：数据库连接信息按 Node 网关配置（见 config/development.yml）。
结构：顶级目录「AI 知识库」→ 子菜单「知识库管理」（组件 views/ai/kb/index.vue）→ 按钮权限
权限：
  - ai:kb:list    列表/文档列表
  - ai:kb:query   详情
  - ai:kb:add     新增知识库
  - ai:kb:edit    修改知识库 / 文档重命名 / 删除文档
  - ai:kb:upload  上传文档
  - ai:kb:remove  删除知识库
  - ai:kb:search  向量检索 / 文档下载

注意：
  - 本脚本只重建「知识库管理」子菜单及其按钮，绝不删除/重建顶级目录 /ai，
    避免让模型配置/AI配置/操作日志等已挂载的子菜单变成孤儿（parentId 失效）。
"""
import pymysql

DB = dict(host="localhost", port=3306, user="root", password="123456", db="ai_sys_nest_server", charset="utf8mb4")

conn = pymysql.connect(**DB)
cur = conn.cursor()

# 0. 只清理知识库管理子菜单及其按钮（不影响其他 AI 子菜单与顶级目录）
cur.execute("DELETE FROM sys_menu WHERE path = '/ai/kb' OR perms LIKE 'ai:kb:%'")

# 1. 顶级目录「AI 知识库」：优先复用已有目录，不存在才创建
cur.execute("SELECT id FROM sys_menu WHERE path = '/ai' AND parentId = 0 AND menuType = 'M' ORDER BY id DESC LIMIT 1")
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

# 2. 子菜单：知识库管理（组件 views/ai/kb/index.vue）
cur.execute(
    "INSERT INTO sys_menu "
    "(parentId, path, menuName, orderNum, query, isFrame, isCache, visible, menuType, perms, component, icon, createdBy, updatedBy) "
    "VALUES (%s, '/ai/kb', '知识库管理', 1, '', '1', '0', '0', 'C', 'ai:kb:list', 'ai/kb/index', 'Document', 'admin', 'admin')",
    (ai_dir_id,),
)
kb_menu_id = cur.lastrowid
print("新建知识库管理菜单 id =", kb_menu_id)

# 3. 按钮权限（F 类型）
buttons = [
    (1, "知识库详情", "ai:kb:query"),
    (2, "新增知识库", "ai:kb:add"),
    (3, "修改知识库", "ai:kb:edit"),
    (4, "上传文档", "ai:kb:upload"),
    (5, "删除知识库", "ai:kb:remove"),
    (6, "向量检索", "ai:kb:search"),
]
for order_num, name, perms in buttons:
    cur.execute(
        "INSERT INTO sys_menu "
        "(parentId, path, menuName, orderNum, query, isFrame, isCache, visible, menuType, perms, component, icon, createdBy, updatedBy) "
        "VALUES (%s, '', %s, %s, '', '1', '0', '0', 'F', %s, NULL, '#', 'admin', 'admin')",
        (kb_menu_id, name, order_num, perms),
    )
    print("新建按钮权限：", perms)

conn.commit()

# 验证
cur.execute("SELECT id, menuName, path, menuType, perms FROM sys_menu WHERE path IN ('/ai', '/ai/kb') OR perms LIKE 'ai:kb:%' ORDER BY id")
for r in cur.fetchall():
    print(r)
conn.close()
