/// 路由菜单信息（GET /auth/getRouters 返回的树形结构）
///
/// 与后端 buildMenus 产出的 Vue Router 兼容结构一致，
/// App 依据该树判断当前用户可见的菜单路径，实现与 web-admin 相同的权限管控。
class RouterInfo {
  final bool hidden;
  final String name;
  final String path;
  final String component;
  final String query;
  final RouterMeta? meta;
  final bool alwaysShow;
  final String? redirect;
  final List<RouterInfo> children;

  const RouterInfo({
    this.hidden = false,
    this.name = '',
    this.path = '',
    this.component = '',
    this.query = '',
    this.meta,
    this.alwaysShow = false,
    this.redirect,
    this.children = const [],
  });

  factory RouterInfo.fromJson(Map<String, dynamic> json) => RouterInfo(
        hidden: json['hidden'] == true,
        name: json['name'] as String? ?? '',
        path: json['path'] as String? ?? '',
        component: json['component'] as String? ?? '',
        query: json['query'] as String? ?? '',
        meta: json['meta'] is Map<String, dynamic>
            ? RouterMeta.fromJson(json['meta'] as Map<String, dynamic>)
            : null,
        alwaysShow: json['alwaysShow'] == true,
        redirect: json['redirect'] as String?,
        children: (json['children'] as List?)
                ?.whereType<Map<String, dynamic>>()
                .map(RouterInfo.fromJson)
                .toList() ??
            const [],
      );
}

class RouterMeta {
  final String title;
  final String icon;
  final bool noCache;
  final String? link;
  final String? path;

  const RouterMeta({
    this.title = '',
    this.icon = '',
    this.noCache = false,
    this.link,
    this.path,
  });

  factory RouterMeta.fromJson(Map<String, dynamic> json) => RouterMeta(
        title: json['title'] as String? ?? '',
        icon: json['icon'] as String? ?? '',
        noCache: json['noCache'] == true,
        link: json['link'] as String?,
        path: json['path'] as String?,
      );
}
