# encoding:utf-8
from datetime import datetime,timedelta
from utils.tools import mysql_exec,mysql_query,now
from utils.mysql_base import MysqlBase
from utils.mysql_do import Mysql_Do
from utils.linux_base import LinuxBase
import re

MysqlKeyWordList=['ERROR','Warning']

TZ_ADJUST = timedelta(hours=8)

def save_mysql_alert_log(tags,host,log_meta):
    check_time = now()
    for key in MysqlKeyWordList:
        if log_meta:
            save = False
            if key in log_meta['log_content']:
                save = True
            if save:
                if 'log_time' in log_meta:
                    log_time = log_meta['log_time']
                else:
                    log_time = ''
                sql = "insert into alert_log(tags,host,type,log_time,log_level,log_content,check_time) values(%s,%s,%s,%s,%s,%s,%s)"
                values = (tags, host,'2',log_time, log_meta['log_level'], log_meta['log_content'],check_time)
                mysql_exec(sql, values)
                log_meta = []

def get_log_level_mysql(log_content):
    if "[ERROR]" in log_content:
        return "error"
    elif "[Warning]" in log_content:
        return "warn"
    else:
        return "info"

def parse_mysql_alert_logs(tags,host,log_stream):

    log_meta = {}

    reg_date = re.compile('(\d{6} \d{2}:\d{2}:\d{2})|(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})|(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})')

    log_buffer = []

    for log_line, log_pos in log_stream:
        log_line = log_line.decode(encoding='utf-8')
        if log_line == '\n' or log_line == '':
            if len(log_buffer) > 0:
                log_content = "".join(log_buffer).strip()
                log_meta['log_content'] = log_content
                log_meta['log_level'] = get_log_level_mysql(log_content)
                save_mysql_alert_log(tags,host,log_meta)
                log_buffer = []
            continue

        m = reg_date.match(log_line)
        if m:
            if len(log_buffer) > 0:
                log_content = "".join(log_buffer).strip()
                log_meta['log_content'] = log_content
                log_meta['log_level'] = get_log_level_mysql(log_content)
                save_mysql_alert_log(tags,host,log_meta)
                log_buffer = []

            log_t1, log_t2,log_t3 = m.groups()
            if log_t2 is not None:
                log_time = datetime.strptime(log_t2, '%Y-%m-%d %H:%M:%S')
            elif log_t3 is not None:
                log_time = datetime.strptime(log_t3, '%Y-%m-%dT%H:%M:%S')
            else:
                log_time = datetime.strptime(log_t1, '%y%m%d %H:%M:%S')

            log_meta['log_time'] = str(log_time - TZ_ADJUST)
            log_meta['log_content'] = log_line.strip()
            log_meta['log_level'] = get_log_level_mysql(log_line)
            save_mysql_alert_log(tags, host, log_meta)
            continue

        log_buffer.append(log_line)
        if len(log_buffer) > 100:
            log_content = "".join(log_buffer).strip()
            log_meta['log_content'] = log_content
            log_meta['log_level'] = get_log_level_mysql(log_content)
            save_mysql_alert_log(tags, host, log_meta)
            log_buffer = []

    if len(log_buffer) > 0:
        log_content = "".join(log_buffer).strip()
        log_meta['log_content'] = log_content
        log_meta['log_level'] = get_log_level_mysql(log_content)
        save_mysql_alert_log(tags, host, log_meta)
        log_buffer = []

    return log_pos

def get_mysql_alert(tags,mysql_params,linux_params):
    host = mysql_params['host']
    try:
        # logfile loglocation
        sql = "select alert_log,alert_log_seek from mysql_list where tags='{}' ".format(tags)
        alert_log,alert_log_seek = mysql_query(sql)[0]
        if not alert_log:
            alert_log = Mysql_Do(mysql_params).get_para('log_error')
            alert_log_seek = 0
            sql = "delete from alert_log where tags='{}' and type=2 ".format(tags)
            mysql_exec(sql)
        
        # 优先尝试从 Docker 容器读取（本地部署）
        alert_content = ''
        success = False
        
        try:
            from utils.docker_utils import read_mysql_log_from_docker
            alert_content, success = read_mysql_log_from_docker(mysql_params, alert_log, alert_log_seek)
            if success:
                import check.checklog as checklog
                checklog.logger.info("{}:从 Docker 容器读取告警日志成功 ({} 字节)".format(tags, len(alert_content)))
        except Exception as docker_err:
            import check.checklog as checklog
            checklog.logger.debug("{}:Docker 方式读取日志失败: {}".format(tags, str(docker_err)))
        
        # 如果 Docker 方式失败，尝试通过 SSH 读取（远程部署）
        if not success and linux_params:
            try:
                linux_oper = LinuxBase(linux_params)
                alert_content = linux_oper.readfile(alert_log, seek=alert_log_seek)
                if alert_content:
                    success = True
                    import check.checklog as checklog
                    checklog.logger.info("{}:通过 SSH 读取告警日志成功".format(tags))
            except Exception as ssh_err:
                pass  # SSH 失败不记录，避免日志刷屏
        
        # parse log
        if alert_content and success:
            # 将字符串内容转换为解析器期望的迭代器格式
            def content_to_stream(content, start_pos=0):
                """将字符串内容转换为 (行, 位置) 元组的迭代器"""
                pos = start_pos
                for line in content.splitlines(keepends=True):
                    line_bytes = line.encode('utf-8')
                    yield line_bytes, pos
                    pos += len(line_bytes)
                # 返回最终位置
                return pos
            
            stream_gen = content_to_stream(alert_content, alert_log_seek)
            final_pos = parse_mysql_alert_logs(tags, host, stream_gen)
            
            # 如果解析器返回了有效位置，使用它；否则计算新位置
            if final_pos:
                alert_log_seek = final_pos
            else:
                alert_log_seek += len(alert_content.encode('utf-8'))
            
            # update alert log info to mysqlinfo
            sql = "update mysql_list set alert_log='{}',alert_log_seek={} where tags='{}' " .format(alert_log,alert_log_seek,tags)
            mysql_exec(sql)
        elif not success:
            import check.checklog as checklog
            checklog.logger.warning("{}:MySQL 告警日志采集失败（Docker 和 SSH 都不可用）".format(tags))
            
    except Exception as e:
        # 意外错误
        import check.checklog as checklog
        checklog.logger.warning("{}:MySQL 告警日志采集失败: {}".format(tags, str(e)))

if __name__ =='__main__':
    mysql_params = {
        'host': '192.168.48.51',
        'port': 3306,
        'user': 'root',
        'password': 'mysqld'
    }
    linux_params =   {
        'hostname': '192.168.48.51',
        'port': 22,
        'username':'root',
        'password':'mysqld'
    }
    get_mysql_alert('mysql-master',mysql_params,linux_params)
