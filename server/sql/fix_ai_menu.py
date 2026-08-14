"""修复 AI 菜单孤儿引用：将指向已删除 /ai 目录的子菜单挂回当前 /ai 目录。

背景：run_kb_menu.py 早期版本先 DELETE 再重建 /ai 顶级目录，导致
模型配置/AI配置/长期记忆/联网搜索配置/操作日志/文件日志 的 parentId
仍指向旧目录 id，成为孤儿菜单，前端菜单丢失。

修复策略（仅限 AI 模块，不影响其他模块）：
  1. 定位当前 /ai 顶级目录 id
  2. 找出 parentId 指向不存在菜单的 AI 相关子菜单（path LIKE '/ai/%'）
  3. 更新其 parentId 为当前 /ai 目录 id

用法：python fix_ai_menu.py
"""
import pymysql

DB = dict(host="localhost", port=3306, user="root", password="123456", db="ai_sys_nest_server", charset="utf8mb4")
conn = pymysql.connect(**DB)
cur = conn.cursor()

# 1. 当前 /ai 顶级目录
cur.execute("SELECT id FROM sys_menu WHERE path = '/ai' AND parentId = 0 AND menuType = 'M' ORDER BY id DESC LIMIT 1")
row = cur.fetchone()
if not row:
    raise SystemExit("未找到 /ai 顶级目录，请先执行 run_kb_menu.py")
ai_dir_id = row[0]
print("当前 /ai 目录 id =", ai_dir_id)

# 2. 孤儿 AI 子菜单
cur.execute(
    "SELECT m.id, m.parentId, m.menuName, m.path "
    "FROM sys_menu m LEFT JOIN sys_menu p ON m.parentId = p.id "
    "WHERE m.parentId > 0 AND p.id IS NULL AND (m.path LIKE '/ai/%' OR m.perms LIKE 'ai:%') "
    "ORDER BY m.id"
)
orphans = cur.fetchall()
print("发现孤儿 AI 子菜单：", orphans)

# 3. 修复
for mid, _old_pid, name, path in orphans:
    cur.execute("UPDATE sys_menu SET parentId = %s WHERE id = %s", (ai_dir_id, mid))
    print(f"修复：{name} ({path}) parentId -> {ai_dir_id}")

conn.commit()

# 4. 验证：无孤儿 + 子菜单齐全
# 注意：必须用新连接查询，避免 InnoDB REPEATABLE READ 下同事务快照读看不到刚提交的修改
conn2 = pymysql.connect(**DB)
cur2 = conn2.cursor()
cur2.execute(
    "SELECT m.id, m.parentId, m.menuName, m.path "
    "FROM sys_menu m LEFT JOIN sys_menu p ON m.parentId = p.id "
    "WHERE m.parentId > 0 AND p.id IS NULL AND (m.path LIKE '/ai/%' OR m.perms LIKE 'ai:%')"
)
remaining = cur2.fetchall()
assert not remaining, f"仍存在孤儿 AI 子菜单：{remaining}"
print("修复完成，AI 模块无孤儿菜单")

print("\n== 当前 /ai 目录下所有子菜单 ==")
cur2.execute("SELECT id, menuName, path, menuType, perms FROM sys_menu WHERE parentId = %s ORDER BY orderNum, id", (ai_dir_id,))
for r in cur2.fetchall():
    print(r)
conn2.close()

conn.close()
