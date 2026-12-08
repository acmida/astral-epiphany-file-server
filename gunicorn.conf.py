# gunicorn.conf.py

import os
import time

# 强制 Gunicorn 主进程及所有 Worker 使用东八区时间（仅类 Unix 系统支持 tzset）
os.environ["TZ"] = "Asia/Shanghai"
if hasattr(time, "tzset"):
    time.tzset()

bind = os.environ.get("GUNICORN_BIND", "127.0.0.1:5000")

# 当前登录限流存于进程内存，先保持单 worker；后续接入 Redis 共享状态后可直接通过环境变量扩容
workers = int(os.environ.get("GUNICORN_WORKERS", "1"))

# 100 分钟超时，配合 config.py 中 2000MB 大文件上传/下载，防止慢速传输时 Worker 被强杀
timeout = 6000

# 默认信任本机环回与 Docker 桥接内网段（需 Gunicorn >= 24.1.0 支持 CIDR），兼顾开箱即用与公网防伪造
forwarded_allow_ips = os.environ.get(
    "FORWARDED_ALLOW_IPS",
    "127.0.0.1,::1,172.16.0.0/12",
)

# 日志输出到标准输出，便于 Docker / 面板 统一收集
accesslog = "-"
capture_output = True

# 精简访问日志：记录 X-Forwarded-For 真实来源 IP，去除了无用的 ident(l) 与 auth_user(u)
# %(t)s 自带方括号，输出形如：[05/Nov/2026:15:06:34 +0800]
access_log_format = '%({x-forwarded-for}i)s %(t)s "%(r)s" %(s)s %(b)s'