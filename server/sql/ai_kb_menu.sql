-- ============================================================
-- AI 知识库菜单初始化 SQL
-- 适用库：ai_sys_nest_server（Node 网关服务数据库）
-- 说明：
--   - 幂等：重复执行前先按 path / perms 清理旧数据
--   - 结构：目录「AI 知识库」→ 子菜单「知识库管理」→ 按钮权限（查询/详情/新增/修改/上传）
--   - 执行方式：mysql -u root -p ai_sys_nest_server < ai_kb_menu.sql
--   - 菜单对角色生效需配置 sys_role_menu 关联；admin 超级管理员自动可见
-- ============================================================

-- 0. 清理旧数据（重复执行安全）
DELETE FROM `sys_menu`
WHERE `path` IN ('/ai', '/ai/kb') OR `perms` LIKE 'ai:kb:%';

-- 1. 顶级目录：AI 知识库
INSERT INTO `sys_menu`
(`parentId`, `path`, `menuName`, `orderNum`, `query`, `isFrame`, `isCache`, `visible`, `menuType`, `perms`, `component`, `icon`, `createdBy`, `updatedBy`)
VALUES (0, '/ai', 'AI 知识库', 5, '', '1', '0', '0', 'M', '', NULL, 'Collection', 'admin', 'admin');
SET @ai_dir_id = LAST_INSERT_ID();

-- 2. 子菜单：知识库管理（component 对应前端 views/ai/kb/index.vue）
INSERT INTO `sys_menu`
(`parentId`, `path`, `menuName`, `orderNum`, `query`, `isFrame`, `isCache`, `visible`, `menuType`, `perms`, `component`, `icon`, `createdBy`, `updatedBy`)
VALUES (@ai_dir_id, '/ai/kb', '知识库管理', 1, '', '1', '0', '0', 'C', 'ai:kb:list', 'ai/kb/index', 'Document', 'admin', 'admin');
SET @ai_kb_menu_id = LAST_INSERT_ID();

-- 3. 按钮权限
INSERT INTO `sys_menu`
(`parentId`, `path`, `menuName`, `orderNum`, `query`, `isFrame`, `isCache`, `visible`, `menuType`, `perms`, `component`, `icon`, `createdBy`, `updatedBy`)
VALUES
(@ai_kb_menu_id, '', '知识库详情', 1, '', '1', '0', '0', 'F', 'ai:kb:query', NULL, '#', 'admin', 'admin'),
(@ai_kb_menu_id, '', '新增知识库', 2, '', '1', '0', '0', 'F', 'ai:kb:add', NULL, '#', 'admin', 'admin'),
(@ai_kb_menu_id, '', '修改知识库', 3, '', '1', '0', '0', 'F', 'ai:kb:edit', NULL, '#', 'admin', 'admin'),
(@ai_kb_menu_id, '', '上传文档', 4, '', '1', '0', '0', 'F', 'ai:kb:upload', NULL, '#', 'admin', 'admin'),
(@ai_kb_menu_id, '', '删除知识库', 5, '', '1', '0', '0', 'F', 'ai:kb:remove', NULL, '#', 'admin', 'admin'),
(@ai_kb_menu_id, '', '向量检索', 6, '', '1', '0', '0', 'F', 'ai:kb:search', NULL, '#', 'admin', 'admin');
