# config.py

import os
import secrets


class Config:
    APP_VERSION = '0.3.0-dev'

    # 未传入 SECRET_KEY 时会随机生成：重启或仅单进程外部署会导致现有登录态与 CSRF 失效
    SECRET_KEY = os.environ.get('SECRET_KEY') or secrets.token_hex(32)
    # 管理员密码务必通过环境变量注入；留空时系统将禁止所有后台登录（fail-closed）
    ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD', '')

    UPLOAD_FOLDER = os.environ.get('UPLOAD_FOLDER') or os.path.join(os.path.dirname(__file__), 'app', 'uploads')
    EXTRAS_FOLDER = os.environ.get('EXTRAS_FOLDER') or os.path.join(os.path.dirname(__file__), 'app', 'extras')
    DATABASE = os.environ.get('DATABASE_PATH') or os.path.join(os.path.dirname(__file__), 'data', 'files.sqlite3')

    ADMIN_LOGIN_MAX_FAILURES = 5          # 单个 IP 统计窗口内允许的最大连续失败次数
    ADMIN_LOGIN_WINDOW_SECONDS = 90000    # 限流统计时间窗口（秒；注：90000 秒=25 小时，若需 15 分钟请设为 900）
    MAX_CONTENT_LENGTH = 2000 * 1024 * 1024  # 单次请求上传上限（2000 MB）
    ADMIN_SESSION_HOURS = 1               # 后台登录会话有效期（小时）

    SESSION_COOKIE_HTTPONLY = True        # 禁止前端 JS 读取 Session Cookie（防 XSS 窃取）
    SESSION_COOKIE_SAMESITE = 'Lax'       # 跨站请求携带策略，缓解 CSRF
    # 默认仅允许在 HTTPS 下保存和发送 Cookie；本地或内网纯 HTTP 调试时可设环境变量 SESSION_COOKIE_SECURE=false
    SESSION_COOKIE_SECURE = os.environ.get('SESSION_COOKIE_SECURE', 'true').strip().lower() in ('1', 'true', 'yes')