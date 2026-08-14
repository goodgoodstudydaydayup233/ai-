/// 全局路由路径常量
class RoutePaths {
  RoutePaths._();

  static const String splash = '/splash';
  static const String login = '/login';
  static const String forbidden = '/403';

  // ===== 底部 Tab =====
  static const String home = '/home';
  static const String chat = '/chat';
  static const String kb = '/kb';
  static const String mine = '/mine';

  // ===== 对话 =====
  static const String chatSession = '/chat/session';

  // ===== 知识库 =====
  static const String kbDetail = '/kb/:id';
  static const String kbEdit = '/kb/edit';
  static const String kbEditId = '/kb/edit/:id';
  static const String kbSearch = '/kb/:id/search';

  // ===== 我的-管理页 =====
  static const String modelConfig = '/mine/model-config';
  static const String modelConfigNew = '/mine/model-config/edit';
  static const String modelConfigEdit = '/mine/model-config/edit/:id';
  static const String memory = '/mine/memory';
  static const String chatConfig = '/mine/chat-config';
  static const String chatConfigNew = '/mine/chat-config/edit';
  static const String chatConfigEdit = '/mine/chat-config/edit/:id';
  static const String webSearch = '/mine/web-search';
  static const String stats = '/mine/stats';
  static const String operLog = '/mine/oper-log';
}
