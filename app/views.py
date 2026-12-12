# app/views.py

import hmac
import json
import os
import secrets
import sqlite3
import time
from datetime import UTC, datetime
from functools import wraps

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)

from .utils import is_safe_inline_media, sanitize_filename

views = Blueprint('views', __name__)
# 进程内按 IP 记录登录失败时间戳；纯内存，多 worker 不共享（生产建议 workers=1）
# 10000 是防止大量来源 IP 撑爆内存的硬上限
_login_failures = {}
_MAX_LOGIN_FAILURES_RECORDS = 10000


def _get_csrf_token():
    # CSRF token 存在 session cookie 里，依赖 SECRET_KEY 在所有 worker 间一致，否则校验会随机失败
    if '_csrf_token' not in session:
        session['_csrf_token'] = secrets.token_hex(32)
    return session['_csrf_token']


def _fun_links():
    # 仓库版 links.json 与本地 links.local.json 合并，同 filename 以 local 覆盖 repo，让私人文件不进版本库
    folder = current_app.config['EXTRAS_FOLDER']
    merged = {}
    for manifest_name in ('links.json', 'links.local.json'):
        try:
            with open(os.path.join(folder, manifest_name), encoding='utf-8') as fh:
                items = json.load(fh)
        except (OSError, ValueError):
            continue
        if not isinstance(items, list):
            continue
        for item in items:
            name = item.get('filename', '')
            if name:
                merged[name] = item
    # 只保留磁盘上真实存在的文件，缺文件自动隐藏，链接不会 404
    links = []
    for name, item in merged.items():
        path = os.path.join(folder, name)
        if os.path.isfile(path):
            links.append({'title': item.get('title') or name, 'filename': name, 'size': os.path.getsize(path)})
    return links


@views.app_context_processor
def inject_globals():
    # 每次渲染模板都会读一次清单文件，I/O 很轻，但不要往这里加重逻辑
    return {'csrf_token': _get_csrf_token, 'fun_links': _fun_links()}


def _connect():
    conn = sqlite3.connect(current_app.config['DATABASE'])
    conn.row_factory = sqlite3.Row
    return conn


def init_storage(app):
    """初始化存储目录与 files 表，并将磁盘文件镜像同步至数据库。"""
    # 三个目录启动时幂等创建，容器首次运行、无挂载卷也不会崩
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    os.makedirs(app.config['EXTRAS_FOLDER'], exist_ok=True)
    os.makedirs(os.path.dirname(app.config['DATABASE']), exist_ok=True)
    with sqlite3.connect(app.config['DATABASE']) as conn:
        conn.execute('''
            CREATE TABLE IF NOT EXISTS files (
                filename TEXT PRIMARY KEY,
                uploaded_at TEXT NOT NULL,
                size INTEGER NOT NULL,
                uploader_ip TEXT
            )
        ''')
        # 跳过 .gitkeep 等点开头占位文件，否则会被误当上传文件登记进 DB
        disk_names = {
            name
            for name in os.listdir(app.config['UPLOAD_FOLDER'])
            if not name.startswith('.')
            and os.path.isfile(
                os.path.join(app.config['UPLOAD_FOLDER'], name)
            )
        }
        # DB 只是磁盘的镜像：磁盘多出的补登记（mtime 当上传时间，UTC 秒精度 ISO8601），DB 多出的删除
        known = {
            row[0]
            for row in conn.execute('SELECT filename FROM files')
        }
        for name in disk_names - known:
            path = os.path.join(app.config['UPLOAD_FOLDER'], name)
            conn.execute(
                'INSERT INTO files '
                '(filename, uploaded_at, size, uploader_ip) '
                'VALUES (?, ?, ?, ?)',
                (
                    name,
                    datetime.fromtimestamp(os.path.getmtime(path),
                    tz=UTC).isoformat(timespec='seconds'),
                    os.path.getsize(path),
                    None
                )
            )
        for name in known - disk_names:
            conn.execute(
                'DELETE FROM files WHERE filename = ?',
                (name,)
            )
        conn.commit()


def _admin_required(fn):
    """校验后台登录态及 POST 请求的 CSRF Token（必须置于 @views.route 之下）。"""
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not session.get('admin_logged_in'):
            return redirect(url_for('views.admin'))
        # 仅校验 POST 的 CSRF Token；任一端为空即 fail-closed，并用常量时间比对防时序攻击
        if request.method == 'POST':
            sent_token = request.form.get('csrf_token') or request.headers.get('X-CSRFToken', '')
            expected_token = session.get('_csrf_token', '')
            if not expected_token or not sent_token or not hmac.compare_digest(sent_token, expected_token):
                abort(403)
        return fn(*args, **kwargs)
    return wrapped


def _check_admin_password(password):
    """校验管理员密码，并按 IP 做滑动窗口限流。"""
    # 限流窗口可在 config 调整，前端提示文案按分钟显示
    ip = request.remote_addr or 'unknown'
    now = time.time()
    max_failures = current_app.config['ADMIN_LOGIN_MAX_FAILURES']
    window_seconds = current_app.config['ADMIN_LOGIN_WINDOW_SECONDS']
    recent = [
        t for t in _login_failures.get(ip, [])
        if now - t < window_seconds
    ]
    if not recent:
        _login_failures.pop(ip, None)
    if len(recent) >= max_failures:
        _login_failures[ip] = recent
        return False
    # 记录表超过上限时裁掉一半键，避免限流表本身成为内存泄漏
    if len(_login_failures) > _MAX_LOGIN_FAILURES_RECORDS:
        keys_to_remove = list(_login_failures.keys())[:5000]
        for key in keys_to_remove:
            _login_failures.pop(key, None)
    # ADMIN_PASSWORD 为空时直接判失败（fail-closed），禁止空密码裸奔
    expected = current_app.config.get('ADMIN_PASSWORD', '')
    if expected and hmac.compare_digest(password, expected):
        _login_failures.pop(ip, None)
        return True
    recent.append(now)
    _login_failures[ip] = recent
    return False


@views.route('/')
def index():
    sort = request.args.get('sort', 'uploaded_at')
    direction = request.args.get('direction', 'desc').lower()
    # 排序列/方向只从白名单映射取值，用户输入绝不拼进 SQL
    columns = {'filename': 'filename', 'size': 'size', 'uploaded_at': 'uploaded_at'}
    column = columns.get(sort, 'uploaded_at')
    direction = 'ASC' if direction == 'asc' else 'DESC'
    order_expression = f'{column} COLLATE NOCASE' if column == 'filename' else column
    with _connect() as conn:
        files = conn.execute(
            f'SELECT filename, size, uploaded_at FROM files ORDER BY {order_expression} {direction}'
        ).fetchall()
    return render_template('index.html', files=files, sort=column, direction=direction.lower())


@views.route('/favicon.ico')
def favicon():
    # 显式指定 MIME，send_from_directory 对 .ico 的自动识别不可靠
    return send_from_directory(current_app.static_folder, 'favicon.ico', mimetype='image/vnd.microsoft.icon')


@views.route('/extras/<path:filename>')
def extra_file(filename):
    # sanitize_filename + send_from_directory 双重防路径穿越
    # as_attachment=False 让浏览器内联渲染；nosniff 防 MIME 嗅探执行脚本
    # 注意：/extras 内联的是站点所有者本地放置的文件，不是用户上传，否则有同源脚本风险
    filename = sanitize_filename(filename)
    if not filename:
        abort(404)
    response = send_from_directory(current_app.config['EXTRAS_FOLDER'], filename, as_attachment=False)
    response.headers['X-Content-Type-Options'] = 'nosniff'
    return response


@views.route('/upload', methods=['POST'])
def upload():
    incoming = request.files.get('upload')
    if not incoming or not incoming.filename:
        flash('请选择文件。')
        return redirect(url_for('views.index'))
    name = sanitize_filename(incoming.filename)
    if not name:
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return jsonify(status='error', message='文件名不合法，请重命名后再上传。'), 400
        flash('文件名不合法，请重命名后再上传。')
        return redirect(url_for('views.index'))
    path = os.path.join(current_app.config['UPLOAD_FOLDER'], name)
    exists = os.path.isfile(path)
    choice = request.form.get('collision')
    # 重名时先返回 409 让前端弹窗，只有前端明确回传 replace/rename 才继续
    if exists and choice not in {'replace', 'rename'}:
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return jsonify(status='conflict', filename=name), 409
        return render_template('upload_conflict.html', filename=name), 409
    if choice == 'rename':
        stem, ext = os.path.splitext(name)
        n = 1
        candidate = f'{stem} ({n}){ext}'
        # 自动改名最多尝试 100 次，防止目录里同名过多时死循环
        max_attempts = 100
        while os.path.exists(os.path.join(current_app.config['UPLOAD_FOLDER'], candidate)):
            n += 1
            if n > max_attempts:
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return jsonify(status='error', message='无法生成唯一文件名，目录中同名文件过多。'), 500
                flash('无法生成唯一文件名，目录中同名文件过多。')
                return redirect(url_for('views.index'))
            candidate = f'{stem} ({n}){ext}'
        name = candidate
    path = os.path.join(current_app.config['UPLOAD_FOLDER'], name)
    # 先落盘再写库：DB 写失败会留下孤儿文件，下次 init_storage 的镜像同步会补登记
    try:
        incoming.save(path)
    except OSError as e:
        current_app.logger.error(f"保存文件失败 {name}: {e}")
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return jsonify(status='error', message='文件保存失败，服务器存储空间可能已满或无权限。'), 500
        flash('文件上传失败，服务器存储空间可能已满或无权限。')
        return redirect(url_for('views.index'))
    with _connect() as conn:
        # ON CONFLICT DO UPDATE 处理 replace 覆盖语义
        conn.execute('''INSERT INTO files(filename, uploaded_at, size, uploader_ip)
            VALUES (?, ?, ?, ?) ON CONFLICT(filename) DO UPDATE SET
            uploaded_at=excluded.uploaded_at, size=excluded.size, uploader_ip=excluded.uploader_ip''',
                    (name, datetime.now(tz=UTC).isoformat(timespec='seconds'), os.path.getsize(path), request.remote_addr))
        conn.commit()
    flash('上传完成。')
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return jsonify(status='success', filename=name)
    return redirect(url_for('views.index'))


@views.route('/admin', methods=['GET', 'POST'])
def admin():
    # session.clear() 防会话固定攻击（session fixation）；429 表示限流命中，401 才是密码错，前端据此区分提示
    if request.method == 'POST':
        if not _check_admin_password(request.form.get('password', '')):
            ip = request.remote_addr or 'unknown'
            now = time.time()
            max_failures = current_app.config['ADMIN_LOGIN_MAX_FAILURES']
            window_seconds = current_app.config['ADMIN_LOGIN_WINDOW_SECONDS']
            recent = [t for t in _login_failures.get(ip, []) if now - t < window_seconds]
            locked = len(recent) >= max_failures
            if locked:
                minutes = max(1, (window_seconds + 59) // 60)
                error = f'尝试次数过多，已达到 {max_failures} 次限制，请约 {minutes} 分钟后再试。'
                return render_template('admin_login.html', error=error), 429
            return render_template('admin_login.html', error='密码错误。'), 401
        session.clear()
        session.permanent = True
        session['admin_logged_in'] = True
        return redirect(url_for('views.admin'))
    if not session.get('admin_logged_in'):
        return render_template('admin_login.html'), 401
    # LIKE 参数化查询，% 通配；排序列白名单在此额外包含 uploader_ip
    query = request.args.get('q', '').strip()
    sort = request.args.get('sort', 'uploaded_at')
    direction = request.args.get('direction', 'desc').lower()
    columns = {'filename': 'filename', 'size': 'size', 'uploaded_at': 'uploaded_at', 'uploader_ip': 'uploader_ip'}
    column = columns.get(sort, 'uploaded_at')
    direction = 'ASC' if direction == 'asc' else 'DESC'
    order_expression = f'{column} COLLATE NOCASE' if column in {'filename', 'uploader_ip'} else column
    with _connect() as conn:
        files = conn.execute(f'''SELECT filename, uploaded_at, size, uploader_ip FROM files WHERE filename LIKE ? ORDER BY {order_expression} {direction}''', ('%' + query + '%',)).fetchall()
    return render_template('admin.html', files=files, q=query, sort=column, direction=direction.lower())


@views.route('/admin/logout', methods=['POST'])
@_admin_required
def admin_logout():
    session.clear()
    return redirect(url_for('views.admin'))


@views.route('/admin/delete/<path:filename>', methods=['POST'])
@_admin_required
def delete_file(filename):
    filename = sanitize_filename(filename)
    if not filename:
        abort(404)
    # 先删磁盘再删 DB；任一步失败靠 init_storage 的镜像同步最终一致
    path = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
    try:
        os.remove(path)
    except FileNotFoundError:
        abort(404)
    except OSError as e:
        current_app.logger.error(f"删除文件失败 {filename}: {e}")
        flash('文件删除失败，可能文件正被占用或无权限。')
        return redirect(url_for('views.admin'))
    with _connect() as conn:
        conn.execute('DELETE FROM files WHERE filename=?', (filename,))
        conn.commit()
    return redirect(url_for('views.admin'))


@views.route('/admin/rename/<path:filename>', methods=['POST'])
@_admin_required
def rename_file(filename):
    filename = sanitize_filename(filename)
    if not filename:
        abort(404)
    new_name = sanitize_filename(request.form.get('new_name', ''))
    if not new_name:
        flash('新文件名不合法或包含无效字符。')
        return redirect(url_for('views.admin'))
    if filename == new_name:
        return redirect(url_for('views.admin'))
    # 目标已存在直接拒绝，绝不静默覆盖；同目录 os.rename 在主流文件系统上是原子的
    old_path = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
    new_path = os.path.join(current_app.config['UPLOAD_FOLDER'], new_name)
    if os.path.exists(new_path):
        flash('目标名称已存在。')
        return redirect(url_for('views.admin'))
    try:
        os.rename(old_path, new_path)
    except FileNotFoundError:
        abort(404)
    except OSError as e:
        current_app.logger.error(f"重命名文件失败 {filename} -> {new_name}: {e}")
        flash('文件重命名失败，可能文件正被占用或无权限。')
        return redirect(url_for('views.admin'))
    with _connect() as conn:
        conn.execute('UPDATE files SET filename=? WHERE filename=?', (new_name, filename))
        conn.commit()
    return redirect(url_for('views.admin'))


@views.route('/uploads/<path:filename>')
def download_file(filename):
    filename = sanitize_filename(filename)
    if not filename:
        abort(404)
    # 白名单外一律 as_attachment=True 强制下载，防止 HTML/SVG 等被内联执行（XSS）
    response = send_from_directory(
        current_app.config['UPLOAD_FOLDER'],
        filename,
        as_attachment=not is_safe_inline_media(filename)
    )
    response.headers['X-Content-Type-Options'] = 'nosniff'
    return response