/// 本地存储 Key
class StorageKeys {
  StorageKeys._();

  /// 访问令牌
  static const String accessToken = 'access_token';

  /// 刷新令牌
  static const String refreshToken = 'refresh_token';
}

/// 后端权限标识（与 sys_menu.perms 一致）
///
/// 服务端 PermissionGuard 依据这些标识做接口级鉴权，
/// App 侧据此控制页面 / 按钮 / 入口的可见性，与 web-admin 保持同一套权限模型。
class Permissions {
  Permissions._();

  // ===== AI 对话 =====
  static const String chat = 'ai:chat:chat';

  // ===== 知识库 =====
  static const String kbList = 'ai:kb:list';
  static const String kbAdd = 'ai:kb:add';
  static const String kbEdit = 'ai:kb:edit';
  static const String kbRemove = 'ai:kb:remove';
  static const String kbUpload = 'ai:kb:upload';
  static const String kbSearch = 'ai:kb:search';

  // ===== AI 配置 =====
  static const String chatConfigList = 'ai:chat:list';
  static const String chatConfigAdd = 'ai:chat:add';
  static const String chatConfigEdit = 'ai:chat:edit';
  static const String chatConfigRemove = 'ai:chat:remove';

  // ===== 模型配置 =====
  static const String modelList = 'ai:model:list';
  static const String modelAdd = 'ai:model:add';
  static const String modelEdit = 'ai:model:edit';
  static const String modelRemove = 'ai:model:remove';

  // ===== 长期记忆 =====
  static const String memoryList = 'ai:memory:list';
  static const String memoryAdd = 'ai:memory:add';
  static const String memoryEdit = 'ai:memory:edit';
  static const String memoryRemove = 'ai:memory:remove';
  static const String memoryCleanup = 'ai:memory:cleanup';

  // ===== 联网搜索配置 =====
  static const String webSearchList = 'ai:web-search:list';
  static const String webSearchEdit = 'ai:web-search:edit';

  // ===== 统计 / 日志 =====
  static const String statsList = 'ai:stats:list';
  static const String operLogList = 'ai:oper-log:list';
}
