-- ============================================================
-- AI 知识库检索菜单初始化 SQL
-- 适用库：ai_sys_nest_server（Node 网关服务数据库）
-- 说明：
--   - 幂等：可重复执行，不会产生重复数据
--   - 结构：顶级目录「AI 知识库」→ 子菜单「知识库检索」（组件 views/ai/search/index.vue）
--   - 权限标识：ai:kb:search（同时用于检索接口与查看原文）
--   - 执行方式：mysql -u root -p ai_sys_nest_server < ai_search_menu.sql
--   - 菜单对角色生效需配置 sys_role_menu 关联；admin 超级管理员自动可见
--   - 若已存在「AI 知识库」目录（/ai），本脚本会自动复用而非重复创建
-- ============================================================

-- 0. 清理旧数据（重复执行安全）
DELETE FROM `sys_menu`
WHERE `path` = '/ai/search' OR `perms` = 'ai:kb:search';

-- 1. 确保顶级目录「AI 知识库」存在（不存在才创建）
INSERT INTO `sys_menu`
(`parentId`, `path`, `menuName`, `orderNum`, `query`, `isFrame`, `isCache`, `visible`, `menuType`, `perms`, `component`, `icon`, `createdBy`, `updatedBy`)
SELECT 0, '/ai', 'AI 知识库', 5, '', '1', '0', '0', 'M', '', NULL, 'Collection', 'admin', 'admin'
FROM DUAL
WHERE NOT EXISTS (
  SELECT 1 FROM `sys_menu` WHERE `path` = '/ai' AND `parentId` = 0 AND `menuType` = 'M'
);

-- 2. 子菜单：知识库检索（component 对应前端 views/ai/search/index.vue）
SET @ai_dir_id = (SELECT id FROM `sys_menu` WHERE `path` = '/ai' AND `parentId` = 0 AND `menuType` = 'M' LIMIT 1);

INSERT INTO `sys_menu`
(`parentId`, `path`, `menuName`, `orderNum`, `query`, `isFrame`, `isCache`, `visible`, `menuType`, `perms`, `component`, `icon`, `createdBy`, `updatedBy`)
VALUES (@ai_dir_id, '/ai/search', '知识库检索', 2, '', '1', '0', '0', 'C', 'ai:kb:search', 'ai/search/index', 'Search', 'admin', 'admin');
SET @ai_search_menu_id = LAST_INSERT_ID();

-- 3. 按钮权限（检索接口 / 查看原文共用）
INSERT INTO `sys_menu`
(`parentId`, `path`, `menuName`, `orderNum`, `query`, `isFrame`, `isCache`, `visible`, `menuType`, `perms`, `component`, `icon`, `createdBy`, `updatedBy`)
VALUES
(@ai_search_menu_id, '', '知识库检索', 1, '', '1', '0', '0', 'F', 'ai:kb:search', NULL, '#', 'admin', 'admin');
