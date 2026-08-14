"""api 包：对外路由层（HTTP 接口）。

所有接口均不对外直接暴露，统一由 Node 网关代理访问，
网关在转发时注入用户身份请求头（见 deps.get_current_user）。
"""
