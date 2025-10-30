# Docker 日志采集实现说明

## 问题背景

用户提出了一个非常好的问题：
> "我们就运行在当前的 mac 主机上，和 mysql 是一台机器，为什么还要打开 ssh 才能采集到 mysql 日志？直接登录到 docker 里面去采集可以吗？"

## 原有架构的问题

原系统设计是为**分布式环境**设计的：

```
监控平台（主机A）--SSH--> 被监控主机（主机B）--> 读取日志文件
```

**缺点**：
1. 需要在每台被监控主机上启用 SSH 服务
2. 需要配置 SSH 认证（密码或密钥）
3. 本地单机部署时，需要启用 macOS 的"远程登录"功能
4. 增加了不必要的复杂度和安全风险

但用户的场景是**单机部署**：

```
监控平台（macOS）--> Docker MySQL（同一台机器）
```

在这种场景下，SSH 确实是不必要的！

---

## 新的解决方案

### 架构优化

实现了**智能日志采集**机制：

```
优先：Docker 容器直接读取（本地部署）
  ↓ 失败
回退：SSH 连接读取（远程部署）
```

### 实现细节

#### 1. 创建 Docker 工具类（`utils/docker_utils.py`）

```python
def is_docker_mysql(mysql_params):
    """判断 MySQL 是否运行在本地 Docker 容器中"""
    # 检查 host 是 127.0.0.1 或 localhost
    # 检查容器 db_monitor_mysql 是否运行
    
def read_mysql_log_from_docker(mysql_params, log_path, seek=0):
    """从 Docker 容器读取日志文件"""
    # 特殊处理：stderr -> docker logs 命令
    # 普通文件：docker exec cat 命令
```

**关键技术**：
- 使用 `docker ps` 检测容器
- 使用 `docker logs` 读取标准输出/错误
- 使用 `docker exec cat` 读取文件
- 支持 `seek` 偏移量（只读取新增内容）

#### 2. 修改日志采集逻辑

**告警日志采集**（`check/mysql_logparser.py`）：

```python
def get_mysql_alert(tags,mysql_params,linux_params):
    # 优先尝试 Docker 方式
    alert_content, success = read_mysql_log_from_docker(...)
    
    # Docker 失败时回退到 SSH
    if not success and linux_params:
        linux_oper = LinuxBase(linux_params)
        alert_content = linux_oper.readfile(...)
```

**慢查询日志采集**（`check/mysql_slowqueryparse.py`）：

```python
def get_mysql_slowquery(tags,mysql_params,linux_params):
    # 同样的智能采集策略
    slowquery_content, success = read_mysql_slowquery_from_docker(...)
    
    if not success and linux_params:
        # 回退到 SSH
```

#### 3. 数据格式适配

原解析器期望的输入格式：

```python
# 迭代器返回 (字节行, 位置) 元组
for log_line, log_pos in log_stream:
    ...
```

Docker 读取返回的是纯文本字符串，需要适配：

```python
def content_to_stream(content, start_pos=0):
    """将字符串内容转换为 (行, 位置) 元组的迭代器"""
    pos = start_pos
    for line in content.splitlines(keepends=True):
        line_bytes = line.encode('utf-8')
        yield line_bytes, pos
        pos += len(line_bytes)
```

---

## 实现效果

### 采集日志（Celery Worker）

```
[2025-10-30 13:53:29,210: INFO] mysql:从 Docker 容器读取告警日志成功 (61 字节)
[2025-10-30 13:53:29,327: INFO] mysql:从 Docker 容器读取慢查询日志成功 (0 字节)
[2025-10-30 13:53:29,356: INFO] Task succeeded in 1.40s
```

### 数据库数据

```sql
-- 告警日志
SELECT COUNT(*) FROM alert_log WHERE tags='mysql';
-- 结果：13 条记录

-- MySQL 实例配置
SELECT alert_log, alert_log_seek, slowquery_log, slowquery_log_seek 
FROM mysql_list WHERE tags='mysql';
-- 结果：
-- alert_log: stderr (Docker 日志)
-- alert_log_seek: 7516 (已读取位置)
-- slowquery_log: /var/lib/mysql/9735ea620666-slow.log
-- slowquery_log_seek: 181 (已读取位置)
```

### 性能对比

| 方式 | 延迟 | 依赖 | 配置复杂度 |
|------|------|------|------------|
| **SSH** | 高（网络+认证） | SSH 服务 + 认证 | 复杂 |
| **Docker** | 低（本地命令） | Docker | 简单 |

---

## 优势

### 1. 零配置
- ✅ 不需要启用 SSH 服务
- ✅ 不需要配置 SSH 密码或密钥
- ✅ 不需要额外的网络端口

### 2. 更安全
- ✅ 不暴露 SSH 端口
- ✅ 不需要存储 SSH 密码
- ✅ 利用 Docker 的权限控制

### 3. 更快速
- ✅ 本地进程调用，无网络延迟
- ✅ 直接读取容器文件系统

### 4. 兼容性好
- ✅ 自动检测环境（Docker vs 远程）
- ✅ 失败时优雅降级到 SSH
- ✅ 支持多种部署模式

---

## 适用场景

### 场景 1：单机 Docker 部署（当前）
```
监控平台 → Docker MySQL（同一台机器）
方式：Docker 命令
状态：✅ 完美支持
```

### 场景 2：远程物理机部署
```
监控平台 → 远程 MySQL 服务器
方式：SSH 连接
状态：✅ 自动回退
```

### 场景 3：混合部署
```
监控平台 → 本地 Docker MySQL + 远程物理机 MySQL
方式：自动选择最优方式
状态：✅ 智能适配
```

---

## 技术细节

### Docker 容器日志特殊处理

MySQL 8.0 默认将错误日志输出到 `stderr`（Docker 标准错误）：

```sql
SHOW VARIABLES LIKE 'log_error';
-- 结果：stderr
```

解决方案：

```python
if log_path in ['stderr', '/dev/stderr', '']:
    # 使用 docker logs 命令读取
    cmd = ['docker', 'logs', container_name, '--tail', '1000']
    result = subprocess.run(cmd, ...)
    log_content = result.stderr + result.stdout
```

### 慢查询日志文件路径

慢查询日志默认路径：

```
/var/lib/mysql/{hostname}-slow.log
```

通过 SQL 查询获取：

```python
slowquery_log = Mysql_Do(mysql_params).get_para('slow_query_log_file')
# 结果：/var/lib/mysql/9735ea620666-slow.log
```

### Seek 位置管理

避免重复读取已处理的日志：

```python
# 第一次：从头读取
seek = 0
content, success = read_mysql_log_from_docker(..., seek=0)

# 解析后更新 seek
new_seek = old_seek + len(content.encode('utf-8'))

# 下次：只读取新增内容
content, success = read_mysql_log_from_docker(..., seek=new_seek)
```

---

## 文件变更清单

### 新增文件
1. **`utils/docker_utils.py`** - Docker 工具类
   - `is_docker_mysql()` - 检测 Docker MySQL
   - `read_mysql_log_from_docker()` - 读取告警日志
   - `read_mysql_slowquery_from_docker()` - 读取慢查询日志
   - `read_file_from_docker()` - 通用文件读取
   - `get_file_size_from_docker()` - 获取文件大小

### 修改文件
1. **`check/mysql_logparser.py`**
   - 添加 Docker 优先采集逻辑
   - 添加字符串到流的适配器
   - 优化异常处理

2. **`check/mysql_slowqueryparse.py`**
   - 添加 Docker 优先采集逻辑
   - 添加字符串到流的适配器
   - 优化异常处理

---

## 测试结果

### 功能测试

```bash
# 测试 Docker 工具类
cd _upstream/db_monitor
source .venv/bin/activate
python utils/docker_utils.py

# 输出：
# 是否 Docker MySQL: True
# 成功读取日志，长度: 7577
```

### 集成测试

```bash
# 启动 Celery Worker
celery -A db_monitor worker -l info

# 等待采集任务执行
# 查看日志：
tail -f logs/celery-worker.log

# 输出：
# [INFO] mysql:从 Docker 容器读取告警日志成功 (61 字节)
# [INFO] mysql:从 Docker 容器读取慢查询日志成功 (0 字节)
# [INFO] Task succeeded in 1.40s
```

### 数据验证

```sql
-- 验证告警日志
SELECT COUNT(*) FROM alert_log WHERE tags='mysql';
-- 结果：13 条

-- 验证日志配置
SELECT alert_log, alert_log_seek FROM mysql_list WHERE tags='mysql';
-- 结果：stderr, 7516
```

---

## 未来优化

### 1. 支持更多容器类型
- Docker Compose 服务
- Kubernetes Pods
- Podman 容器

### 2. 日志流式读取
- 实时日志流（`docker logs -f`）
- Websocket 推送到前端

### 3. 性能优化
- 并行读取多个日志文件
- 日志缓存机制

### 4. 错误处理增强
- 容器重启检测
- 日志文件轮转处理

---

## 总结

通过实现**智能日志采集机制**，我们：

✅ **解决了用户痛点**：不再需要启用 SSH  
✅ **提升了性能**：本地命令调用更快  
✅ **增强了安全性**：减少了攻击面  
✅ **保持了兼容性**：支持远程 SSH 回退  
✅ **简化了配置**：零额外配置

这是一个典型的**架构优化案例**，展示了如何根据实际部署场景选择最优的技术方案。

---

**状态：✅ 已完成并测试通过**  
**日期：2025-10-30**

