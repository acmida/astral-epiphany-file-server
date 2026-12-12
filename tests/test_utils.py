# tests/test_utils.py

import pytest

from app.utils import (
    _MAX_FILENAME_BYTES,
    _MAX_FILENAME_UNITS,
    _utf16_units,
    _valid_stored_name,
    is_safe_inline_media,
    sanitize_filename,
)


@pytest.mark.parametrize(
    'raw_name, expected',
    [
        (None, ''),
        ('', ''),
        ('   ', ''),
        (' ',''),
        ('.', ''),
        ('..', ''),
        ('... . ', ''),
        ('报告 2026.pdf', '报告 2026.pdf'),
        ('.gitignore', '.gitignore'),
        ('...txt', '_.txt'),
        ('.......text...txt','_.text...txt'),
        ('.......text...','_.text'),
        ('...AUX','_.AUX'),
        ('cafe\u0301.txt', 'caf\u00e9.txt'),
        ('../../etc/passwd', 'passwd'),
        ('..\\..\\Windows\\win.ini', 'win.ini'),
        ('only-dir/', ''),
        ('a\nb\tc\rd.txt', 'a b c d.txt'),
        ('evil\u202egpj.exe', 'evilgpj.exe'),
        ('a\x00b.txt', 'ab.txt'),
        ('a<b>c:d"e|f?g*h.txt', 'a_b_c_d_e_f_g_h.txt'),
        ('file.txt:hidden', 'file.txt_hidden'),
        ('  hello.txt. . ', 'hello.txt'),
        ('CON', '_CON'),
        ('con.txt', '_con.txt'),
        ('NUL.tar.gz', '_NUL.tar.gz'),
        ('clock$.log', '_clock$.log'),
        ('com1', '_com1'),
        ('CON1', 'CON1'),
    ],
)
def test_sanitize_filename_cases(raw_name, expected):
    """覆盖文件名清洗的常规路径、安全防御与 Windows 兼容规则。"""
    assert sanitize_filename(raw_name) == expected


def test_sanitize_filename_truncates_ascii_by_utf16_units():
    """纯 ASCII 超长时触发 180 码元上限，并保留扩展名。"""
    raw = 'a' * 200 + '.txt'
    result = sanitize_filename(raw)

    assert result == 'a' * 176 + '.txt'
    assert _utf16_units(result) <= _MAX_FILENAME_UNITS
    assert len(result.encode('utf-8')) <= _MAX_FILENAME_BYTES


def test_sanitize_filename_truncates_cjk_by_utf8_bytes():
    """中文字符单字占 3 字节，优先触发 240 字节上限。"""
    raw = '文' * 100 + '.txt'
    result = sanitize_filename(raw)

    # 240 - 4(.txt) = 236 字节，最多容纳 78 个三字节汉字（234 字节）
    assert result == '文' * 78 + '.txt'
    assert _utf16_units(result) <= _MAX_FILENAME_UNITS
    assert len(result.encode('utf-8')) <= _MAX_FILENAME_BYTES


def test_sanitize_filename_truncates_non_bmp_emoji():
    """非 BMP 字符同时占 2 个 UTF-16 码元与 4 个 UTF-8 字节，验证不切坏代理对。"""
    raw = '😀' * 100 + '.png'
    result = sanitize_filename(raw)

    # 240 - 4(.png) = 236 字节，容纳 59 个四字节 Emoji
    assert result == '😀' * 59 + '.png'
    assert _utf16_units(result) <= _MAX_FILENAME_UNITS
    assert len(result.encode('utf-8')) <= _MAX_FILENAME_BYTES


def test_sanitize_filename_drops_oversized_extension():
    """扩展名本身用满预算时放弃保留扩展名，防止主名预算归零。"""
    raw = 'a.' + 'b' * 200
    result = sanitize_filename(raw)

    assert result == 'a.' + 'b' * 178
    assert _utf16_units(result) == _MAX_FILENAME_UNITS


def test_sanitize_filename_truncation_fallback_stem():
    """主名截断并清理末尾点/空格后为空时，使用下划线兜底。"""
    raw = '.' * 180 + '.txt'
    assert sanitize_filename(raw) == '_.txt'


@pytest.mark.parametrize(
    'filename, expected',
    [
        # 白名单内安全媒体/文本允许内联预览（不区分扩展名大小写）
        ('photo.png', True),
        ('PHOTO.PNG', True),
        ('mUsiC.mP3',True),
        ('clip.mp4', True),
        ('114514.txt', True),
        ('sub.vtt', True),
        # 可执行/脚本类格式刻意排除，防同源 XSS
        ('index.html', False),
        ('index.HTML', False),
        ('icon.sVg', False),
        ('icon.svg', False),
        ('Pdf.pdf', False),
        ('data.xml', False),
        ('app.js', False),
        ('noext', False),
        ('123.png.html', False),
    ],
)
def test_is_safe_inline_media(filename, expected):
    """验证内联预览白名单及危险格式隔离。"""
    assert is_safe_inline_media(filename) is expected


@pytest.mark.parametrize(
    'filename, expected',
    [
        ('hello.txt', True),
        ('图片.png', True),
        ('', False),
        (None, False),
        ('.', False),
        ('..', False),
        ('a/b.txt', False),
        ('a\\b.txt', False),
        ('a\x00b.txt', False),
        ('file.txt:stream', False),
    ],
)
def test_valid_stored_name(filename, expected):
    """校验历史存储文件名合法性判定。"""
    assert _valid_stored_name(filename) is expected