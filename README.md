# 繁星神谕文件服务器 · Astral Epiphany File Server

[简体中文](#简体中文) | [繁體粵語](#繁體粵語) | [English](#english)

## 简体中文

繁星神谕文件服务器（Astral Epiphany File Server）是一个基于 Flask 和 SQLite 的文件上传、直链下载及管理网站。上传入口对访客开放；管理操作使用共用管理员密码。

### 功能

- **文件列表与排序**：首页列出文件、大小，并支持按文件名、大小或上传时间升序/降序排列。
- **公开上传与重名处理**：支持多文件选择，浏览器逐个上传并显示进度；同名时可选择覆盖、自动改名或跳过。覆盖会更新大小、上传时间和最后上传者 IP。请求大小上限由 `MAX_CONTENT_LENGTH` 配置。
- **内联预览与下载**：`app/utils.py` 中按扩展名维护媒体及部分文本类型白名单，白名单内文件可内联显示；其他扩展名作为附件下载，并返回 `X-Content-Type-Options: nosniff`。这是按扩展名判断，不会检查文件实际内容。
- **管理后台**：`/admin` 提供密码登录、按文件名搜索、排序、改名、删除和登出。每个来源 IP 的密码失败次数在配置的时间窗口内限流；该计数保存在单个 Gunicorn worker 的内存中，默认一个 worker。
- **跨平台文件名清洗**：保留 Unicode 文件名并统一 NFC，去除路径部分、控制字符和格式控制符，处理 Windows 保留名及非法字符，并按长度限制截断。
- **启动时磁盘与数据库同步**：应用创建时扫描上传目录。数据库缺少但磁盘存在的普通文件会补登记（以文件修改时间作为记录时间，上传者 IP 为空）；数据库中对应文件已不在磁盘的记录会删除。已有记录的大小、时间不会因本次扫描而重新计算。
- **扩展静态页**：`/extras/<path:filename>` 从 `EXTRAS_FOLDER` 提供站点管理者放置的扩展文件并以内联方式响应；底部链接从扩展目录中的 `links.json` 读取。仅应在该目录放置可信内容。
- **其他路由**：`/` 为公开首页，`/upload` 接收公开上传，`/uploads/<path:filename>` 提供文件，`/favicon.ico` 提供网站图标。管理操作路由为 `/admin/logout`、`/admin/delete/<path:filename>` 和 `/admin/rename/<path:filename>`。

### 运行环境

- Python：**3.12.10**（见 `.python-version`）。
- Windows 可用 Flask 开发服务器进行本地调试。
- Linux 生产环境建议使用 Gunicorn，并由启用 HTTPS 的 Nginx 反向代理转发请求。项目默认 Gunicorn 监听 `127.0.0.1:5000`，适合与同机 Nginx 配合。

### 快速开始

#### Windows PowerShell：本地开发调试

在仓库根目录执行：

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:ADMIN_PASSWORD = "请替换为管理员密码"
# 可选：不设置时每次启动自动生成随机密钥，重启后旧登录态失效；如需保留会话，请填入已生成并保存的固定值
# $env:SECRET_KEY = "替换为已保存的固定密钥"
$env:SESSION_COOKIE_SECURE = "false"
$env:ENABLE_PROXY_FIX = "false"
python run.py
```

本地 HTTP 调试需要将 `SESSION_COOKIE_SECURE` 设为 `false`，否则浏览器不会通过 HTTP 发送 Secure Cookie。直接访问且没有可信反向代理时，将 `ENABLE_PROXY_FIX` 设为 `false`。`run.py` 的本地直接启动默认启用调试模式；不要将开发服务器或调试模式用于生产环境。

#### Linux：Gunicorn 与 Nginx HTTPS 反向代理

先在服务环境中设置管理员密码；`SECRET_KEY` 可按是否需要跨重启保留登录态来决定是否设置：

```bash
export ADMIN_PASSWORD='请替换为管理员密码'
# 可选：不设置时每次启动自动生成随机密钥，重启后旧会话失效；如需保留会话，请填入已生成并保存的固定值
# export SECRET_KEY='替换为已保存的固定密钥'
export SESSION_COOKIE_SECURE=true
export ENABLE_PROXY_FIX=true
gunicorn -c gunicorn.conf.py run:app
```

不设置 `SECRET_KEY` 时，应用每次启动都会生成新的随机密钥，重启服务会使旧会话失效，相当于强制重新登录；单 Worker 部署可以正常使用这种方式。只有启用多 Worker（`GUNICORN_WORKERS > 1`），或希望重启后保留管理员登录态时，才需要显式设置 `SECRET_KEY` 并在各 Worker 和重启之间保持同一个值。HTTPS 应由 Nginx 终止，并正确传递 `X-Forwarded-*` 请求头。若使用 HTTP 做临时测试，将 `SESSION_COOKIE_SECURE` 设为 `false`；若不经过反向代理直接访问，将 `ENABLE_PROXY_FIX` 设为 `false`。Gunicorn 默认只绑定本机回环地址；若部署拓扑要求其他网络接口连接，需按实际网络调整 `GUNICORN_BIND`，并限制端口访问。

### 环境变量

下表覆盖 `config.py`、`run.py` 和 `gunicorn.conf.py` 中读取或设置的环境变量。布尔值中，`1`、`true`、`yes`（忽略大小写和首尾空格）表示启用；其他值表示关闭。

| 变量 | 默认值 | 作用 |
| --- | --- | --- |
| `SECRET_KEY` | 未设置时，每次应用进程启动随机生成 32 字节十六进制密钥 | 用于签名 Flask Cookie 会话与会话内 CSRF token。留空时每次启动生成随机密钥（重启后旧会话失效，适合单 Worker 下的密钥轮换）；若启用多 Worker 或需跨重启保留登录态，请显式配置为固定值。 |
| `ADMIN_PASSWORD` | 空字符串 | 管理员密码。留空时将禁止所有管理员登录。 |
| `EXTRAS_FOLDER` | 项目目录下的 `app/extras/` | `/extras/<path:filename>` 和底部扩展链接读取的目录。 |
| `DATABASE_PATH` | 项目目录下 `data/` 中的默认 SQLite 路径 | 指定文件元数据数据库位置。 |
| `SESSION_COOKIE_SECURE` | `true` | 是否仅在 HTTPS 请求中发送 Session Cookie。本地 HTTP 调试设为 `false`。 |
| `ENABLE_PROXY_FIX` | `true` | 是否启用 Werkzeug `ProxyFix`，默认信任一层代理提供的转发信息；无可信反向代理直连时应设为 `false`。 |
| `FLASK_DEBUG` | `true` | 仅在直接执行 `python run.py` 时控制 Flask 开发服务器调试模式；Gunicorn 导入 `run:app` 时不执行该启动分支。 |
| `GUNICORN_BIND` | `127.0.0.1:5000` | Gunicorn 监听地址。 |
| `GUNICORN_WORKERS` | `1` | Gunicorn worker 数。登录失败限流是进程内存状态，默认保持单 worker。 |
| `FORWARDED_ALLOW_IPS` | `127.0.0.1,::1,172.16.0.0/12` | Gunicorn 接受转发头的代理来源地址列表；只应信任实际代理所在网络。 |
| `TZ` | Gunicorn 配置启动时强制设为 `Asia/Shanghai` | 这是 `gunicorn.conf.py` 写入的时区值，不是该配置提供的可选时区开关。 |

以下是源码常量而非环境变量：单次请求大小上限为 `2000 * 1024 * 1024` 字节；管理员登录限制为每 IP 5 次失败／90,000 秒窗口（25 小时）；管理会话有效期为 1 小时。Session Cookie 设置为 `HttpOnly` 和 `SameSite=Lax`。

### 开源协议与版权

本项目源代码采用 [MIT License](./LICENSE)，版权归 Acmida 所有，年份为 2026。该协议不适用于 `app/static/images/response-codes/` 下的状态码图片；这些图片仍受原作者的专有条款约束，使用限制见 [`LICENSE.txt`](./app/static/images/response-codes/LICENSE.txt) 和 [`CREDITS.md`](./CREDITS.md)。

## 繁體粵語

繁星神諭文件伺服器（Astral Epiphany File Server）係一個以 Flask 同 SQLite 編寫嘅檔案上載、直連下載同管理網站。訪客可以公開上載；管理操作就要用共用管理員密碼。

### 功能

- **檔案清單同排序**：首頁列出檔案同大小，可以按檔名、大小或者上載時間升序／降序排列。
- **公開上載同重名處理**：可以一次揀多個檔案，由瀏覽器逐個上載並顯示進度；遇到同名檔案可以選擇覆蓋、自動改名或者跳過。覆蓋後會更新大小、上載時間同最後上載者 IP。請求大小上限由 `MAX_CONTENT_LENGTH` 設定。
- **內聯預覽同下載**：`app/utils.py` 按副檔名維護媒體及部分文字格式白名單；白名單內嘅檔案可以內聯顯示，其他格式會強制作附件下載，並回傳 `X-Content-Type-Options: nosniff`。程式只按副檔名判斷，唔會檢查檔案實際內容。
- **管理後台**：`/admin` 提供密碼登入、按檔名搜尋、排序、改名、刪除同登出。每個來源 IP 嘅密碼失敗次數會按設定時間窗口限流；計數保存在單一 Gunicorn worker 嘅記憶體，預設只開一個 worker。
- **跨平台檔名清洗**：保留 Unicode 檔名並統一 NFC，移除路徑部分、控制字元同格式控制字元，處理 Windows 保留名稱及非法字元，並按長度限制截短。
- **啟動時同步磁碟同資料庫**：應用建立時會掃描上載目錄。磁碟有而資料庫未記錄嘅一般檔案會補登記（以檔案修改時間作記錄時間，上載者 IP 留空）；資料庫中對應檔案已不在磁碟嘅記錄會刪除。已有記錄嘅大小同時間唔會喺呢次掃描重新計算。
- **擴展靜態頁**：`/extras/<path:filename>` 會由 `EXTRAS_FOLDER` 提供網站管理者放置嘅擴展檔案，並以內聯方式回應；頁尾連結會讀取擴展目錄內嘅 `links.json`。呢個目錄只應放可信內容。
- **其他路由**：`/` 係公開首頁，`/upload` 接收公開上載，`/uploads/<path:filename>` 提供檔案，`/favicon.ico` 提供網站圖示。管理操作路由包括 `/admin/logout`、`/admin/delete/<path:filename>` 同 `/admin/rename/<path:filename>`。

### 執行環境

- Python：**3.12.10**（見 `.python-version`）。
- Windows 可用 Flask 開發伺服器作本機除錯。
- Linux 正式環境建議用 Gunicorn，再由啟用 HTTPS 嘅 Nginx 反向代理轉發請求。Gunicorn 預設監聽 `127.0.0.1:5000`，適合配合同一部機上嘅 Nginx。

### 快速開始

#### Windows PowerShell：本機開發除錯

喺倉庫根目錄執行：

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:ADMIN_PASSWORD = "請換成管理員密碼"
# 可選：留空時每次啟動自動產生隨機密鑰，重啟後舊登入狀態失效；如要保留會話，請填入已產生並保存嘅固定值
# $env:SECRET_KEY = "換成已保存嘅固定密鑰"
$env:SESSION_COOKIE_SECURE = "false"
$env:ENABLE_PROXY_FIX = "false"
python run.py
```

本機用 HTTP 除錯時，要將 `SESSION_COOKIE_SECURE` 設為 `false`，否則瀏覽器唔會透過 HTTP 傳送 Secure Cookie。冇可信反向代理而直接瀏覽時，將 `ENABLE_PROXY_FIX` 設為 `false`。直接執行 `run.py` 預設會開啟除錯模式；正式環境唔好用開發伺服器或除錯模式。

#### Linux：Gunicorn 配合 Nginx HTTPS 反向代理

先設定管理員密碼；`SECRET_KEY` 可以按需要跨重啟保留登入狀態與否決定是否設定：

```bash
export ADMIN_PASSWORD='請換成管理員密碼'
# 可選：留空時每次啟動自動產生隨機密鑰，重啟後舊會話失效；如要保留會話，請填入已產生並保存嘅固定值
# export SECRET_KEY='換成已保存嘅固定密鑰'
export SESSION_COOKIE_SECURE=true
export ENABLE_PROXY_FIX=true
gunicorn -c gunicorn.conf.py run:app
```

唔設定 `SECRET_KEY` 時，應用每次啟動都會產生新嘅隨機密鑰；重啟服務會令舊會話失效，相當於強制重新登入，單 Worker 部署可以正常使用呢種方式。只有啟用多 Worker（`GUNICORN_WORKERS > 1`），或者想喺重啟後保留管理員登入狀態時，先需要明確設定 `SECRET_KEY`，並喺各 Worker 同重啟之間保持相同值。HTTPS 應由 Nginx 終止，並正確傳遞 `X-Forwarded-*` 請求標頭。臨時用 HTTP 測試時將 `SESSION_COOKIE_SECURE` 設為 `false`；唔經反向代理直接連線時將 `ENABLE_PROXY_FIX` 設為 `false`。Gunicorn 預設只監聽本機回環地址；如果部署網絡需要其他介面連入，按實際拓撲調整 `GUNICORN_BIND`，並限制連接埠存取。

### 環境變數

下表列出 `config.py`、`run.py` 同 `gunicorn.conf.py` 讀取或設定嘅環境變數。布林值中，`1`、`true`、`yes`（忽略大小寫同首尾空格）代表啟用；其他值代表關閉。

| 變數 | 預設值 | 用途 |
| --- | --- | --- |
| `SECRET_KEY` | 未設定時，每次應用程序啟動都隨機產生 32 字節十六進制密鑰 | 用於簽署 Flask Cookie 會話同會話內 CSRF token。留空時每次啟動會產生隨機密鑰（重啟後舊會話失效，適合單 Worker 下自動輪換）；若啟用多 Worker 或者想喺重啟後保留登入狀態，請明確設定為固定值。 |
| `ADMIN_PASSWORD` | 空字串 | 管理員密碼。留空時會拒絕所有管理員登入。 |
| `EXTRAS_FOLDER` | 專案目錄內嘅 `app/extras/` | `/extras/<path:filename>` 同頁尾擴展連結讀取嘅目錄。 |
| `DATABASE_PATH` | 專案目錄內 `data/` 嘅預設 SQLite 路徑 | 指定檔案中繼資料資料庫位置。 |
| `SESSION_COOKIE_SECURE` | `true` | 是否只喺 HTTPS 請求傳送 Session Cookie。本機 HTTP 除錯請設為 `false`。 |
| `ENABLE_PROXY_FIX` | `true` | 是否啟用 Werkzeug `ProxyFix`，預設信任一層代理提供嘅轉發資料；冇可信反向代理而直連時應設為 `false`。 |
| `FLASK_DEBUG` | `true` | 只喺直接執行 `python run.py` 時控制 Flask 開發伺服器除錯模式；Gunicorn 匯入 `run:app` 時唔會執行該啟動分支。 |
| `GUNICORN_BIND` | `127.0.0.1:5000` | Gunicorn 監聽地址。 |
| `GUNICORN_WORKERS` | `1` | Gunicorn worker 數量。登入失敗限流係程序內存狀態，預設維持單一 worker。 |
| `FORWARDED_ALLOW_IPS` | `127.0.0.1,::1,172.16.0.0/12` | Gunicorn 接受轉發標頭嘅代理來源地址；只應信任實際代理所在網絡。 |
| `TZ` | Gunicorn 設定啟動時強制設為 `Asia/Shanghai` | 呢個係 `gunicorn.conf.py` 寫入嘅時區值，唔係可選時區設定。 |

以下係源碼常數，唔係環境變數：單次請求大小上限為 `2000 * 1024 * 1024` 字節；管理員登入限制為每 IP 5 次失敗／90,000 秒窗口（25 小時）；管理會話有效期為 1 小時。Session Cookie 設為 `HttpOnly` 同 `SameSite=Lax`。

### 開源協議與版權

本專案源碼採用 [MIT License](./LICENSE)，版權屬於 Acmida，年份為 2026。呢個協議唔適用於 `app/static/images/response-codes/` 入面嘅狀態碼圖片；圖片仍受原作者專有條款約束，使用限制請睇 [`LICENSE.txt`](./app/static/images/response-codes/LICENSE.txt) 同 [`CREDITS.md`](./CREDITS.md)。

## English

**Astral Epiphany File Server** is a Flask and SQLite application for public file uploads, direct downloads, and password-protected administration. Uploads are open to visitors; administrative actions use one shared password.

### Features

- **File listing and sorting:** The home page lists files and their sizes. It supports ascending and descending sorting by filename, size, or upload time.
- **Public uploads and name conflicts:** Multiple files can be selected; the browser uploads them sequentially and reports progress. A name conflict can be handled by replacing the file, automatically renaming the new file, or skipping it. Replacement updates size, upload time, and the last uploader IP. The request size limit is controlled by `MAX_CONTENT_LENGTH`.
- **Inline preview and downloads:** An extension-based allowlist in `app/utils.py` permits inline display for media and selected text formats. Other extensions are served as attachments with `X-Content-Type-Options: nosniff`. The application checks the extension, not the file's actual contents.
- **Administration:** `/admin` provides password login, filename search, sorting, rename, delete, and logout. Failed password attempts are limited per source IP over a configured time window. The counters are held in one Gunicorn worker's memory; the default is one worker.
- **Cross-platform filename sanitization:** Unicode names are preserved and normalized to NFC. Path components and control/format characters are removed; Windows reserved names and invalid characters are handled; long names are truncated to configured limits.
- **Startup disk-to-database reconciliation:** The application scans the upload directory when it is created. Regular files missing from the database are registered using their filesystem modification time, with no uploader IP; database rows whose files are absent from disk are removed. Existing rows' size and time are not recalculated during this scan.
- **Extension pages:** `/extras/<path:filename>` serves files placed by the site operator in `EXTRAS_FOLDER` as inline responses. Footer links are read from `links.json` in that directory. Only trusted content should be placed there.
- **Other routes:** `/` is the public home page, `/upload` accepts public uploads, `/uploads/<path:filename>` serves files, and `/favicon.ico` serves the site icon. Administrative action routes are `/admin/logout`, `/admin/delete/<path:filename>`, and `/admin/rename/<path:filename>`.

### Requirements

- Python **3.12.10** (see `.python-version`).
- On Windows, use Flask's development server for local debugging.
- For Linux production, use Gunicorn behind an HTTPS-enabled Nginx reverse proxy. Gunicorn binds to `127.0.0.1:5000` by default, suitable for Nginx on the same host.

### Quick start

#### Windows PowerShell: local development

Run from the repository root:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:ADMIN_PASSWORD = "replace-with-an-admin-password"
# Optional: if unset, a new random key is generated on each start and prior sessions expire after a restart; enter a previously generated and saved fixed value to preserve sessions.
# $env:SECRET_KEY = "replace-with-a-saved-fixed-key"
$env:SESSION_COOKIE_SECURE = "false"
$env:ENABLE_PROXY_FIX = "false"
python run.py
```

For local HTTP testing, set `SESSION_COOKIE_SECURE=false`; otherwise the browser will not send the Secure cookie over HTTP. Set `ENABLE_PROXY_FIX=false` when connecting directly without a trusted reverse proxy. Direct execution of `run.py` enables debug mode by default. Do not use the development server or debug mode in production.

#### Linux: Gunicorn behind Nginx HTTPS

Set the administrator password; choose whether to set `SECRET_KEY` based on whether sessions need to survive restarts:

```bash
export ADMIN_PASSWORD='replace-with-an-admin-password'
# Optional: if unset, a new random key is generated on each start and prior sessions expire after a restart; enter a previously generated and saved fixed value to preserve sessions.
# export SECRET_KEY='replace-with-a-saved-fixed-key'
export SESSION_COOKIE_SECURE=true
export ENABLE_PROXY_FIX=true
gunicorn -c gunicorn.conf.py run:app
```

If `SECRET_KEY` is unset, the application generates a new random key at each startup. Restarting the service invalidates old sessions and forces a new login; this works normally with a single worker. Set `SECRET_KEY` explicitly to the same fixed value across workers and restarts only when running multiple workers (`GUNICORN_WORKERS > 1`) or when administrator sessions should survive restarts. Terminate HTTPS at Nginx and forward the `X-Forwarded-*` headers correctly. For temporary HTTP testing, set `SESSION_COOKIE_SECURE=false`; for direct access without a reverse proxy, set `ENABLE_PROXY_FIX=false`. Gunicorn binds only to loopback by default. If the deployment topology requires access through another interface, adjust `GUNICORN_BIND` accordingly and restrict port access.

### Environment variables

This table covers environment variables read or set in `config.py`, `run.py`, and `gunicorn.conf.py`. For boolean settings, `1`, `true`, and `yes` (case-insensitive, with surrounding whitespace ignored) enable the option; other values disable it.

| Variable | Default | Purpose |
| --- | --- | --- |
| `SECRET_KEY` | If unset, a random 32-byte hexadecimal key is generated at each application process start | Signs Flask cookie sessions and the session CSRF token. Leaving it unset rotates the key on each startup and invalidates prior sessions, which suits session-reset needs with one worker. Set a fixed value when running multiple workers or preserving sessions across restarts. |
| `ADMIN_PASSWORD` | Empty string | Shared administrator password. An empty value causes all administrator logins to fail closed. |
| `EXTRAS_FOLDER` | `app/extras/` under the project directory | Directory used by `/extras/<path:filename>` and footer extension links. |
| `DATABASE_PATH` | Default SQLite path under the project's `data/` directory | Selects the file metadata database location. |
| `SESSION_COOKIE_SECURE` | `true` | Whether the session cookie is sent only over HTTPS. Set to `false` for local HTTP debugging. |
| `ENABLE_PROXY_FIX` | `true` | Enables Werkzeug `ProxyFix`, which trusts one proxy hop by default. Set to `false` for direct access without a trusted reverse proxy. |
| `FLASK_DEBUG` | `true` | Controls Flask development-server debug mode only when running `python run.py` directly. Gunicorn's `run:app` import does not execute that startup branch. |
| `GUNICORN_BIND` | `127.0.0.1:5000` | Gunicorn listen address. |
| `GUNICORN_WORKERS` | `1` | Number of Gunicorn workers. Login-failure counters are process-local, so the default is one worker. |
| `FORWARDED_ALLOW_IPS` | `127.0.0.1,::1,172.16.0.0/12` | Proxy source addresses from which Gunicorn accepts forwarded headers. Trust only the network containing the actual proxy. |
| `TZ` | Forced to `Asia/Shanghai` when the Gunicorn configuration starts | This value is assigned by `gunicorn.conf.py`; it is not a configurable timezone option in this project. |

The following are source-code constants, not environment variables: the per-request size limit is `2000 * 1024 * 1024` bytes; administrator login is limited to 5 failed attempts per IP in a 90,000-second window (25 hours); the admin session lasts 1 hour. Session cookies use `HttpOnly` and `SameSite=Lax`.

### License and copyright

The **source code** of this project is licensed under the [MIT License](./LICENSE), copyright Acmida, 2026. This license does not cover the response-code images in `app/static/images/response-codes/`; those images remain subject to their author's proprietary terms. See [`LICENSE.txt`](./app/static/images/response-codes/LICENSE.txt) and [`CREDITS.md`](./CREDITS.md) for the applicable terms and attribution.
