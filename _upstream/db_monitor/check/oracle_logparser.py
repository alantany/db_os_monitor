# encoding: utf-8
from datetime import datetime
from utils.oracle_base import query_one
from utils.linux_base import LinuxBase
from utils.tools import mysql_exec,mysql_query,now
from utils.oracle_base import get_connection
import check.checklog as checklog

parse_result = []

OracleKeyWordList=['ORA-','WARNING:','Starting ORACLE instance','Shutting down instance']

def get_log_level_oracle(log_content):
    if 'ORA-' in log_content or 'Error' in log_content:
        return "error"
    elif 'WARNING:' in log_content:
        return "warn"
    elif 'Starting ORACLE instance' in log_content:
        return 'info'
    elif 'Shutting down instance' in log_content:
        return 'info'
    else:
        return "info"

def save_oracle_alert_log(tags,host,log_meta):
    for key in OracleKeyWordList:
        if log_meta:
            save = False
            save_type = '1'
            check_time = now()
            if key in log_meta['log_content']:
                save = True
            if save:
                if 'log_time' in log_meta:
                    log_time = log_meta['log_time']
                else:
                    log_time = ''

                sql = "insert into alert_log(tags,host,type,log_time,log_level,log_content,check_time)" \
                      "values(%s,%s,%s,%s,%s,%s,%s)"
                values = (tags,host,save_type,log_time,log_meta['log_level'],log_meta['log_content'],check_time)
                mysql_exec(sql,values)
                log_meta = []


def parse_oracle_alert_logs(tags,host,log_stream,version):
    """
    解析 Oracle 告警日志
    支持多种时间格式：
    - Oracle 23ai: 2025-10-30T06:24:52.105734+00:00
    - Oracle 12c+: 2016-03-02T14:00:30.123456+08:00
    - Oracle 11g: Wed Mar 02 14:00:30 2016
    """
    log_buffer = []
    log_meta = {}

    for log_line, log_pos in log_stream:
        try:
            log_line = log_line.decode(encoding='utf-8')
            log_line_strip = log_line.strip()
            match_time = False
            log_time = None
            
            # 尝试多种时间格式
            time_formats = [
                # Oracle 23ai / 12c+ (ISO 8601)
                '%Y-%m-%dT%H:%M:%S.%f+00:00',
                '%Y-%m-%dT%H:%M:%S.%f+08:00',
                '%Y-%m-%dT%H:%M:%S.%f-08:00',
                # Oracle 12c (without microseconds)
                '%Y-%m-%dT%H:%M:%S+00:00',
                '%Y-%m-%dT%H:%M:%S+08:00',
                # Oracle 11g (old format)
                '%a %b %d %H:%M:%S %Y',
            ]
            
            for fmt in time_formats:
                try:
                    log_time = datetime.strptime(log_line_strip, fmt)
                    match_time = True
                    break
                except ValueError:
                    continue

        except Exception:
            match_time = False

        if match_time:
            if len(log_buffer) > 0:
                log_content = "\r\n".join(log_buffer).strip()
                log_meta['log_content'] = log_content
                log_meta['log_level'] = get_log_level_oracle(log_content)
                save_oracle_alert_log(tags,host,log_meta)
                log_buffer = []


            log_meta['log_time'] = str(log_time)
        else:
            if log_line != '':
                log_buffer.append(log_line)

        if len(log_buffer) > 100:
            log_buffer = [str(each) if type(each)!=type('str') else each for each in log_buffer]
            print(log_buffer)
            for each in log_buffer:
                if type(each) != type('str'):
                    print(each)
            log_content = "\r\n".join(log_buffer).strip()
            log_meta['log_content'] = log_content
            log_meta['log_level'] = get_log_level_oracle(log_content)
            save_oracle_alert_log(tags,host,log_meta)
            log_buffer = []

    if len(log_buffer) > 0:
        log_content = "\r\n".join(log_buffer).strip()
        log_meta['log_content'] = log_content
        log_meta['log_level'] = get_log_level_oracle(log_content)
        save_oracle_alert_log(tags,host,log_meta)

    return log_pos


def get_oracle_alert(tags,db_conn,oracle_params,linux_params):
    db_version = oracle_params.get('db_version', 'Oracle12c')
    host = oracle_params['host']
    
    try:
        # 取alert日志路径和偏移量
        sql = "select alert_log,alert_log_seek from oracle_list where tags='{}' ".format(tags)
        result = mysql_query(sql)
        if not result:
            checklog.logger.warning('{}:未找到 Oracle 实例配置'.format(tags))
            return
            
        alert_log, alert_log_seek = result[0]
        
        if not alert_log:
            sql = "select value from v$diag_info where name = 'Diag Trace'"
            alert_dir = query_one(db_conn, sql)
            # 取实例名
            sql = "select instance_name from v$instance"
            instance_name = query_one(db_conn, sql)
            alert_log = '{}/alert_{}.log'.format(alert_dir[0], instance_name[0])
            alert_log_seek = 0
            sql = "delete from alert_log where tags='{}' and type=1 ".format(tags)
            mysql_exec(sql)
            checklog.logger.info('{}:Oracle 告警日志路径: {}'.format(tags, alert_log))
        
        # 优先尝试从 Docker 容器读取（本地部署）
        alert_content_str = ''
        success = False
        
        try:
            from utils.docker_utils import read_oracle_log_from_docker
            alert_content_str, success = read_oracle_log_from_docker(oracle_params, alert_log, alert_log_seek)
            if success:
                checklog.logger.info('{}:从 Docker 容器读取 Oracle 告警日志成功 ({} 字节)'.format(tags, len(alert_content_str)))
        except Exception as docker_err:
            checklog.logger.debug('{}:Docker 方式读取日志失败: {}'.format(tags, str(docker_err)))
        
        # 如果 Docker 方式失败，尝试通过 SSH 读取（远程部署）
        if not success and linux_params:
            try:
                linux_oper = LinuxBase(linux_params)
                alert_content = linux_oper.readfile(alert_log, seek=alert_log_seek)
                if alert_content:
                    # SSH 返回的是迭代器，需要转换
                    success = True
                    checklog.logger.info('{}:通过 SSH 读取 Oracle 告警日志成功'.format(tags))
                    # 直接解析 SSH 返回的迭代器
                    alert_log_seek = parse_oracle_alert_logs(tags, host, alert_content, db_version)
            except Exception as ssh_err:
                checklog.logger.warning('{}:SSH 方式读取日志失败: {}'.format(tags, str(ssh_err)))
        
        # Docker 方式需要转换字符串为迭代器
        if success and alert_content_str:
            # 将字符串内容转换为解析器期望的迭代器格式
            def content_to_stream(content, start_pos=0):
                """将字符串内容转换为 (行, 位置) 元组的迭代器"""
                pos = start_pos
                for line in content.splitlines(keepends=True):
                    line_bytes = line.encode('utf-8')
                    yield line_bytes, pos
                    pos += len(line_bytes)
            
            stream_gen = content_to_stream(alert_content_str, alert_log_seek)
            alert_log_seek = parse_oracle_alert_logs(tags, host, stream_gen, db_version)
            
            # 如果返回的 seek 无效，计算新位置
            if not alert_log_seek or alert_log_seek <= 0:
                alert_log_seek += len(alert_content_str.encode('utf-8'))
        
        # 更新配置表中日志路径和偏移量
        if success:
            sql = "update oracle_list set alert_log='{}',alert_log_seek={} where tags='{}' ".format(
                alert_log, alert_log_seek, tags)
            mysql_exec(sql)
            checklog.logger.info('{}:Oracle 告警日志采集完成'.format(tags))
        else:
            checklog.logger.warning('{}:Oracle 告警日志采集失败（Docker 和 SSH 都不可用）'.format(tags))
            
    except Exception as e:
        checklog.logger.error('{}:Oracle 告警日志采集异常: {}'.format(tags, str(e)))


if __name__ =='__main__':
    oracle_params = {
        'host' : '192.168.48.60',
        'port':1521,
        'service_name':'pdb1',
        'user':'dbmon',
        'password':'oracle',
        'service_name_cdb':'orcl19c',
        'user_cdb':'c##dbmon',
        'password_cdb':'oracle',
        'db_version' : 'Oracle12c'
    }
    linux_params =   {
        'hostname': '192.168.48.60',
        'port': 22,
        'username':'root',
        'password':'oracle'
    }
    db_conn = get_connection(oracle_params)

    get_oracle_alert('19cpdb1',db_conn,oracle_params,linux_params)

