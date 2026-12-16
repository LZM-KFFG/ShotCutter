# AGENTS.md

给 AI 编码代理（Claude Code / Codex / Cursor / Copilot 等）的项目说明。人类读者请看 [README](README.md)；从零安装见 [docs/INSTALL.md](docs/INSTALL.md)。

## 这是什么

Windows 本机的短视频出片工具，浏览器就是界面（`http://127.0.0.1:8777`）。一条链路：

```
素材 → PySceneDetect 切镜头 → VSR 擦硬字幕 → video2x 超分补帧
     → faster-whisper 转写口播 → 挑句/写稿 → 分镜对齐 → ffmpeg 合成 + 成片体检
```

后端是 Python 标准库 `http.server`（没有 Flask/FastAPI），前端是原生 HTML/CSS/JS（没有构建步骤、没有 npm）。

## 硬约束（违反会直接出错）

1. **只用项目虚拟环境的解释器**：`.venv\Scripts\python.exe`（Windows）。
   系统 Python 跑 `app.py` 会报「没装 faster-whisper」——依赖只装在 `.venv` 里。
2. **不要动 `_work/`，也不要提交它**。这是运行时数据：素材池 `_work/pipe/pool.json`、项目 `projects/`、成片 `out/`、ASR 缓存 `asr/`、日志。`_work/` 和 `pipeline.json`（含本机路径/模型路径）都在 `.gitignore` 里。
3. **自动挑素材必须带范围**。素材池是全局的，几个商品混在一起；出片只允许用项目/脚本记录的目录：
   - `pipe.scope_items(items, folders)`：按目录过滤；
   - `pipe.script_scope(script, project, extra)`：取这条脚本的素材范围（脚本 → 项目 → 兜底目录 → 反推）；
   - `pipe.align()` / `pipe.swap_clip()` / `director.director_worker()` 内部已经守范围。
   新增任何「自动从池子里挑素材」的逻辑，必须复用这几个，**不要在范围为空时退回整个池子**——那是历史上「柿饼素材混进腰果片子」的根因。
4. **素材池写入有保护**。`pipeline._pool_save()` 遇到「非空池被写空」会抛错并记 `_work/pipe/pool-guard.log`；真要清空走 `pool_clear()`（内部 `allow_empty=True`）。不要绕过它。
5. **子进程输出用 `app._decode_line()` 解码**。Windows 控制台/工具输出常是 GBK，直接 `utf-8` 解会乱码。
6. **前端没有构建**。改 `web/*.html` 直接刷新即生效；不要引入 npm、打包器、CDN 依赖（离线可用是卖点）。
7. **不要写死本机路径、模型路径、密钥**。配置走 `pipeline.json`（首次保存设置时生成）或环境变量。

## 目录与职责

| 路径 | 职责 |
|---|---|
| `app.py` | HTTP 服务、全部接口（`do_GET` / `do_POST` 里按 `u.path` 分发）、静态文件、任务队列 `JOBS`、文件选择框、退出 |
| `pipeline.py` | 素材池、切片/导出、分镜 `align/swap_clip`、字幕 ASS、渲染合成、BGM、打包、去重、打标、本地模型管理 |
| `director.py` | 一键出片导演：素材体检分流（口播/空镜）→ 转写 → 挑句 → 时间轴 → 画面匹配 → 生成脚本 |
| `qc.py` | 成片体检规则（黑边、字幕超宽、静音段、音量、首尾黑场、码率） |
| `vsr_runner.py` | 字幕去除工具（VSR）的命令行封装 |
| `launch.py` / `launcher.py` | 启动入口（找端口、开浏览器）/ 打包成 exe 的桌面启动器 |
| `pack.py` | 打包脚本（便携版 `--exe` / 免安装版 `--only-embed`） |
| `web/` | `home` 首页、`index` 切割器、`sub` 字幕去除、`hd` 超分、`one` 一键出片、`pipe` 成片流水线 |
| `tests/test_scope.py` | 素材范围隔离的回归测试（唯一测试文件） |

运行时目录（`_work/pipe/`）：`pool.json` 素材池、`projects/` 项目、`out/` 成片、`asr/` 转写缓存、`desub/` 去字幕记录、`zip/` 打包临时。

## 跑起来

```bat
install.bat                        :: 建 .venv + 装 requirements（首次 3~8 分钟）
start.bat                          :: 前台启动，浏览器开 127.0.0.1:8777
.venv\Scripts\python.exe app.py 8777 --no-browser   :: 等价的手工启动（调试用这个）
```

端口被占用会自动往后顺延，实际端口看控制台。`serve.bat` 是后台启动版（跑 `launch.py`）。

ffmpeg 查找顺序：`.venv\Scripts\ffmpeg.exe` → `tools\ffmpeg.exe` → 项目根目录 → PATH。

## 部署 / 交付给别的电脑（Agent 专用）

没有数据库、没有 Docker、没有前端构建、没有守护进程。整个"部署"就是一个 Windows 进程监听
`127.0.0.1:8777`（被占用自动往后顺延），浏览器是界面。只有两种场景：**本机更新**、**打包拷去新机器**。

### 1. 本机更新（最常见）

```bat
git pull
.venv\Scripts\python.exe -m pip install -r requirements.txt   :: 只有 requirements.txt 变了才需要
```

- 改了后端（`app.py` / `pipeline.py` / `director.py` / `qc.py` / `vsr_runner.py`）**必须重启服务才生效**：
  `serve.bat` 起后台版，退出用网网页页脚「退出服务」或 `ShotCutter.exe --stop`，再 `start.bat` / `serve.bat`。
- 只改 `web/*.html` 不用重启，浏览器 **Ctrl+F5 硬刷新**即可（静态文件有缓存）。
- 重启前先确认没任务在跑（页面进度条，或 `curl -s http://127.0.0.1:8777/api/sub/status`、`/api/hd/status`）。
  `/api/shutdown` 在忙时会返回 400 拒绝退出；别为了重启把用户正在跑的渲染/去字幕掐掉。
- 对外报告里不要写「服务已重启生效」除非你真的重启过并验证了 `/api/health`。

### 2. 打包（在新机器上部署）

只在本机执行（需已有 `.venv`，且 `wheels/` 存在）。产物全在 `dist/`（**不入库**）：

| 命令 | 产物 | 目标机器要求 |
|---|---|---|
| `.venv\Scripts\python.exe pack.py` | `dist\ShotCutter-portable`（约 1.5GB：代码 + `wheels/` 离线依赖 + `安装.bat`） | Python 3.10~3.13，离线装依赖约 1 分钟 |
| 追加 `--zip` | 再压成 zip | 同上 |
| 追加 `--refresh` | 重新下 wheel | 只有 requirements 变了才用 |
| 追加 `--exe` | 附带单文件 `ShotCutter.exe` 启动器（后台起服务 + 开浏览器） | 同上 |
| `--only-embed`（或 `--embed`） | `dist\ShotCutter-免安装`（约 2.6GB：内嵌 Python 3.13.14 + site-packages + ffmpeg） | 什么都不用装，双击 `ShotCutter.exe` / `启动.bat` |

打包前必查（按顺序）：

1. `.venv\Scripts\python.exe tests\test_scope.py` 全绿。
2. **新增/改名了根目录代码文件 → 更新 `pack.py` 的 `CODE_FILES` / `CODE_DIRS`**，否则包里没有它，新机器装完直接 ImportError。`tests/` 不进包。
3. 代码里没有写死本机路径/密钥（配置只走 `pipeline.json`；包里那份是干净默认值）。
4. **不要把 `.venv/` 拷进包**：`pyvenv.cfg` 绑死本机的 base Python 路径，换机器必炸。包里的 `安装.bat` / `setup_env.py` 现场重建。之前有人把 nvidia DLL 拷进 `.venv\Scripts` 白占 2.3GB 也没用——正确做法是 `director._add_cuda_dll_dirs()` 往 PATH 里加。
5. `dist/`、`_work/`、`pipeline.json`、`__pycache__/` 不要提交。
6. 打包在受限沙箱里可能被拦（`rmtree` 删大量文件）；`pack.py` 在这台机器上由用户自己跑，Agent 只改脚本、不要让用户重装环境。

新机器怎么装（写进交接说明时照抄）：

```bat
:: 便携版：解压 → 双击 安装.bat（离线装依赖）→ 双击 启动.bat（或 ShotCutter.exe）
:: 免安装版：解压 → 双击 ShotCutter.exe（或 启动.bat），不装 Python
```

外置引擎不进包，由目标机器自己放好并在 `pipeline.json` 指路径：

| 引擎 | 默认/查找位置 | 配置项 |
|---|---|---|
| ffmpeg | `.venv\Scripts\ffmpeg.exe` → `tools\ffmpeg.exe` → 根目录 → PATH | — |
| 视频变高清（video2x/VideoUpscaler） | `D:\VideoUpscaler`，否则 `tools\VideoUpscaler` | `upscale.root` |
| 字幕去除（VSR 1.4.0） | `D:\Tools\VSR140` | `desub.root` |

### 3. 部署后验收（在目标机器上做，不能只看进程起来了）

```bat
curl -s http://127.0.0.1:8777/api/health              :: 要 ok:true
curl -s -o NUL -w "%{http_code}" http://127.0.0.1:8777/api/health   :: 200
:: 六个页面都要 200：/  /cutter  /sub  /hd  /one  /pipeline
curl -s "http://127.0.0.1:8777/api/sub/frame?path=<一条真实视频>&t=1" -o t.jpg   :: 抽帧出图
curl -s http://127.0.0.1:8777/api/sub/info              :: gpu 字段（有 N 卡应带型号）
```

然后拿 10 秒以内的片子把「字幕去除」或「一键出片」真跑通一条。**接口 200 不等于能干活**——历史事故都是
接口通但解释器/引擎路径不对（系统 Python 没装 faster-whisper、VSR 缺 `QPT_MODE=Running`、外置引擎不在），
真跑一条才算验收。

### 4. 服务怎么起停

- 前台：`start.bat`（= `.venv\Scripts\python.exe app.py`）；调试：`.venv\Scripts\python.exe app.py 8777 --no-browser`。
- 后台常驻：`serve.bat`（= `launch.py`，`DETACHED_PROCESS`，关终端不死）。端口已被占视为已在运行，直接退出。
- 退出：网页页脚「退出服务」（`GET /api/shutdown`，仅 127.0.0.1 且无任务在跑）、或 `ShotCutter.exe --stop`。
- `launcher.py` 的 `--headless`（不开浏览器，自测用）、`--stop` 保留；沙箱里 `CREATE_BREAKAWAY_FROM_JOB` 会报
  WinError 5，里面已有三级 flags 回退，别删。

### 5. 部署红线

- 只监听 `127.0.0.1`，没有登录/鉴权体系。要暴露到局域网或公网，**先加鉴权**；禁止直接 `--host 0.0.0.0` 或拿 frp 内网穿透裸奔。
- AGPL-3.0：对外分发任何二进制/安装包，必须随包带上 `LICENSE` 并提供源码获取方式（`pack.py` 已带 `LICENSE`/`CLA.md`/`AGENTS.md`，改打包清单时别弄丢）。外部 PR 先签 [CLA](CLA.md)。
- 不碰用户运行时数据：`_work/`（素材池/项目/成片/ASR 缓存）、`pipeline.json` 里的本机路径。部署/更新过程中不需要也不应该删它们。

### 6. 换机器 / 给别人用：本地模型和显卡不是必须的

**本地大模型（llama.cpp gguf 或任何 OpenAI 兼容 API）是纯可选项**，不配也能用全部功能，只有两处降级：

| 功能 | 没配大模型时 | 已配大模型时 |
|---|---|---|
| 写脚本 / 挑句 / 补句（`gen_scripts` / `director`） | 走 `template_script` 模板，能出片；文案质量一般 | 大模型生成 |
| 素材打标（`tag_worker`） | 只算视觉特征（亮度/饱和/暖色/细节/动态），无语义标签 | 另加画面语义标签（需视觉模型） |
| 其余全部（切割、转写、对齐、字幕、BGM、合成、体检、去字幕、超分、去重、打包） | 不受影响 | 不受影响 |

配置入口：设置里的接口地址（本地 llama.cpp / Ollama / LM Studio 或云端 Key）留空即可；状态看
`/api/pipe/llm/status`（或页面芯片「无模型 · 脚本走模板」）。`llm_ready(cfg)` 为 False 时上面两处自动回落，**不要**让它们变成硬报错。

**显卡不一样时各功能的真实依赖**：

| 功能 | NVIDIA | AMD / Intel / 无独显 | 代码位置 |
|---|---|---|---|
| 转写 faster-whisper | 可选 `director.asr_device=cuda`（快约 4 倍） | 默认 `cpu` 就能跑，只是慢；cuda 失败自动回落 cpu | `director.transcribe_file` |
| 字幕去除 VSR | `CUDAExecutionProvider`（GPU） | 走 `CPUExecutionProvider`，能跑、慢很多；页面会显示 CPU | VSR `hardware_accelerator` |
| 视频变高清 video2x | `hevc_nvenc` / `h264_nvenc` 硬编 | 需要 Vulkan 驱动；编码器必须软编（`libx264`/`libx265`）——页面会按 `video2x -l` 列出的 GPU 自动切到 `libx264` 并提示；强行选 nvenc 会报错并提示改软编 | `web/hd.html` init、`app.hd_worker` |
| 切割 / 打标特征 / 对齐 / 字幕 / 合成 / 体检 / 去重 | CPU | CPU | 无显卡依赖 |

所以给别人部署时：**不要求有本地模型、不要求是 N 卡**；唯一要记住的是非 N 卡上超分页面会自动用软编，慢但能跑。

## 改代码的常见动作

**加一个页面**：`web/xxx.html` → `app.py` 的 `do_GET` 加 `elif u.path in ("/xxx", "/xxx.html")` → 首页 `web/home.html` 加入口。

**加一个接口**：GET 写在 `do_GET`，参数从 `q`（`parse_qs`）取；POST 写在 `do_POST`，参数从 `payload`（已解析的 JSON）取，返回统一用 `self._json({...})`，出错用 `self._json({"error": "..."}, 400)`。长任务用 `new_job(kind, total)` + `threading.Thread(target=_run_job, ...)`，前端用 `pollJob` 轮询 `/api/job?id=`。

**改分镜挑片**：只改 `pipeline.align()` 里的评分 `_score()` / 候选 `_candidates()`，或者 `_scope_*` 相关函数。改完跑 `tests/test_scope.py`，并注意 `align()` 的 `used` 参数是批量渲染跨版本共享的「已用素材」计数（保证几条片子不重复用同一批镜头）。

**改安全/权限**：这个服务只监听 `127.0.0.1`，没有登录体系（单人本机工具）。如果要暴露到局域网，必须先自己做鉴权，不要直接把 `--host 0.0.0.0` 打开。

## 测试

```bat
.venv\Scripts\python.exe tests\test_scope.py
```

覆盖：脚本范围优先、换镜头不越界、无范围时报错、老项目按品名猜范围、无效目录不退回全池、同一脚本多版本不能同一批镜头。

改 `pipeline.py` / `director.py` 的分镜、素材池、范围相关逻辑后**必须跑这个**。其它模块没有自动化测试，改了要手点对应页面。

## 提交约定

- commit message 用 `fix:` / `feat:` / `docs:` / `refactor:` + 中文描述，说清「原来什么问题 → 现在怎么做」
- 不提交 `_work/`、`pipeline.json`、`dist/`、`__pycache__/`
- 代码里注释用中文，解释「为什么」而不是「做什么」

## 许可证与贡献

AGPL-3.0。项目保留商业双许可的可能，因此**外部代码 PR 必须先签署 [CLA](CLA.md)**，未签署的 PR 不会合并；Issue 和 bug 反馈不受限制。
