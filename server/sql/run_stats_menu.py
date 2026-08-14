"""执行 AI 统计菜单初始化（幂等，重复执行安全）。

用法：python run_stats_menu.py
说明：数据库连接信息按 Node 网关配置（见 config/development.yml）。
结构：顶级目录「AI 知识库」→ 子菜单「统计看板」（组件 views/ai/stats/index.vue）
权限：
  - ai:stats:list   统计总览 / 按用户统计 / 趋势（统计页为只读，无额外按钮权限）

注意：
  - 本脚本只重建「统计看板」子菜单，绝不删除/重建顶级目录 /ai，
    避免让知识库管理/模型配置/AI配置等已挂载的子菜单变成孤儿（parentId 失效）。
"""
import pymysql

DB = dict(host="localhost", port=3306, user="root", password="123456", db="ai_sys_nest_server", charset="utf8mb4")

conn = pymysql.connect(**DB)
cur = conn.cursor()

# 0. 只清理统计子菜单（不影响其他 AI 子菜单与顶级目录）
cur.execute("DELETE FROM sys_menu WHERE path = '/ai/stats' OR perms = 'ai:stats:list'")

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

# 2. 子菜单：统计看板（组件 views/ai/stats/index.vue，只读无按钮）
cur.execute(
    "INSERT INTO sys_menu "
    "(parentId, path, menuName, orderNum, query, isFrame, isCache, visible, menuType, perms, component, icon, createdBy, updatedBy) "
    "VALUES (%s, '/ai/stats', '统计看板', 2, '', '1', '0', '0', 'C', 'ai:stats:list', 'ai/stats/index', 'TrendCharts', 'admin', 'admin')",
    (ai_dir_id,),
)
stats_menu_id = cur.lastrowid
print("新建统计看板菜单 id =", stats_menu_id)

conn.commit()

# 验证
cur.execute("SELECT id, menuName, path, menuType, perms FROM sys_menu WHERE path IN ('/ai', '/ai/stats') OR perms = 'ai:stats:list' ORDER BY id")
for r in cur.fetchall():
    print(r)
conn.close()
