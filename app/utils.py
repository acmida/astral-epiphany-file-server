# app/utils.py

import os
import unicodedata

# 180 为 Windows 路径扣除上传目录后的 UTF-16 码元安全余量；
# 240 为 Linux（255 字节上限）扣除冲突重命名后缀（如 " (100)"）后的 UTF-8 字节上限
_MAX_FILENAME_UNITS = 180
_MAX_FILENAME_BYTES = 240

# 含两种路径分隔符（sanitize_filename 已先取 basename，保留用于防其他调用方绕过）与 Windows 保留字符；
# 冒号另防 NTFS 备用数据流写法（如 file.txt:stream）
_INVALID_FILENAME_CHARS = frozenset('<>:"/\\|?*')

# 设备名不区分大小写，且带扩展名同样生效（如 CON.txt），命中判断只看第一个 "." 前的主名；
# CLOCK$/CONIN$/CONOUT$ 是最容易漏掉的旧式保留名；Windows 11 还保留 COM¹ 等上标形式，此处未覆盖
_WINDOWS_RESERVED_NAMES = frozenset(
    {'CON', 'PRN', 'AUX', 'NUL', 'CLOCK$', 'CONIN$', 'CONOUT$'}
    | {f'COM{i}' for i in range(1, 10)}
    | {f'LPT{i}' for i in range(1, 10)}
)

# 预览扩展名白名单
# 安全边界：仅决定「内联预览 / 强制下载」，刻意不含 .html/.svg/.xml/.pdf 等可执行类型防同源 XSS；
# 判断只看扩展名、不校验内容，最终兜底靠下载路由的 X-Content-Type-Options: nosniff
INLINE_MEDIA_EXTENSIONS = {
    '.mp3', '.wav', '.wave', '.ogg', '.oga', '.spx', '.m4a', '.m4b', '.m4r', '.flac', '.aac', '.opus', '.weba',
    '.aif', '.aiff', '.aifc', '.caf', '.mid', '.midi', '.amr', '.wma', '.mka', '.mp2', '.ac3',
    '.mp4', '.m4v', '.webm', '.ogv', '.mov', '.mkv', '.avi', '.wmv', '.asf', '.flv', '.f4v', '.ts', '.mts', '.m2ts',
    '.3gp', '.3g2', '.mpg', '.mpeg', '.mpe', '.vob',
    '.png', '.apng', '.jpg', '.jpeg', '.jfif', '.pjpeg', '.pjp', '.gif', '.webp', '.avif', '.ico', '.cur', '.bmp',
    '.dib', '.tiff', '.tif', '.heic', '.heif', '.jxl',
    '.vtt', '.srt', '.ass', '.ssa',
    '.txt', '.log', '.md', '.json', '.csv', '.tsv', '.yaml', '.yml', '.ini', '.conf', '.cfg', '.toml', '.diff',
    '.patch'
}


def _utf16_units(text):
    """按 UTF-16-LE 码元数计算长度（非 BMP 字符占 2 单元，对齐 Windows 路径限制）。"""
    return len(text.encode('utf-16-le')) // 2


def _truncate_filename(name, max_units=_MAX_FILENAME_UNITS, max_bytes=_MAX_FILENAME_BYTES):
    """同时按 UTF-16 码元与 UTF-8 字节上限截断超长文件名，尽量保留扩展名。"""
    if _utf16_units(name) <= max_units and len(name.encode('utf-8')) <= max_bytes:
        return name
    stem, ext = os.path.splitext(name)
    ext_units = _utf16_units(ext)
    ext_bytes = len(ext.encode('utf-8'))
    # 用 >= 而非 >：扩展名恰好用满任一额度时也放弃保留，否则主名可用预算为 0
    if ext_units >= max_units or ext_bytes >= max_bytes:
        stem, ext = name, ''
        ext_units = 0
        ext_bytes = 0
    unit_budget = max_units - ext_units
    byte_budget = max_bytes - ext_bytes
    kept = []
    used_units = 0
    used_bytes = 0
    for char in stem:
        # 0x10000 起是补充平面字符（非 BMP），UTF-16 需代理对、占 2 码元
        char_units = 2 if ord(char) > 0xFFFF else 1
        char_bytes = len(char.encode('utf-8'))
        if used_units + char_units > unit_budget or used_bytes + char_bytes > byte_budget:
            break
        kept.append(char)
        used_units += char_units
        used_bytes += char_bytes
    # Windows 不允许文件名以空格或点结尾；截断可能正好切在这些字符前，若整体被截空则用 "_" 兜底
    stem = ''.join(kept).rstrip(' .') or '_'
    return stem + ext


def sanitize_filename(filename):
    """清洗上传文件名，在保留中文等 Unicode 的同时保证跨平台与安全合规。

    未直接采用 Werkzeug 的 `secure_filename`（其会直接丢弃非 ASCII 字符），
    本函数依次防御路径穿越、控制符/RTLO 伪装攻击、Windows 保留名及超长截断。
    输入为空或清洗后无效（如仅剩点号）时返回空字符串。
    """
    if not filename:
        return ''
    # 统一为 NFC（避免 macOS 的 NFD 编码导致同名冲突判定绕过或产生视觉相同的双份文件）
    name = unicodedata.normalize('NFC', str(filename))
    # 兼容 Windows/POSIX 分隔符并只取末段，杜绝 ../ 路径穿越
    name = name.replace('\\', '/').rsplit('/', 1)[-1]
    chars = []
    for char in name:
        # 换行/制表符会破坏路径与日志解析（防日志注入），转为空格保留可读性
        if char in '\t\r\n\f\v':
            chars.append(' ')
            continue
        # Cf 含 U+202E（RTLO）等双向控制符，可伪装扩展名；Cs/Zl/Zp 等不可见控制类字符一并剔除
        if unicodedata.category(char) in {'Cc', 'Cf', 'Cs', 'Zl', 'Zp'}:
            continue
        if char in _INVALID_FILENAME_CHARS:
            chars.append('_')
            continue
        chars.append(char)
    # Windows 会静默忽略首尾空格与末尾点号；同时拦截清洗后仅剩 "." / ".." 的目录引用
    name = ''.join(chars).strip().rstrip(' .')
    if not name or not name.strip('.'):
        return ''
    # 前文已拦截全点文件名，此处收敛以连续多个点开头的情况（如 "..txt" / "....png"）
    stem = name.split('.', 1)[0].strip()
    dots = len(name) - len(name.lstrip('.'))
    if dots > 1 and not stem: # 放行正常的单点隐藏文件（如 ".gitignore"）
        ext = name.lstrip('.')
        if ext:
            name = '_.' + ext
        else:
            name = '_'
    # 命中保留名时加 "_" 前缀而不是拒绝上传，兼顾可用性与原名辨识度（upper 对齐 Windows 大小写不敏感）
    if stem.upper() in _WINDOWS_RESERVED_NAMES:
        name = '_' + name
    return _truncate_filename(name)


def _valid_stored_name(filename):
    """校验已落盘或数据库中的历史文件名是否合法安全（当前未被调用！）。"""
    if not filename or filename in {'.', '..'}:
        return False
    return not any(char in filename for char in ('/', '\\', '\x00', ':'))


def is_safe_inline_media(filename):
    """仅依据扩展名判断是否允许内联预览；真正的防脚本执行由下载路由的 nosniff 头兜底。"""
    _, ext = os.path.splitext(filename)
    return ext.lower() in INLINE_MEDIA_EXTENSIONS