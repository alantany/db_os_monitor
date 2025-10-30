# encoding:utf-8
"""
Docker 工具类
用于在单机部署环境下直接从 Docker 容器读取日志，避免 SSH 连接
"""

import subprocess
import os


def is_docker_mysql(mysql_params):
    """
    判断 MySQL 是否运行在 Docker 容器中
    
    规则：如果 host 是 127.0.0.1 或 localhost，且端口是 3306，
          尝试连接 db_monitor_mysql 容器
    """
    host = mysql_params.get('host', '')
    port = mysql_params.get('port', 0)
    
    # 本地 MySQL 且使用标准端口
    if host in ['127.0.0.1', 'localhost'] and port == 3306:
        # 检查容器是否存在
        try:
            result = subprocess.run(
                ['docker', 'ps', '--filter', 'name=db_monitor_mysql', '--format', '{{.Names}}'],
                capture_output=True,
                text=True,
                timeout=5
            )
            return 'db_monitor_mysql' in result.stdout
        except Exception:
            return False
    return False


def read_file_from_docker(container_name, file_path, seek=0):
    """
    从 Docker 容器中读取文件内容
    
    Args:
        container_name: 容器名称
        file_path: 容器内文件路径
        seek: 读取起始位置（字节偏移）
        
    Returns:
        (content, success): 文件内容和是否成功的元组
    """
    try:
        # 检查文件是否存在
        check_cmd = ['docker', 'exec', container_name, 'test', '-f', file_path]
        result = subprocess.run(check_cmd, capture_output=True, timeout=5)
        
        if result.returncode != 0:
            # 文件不存在
            return '', False
        
        # 读取文件（从指定位置开始）
        if seek > 0:
            # 使用 tail -c +N 从第 N 字节开始读取
            read_cmd = ['docker', 'exec', container_name, 'tail', '-c', f'+{seek + 1}', file_path]
        else:
            # 读取整个文件
            read_cmd = ['docker', 'exec', container_name, 'cat', file_path]
        
        result = subprocess.run(read_cmd, capture_output=True, text=True, timeout=10)
        
        if result.returncode == 0:
            return result.stdout, True
        else:
            return '', False
            
    except subprocess.TimeoutExpired:
        return '', False
    except Exception as e:
        print(f"读取 Docker 文件失败: {e}")
        return '', False


def get_file_size_from_docker(container_name, file_path):
    """
    获取 Docker 容器中文件的大小
    
    Args:
        container_name: 容器名称
        file_path: 容器内文件路径
        
    Returns:
        文件大小（字节），失败返回 0
    """
    try:
        cmd = ['docker', 'exec', container_name, 'stat', '-c', '%s', file_path]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
        
        if result.returncode == 0:
            return int(result.stdout.strip())
        else:
            return 0
            
    except Exception:
        return 0


def read_mysql_log_from_docker(mysql_params, log_path, seek=0):
    """
    从 Docker MySQL 容器中读取日志文件
    
    Args:
        mysql_params: MySQL 连接参数
        log_path: 日志文件路径（容器内路径或 stderr）
        seek: 读取起始位置
        
    Returns:
        (content, success): 日志内容和是否成功的元组
    """
    # 检查是否是 Docker MySQL
    if not is_docker_mysql(mysql_params):
        return '', False
    
    container_name = 'db_monitor_mysql'
    
    # 特殊处理：如果日志输出到 stderr（Docker 日志）
    if log_path in ['stderr', '/dev/stderr', '']:
        try:
            # 从 Docker 容器日志读取
            cmd = ['docker', 'logs', container_name, '--tail', '1000']
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
            
            if result.returncode == 0:
                # Docker logs 输出到 stderr
                log_content = result.stderr + result.stdout
                # 如果有 seek，只返回新增内容
                if seek > 0 and len(log_content) > seek:
                    return log_content[seek:], True
                else:
                    return log_content, True
            else:
                return '', False
        except Exception as e:
            print(f"读取 Docker 日志失败: {e}")
            return '', False
    
    # 普通日志文件（慢查询日志等）
    return read_file_from_docker(container_name, log_path, seek)


def read_mysql_slowquery_from_docker(mysql_params, log_path, seek=0):
    """
    从 Docker MySQL 容器中读取慢查询日志
    
    Args:
        mysql_params: MySQL 连接参数
        log_path: 慢查询日志文件路径
        seek: 读取起始位置
        
    Returns:
        (content, success): 日志内容和是否成功的元组
    """
    return read_mysql_log_from_docker(mysql_params, log_path, seek)


def is_docker_oracle(oracle_params):
    """
    判断 Oracle 是否运行在 Docker 容器中
    
    规则：如果 host 是 127.0.0.1 或 localhost，且端口是 1521，
          尝试连接 oracle-db 容器
    """
    host = oracle_params.get('host', '')
    port = oracle_params.get('port', 0)
    
    # 本地 Oracle 且使用标准端口
    if host in ['127.0.0.1', 'localhost'] and port == 1521:
        # 检查容器是否存在
        try:
            result = subprocess.run(
                ['docker', 'ps', '--filter', 'name=oracle-db', '--format', '{{.Names}}'],
                capture_output=True,
                text=True,
                timeout=5
            )
            return 'oracle-db' in result.stdout
        except Exception:
            return False
    return False


def read_oracle_log_from_docker(oracle_params, log_path, seek=0):
    """
    从 Docker Oracle 容器中读取告警日志文件
    
    Args:
        oracle_params: Oracle 连接参数
        log_path: 告警日志文件路径（容器内路径）
        seek: 读取起始位置
        
    Returns:
        (content, success): 日志内容和是否成功的元组
    """
    # 检查是否是 Docker Oracle
    if not is_docker_oracle(oracle_params):
        return '', False
    
    container_name = 'oracle-db'
    
    # 读取告警日志文件
    return read_file_from_docker(container_name, log_path, seek)


if __name__ == '__main__':
    # 测试代码
    mysql_params = {
        'host': '127.0.0.1',
        'port': 3306
    }
    
    print(f"是否 Docker MySQL: {is_docker_mysql(mysql_params)}")
    
    # 测试读取错误日志
    content, success = read_mysql_log_from_docker(mysql_params, 'stderr', 0)
    if success:
        print(f"成功读取日志，长度: {len(content)}")
        print("最后 500 字符:")
        print(content[-500:])
    else:
        print("读取日志失败")
