# app/__init__.py

from datetime import timedelta

from flask import Flask, render_template

from config import Config

from .views import init_storage, views


def human_size(size):
    """将字节数格式化为易读单位（如 1.5 MB），并去掉多余小数零。"""
    size = max(0, int(size or 0))
    if size < 1024:
        return f'{size} B'

    value = float(size)
    for unit in ('KB', 'MB', 'GB', 'TB', 'PB'):
        value /= 1024
        if value < 1024 or unit == 'PB':
            return f"{value:.1f}".rstrip('0').rstrip('.') + f' {unit}'


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_object(Config)

    if test_config is not None:
        app.config.update(test_config)

    app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(
        hours=app.config['ADMIN_SESSION_HOURS']
    )
    app.jinja_env.filters['human_size'] = human_size
    app.register_blueprint(views)

    for status_code in (403, 404, 418, 500, 503):
        # 必须用默认参数 code=status_code 绑定当前值，避免闭包延迟绑定导致全部命中 503
        app.register_error_handler(
            status_code,
            lambda error, code=status_code: (
                render_template(f'errors/{code}.html'), code
            )
        )

    # 启动时同步磁盘文件与 SQLite 记录（注：多 worker 扩容时需避免多进程同时初始化抢锁）
    with app.app_context():
        init_storage(app)
    return app