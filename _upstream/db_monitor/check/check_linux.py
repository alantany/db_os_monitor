# encoding:utf-8

import check.checklog as checklog
from utils.tools import mysql_exec,now,clear_table,archive_table
from check.linux_stat import LinuxStat
from utils.linux_base import LinuxBase

def check_linux(tags,linux_params):
    check_time = now()
    host = linux_params['hostname']
    port = linux_params['port']
    
    # 优先尝试本地采集（macOS）
    success = False
    try:
        from utils.local_system import is_local_host, get_local_system_stats
        if is_local_host(host):
            checklog.logger.info('{}:检测到本地主机，使用本地采集' .format(tags))
            success = check_linux_local(tags, host, port, check_time)
    except Exception as e:
        checklog.logger.debug('{}:本地采集失败: {}，尝试 SSH 连接'.format(tags, str(e)))
    
    # 如果本地采集失败，尝试 SSH
    if not success:
        # create connection
        linux_conn, _ = LinuxBase(linux_params).connection()
        if linux_conn:
            success = check_linux_ssh(tags, host, port, check_time, linux_params, linux_conn)
    
    # 两种方式都失败
    if not success:
        error_msg = "{}:linux主机连接失败" .format(tags)
        checklog.logger.error(error_msg)
        checklog.logger.info('{}:写入linux_stat采集数据'.format(tags))
        clear_table(tags,'linux_stat')
        sql = "insert into linux_stat(tags,host,port,status,check_time) values('{tags}','{host}',{port},1,'{check_time}')"
        sql = sql.format(**locals())
        mysql_exec(sql)
        archive_table(tags,'linux_stat')
    
    # 采集系统日志
    try:
        from check.linux_logparser import get_linux_alert
        from utils.tools import mysql_query
        
        # 检查是否启用日志告警
        sql = "select alarm_alert_log from linux_list where tags='{}'".format(tags)
        result = mysql_query(sql)
        if result and result[0][0] == 0:  # 0 表示启用
            checklog.logger.info('{}:开始采集系统日志'.format(tags))
            get_linux_alert(tags, linux_params)
    except Exception as e:
        checklog.logger.debug('{}:日志采集失败: {}'.format(tags, str(e)))


def check_linux_local(tags, host, port, check_time):
    """
    本地主机采集（macOS）
    """
    try:
        from utils.local_system import get_local_system_stats
        import check.checklog as checklog
        
        checklog.logger.info('{}:开始获取本地主机监控信息' .format(tags))
        
        # 获取系统信息
        stats = get_local_system_stats()
        
        # 适配字段名
        hostinfo = {
            'hostname': stats.get('hostname', ''),
            'linux_version': stats.get('system', 'Darwin'),
            'updays': stats.get('updays', 0),
            'kernel': stats.get('release', ''),
            'frame': stats.get('machine', ''),
        }
        
        cpuinfo = {
            'cpu_mode': stats.get('cpu_model', ''),
            'cpu_cache': '',
            'processor': stats.get('processor', ''),
            'cpu_speed': stats.get('cpu_speed', ''),
        }
        
        memtotal = {
            'memtotal': stats.get('memtotal_mb', 0),
        }
        
        ipinfo = {
            'ipinfo': host,
        }
        
        load = {
            'load1': stats.get('load1', 0),
            'load5': stats.get('load5', 0),
            'load15': stats.get('load15', 0),
        }
        
        cpustat = {
            'cpu_user': stats.get('cpu_user', 0),
            'cpu_sys': stats.get('cpu_sys', 0),
            'cpu_idle': stats.get('cpu_idle', 0),
            'cpu_iowait': 0,  # macOS 不支持
        }
        
        memstat = {
            'mem_used_mb': stats.get('mem_used_mb', 0),
            'mem_cache': stats.get('mem_cache', 0),
            'mem_buffer': 0,  # macOS 合并到 cache
            'mem_free': stats.get('mem_free', 0),
        }
        
        vmstat = {
            'swap_used': stats.get('swap_used', 0),
            'swap_free': stats.get('swap_free', 0),
            'swapin': 0,  # 需要差值计算
            'swapout': 0,
            'pgin': 0,
            'pgout': 0,
            'pgfault': 0,
            'pgmjfault': 0,
        }
        
        tcpstat = {
            'tcp_close': 0,
            'tcp_timewait': 0,
            'tcp_connected': 0,
            'tcp_syn': 0,
            'tcp_listen': 0,
        }
        
        procstat = {
            'proc_new': 0,
            'proc_running': stats.get('proc_running', 0),
            'proc_block': 0,
            'intr': 0,
            'ctx': 0,
            'softirq': 0,
        }
        
        # 计算汇总值
        recv_kbps = round(stats.get('recv_kbps', 0), 2)
        send_kbps = round(stats.get('send_kbps', 0), 2)
        
        # 获取磁盘 IO 统计
        from utils.local_system import get_disk_io_macos
        iostat = get_disk_io_macos()
        
        read_mb = round(sum([d.get('rd_m_s', 0) for d in iostat]), 2)
        write_mb = round(sum([d.get('wr_m_s', 0) for d in iostat]), 2)
        iops = round(sum([d.get('io_s', 0) for d in iostat]), 2)
        
        cpu_used = round(stats.get('cpu_used', 0), 2)
        mem_used = round(stats.get('mem_used', 0), 2)
        
        # 插入数据
        insert_data_values = {**locals(), **hostinfo, **cpuinfo, **memtotal, **ipinfo, **load, **cpustat, **memstat,
                              **vmstat, **tcpstat, **procstat}
        
        insert_data_sql = "insert into linux_stat(tags,host,port,hostname,ipinfo,linux_version,updays,kernel,frame,cpu_mode,cpu_cache,processor,cpu_speed," \
                          "recv_kbps,send_kbps,load1,load5,load15,cpu_sys,cpu_iowait,cpu_user,cpu_used,memtotal,mem_used,mem_cache,mem_buffer,mem_free,mem_used_mb," \
                          "swap_used,swap_free,swapin,swapout,pgin,pgout,pgfault,pgmjfault,tcp_close,tcp_timewait,tcp_connected,tcp_syn,tcp_listen,iops,read_mb,write_mb," \
                          "proc_new,proc_running,proc_block,intr,ctx,softirq,status,check_time) " \
                          "values ('{tags}','{host}',{port},'{hostname}','{ipinfo}','{linux_version}',{updays},'{kernel}','{frame}','{cpu_mode}','{cpu_cache}','{processor}','{cpu_speed}'," \
                          "{recv_kbps},{send_kbps},{load1},{load5},{load15},{cpu_sys},{cpu_iowait},{cpu_user},{cpu_used},{memtotal},{mem_used},{mem_cache},{mem_buffer},{mem_free},{mem_used_mb}," \
                          "{swap_used},{swap_free},{swapin},{swapout},{pgin},{pgout},{pgfault},{pgmjfault},{tcp_close},{tcp_timewait},{tcp_connected},{tcp_syn},{tcp_listen},{iops},{read_mb},{write_mb}," \
                          "{proc_new},{proc_running},{proc_block},{intr},{ctx},{softirq},0,'{check_time}')"
        
        clear_table(tags,'linux_stat')
        insert_sql = insert_data_sql.format(**insert_data_values)
        mysql_exec(insert_sql)
        archive_table(tags,'linux_stat')
        
        # 保存磁盘 IO 统计
        clear_table(tags,'linux_io_stat')
        for each in iostat:
            insert_data_sql = "insert into linux_io_stat(tags,host,dev,rd_s,rd_avgkb,rd_m_s,rd_mrg_s,rd_cnc,rd_rt,wr_s,wr_avgkb,wr_m_s,wr_mrg_s,wr_cnc,wr_rt,busy,in_prg,io_s,qtime,stime,check_time)" \
                            " values ('{tags}','{host}','{dev}',{rd_s},{rd_avgkb},{rd_m_s},{rd_mrg_s},{rd_cnc},{rd_rt},{wr_s},{wr_avgkb},{wr_m_s},{wr_mrg_s},{wr_cnc},{wr_rt},{busy},{in_prg},{io_s},{qtime},{stime},'{check_time}')"
            insert_data_values_io = {**locals(), **each}
            insert_sql_io = insert_data_sql.format(**insert_data_values_io)
            mysql_exec(insert_sql_io)
        archive_table(tags,'linux_io_stat')
        
        # 保存磁盘使用率信息
        from utils.local_system import get_disk_usage_macos
        clear_table(tags,'linux_disk')
        diskfree_list = get_disk_usage_macos()
        for each in diskfree_list:
            dev, total_size, used_size, free_size, used_percent, mount_point = each
            insert_data_sql = '''insert into linux_disk(tags,host,dev,total_size,used_size,free_size,used_percent,mount_point,check_time) values(%s,%s,%s,%s,%s,%s,%s,%s,%s)'''
            values = (tags, host, dev, round(float(total_size) / 1024, 2), round(float(used_size) / 1024, 2),
                     round(float(free_size) / 1024, 2), used_percent, mount_point, now())
            mysql_exec(insert_data_sql, values)
        archive_table(tags,'linux_disk')
        
        checklog.logger.info('{}:本地主机监控数据采集成功'.format(tags))
        return True
        
    except Exception as e:
        import check.checklog as checklog
        checklog.logger.error('{}:本地采集异常: {}' .format(tags, str(e)))
        return False


def check_linux_ssh(tags, host, port, check_time, linux_params, linux_conn):
    """
    通过 SSH 采集（远程主机）
    """
    try:
        import check.checklog as checklog
        checklog.logger.info('{}:开始获取Linux主机监控信息（SSH）' .format(tags))
        # get linuxstat data
        linuxstat = LinuxStat(linux_params, linux_conn).get_linux()
        hostinfo = linuxstat['hostinfo']
        cpuinfo = linuxstat['cpuinfo']
        memtotal = linuxstat['Memtotal']
        ipinfo = linuxstat['ipinfo']
        load = linuxstat['load']
        cpustat = linuxstat['cpu']
        iostat = linuxstat['iostat']
        memstat = linuxstat['mem']
        vmstat = linuxstat['vmstat']
        tcpstat = linuxstat['tcpstat']
        netstat = linuxstat['net']
        procstat = linuxstat['proc']

        # total network in/out
        recv_kbps = round(sum([d['recv'] for d in netstat]),2)
        send_kbps = round(sum([d['send'] for d in netstat]),2)
        # total io
        read_mb = round(sum([d['rd_m_s'] for d in iostat]),2)
        write_mb = round(sum([d['wr_m_s'] for d in iostat]),2)
        iops = round(sum([d['io_s'] for d in iostat]),2)
        # cpu used percent
        cpu_used = round(100 - cpustat['cpu_idle'], 2)
        # memory used percent
        mem_used = round((float(memstat['mem_used_mb']) / (float(memtotal['memtotal']) / 1024)) * 100, 2)

        insert_data_values = {**locals(), **hostinfo, **cpuinfo, **memtotal, **ipinfo, **load, **cpustat, **memstat,
                              **vmstat, **tcpstat, **procstat}

        insert_data_sql = "insert into linux_stat(tags,host,port,hostname,ipinfo,linux_version,updays,kernel,frame,cpu_mode,cpu_cache,processor,cpu_speed," \
                          "recv_kbps,send_kbps,load1,load5,load15,cpu_sys,cpu_iowait,cpu_user,cpu_used,memtotal,mem_used,mem_cache,mem_buffer,mem_free,mem_used_mb," \
                          "swap_used,swap_free,swapin,swapout,pgin,pgout,pgfault,pgmjfault,tcp_close,tcp_timewait,tcp_connected,tcp_syn,tcp_listen,iops,read_mb,write_mb," \
                          "proc_new,proc_running,proc_block,intr,ctx,softirq,status,check_time) " \
                          "values ('{tags}','{host}',{port},'{hostname}','{ipinfo}','{linux_version}',{updays},'{kernel}','{frame}','{cpu_mode}','{cpu_cache}','{processor}','{cpu_speed}'," \
                          "{recv_kbps},{send_kbps},{load1},{load5},{load15},{cpu_sys},{cpu_iowait},{cpu_user},{cpu_used},{memtotal},{mem_used},{mem_cache},{mem_buffer},{mem_free},{mem_used_mb}," \
                          "{swap_used},{swap_free},{swapin},{swapout},{pgin},{pgout},{pgfault},{pgmjfault},{tcp_close},{tcp_timewait},{tcp_connected},{tcp_syn},{tcp_listen},{iops},{read_mb},{write_mb}," \
                          "{proc_new},{proc_running},{proc_block},{intr},{ctx},{softirq},0,'{check_time}')"

        clear_table(tags,'linux_stat')
        insert_sql = insert_data_sql.format(**insert_data_values)
        mysql_exec(insert_sql)
        archive_table(tags,'linux_stat')

        # disk free
        clear_table(tags,'linux_disk')
        diskfree_list = LinuxStat(linux_params, linux_conn).get_diskfree()
        for each in diskfree_list:
            dev, total_size, used_size, free_size, used_percent, mount_point = each
            used_percent = float(used_percent.replace('%',''))
            insert_data_sql = '''insert into linux_disk(tags,host,dev,total_size,used_size,free_size,used_percent,mount_point,check_time) values(%s,%s,%s,%s,%s,%s,%s,%s,%s)'''
            values = (tags, host, dev, round(float(total_size) / 1024, 2), round(float(used_size) / 1024, 2),
                      round(float(free_size) / 1024, 2), used_percent, mount_point, now())
            mysql_exec(insert_data_sql, values)
        archive_table(tags,'linux_disk')

        # io stat
        clear_table(tags,'linux_io_stat')
        for each in iostat:
            insert_data_sql = "insert into linux_io_stat(tags,host,dev,rd_s,rd_avgkb,rd_m_s,rd_mrg_s,rd_cnc,rd_rt,wr_s,wr_avgkb,wr_m_s,wr_mrg_s,wr_cnc,wr_rt,busy,in_prg,io_s,qtime,stime,check_time)" \
                              " values ('{tags}','{host}','{dev}',{rd_s},{rd_avgkb},{rd_m_s},{rd_mrg_s},{rd_cnc},{rd_rt},{wr_s},{wr_avgkb},{wr_m_s},{wr_mrg_s},{wr_cnc},{wr_rt},{busy},{in_prg},{io_s},{qtime},{stime},'{check_time}')"
            insert_data_values = {**locals(), **each}
            insert_sql = insert_data_sql.format(**insert_data_values)
            mysql_exec(insert_sql)
        archive_table(tags,'linux_io_stat')
        
        checklog.logger.info('{}:Linux主机监控数据采集成功（SSH）'.format(tags))
        return True
        
    except Exception as e:
        import check.checklog as checklog
        checklog.logger.error('{}:SSH采集异常: {}' .format(tags, str(e)))
        return False


if __name__ == '__main__':
    print(now())
