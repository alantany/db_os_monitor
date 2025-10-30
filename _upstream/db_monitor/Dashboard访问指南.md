# Dashboard 访问指南

## 🎉 Dashboard 已就绪！

### 主要访问地址

1. **Dashboard 首页**（推荐）
   - 地址：http://localhost:8000/
   - 功能：现代化监控面板，实时展示 MySQL/Redis/Linux 监控数据
   - 特点：自动刷新、响应式设计、卡片式布局

2. **Admin 管理后台**
   - 地址：http://localhost:8000/admin/
   - 用户名：`admin`
   - 密码：`111111`
   - 功能：完整的资产管理、用户管理、任务配置

## Dashboard 功能概览

### 1. MySQL 监控
- 实例列表：查看所有 MySQL 实例信息
- 实时统计：QPS、TPS、连接数、慢查询等核心指标
- 状态监控：在线/离线状态一目了然

### 2. Redis 监控
- 实例列表：Redis 服务器信息
- 基本指标：内存使用、连接数等

### 3. Linux 监控
- 主机列表：服务器资产信息
- 系统指标：CPU、内存、磁盘等

### 4. 资产管理
- 快速跳转到 Admin 后台
- 管理各类实例配置

## 使用流程

### 第一步：添加监控实例

访问 Admin 后台添加要监控的资源：

1. **添加 MySQL 实例**
   - 地址：http://localhost:8000/admin/assets/mysqllist/
   - 点击「增加 Mysql list」
   - 填写：主机、端口、用户名、密码、实例名称等
   - 保存

2. **添加 Redis 实例**
   - 地址：http://localhost:8000/admin/assets/redislist/
   - 填写 Redis 连接信息

3. **添加 Linux 主机**
   - 地址：http://localhost:8000/admin/assets/linuxlist/
   - 填写主机 IP、SSH 用户名、密码等

### 第二步：配置采集任务

访问 Celery Beat 任务配置：

- 地址：http://localhost:8000/admin/django_celery_beat/periodictask/
- 查看/启用预设的采集任务
- 调整采集频率（默认每 5 分钟）

### 第三步：查看监控数据

返回 Dashboard 首页：

- 地址：http://localhost:8000/
- 切换不同的监控模块
- 数据每 30 秒自动刷新
- 点击右下角「↻」按钮手动刷新

## API 端点（供前端开发使用）

### 资产管理 API

```
GET /assets/api/mysql          # MySQL 实例列表
GET /assets/api/mysql/<id>     # MySQL 实例详情
GET /assets/api/redis          # Redis 实例列表
GET /assets/api/linux          # Linux 主机列表
```

### MySQL 监控 API

```
GET /mysql/api/mysql-stat-list # MySQL 统计列表
GET /mysql/api/mysql-stat      # MySQL 统计数据
GET /mysql/api/mysql-stat-his  # MySQL 历史统计
GET /mysql/api/mysql-slowquery # 慢查询列表
```

### Redis 监控 API

```
GET /rds/api/redis-stat        # Redis 统计数据
```

### Linux 监控 API

```
GET /linux/api/linux-stat      # Linux 统计数据
```

## 常见问题

### Q1: Dashboard 显示「暂无数据」

**原因**：还没有添加监控实例

**解决**：
1. 访问 http://localhost:8000/admin/
2. 进入对应的资产管理页面
3. 添加至少一个实例

### Q2: 添加实例后仍然没有统计数据

**原因**：Celery 采集任务尚未执行

**解决**：
1. 检查 Celery 是否运行：`ps aux | grep celery`
2. 手动触发采集（在 Admin 后台执行任务）
3. 等待下一个采集周期（默认 5 分钟）

### Q3: 如何查看采集日志

**日志位置**：
- Celery Worker：`logs/celery-worker.log`
- Celery Beat：`logs/celery-beat.log`
- Django：`logs/django-runserver.log`

**查看命令**：
```bash
tail -f logs/celery-worker.log
```

### Q4: 如何修改采集频率

1. 访问：http://localhost:8000/admin/django_celery_beat/periodictask/
2. 点击要修改的任务
3. 修改「Crontab」或「Interval」配置
4. 保存（自动生效）

## 技术栈说明

### 当前 Dashboard

- **前端**：原生 HTML + CSS + JavaScript
- **后端**：Django REST Framework
- **优点**：轻量、无需编译、开箱即用
- **适用**：快速查看监控数据、日常运维

### 完整前端（可选）

如需完整的 Vue.js 前端项目（图表、权限、高级功能）：

```bash
# 克隆前端项目
git clone https://github.com/gumengkai/db_monitor_vue

# 安装依赖
cd db_monitor_vue
npm install

# 配置后端 API 地址（.env 或 config.js）
VUE_APP_API_URL=http://localhost:8000

# 启动开发服务器
npm run serve
```

访问：http://localhost:8080

## 下一步建议

1. **添加真实监控实例**：在 Admin 中录入生产环境的数据库信息
2. **配置告警**：设置阈值触发邮件告警
3. **启用 Oracle 支持**：按照 `运行状态.md` 安装 cx_Oracle
4. **定制 Dashboard**：修改 `templates/dashboard.html` 满足个性化需求

## 停止与重启

### 停止服务

```bash
# 停止 Django
ps aux | grep "[r]unserver" | awk '{print $2}' | xargs kill

# 停止 Celery
kill $(cat logs/celery-worker.pid)
kill $(cat logs/celery-beat.pid)

# 停止 Docker
docker-compose down
```

### 重启服务

```bash
# 启动 Docker
docker-compose up -d

# 启动 Django
cd /Users/huaiyuan/Library/Mobile\ Documents/com~apple~CloudDocs/Tan工作资料/Oracle公司/PPT/cursor/db_monitor/_upstream/db_monitor
source .venv/bin/activate
export DJANGO_SETTINGS_MODULE=db_monitor.settings_docker
nohup python manage.py runserver 0.0.0.0:8000 > logs/django-runserver.log 2>&1 &

# 启动 Celery
celery -A db_monitor worker -l info --detach --pidfile=logs/celery-worker.pid --logfile=logs/celery-worker.log
celery -A db_monitor beat -l info --detach --pidfile=logs/celery-beat.pid --logfile=logs/celery-beat.log
```

---

**祝使用愉快！** 🚀

如有问题，请查看：
- `运行状态.md`：服务状态与技术细节
- `docs/操作手册.md`：完整运维手册
- `docs/产品说明.md`：产品架构说明

