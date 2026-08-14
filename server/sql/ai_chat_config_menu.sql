-- AI 配置菜单初始化 SQL（供参考；实际执行使用 run_chat_config_menu.py 以避免 MySQL 会话变量兼容问题）

-- 1. 复用顶级目录「AI 知识库」（/ai）
-- SELECT id FROM sys_menu WHERE path = '/ai' AND parentId = 0 AND menuType = 'M';

-- 2. 子菜单：AI 配置
-- INSERT INTO sys_menu
-- (`parentId`, `path`, `menuName`, `orderNum`, `query`, `isFrame`, `isCache`, `visible`, `menuType`, `perms`, `component`, `icon`, `createdBy`, `updatedBy`)
-- VALUES
-- (@ai_dir_id, '/ai/chat-config', 'AI 配置', 4, '', '1', '0', '0', 'C', 'ai:chat:list', 'ai/chat-config/index', 'Avatar', 'admin', 'admin');

-- 3. 按钮权限
-- INSERT INTO sys_menu
-- (`parentId`, `path`, `menuName`, `orderNum`, `query`, `isFrame`, `isCache`, `visible`, `menuType`, `perms`, `component`, `icon`, `createdBy`, `updatedBy`)
-- VALUES
-- (@ai_chat_menu_id, '', 'AI 配置查询', 1, '', '1', '0', '0', 'F', 'ai:chat:query', NULL, '#', 'admin', 'admin'),
-- (@ai_chat_menu_id, '', 'AI 配置新增', 2, '', '1', '0', '0', 'F', 'ai:chat:add', NULL, '#', 'admin', 'admin'),
-- (@ai_chat_menu_id, '', 'AI 配置编辑', 3, '', '1', '0', '0', 'F', 'ai:chat:edit', NULL, '#', 'admin', 'admin'),
-- (@ai_chat_menu_id, '', 'AI 配置删除', 4, '', '1', '0', '0', 'F', 'ai:chat:remove', NULL, '#', 'admin', 'admin');
