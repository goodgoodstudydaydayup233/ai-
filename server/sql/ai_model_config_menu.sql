-- ============================================================
-- AI 模型配置菜单初始化 SQL
-- 适用库：ai_sys_nest_server（Node 网关服务数据库）
-- 说明：
--   - 幂等：可重复执行，不会产生重复数据
--   - 结构：顶级目录「AI 知识库」→ 子菜单「模型配置」（组件 views/ai/model-config/index.vue）
--   - 权限标识：ai:model:list / query / add / edit / remove
--   - 执行方式：mysql -u root -p ai_sys_nest_server < ai_model_config_menu.sql
--     或直接运行配套脚本：python run_model_config_menu.py
--   - 菜单对角色生效需配置 sys_role_menu 关联；admin 超级管理员自动可见
-- ============================================================

-- 0. 清理旧数据（重复执行安全）
DELETE FROM `sys_menu`
WHERE `path` = '/ai/model-config' OR `perms` LIKE 'ai:model:%';

-- 1. 确保顶级目录「AI 知识库」存在（不存在才创建）
INSERT INTO `sys_menu`
(`parentId`, `path`, `menuName`, `orderNum`, `query`, `isFrame`, `isCache`, `visible`, `menuType`, `perms`, `component`, `icon`, `createdBy`, `updatedBy`)
SELECT 0, '/ai', 'AI 知识库', 5, '', '1', '0', '0', 'M', '', NULL, 'Collection', 'admin', 'admin'
FROM DUAL
WHERE NOT EXISTS (
  SELECT 1 FROM `sys_menu` WHERE `path` = '/ai' AND `parentId` = 0 AND `menuType` = 'M'
);

-- 2. 子菜单：模型配置（component 对应前端 views/ai/model-config/index.vue）
SET @ai_dir_id = (SELECT id FROM `sys_menu` WHERE `path` = '/ai' AND `parentId` = 0 AND `menuType` = 'M' LIMIT 1);

INSERT INTO `sys_menu`
(`parentId`, `path`, `menuName`, `orderNum`, `query`, `isFrame`, `isCache`, `visible`, `menuType`, `perms`, `component`, `icon`, `createdBy`, `updatedBy`)
VALUES (@ai_dir_id, '/ai/model-config', '模型配置', 3, '', '1', '0', '0', 'C', 'ai:model:list', 'ai/model-config/index', 'Cpu', 'admin', 'admin');
SET @ai_model_menu_id = LAST_INSERT_ID();

-- 3. 按钮权限
INSERT INTO `sys_menu`
(`parentId`, `path`, `menuName`, `orderNum`, `query`, `isFrame`, `isCache`, `visible`, `menuType`, `perms`, `component`, `icon`, `createdBy`, `updatedBy`)
VALUES
(@ai_model_menu_id, '', '模型配置查询', 1, '', '1', '0', '0', 'F', 'ai:model:query', NULL, '#', 'admin', 'admin'),
(@ai_model_menu_id, '', '模型配置新增', 2, '', '1', '0', '0', 'F', 'ai:model:add', NULL, '#', 'admin', 'admin'),
(@ai_model_menu_id, '', '模型配置编辑', 3, '', '1', '0', '0', 'F', 'ai:model:edit', NULL, '#', 'admin', 'admin'),
(@ai_model_menu_id, '', '模型配置删除', 4, '', '1', '0', '0', 'F', 'ai:model:remove', NULL, '#', 'admin', 'admin'),
(@ai_model_menu_id, '', '服务商配置', 5, '', '1', '0', '0', 'F', 'ai:model:provider', NULL, '#', 'admin', 'admin');
