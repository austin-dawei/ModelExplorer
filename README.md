# Model Explorer

一个可配置的本地模型分析项目入口。门户会自动启动每个子项目，并通过独立 URL 前缀代理其网页和 API。

## 启动

```bash
python3 server.py
```

访问 `http://127.0.0.1:8080`。退出门户时，它启动的子项目服务也会一同退出。

可选参数：

```bash
python3 server.py --host 0.0.0.0 --port 8080
python3 server.py --no-start  # 子项目服务已经单独运行时使用
```

## 添加项目

编辑 `projects.json`，在 `projects` 数组中增加一项。必填字段为：

- `id`：URL 中使用的唯一英文标识
- `name`、`description`：入口卡片文案
- `path`：项目目录
- `command`：启动命令（参数数组）
- `upstream`：该命令监听的本地地址，端口不能与其他项目重复

`subtitle`、`accent`（`violet` 或 `cyan`）、`tags` 用于控制卡片展示。被接入的项目应通过 HTTP 提供网页；门户会将 JavaScript 中以 `/api/` 开头的请求改写到该项目自己的代理路径。
