# Docker 学习笔记（2026-11-28）

> 主线：项目① `wordfreq` FastAPI 服务的容器化验收。只学够用的一层，不学 compose / k8s / 镜像优化。bind mount 本轮跳过。

## 1. 为什么学 Docker

- **环境复现**：代码在这个环境能跑，换机器也能跑，不靠“我电脑上是好的”。
- **服务交付**：模型/接口打成镜像，别人 `docker run` 就能用，不用装一堆 Python 包。
- **ML/AI 意义**：训练、推理、服务部署都越来越容器化；至少要看懂 Dockerfile、能 build/run。
- **本轮范围**：Dockerfile → build → run → 端口 → 日志 → exec → 镜像层 → 重建。够用即停。

## 2. 核心对象

| 概念 | 是什么 | 类比 |
| --- | --- | --- |
| Dockerfile | 文本配方，写明怎么做镜像 | 菜谱 |
| 镜像 image | 静态只读成品，含代码+依赖+环境 | 做好的菜/安装包 |
| 容器 container | 镜像跑起来的实例，有独立可写层 | 端到面前的一盘菜 |
| 构建上下文 context | `docker build` 最后那个路径，Docker 从这里拿 Dockerfile 和 COPY 的文件 | 厨房和原料区 |

关键关系：

```text
~/wordfreq（源文件/上下文） --build--> wordfreq 镜像 --run--> 容器
```

`~/wordfreq` 是原料，镜像是成品。build 完成后删掉文件夹不影响镜像；但改代码要重新 build。

## 3. 项目文件各自的作用

| 文件 | 作用 |
| --- | --- |
| `main.py` | FastAPI 服务本体，定义 `app = FastAPI()` 和端点 |
| `freq.py` | `wordfreq(text) -> dict` 词频函数，被 main 调用 |
| `test_main.py` | 端点测试，本机 4 passed |
| `README.md` | 启动方式和接口说明 |
| `requirements.txt` | 依赖清单+固定版本，镜像里 `pip install -r` 用 |
| `Dockerfile` | 构建镜像的配方 |

## 4. Dockerfile 逐行

```dockerfile
FROM python:3.10-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY main.py freq.py test_main.py ./
EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

| 行 | 意思 | 为什么 |
| --- | --- | --- |
| `FROM python:3.10-slim` | 以官方 Python 3.10 精简镜像为基础 | 代码是 Python；slim 更小 |
| `WORKDIR /app` | 设镜像内工作目录为 `/app` | 后续命令路径统一；`/app` 只是约定，app=application，可换成 `/myname` |
| `COPY requirements.txt .` | 先单独拷依赖清单 | 让依赖层能命中缓存，代码变动不会触发重装依赖 |
| `RUN pip install --no-cache-dir -r requirements.txt` | 构建时安装依赖 | 依赖进镜像，别人拿到就能跑；不保留 pip 缓存以减小镜像 |
| `COPY main.py freq.py test_main.py ./` | 把代码拷进 `/app` | 放在依赖之后，改代码只重跑这一层 |
| `EXPOSE 8000` | 声明服务端口 | 只是文档，真正监听由下一行决定 |
| `CMD ["uvicorn", ...]` | 容器启动默认命令 | 启动 FastAPI 服务 |

### `WORKDIR /app` 为什么是这个

- 不是规定，只是容器里 app=application 的常见约定。可写 `/myname`、`/code`。
- 开头 `/` 表示绝对路径；`app/` 是相对路径，会受上一个 `WORKDIR` 影响，容易乱。
- `/app` 和 `/app/` 一样，结尾斜杠不重要。
- 只要 `COPY` 和 `CMD` 跟它一致，起什么名字都行。

### `CMD` 怎么读

```text
uvicorn main:app --host 0.0.0.0 --port 8000
```

- `uvicorn`：真正监听端口、接请求的 ASGI 服务器；FastAPI 只是框架。
- `main:app`：从 `main.py` 里找变量 `app`（即 `app = FastAPI()`）。
- `--host 0.0.0.0`：监听容器内所有网卡。写 `127.0.0.1` 时外部映射进不来。
- `--port 8000`：容器内监听端口，对应 `-p` 右边的 8000。
- 数组写法是 exec form，不经过 shell，信号传递更干净。
- `docker run IMAGE 其他命令` 会覆盖默认 CMD。

## 5. `requirements.txt` 哪来的

- 不是从代码自动推导的真相，而是“环境里实际装了什么版本”的导出。
- 小项目手写并固定版本，例如 `fastapi==0.162.5`。
- 大项目用干净 venv + `pip freeze > requirements.txt`，或 lock 文件；不用一个一个看 py 文件。
- 已核实工具 `pipreqs`（GitHub `bndr/pipreqs`）可扫描 import 生成清单，但会猜版本、可能误报。
- 本项目的五行：`fastapi`、`uvicorn`、`pydantic`、`httpx`、`pytest`，版本来自本机 `conda test` 实测。

## 6. 常用命令

| 命令 | 作用 |
| --- | --- |
| `docker build -t wordfreq .` | 用当前目录作上下文构建镜像；`-t` 命名，`.` 是上下文 |
| `docker build -t name ./wordfreq` | 从 `~` 直接构建，等价；上下文是 `./wordfreq` |
| `docker images` | 列出本地镜像 |
| `docker run --rm -p 8000:8000 wordfreq` | 前台运行容器；`Ctrl+C` 停止 |
| `docker run -d --name wordfreq.api --rm -p 8009:8000 wordfreq` | 后台运行，固定名字 |
| `docker ps` | 看正在运行的容器 |
| `docker logs wordfreq.api` | 看容器日志，必须带容器名或 ID |
| `docker exec -it wordfreq.api bash` | 进入运行中的容器开 shell |
| `docker stop wordfreq.api` | 停止容器；有 `--rm` 则自动删除 |
| `docker cp wordfreq.api:/app/main.py ./main.py.from_container` | 从容器拷文件到 VM |
| `docker rmi wordfreq` | 删除镜像 |

### 参数约定

- `-` 短选项，如 `-p`（`--publish` 的短写）、`-d`、`-i`、`-t`。
- `--` 长选项，如 `--rm`、`--name`、`--help`。
- 短选项可合并：`-it` = `-i -t`；长选项不能。
- `-p 8000:8000` = 主机端口:容器端口。右边来自 CMD 的 `--port 8000`；左边是 VM 上自选的空闲端口。
- `-d` detach 后台运行；`--rm` 停止后自动删容器；`--name` 固定容器名。

## 7. 端口映射

```text
-p 8009:8000
     ↑    ↑
   主机  容器
```

- 容器网络隔离，里面监听 8000，VM 直接访问不到。
- `-p` 把 VM 的 8009 转到容器的 8000。
- 外部访问 `http://192.168.65.130:8009/docs`。
- `EXPOSE 8000` 只是声明，真正监听看 `CMD --port 8000`。
- 服务必须监听 `0.0.0.0`，否则映射进不来。

## 8. 镜像层与容器层

- 镜像是只读层；容器启动时在镜像上叠一层可写层。
- 在容器里改文件，改的是可写层，`docker cp` 能拷出来。
- `docker stop` + `--rm` 会删掉可写层，改动消失，镜像不受影响。
- 正路：改源文件 → `scp` → `docker build` → 新容器。

### 分层缓存实测

- 首次 build：68.2s，其中 `RUN pip install` 59.6s。
- 改一行代码后 rebuild：6.1s。
- `COPY requirements.txt` 和 `RUN pip install` 显示 `CACHED`，只重跑最后 `COPY main.py ...`。
- 所以依赖放前面、代码放后面，是为了让缓存生效。

## 9. 遇到的问题与解决

1. **`docker images` 报 `permission denied ... /var/run/docker.sock`**
   - 原因：`usermod -aG docker kk` 只对新登录会话生效，旧 SSH 会话组没更新。
   - 解决：退出重新 `ssh learn`，或当前会话 `newgrp docker`。

2. **`scp` 报 `local ... is not a regular file`**
   - 原因：源是目录，没加 `-r`，`scp` 当文件处理。
   - 解决：`scp -r 本地目录/. learn:~/wordfreq/`；`/.` 表示传目录里的内容，不套外层目录名。

3. **没 build 却已经有 `wordfreq` 镜像**
   - 原因：AI 之前在后台替用户 build 过。
   - 处理：按用户要求删掉镜像，由用户自己从零 build。

4. **AI 未经授权删除 Windows 文件**
   - 用户只授权删 VM 镜像，AI 擅自删了 Windows 上的 5 个文件和缓存。
   - 已按原内容恢复；以后增删改前必须列清单等确认。

5. **`docker logs` 报 `requires 1 argument`**
   - 原因：`logs` 必须指定容器。
   - 解决：`docker logs wordfreq.api`。

6. **容器里 `ps: command not found`**
   - 原因：`python:3.10-slim` 是精简镜像，没装 `procps`。
   - 解决：看 1 号进程用 `python -c "print(open('/proc/1/cmdline').read().replace(chr(0),' '))"`。

7. **聊天里出现 `@file: ... file not found` 警告**
   - 原因：聊天界面把终端输出里的 `@app.get(...)` 误当成文件引用。
   - 不是 Docker 或 Python 报错，终端里没有这个错误。

8. **端口冲突**
   - 试过 8000、8008、8009、8010。外部端口随便换没被占用的；右边容器端口保持 8000。

9. **容器里改的代码重启后没了**
   - 原因：改的是容器可写层，`--rm` 停止时随之删除，镜像没变。
   - 解决：改源文件后重新 build。

## 10. 验收证据

- `docker build -t wordfreq .`：`(10/10) FINISHED`，`naming to docker.io/library/wordfreq:latest`。
- `docker images`：`wordfreq:latest` 236MB。
- `docker ps`：`0.0.0.0:8009->8000/tcp`，`Up`。
- `docker logs`：`GET /docs`、`GET /openapi.json`、`POST /wordfreq` 全 200，来源 `192.168.65.1`。
- `docker exec`：`pwd` = `/app`，`ls` 看到源码，`cat main.py` 是镜像里的副本。
- 改 VM 源文件重新 build 后，`curl http://127.0.0.1:8009/` 返回 `{"message":"Hello Docker"}`。

## 11. 本轮跳过 / 以后再说

- bind mount：命令太长，当前不需要；以后嫌反复 build 慢再学。
- compose / k8s / 镜像优化 / volume：超出当前够用范围。

## 12. 下一步

项目①验收完成，回到主线项目②。
