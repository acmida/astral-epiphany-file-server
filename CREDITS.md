# 致谢与第三方组件 · Credits

[简体中文](#简体中文) | [繁體粵語](#繁體粵語) | [English](#english)

## 简体中文

### 美术与静态资源

- **响应码图片**：感谢 [SAWARATSUKI/KawaiiLogos](https://github.com/SAWARATSUKI/KawaiiLogos) 作者 Sawaratsuki。当前使用范围为 `app/static/images/response-codes/403.webp`、`404.webp`、`418.webp`、`500.webp` 和 `503.webp`。这些图片不受本仓库主代码开源协议约束，仍适用原作者条款；请先阅读 [`app/static/images/response-codes/LICENSE.txt`](./app/static/images/response-codes/LICENSE.txt) 及[原仓库 README](https://github.com/SAWARATSUKI/KawaiiLogos)。这些作品不是相关服务或组织的官方标志。
- **网站图标**：`app/static/favicon.ico` 由项目作者 Acmida 自制。

### 核心开源依赖

以下组件来自项目的直接依赖或 Flask 的运行依赖。协议名称以各组件发布的许可为准。

| 组件 | 本项目中的用途/依赖关系 | 协议 | 官方仓库 |
| --- | --- | --- | --- |
| Flask | Web 框架；直接依赖，版本 `3.1.3` | BSD-3-Clause | [pallets/flask](https://github.com/pallets/flask) |
| Werkzeug | WSGI 工具及请求/响应组件；直接依赖，版本 `3.1.9` | BSD-3-Clause | [pallets/werkzeug](https://github.com/pallets/werkzeug) |
| Jinja2 | Flask 模板引擎依赖 | BSD-3-Clause | [pallets/jinja](https://github.com/pallets/jinja) |
| Click | Flask 命令行工具依赖 | BSD-3-Clause | [pallets/click](https://github.com/pallets/click) |
| ItsDangerous | Flask 安全签名依赖 | BSD-3-Clause | [pallets/itsdangerous](https://github.com/pallets/itsdangerous) |
| MarkupSafe | Jinja2 字符串安全处理依赖 | BSD-3-Clause | [pallets/markupsafe](https://github.com/pallets/markupsafe) |
| Blinker | Flask 信号依赖 | MIT | [pallets-eco/blinker](https://github.com/pallets-eco/blinker) |
| Gunicorn | Linux/非 Windows 生产环境的 WSGI 服务器；条件依赖，要求 `>=24.1.0` | MIT | [benoitc/gunicorn](https://github.com/benoitc/gunicorn) |

## 繁體粵語

### 美術同靜態資源

- **響應碼圖片**：感謝 [SAWARATSUKI/KawaiiLogos](https://github.com/SAWARATSUKI/KawaiiLogos) 同作者 Sawaratsuki。本站使用範圍包括 `app/static/images/response-codes/403.webp`、`404.webp`、`418.webp`、`500.webp` 同 `503.webp`。呢啲圖片唔受本倉庫主程式開源協議約束，仍然適用原作者條款；請先閱讀 [`app/static/images/response-codes/LICENSE.txt`](./app/static/images/response-codes/LICENSE.txt) 同[原倉庫 README](https://github.com/SAWARATSUKI/KawaiiLogos)。圖片唔係相關服務或組織嘅官方標誌。
- **網站圖示**：`app/static/favicon.ico` 由專案作者 Acmida 自行製作。

### 核心開源依賴

以下組件屬於專案直接依賴，或者係 Flask 嘅執行依賴。協議名稱以各組件發布嘅授權為準。

| 組件 | 本專案用途／依賴關係 | 協議 | 官方倉庫 |
| --- | --- | --- | --- |
| Flask | Web 框架；直接依賴，版本 `3.1.3` | BSD-3-Clause | [pallets/flask](https://github.com/pallets/flask) |
| Werkzeug | WSGI 工具及請求／回應組件；直接依賴，版本 `3.1.9` | BSD-3-Clause | [pallets/werkzeug](https://github.com/pallets/werkzeug) |
| Jinja2 | Flask 模板引擎依賴 | BSD-3-Clause | [pallets/jinja](https://github.com/pallets/jinja) |
| Click | Flask 命令列工具依賴 | BSD-3-Clause | [pallets/click](https://github.com/pallets/click) |
| ItsDangerous | Flask 安全簽署依賴 | BSD-3-Clause | [pallets/itsdangerous](https://github.com/pallets/itsdangerous) |
| MarkupSafe | Jinja2 字串安全處理依賴 | BSD-3-Clause | [pallets/markupsafe](https://github.com/pallets/markupsafe) |
| Blinker | Flask 訊號依賴 | MIT | [pallets-eco/blinker](https://github.com/pallets-eco/blinker) |
| Gunicorn | Linux／非 Windows 正式環境使用嘅 WSGI 伺服器；條件依賴，要求 `>=24.1.0` | MIT | [benoitc/gunicorn](https://github.com/benoitc/gunicorn) |

## English

### Artwork and static assets

- **Response-code images:** Thanks to Sawaratsuki and [SAWARATSUKI/KawaiiLogos](https://github.com/SAWARATSUKI/KawaiiLogos). The files used are `app/static/images/response-codes/403.webp`, `404.webp`, `418.webp`, `500.webp`, and `503.webp`. These images are outside the license for this repository's main source code and remain subject to the author's terms. See [`app/static/images/response-codes/LICENSE.txt`](./app/static/images/response-codes/LICENSE.txt) and the [upstream README](https://github.com/SAWARATSUKI/KawaiiLogos). They are not official logos of the referenced services or organizations.
- **Site icon:** `app/static/favicon.ico` was created by the project author, Acmida.

### Core open-source dependencies

The components below are direct project dependencies or runtime dependencies of Flask. License identifiers refer to the licenses published by their respective projects.

| Component | Use/dependency relationship in this project | License | Official repository |
| --- | --- | --- | --- |
| Flask | Web framework; direct dependency, version `3.1.3` | BSD-3-Clause | [pallets/flask](https://github.com/pallets/flask) |
| Werkzeug | WSGI utilities and request/response components; direct dependency, version `3.1.9` | BSD-3-Clause | [pallets/werkzeug](https://github.com/pallets/werkzeug) |
| Jinja2 | Flask template-engine dependency | BSD-3-Clause | [pallets/jinja](https://github.com/pallets/jinja) |
| Click | Flask command-line dependency | BSD-3-Clause | [pallets/click](https://github.com/pallets/click) |
| ItsDangerous | Flask signing dependency | BSD-3-Clause | [pallets/itsdangerous](https://github.com/pallets/itsdangerous) |
| MarkupSafe | Jinja2 string-safety dependency | BSD-3-Clause | [pallets/markupsafe](https://github.com/pallets/markupsafe) |
| Blinker | Flask signals dependency | MIT | [pallets-eco/blinker](https://github.com/pallets-eco/blinker) |
| Gunicorn | WSGI server for Linux/non-Windows production; conditional dependency, version `>=24.1.0` | MIT | [benoitc/gunicorn](https://github.com/benoitc/gunicorn) |
