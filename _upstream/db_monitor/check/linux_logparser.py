# encoding:utf-8
"""
Linux 系统日志解析器
支持 /var/log/system.log (macOS) 和标准 syslog 格式
"""
from datetime import datetime, timedelta
from utils.tools import mysql_exec, mysql_query, now
from utils.linux_base import LinuxBase
from utils.local_system import is_local_host
import re
import subprocess
import check.checklog as checklog

# Linux 系统日志关键字（错误和警告）
LinuxKeyWordList = ['error', 'ERROR', 'Error', 'warning', 'WARNING', 'Warning', 'fail', 'FAIL', 'Fail', 'critical', 'CRITICAL', 'Critical']

TZ_ADJUST = timedelta(hours=8)


def save_linux_alert_log(tags, host, log_meta):
    """保存 Linux 告警日志到数据库"""
    check_time = now()
    if log_meta and log_meta.get('log_content'):
        log_content = log_meta['log_content']
        # 检查是否包含关键字
        save = False
        for keyword in LinuxKeyWordList:
            if keyword in log_content:
                save = True
                break
        
        if save:
            log_time = log_meta.get('log_time', '')
            log_level = log_meta.get('log_level', 'info')
            
            sql = "insert into alert_log(tags,host,type,log_time,log_level,log_content,check_time) values(%s,%s,%s,%s,%s,%s,%s)"
            values = (tags, host, '4', log_time, log_level, log_content, check_time)
            mysql_exec(sql, values)


def get_log_level_linux(log_content):
    """判断日志级别"""
    log_content_upper = log_content.upper()
    if 'ERROR' in log_content_upper or 'CRITICAL' in log_content_upper or 'FATAL' in log_content_upper:
        return "error"
    elif 'WARNING' in log_content_upper or 'WARN' in log_content_upper:
        return "warn"
    elif 'FAIL' in log_content_upper:
        return "error"
    else:
        return "info"


def parse_linux_system_logs(tags, host, log_stream):
    """
    解析 Linux 系统日志（syslog 格式）
    格式: 月 日 时:分:秒 主机名 进程名[PID]: 消息
    例如: Oct 30 15:30:05 hostname syslogd[127]: Configuration Notice:
    """
    log_meta = {}
    log_buffer = []
    f_pos = 0
    
    # 匹配 syslog 格式的时间戳
    # 格式: MMM DD HH:MM:SS 或 MMM  D HH:MM:SS (日期可能是一位或两位)
    reg_date = re.compile(r'^(\w{3})\s+(\d{1,2})\s+(\d{2}):(\d{2}):(\d{2})')
    
    current_year = datetime.now().year  # 使用当前年份
    
    for log_line_bytes, log_pos in log_stream:
        log_line = log_line_bytes.decode(encoding='utf-8', errors='ignore')
        f_pos = log_pos + len(log_line_bytes)
        
        # 跳过空行
        if not log_line.strip():
            if len(log_buffer) > 0:
                log_content = "".join(log_buffer).strip()
                log_meta['log_content'] = log_content
                log_meta['log_level'] = get_log_level_linux(log_content)
                save_linux_alert_log(tags, host, log_meta)
                log_buffer = []
            continue
        
        # 匹配时间戳
        m = reg_date.match(log_line)
        if m:
            # 处理上一个日志条目
            if len(log_buffer) > 0:
                log_content = "".join(log_buffer).strip()
                log_meta['log_content'] = log_content
                log_meta['log_level'] = get_log_level_linux(log_content)
                save_linux_alert_log(tags, host, log_meta)
                log_buffer = []
            
            # 解析时间
            month_str, day_str, hour_str, minute_str, second_str = m.groups()
            try:
                # 构建完整的时间字符串
                month_map = {
                    'Jan': 1, 'Feb': 2, 'Mar': 3, 'Apr': 4, 'May': 5, 'Jun': 6,
                    'Jul': 7, 'Aug': 8, 'Sep': 9, 'Oct': 10, 'Nov': 11, 'Dec': 12
                }
                month = month_map.get(month_str, datetime.now().month)
                day = int(day_str)
                hour = int(hour_str)
                minute = int(minute_str)
                second = int(second_str)
                
                log_time = datetime(current_year, month, day, hour, minute, second)
                log_meta['log_time'] = str(log_time - TZ_ADJUST)
                log_meta['log_content'] = log_line.strip()
                log_meta['log_level'] = get_log_level_linux(log_line)
                save_linux_alert_log(tags, host, log_meta)
                
                log_buffer = []
            except Exception as e:
                checklog.logger.debug("解析时间失败: {}, 日志行: {}".format(e, log_line[:50]))
                log_buffer.append(log_line)
            
            continue
        
        # 继续添加到缓冲区
        log_buffer.append(log_line)
        
        # 防止缓冲区过大
        if len(log_buffer) > 100:
            log_content = "".join(log_buffer).strip()
            log_meta['log_content'] = log_content
            log_meta['log_level'] = get_log_level_linux(log_content)
            save_linux_alert_log(tags, host, log_meta)
            log_buffer = []
    
    # 处理剩余的缓冲区
    if len(log_buffer) > 0:
        log_content = "".join(log_buffer).strip()
        log_meta['log_content'] = log_content
        log_meta['log_level'] = get_log_level_linux(log_content)
        save_linux_alert_log(tags, host, log_meta)
    
    return f_pos


def read_linux_log_local(log_path, seek=0):
    """
    从本地主机读取日志文件（macOS/Linux）
    """
    try:
        # 检查文件是否存在
        import os
        if not os.path.exists(log_path):
            checklog.logger.debug("日志文件不存在: {}".format(log_path))
            return '', False
        
        # 从指定位置读取
        if seek > 0:
            # 获取文件大小
            file_size = os.path.getsize(log_path)
            if seek >= file_size:
                # 如果 seek 位置超过文件大小，返回空
                return '', True
            
            cmd = ['tail', '-c', f'+{seek + 1}', log_path]
        else:
            # 读取最后 1000 行
            cmd = ['tail', '-1000', log_path]
        
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        
        if result.returncode == 0:
            return result.stdout, True
        else:
            return '', False
    except Exception as e:
        checklog.logger.debug("本地读取日志失败: {}".format(e))
        return '', False


def get_linux_alert(tags, linux_params):
    """
    获取 Linux 系统告警日志
    """
    host = linux_params.get('hostname', '')
    port = linux_params.get('port', 22)
    
    try:
        # 获取日志路径和偏移量
        sql = "select alert_log, alert_log_seek from linux_list where tags='{}'".format(tags)
        result = mysql_query(sql)
        
        if not result:
            checklog.logger.warning("{}:未找到 Linux 主机配置".format(tags))
            return
        
        alert_log, alert_log_seek = result[0]
        
        # 默认日志路径
        if not alert_log:
            # macOS 使用 /var/log/system.log，Linux 使用 /var/log/messages
            alert_log = '/var/log/system.log'
            alert_log_seek = 0
            # 更新数据库
            sql = "update linux_list set alert_log='{}', alert_log_seek={} where tags='{}'".format(
                alert_log, alert_log_seek, tags)
            mysql_exec(sql)
            # 清空旧日志
            sql = "delete from alert_log where tags='{}' and type=4".format(tags)
            mysql_exec(sql)
        
        alert_content = ''
        success = False
        
        # 优先尝试本地读取（macOS 或本地 Linux）
        try:
            if is_local_host(host):
                checklog.logger.info("{}:检测到本地主机，使用本地方式读取日志".format(tags))
                alert_content, success = read_linux_log_local(alert_log, alert_log_seek)
                if success:
                    checklog.logger.info("{}:从本地读取系统日志成功 ({} 字节)".format(tags, len(alert_content)))
        except Exception as e:
            checklog.logger.debug("{}:本地读取日志失败: {}".format(tags, str(e)))
        
        # 如果本地读取失败，尝试 SSH
        if not success:
            try:
                linux_oper = LinuxBase(linux_params)
                alert_content = linux_oper.readfile(alert_log, seek=alert_log_seek)
                if alert_content:
                    success = True
                    checklog.logger.info("{}:通过 SSH 读取系统日志成功".format(tags))
            except Exception as ssh_err:
                checklog.logger.debug("{}:SSH 读取日志失败: {}".format(tags, str(ssh_err)))
        
        # 解析日志
        if alert_content and success:
            # 将字符串内容转换为解析器期望的迭代器格式
            def content_to_stream(content, start_pos=0):
                """将字符串内容转换为 (行, 位置) 元组的迭代器"""
                pos = start_pos
                for line in content.splitlines(keepends=True):
                    line_bytes = line.encode('utf-8')
                    yield line_bytes, pos
                    pos += len(line_bytes)
            
            stream_gen = content_to_stream(alert_content, alert_log_seek)
            final_pos = parse_linux_system_logs(tags, host, stream_gen)
            
            # 更新日志位置
            if final_pos:
                alert_log_seek = final_pos
            else:
                alert_log_seek += len(alert_content.encode('utf-8'))
            
            # 更新数据库
            sql = "update linux_list set alert_log='{}', alert_log_seek={} where tags='{}'".format(
                alert_log, alert_log_seek, tags)
            mysql_exec(sql)
        elif not success:
            checklog.logger.warning("{}:Linux 系统日志采集失败（本地和 SSH 都不可用）".format(tags))
    
    except Exception as e:
        checklog.logger.warning("{}:Linux 系统日志采集失败: {}".format(tags, str(e)))


if __name__ == '__main__':
    # 测试代码
    linux_params = {
        'hostname': '127.0.0.1',
        'port': 22,
        'username': 'test',
        'password': 'test'
    }
    get_linux_alert('test_host', linux_params)

