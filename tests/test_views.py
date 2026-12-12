# tests/test_views.py

import io
import os
import sqlite3
import time

from app.views import init_storage


def _get_csrf_token(client):
    """从当前测试会话中读取（或兜底写入）CSRF Token。"""
    with client.session_transaction() as sess:
        token = sess.get('_csrf_token')
        if not token:
            token = 'test-csrf-token'
            sess['_csrf_token'] = token
    return token


def test_index_lists_uploaded_files_and_handles_invalid_sort(client):
    """首页正常展示已上传文件，且恶意排序参数会安全回退而非报错。"""
    client.post(
        '/upload',
        data={'upload': (io.BytesIO(b'small'), 'a_small.txt')},
    )
    client.post(
        '/upload',
        data={'upload': (io.BytesIO(b'much larger content'), 'b_large.txt')},
    )

    resp = client.get('/?sort=size&direction=asc')
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert html.index('a_small.txt') < html.index('b_large.txt')

    # 非白名单排序字段应安全回退，绝不触发 SQL 异常
    evil_resp = client.get('/?sort=filename;DROP TABLE files--&direction=hack')
    assert evil_resp.status_code == 200


def test_upload_ajax_and_409_conflict_flows(app, client):
    """覆盖正常上传、409 冲突拦截、自动重命名与覆盖写四条主路径。"""
    ajax_headers = {'X-Requested-With': 'XMLHttpRequest'}

    # 1) 首次上传成功
    resp1 = client.post(
        '/upload',
        data={'upload': (io.BytesIO(b'v1'), 'report.txt')},
        headers=ajax_headers,
    )
    assert resp1.status_code == 200
    assert resp1.get_json() == {'status': 'success', 'filename': 'report.txt'}

    # 2) 未传冲突策略重复上传：必须返回 409 且不覆盖原文件
    resp_conflict = client.post(
        '/upload',
        data={'upload': (io.BytesIO(b'v2'), 'report.txt')},
        headers=ajax_headers,
    )
    assert resp_conflict.status_code == 409
    assert resp_conflict.get_json()['status'] == 'conflict'

    # 3) 选择 rename：生成序号新文件，两份文件各自保留内容
    resp_rename = client.post(
        '/upload',
        data={
            'upload': (io.BytesIO(b'v2'), 'report.txt'),
            'collision': 'rename',
        },
        headers=ajax_headers,
    )
    assert resp_rename.status_code == 200
    assert resp_rename.get_json()['filename'] == 'report (1).txt'

    upload_dir = app.config['UPLOAD_FOLDER']
    with open(os.path.join(upload_dir, 'report.txt'), 'rb') as fh:
        assert fh.read() == b'v1'
    with open(os.path.join(upload_dir, 'report (1).txt'), 'rb') as fh:
        assert fh.read() == b'v2'

    # 4) 选择 replace：覆盖原文件并更新数据库大小
    resp_replace = client.post(
        '/upload',
        data={
            'upload': (io.BytesIO(b'v3-updated'), 'report.txt'),
            'collision': 'replace',
        },
        headers=ajax_headers,
    )
    assert resp_replace.status_code == 200
    with open(os.path.join(upload_dir, 'report.txt'), 'rb') as fh:
        assert fh.read() == b'v3-updated'


def test_upload_rejects_empty_or_invalid_filename(client):
    """未选文件或全点号等非法文件名应被安全拒绝。"""
    resp_empty = client.post('/upload', data={})
    assert resp_empty.status_code == 302

    resp_bad = client.post(
        '/upload',
        data={'upload': (io.BytesIO(b'x'), '...')},
        headers={'X-Requested-With': 'XMLHttpRequest'},
    )
    assert resp_bad.status_code == 400
    assert resp_bad.get_json()['status'] == 'error'


def test_download_headers_enforce_attachment_for_unsafe_extensions(app, client):
    """HTML/SVG 等高危格式必须强制附件下载并带 nosniff；安全媒体允许内联。"""
    upload_dir = app.config['UPLOAD_FOLDER']
    with open(os.path.join(upload_dir, 'xss.html'), 'wb') as fh:
        fh.write(b'<script>alert(1)</script>')
    with open(os.path.join(upload_dir, 'note.txt'), 'wb') as fh:
        fh.write(b'plain text')

    html_resp = client.get('/uploads/xss.html')
    assert html_resp.status_code == 200
    assert html_resp.headers.get('X-Content-Type-Options') == 'nosniff'
    assert 'attachment' in html_resp.headers.get('Content-Disposition', '').lower()

    txt_resp = client.get('/uploads/note.txt')
    assert txt_resp.status_code == 200
    assert txt_resp.headers.get('X-Content-Type-Options') == 'nosniff'
    assert 'attachment' not in txt_resp.headers.get('Content-Disposition', '').lower()


def test_admin_requires_login_and_fails_closed_when_password_empty(app, client):
    """未登录访问后台返回 401，未登录调用管理写接口重定向，空密码配置禁止登录。"""
    assert client.get('/admin').status_code == 401
    assert client.post('/admin/delete/anything.txt').status_code == 302

    app.config['ADMIN_PASSWORD'] = ''
    resp = client.post('/admin', data={'password': ''})
    assert resp.status_code == 401


def test_admin_login_clears_old_session_against_fixation(client):
    """登录成功应清空旧 Session，防止会话固定攻击。"""
    with client.session_transaction() as sess:
        sess['stale_key'] = 'should_be_cleared'

    resp = client.post('/admin', data={'password': 'test-password'})
    assert resp.status_code == 302

    with client.session_transaction() as sess:
        assert 'stale_key' not in sess
        assert sess.get('admin_logged_in') is True


def test_admin_rate_limit_locks_ip_without_affecting_other_ips(app, client):
    """连续失败达上限返回 429（即使后续传对密码也拦截），且其他 IP 不受连坐。"""
    max_failures = app.config['ADMIN_LOGIN_MAX_FAILURES']
    ip_a = {'REMOTE_ADDR': '10.0.0.1'}
    ip_b = {'REMOTE_ADDR': '10.0.0.2'}

    for _ in range(max_failures - 1):
        resp = client.post('/admin', data={'password': 'wrong'}, environ_base=ip_a)
        assert resp.status_code == 401

    # 达到第 max_failures 次失败即触发 429 锁定
    locked_resp = client.post('/admin', data={'password': 'wrong'}, environ_base=ip_a)
    assert locked_resp.status_code == 429

    # 锁定期间即使换用正确密码仍应被 429 拦截
    still_locked = client.post('/admin', data={'password': 'test-password'}, environ_base=ip_a)
    assert still_locked.status_code == 429

    # 另一个来源 IP 应可正常登录
    other_ip_resp = client.post('/admin', data={'password': 'test-password'}, environ_base=ip_b)
    assert other_ip_resp.status_code == 302


def test_admin_post_actions_require_valid_csrf(app, admin_client):
    """缺少或错误 CSRF Token 的管理写请求必须 fail-closed 返回 403。"""
    target = os.path.join(app.config['UPLOAD_FOLDER'], 'keep.txt')
    with open(target, 'wb') as fh:
        fh.write(b'data')

    # 缺 token
    assert admin_client.post('/admin/delete/keep.txt').status_code == 403
    # 错 token
    assert admin_client.post(
        '/admin/delete/keep.txt',
        data={'csrf_token': 'invalid-token'},
    ).status_code == 403
    assert os.path.isfile(target)

    assert admin_client.post('/admin/logout').status_code == 403
    assert admin_client.get('/admin').status_code == 200


def test_admin_rename_delete_and_logout_flow(app, admin_client):
    """验证携带合法 CSRF 时的重命名（含防覆盖）、删除与退出登录完整流程。"""
    upload_dir = app.config['UPLOAD_FOLDER']
    with open(os.path.join(upload_dir, 'old.txt'), 'wb') as fh:
        fh.write(b'content-old')
    with open(os.path.join(upload_dir, 'existing.txt'), 'wb') as fh:
        fh.write(b'content-existing')
    with app.app_context():
        init_storage(app)

    token = _get_csrf_token(admin_client)

    # 重名目标不允许静默覆盖
    conflict_resp = admin_client.post(
        '/admin/rename/old.txt',
        data={'new_name': 'existing.txt', 'csrf_token': token},
    )
    assert conflict_resp.status_code == 302
    assert os.path.isfile(os.path.join(upload_dir, 'old.txt'))

    # 正常重命名：磁盘与路由访问同步生效
    rename_resp = admin_client.post(
        '/admin/rename/old.txt',
        data={'new_name': 'renamed.txt', 'csrf_token': token},
    )
    assert rename_resp.status_code == 302
    assert not os.path.exists(os.path.join(upload_dir, 'old.txt'))
    assert admin_client.get('/uploads/renamed.txt').status_code == 200

    # 删除存在文件成功，删除不存在文件返回 404
    del_resp = admin_client.post(
        '/admin/delete/renamed.txt',
        data={'csrf_token': token},
    )
    assert del_resp.status_code == 302
    assert admin_client.get('/uploads/renamed.txt').status_code == 404
    assert admin_client.post(
        '/admin/delete/renamed.txt',
        data={'csrf_token': token},
    ).status_code == 404

    # 退出登录后再次访问 /admin 应回到 401
    logout_resp = admin_client.post('/admin/logout', data={'csrf_token': token})
    assert logout_resp.status_code == 302
    assert admin_client.get('/admin').status_code == 401


def test_init_storage_syncs_disk_and_database(app):
    """init_storage 应补录磁盘新文件、清除数据库幽灵记录，并忽略点开头的隐藏占位文件。"""
    upload_dir = app.config['UPLOAD_FOLDER']
    with open(os.path.join(upload_dir, 'manual.txt'), 'wb') as fh:
        fh.write(b'placed-on-disk')
    with open(os.path.join(upload_dir, '.gitkeep'), 'wb') as fh:
        fh.write(b'')

    with sqlite3.connect(app.config['DATABASE']) as conn:
        conn.execute(
            "INSERT INTO files (filename, uploaded_at, size, uploader_ip) VALUES (?, ?, ?, ?)",
            ('ghost.txt', '2026-01-01T00:00:00+00:00', 10, None),
        )
        conn.commit()

    with app.app_context():
        init_storage(app)

    with sqlite3.connect(app.config['DATABASE']) as conn:
        names = {row[0] for row in conn.execute('SELECT filename FROM files')}

    assert names == {'manual.txt'}


def test_rate_limit_resets_on_success_and_expires_after_window(app, client, monkeypatch):
    """登录成功应清零失败计数；超过限流窗口后应自动解除锁定。"""
    max_failures = app.config['ADMIN_LOGIN_MAX_FAILURES']
    window = app.config['ADMIN_LOGIN_WINDOW_SECONDS']
    fake_now = [time.time()]
    monkeypatch.setattr(time, 'time', lambda: fake_now[0])

    # 失败 max_failures - 1 次后成功登录，失败计数应清零
    for _ in range(max_failures - 1):
        assert client.post('/admin', data={'password': 'wrong'}).status_code == 401
    assert client.post('/admin', data={'password': 'test-password'}).status_code == 302

    # 登出后再次输错 1 次，应该回到 401 而不是直接 429
    assert client.post('/admin', data={'password': 'wrong'}).status_code == 401

    # 凑满锁定次数触发 429，随后将时间拨快到窗口之外，应恢复可登录
    for _ in range(max_failures - 1):
        client.post('/admin', data={'password': 'wrong'})
    assert client.post('/admin', data={'password': 'test-password'}).status_code == 429

    fake_now[0] += window + 1
    assert client.post('/admin', data={'password': 'test-password'}).status_code == 302


def test_extras_and_favicon_routes(app, client):
    """验证 /extras 内联预览、nosniff、路径防穿越，以及 /favicon.ico 正常返回。"""
    extras_dir = app.config['EXTRAS_FOLDER']
    with open(os.path.join(extras_dir, 'demo.html'), 'wb') as fh:
        fh.write(b'<h1>extra</h1>')

    ok_resp = client.get('/extras/demo.html')
    assert ok_resp.status_code == 200
    assert ok_resp.headers.get('X-Content-Type-Options') == 'nosniff'
    assert 'attachment' not in ok_resp.headers.get('Content-Disposition', '').lower()

    assert client.get('/extras/..').status_code == 404
    assert client.get('/extras/not-exist.html').status_code == 404
    assert client.get('/favicon.ico').status_code == 200


def test_fun_links_merges_local_override_and_skips_missing_files(app, client):
    """links.local.json 应覆盖 links.json 同名标题，磁盘缺失文件隐藏，且首页页脚正常渲染。"""
    extras_dir = app.config['EXTRAS_FOLDER']
    with open(os.path.join(extras_dir, 'a.html'), 'wb') as fh:
        fh.write(b'ok')
    with open(os.path.join(extras_dir, 'links.json'), 'w', encoding='utf-8') as fh:
        fh.write('[{"filename": "a.html", "title": "RepoTitle"}, {"filename": "gone.html", "title": "ShouldHide"}]')
    with open(os.path.join(extras_dir, 'links.local.json'), 'w', encoding='utf-8') as fh:
        fh.write('[{"filename": "a.html", "title": "LocalTitle"}]')

    html = client.get('/').get_data(as_text=True)
    assert 'LocalTitle' in html
    assert 'RepoTitle' not in html
    assert 'ShouldHide' not in html


def test_upload_html_conflict_and_size_limit(app, client):
    """非 AJAX 冲突返回 409 页面；请求超过 MAX_CONTENT_LENGTH 返回 413。"""
    client.post('/upload', data={'upload': (io.BytesIO(b'v1'), 'dup.txt')})
    conflict_resp = client.post('/upload', data={'upload': (io.BytesIO(b'v2'), 'dup.txt')})
    assert conflict_resp.status_code == 409

    app.config['MAX_CONTENT_LENGTH'] = 10
    too_large_resp = client.post('/upload', data={'upload': (io.BytesIO(b'0123456789abcdef'), 'big.txt')})
    assert too_large_resp.status_code == 413


def test_admin_search_filters_files(app, admin_client):
    """后台搜索框 q 参数应过滤文件名列表。"""
    upload_dir = app.config['UPLOAD_FOLDER']
    for name in ('alpha_report.txt', 'beta_notes.txt'):
        with open(os.path.join(upload_dir, name), 'wb') as fh:
            fh.write(b'x')
    with app.app_context():
        init_storage(app)

    html = admin_client.get('/admin?q=alpha').get_data(as_text=True)
    assert 'alpha_report.txt' in html
    assert 'beta_notes.txt' not in html