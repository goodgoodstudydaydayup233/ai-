"""诊断 AI 菜单状态：查看 /ai 目录及子菜单、孤儿菜单。

用法：python diag_ai_menu.py
"""
import pymysql

DB = dict(host="localhost", port=3306, user="root", password="123456", db="ai_sys_nest_server", charset="utf8mb4")
conn = pymysql.connect(**DB)
cur = conn.cursor()

print("== 所有 /ai 顶级目录 ==")
cur.execute("SELECT id, menuName, path, menuType FROM sys_menu WHERE path = '/ai' ORDER BY id")
for r in cur.fetchall():
    print(r)

print("\n== 所有 path 以 /ai 开头的菜单 ==")
cur.execute("SELECT id, parentId, menuName, path, menuType, perms FROM sys_menu WHERE path LIKE '/ai%' ORDER BY parentId, id")
for r in cur.fetchall():
    print(r)

print("\n== perms 以 ai: 开头的按钮 ==")
cur.execute("SELECT id, parentId, menuName, path, menuType, perms FROM sys_menu WHERE perms LIKE 'ai:%' ORDER BY parentId, id")
for r in cur.fetchall():
    print(r)

print("\n== 孤儿菜单（parentId 指向不存在的菜单） ==")
cur.execute(
    "SELECT m.id, m.parentId, m.menuName, m.path, m.menuType, m.perms "
    "FROM sys_menu m LEFT JOIN sys_menu p ON m.parentId = p.id "
    "WHERE m.parentId > 0 AND p.id IS NULL ORDER BY m.id"
)
for r in cur.fetchall():
    print(r)

conn.close()
