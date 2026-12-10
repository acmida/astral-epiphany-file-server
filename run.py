# run.py

import os

from werkzeug.middleware.proxy_fix import ProxyFix

from app import create_app

# 变量名必须为 app，对应 Gunicorn 启动参数 run:app
app = create_app()

# 仅在前面挂有 1 层反向代理（如 Nginx）时启用，以还原真实客户端 IP 与 HTTPS 协议；
# 若不经反代直接将端口暴露给外网，务必设 ENABLE_PROXY_FIX=false，防止攻击者伪造 X-Forwarded-For 绕过限流
if os.environ.get("ENABLE_PROXY_FIX", "true").strip().lower() in ("1", "true", "yes"):
    app.wsgi_app = ProxyFix(
        app.wsgi_app,
        x_for=1,
        x_proto=1,
        x_host=1,
        x_port=1,
        x_prefix=1,
    )

# 本地开发调试入口：通过 Gunicorn 模块导入（run:app）时不会执行此处
if __name__ == "__main__":
    debug = os.environ.get("FLASK_DEBUG", "true").strip().lower() in ("1", "true", "yes")
    app.run(host="127.0.0.1", port=5000, debug=debug)