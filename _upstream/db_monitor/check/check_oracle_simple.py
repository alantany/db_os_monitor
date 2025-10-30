# encoding:utf-8
"""
Oracle 简化版监控 - 专为 Oracle 23ai Free 设计
只采集核心指标，避免复杂的性能统计
"""

import check.checklog as checklog
from utils.oracle_base import OracleBase
from utils.tools import mysql_exec, now, clear_table, archive_table
from datetime import datetime

def check_oracle_simple(tags, oracle_params):
    """
    简化版 Oracle 监控
    只采集：数据库基本信息、表空间、状态
    """
    host = oracle_params['host']
    port = oracle_params['port']
    service_name = oracle_params['service_name']
    check_time = now()
    
    try:
        # 创建连接
        checklog.logger.info('{}:开始 Oracle 简化版监控'.format(tags))
        db_conn = OracleBase(oracle_params).connection()
        
        if not db_conn:
            checklog.logger.error('{}:Oracle 连接失败'.format(tags))
            # 记录失败状态
            clear_table(tags, 'oracle_stat')
            sql = "insert into oracle_stat(tags,host,port,service_name,status,check_time) values('{}','{}',{},'{}',1,'{}')".format(
                tags, host, port, service_name, check_time)
            mysql_exec(sql)
            archive_table(tags, 'oracle_stat')
            return
        
        # 1. 数据库基本信息
        cursor = db_conn.cursor()
        
        # 数据库信息
        cursor.execute("SELECT name, db_unique_name, database_role, open_mode, log_mode FROM v$database")
        db_result = cursor.fetchone()
        dbname = db_result[0] if db_result else 'UNKNOWN'
        db_unique_name = db_result[1] if db_result else dbname
        database_role = db_result[2] if db_result else 'PRIMARY'
        open_mode = db_result[3] if db_result else 'UNKNOWN'
        log_mode = db_result[4] if db_result else 'NOARCHIVELOG'
        
        # 实例信息
        cursor.execute("SELECT instance_number, instance_name, host_name, startup_time, version FROM v$instance")
        inst_result = cursor.fetchone()
        inst_id = inst_result[0] if inst_result else 1
        instance_name = inst_result[1] if inst_result else dbname
        hostname = inst_result[2] if inst_result else host
        startup_time_str = str(inst_result[3]) if inst_result else check_time
        version = inst_result[4] if inst_result else '23.0.0.0.0'
        
        # 计算运行天数
        try:
            if isinstance(inst_result[3], str):
                from dateutil import parser
                startup_time = parser.parse(inst_result[3])
            else:
                startup_time = inst_result[3]
            updays = (datetime.now() - startup_time).days
        except:
            updays = 0
        
        # 平台信息
        cursor.execute("SELECT platform_name FROM v$database")
        platform_result = cursor.fetchone()
        platform = platform_result[0] if platform_result else 'Linux'
        
        # 数据文件大小
        cursor.execute("SELECT NVL(SUM(bytes)/1024/1024/1024, 0) FROM dba_data_files")
        datafile_result = cursor.fetchone()
        datafile_size = round(float(datafile_result[0]), 2) if datafile_result else 0
        
        # 临时文件大小
        cursor.execute("SELECT NVL(SUM(bytes)/1024/1024/1024, 0) FROM dba_temp_files")
        tempfile_result = cursor.fetchone()
        tempfile_size = round(float(tempfile_result[0]), 2) if tempfile_result else 0
        
        checklog.logger.info('{}:Oracle 基本信息采集完成 - {} ({})'.format(tags, dbname, version))
        
        # 连接数和会话统计
        try:
            cursor.execute("SELECT value FROM v$parameter WHERE name = 'processes'")
            max_process = int(cursor.fetchone()[0])
            
            cursor.execute("SELECT COUNT(*) FROM v$process")
            current_process = int(cursor.fetchone()[0])
            
            process_used_percent = round((current_process / max_process * 100) if max_process > 0 else 0, 2)
        except:
            max_process, current_process, process_used_percent = 0, 0, 0
        
        try:
            cursor.execute("SELECT COUNT(*) FROM v$session")
            total_sessions = int(cursor.fetchone()[0])
            
            cursor.execute("SELECT COUNT(*) FROM v$session WHERE status = 'ACTIVE' AND username IS NOT NULL")
            active_sessions = int(cursor.fetchone()[0])
        except:
            total_sessions, active_sessions = 0, 0
        
        # 内存统计
        try:
            cursor.execute("SELECT SUM(value)/1024/1024/1024 FROM v$sga")
            sga_size = round(float(cursor.fetchone()[0]), 2)
        except:
            sga_size = 0
        
        try:
            cursor.execute("SELECT value/1024/1024/1024 FROM v$pgastat WHERE name = 'total PGA allocated'")
            pga_result = cursor.fetchall()
            pga_size = round(float(pga_result[0][0]), 2) if pga_result else 0
        except:
            pga_size = 0
        
        memory_used_percent = 0  # 需要更复杂的计算，暂时设为0
        
        checklog.logger.info('{}:连接数和内存统计采集完成'.format(tags))
        
        # 2. 写入 oracle_stat 表
        clear_table(tags, 'oracle_stat')
        insert_sql = """
        INSERT INTO oracle_stat(
            tags, host, port, service_name, hostname, platform,
            inst_id, instance_name, db_version, dbname, db_unique_name,
            database_role, open_mode, updays, log_mode,
            datafile_size, tempfile_size, archivelog_size,
            max_process, current_process, process_used_percent,
            total_sessions, active_sessions,
            sga_size, pga_size, memory_used_percent,
            status, check_time
        ) VALUES (
            '{}', '{}', {}, '{}', '{}', '{}',
            {}, '{}', '{}', '{}', '{}',
            '{}', '{}', {}, '{}',
            {}, {}, 0,
            {}, {}, {},
            {}, {},
            {}, {}, {},
            0, '{}'
        )
        """.format(
            tags, host, port, service_name, hostname, platform,
            inst_id, instance_name, version, dbname, db_unique_name,
            database_role, open_mode, updays, log_mode,
            datafile_size, tempfile_size,
            max_process, current_process, process_used_percent,
            total_sessions, active_sessions,
            sga_size, pga_size, memory_used_percent,
            check_time
        )
        mysql_exec(insert_sql)
        archive_table(tags, 'oracle_stat')
        
        # 3. 表空间信息 - 简化查询（分步查询更兼容）
        clear_table(tags, 'oracle_tablespace')
        
        # 首先获取所有永久表空间
        cursor.execute("SELECT tablespace_name FROM dba_tablespaces WHERE contents = 'PERMANENT'")
        tablespace_names = [row[0] for row in cursor.fetchall()]
        
        tablespace_results = []
        for ts_name in tablespace_names:
            try:
                # 总大小
                cursor.execute(f"SELECT NVL(SUM(bytes)/1024/1024, 0) FROM dba_data_files WHERE tablespace_name = '{ts_name}'")
                total_mb = round(float(cursor.fetchone()[0]), 2)
                
                # 空闲大小
                cursor.execute(f"SELECT NVL(SUM(bytes)/1024/1024, 0) FROM dba_free_space WHERE tablespace_name = '{ts_name}'")
                free_mb = round(float(cursor.fetchone()[0]), 2)
                
                # 已用大小
                used_mb = round(total_mb - free_mb, 2)
                
                # 使用率
                used_percent = round((used_mb / total_mb * 100) if total_mb > 0 else 0, 2)
                free_percent = round((free_mb / total_mb * 100) if total_mb > 0 else 100, 2)
                
                # 数据文件数量
                cursor.execute(f"SELECT COUNT(*) FROM dba_data_files WHERE tablespace_name = '{ts_name}'")
                datafile_count = cursor.fetchone()[0]
                
                tablespace_results.append((ts_name, datafile_count, total_mb, free_mb, used_mb, free_mb, used_percent, free_percent))
            except Exception as e:
                checklog.logger.warning(f'{tags}:表空间 {ts_name} 查询失败: {e}')
                continue
        
        for ts in tablespace_results:
            ts_sql = """
            INSERT INTO oracle_tablespace(
                tags, host, port, service_name, tablespace_name,
                datafile_count, total_size, free_size, used_size,
                max_free_size, percent_used, percent_free, used_mb, check_time
            ) VALUES (
                '{}', '{}', {}, '{}', '{}',
                {}, {}, {}, {},
                {}, {}, {}, {}, '{}'
            )
            """.format(
                tags, host, port, service_name, ts[0],
                ts[1], ts[2], ts[3], ts[4],
                ts[5], ts[6], ts[7], ts[4], check_time
            )
            mysql_exec(ts_sql)
        
        archive_table(tags, 'oracle_tablespace')
        checklog.logger.info('{}:表空间信息采集完成 ({} 个)'.format(tags, len(tablespace_results)))
        
        # 4. 临时表空间 - 简化查询
        clear_table(tags, 'oracle_temp_tablespace')
        
        cursor.execute("SELECT tablespace_name FROM dba_tablespaces WHERE contents = 'TEMPORARY'")
        temp_tablespace_names = [row[0] for row in cursor.fetchall()]
        
        temp_tablespace_results = []
        for ts_name in temp_tablespace_names:
            try:
                cursor.execute(f"SELECT NVL(SUM(bytes)/1024/1024, 0) FROM dba_temp_files WHERE tablespace_name = '{ts_name}'")
                total_mb = round(float(cursor.fetchone()[0]), 2)
                temp_tablespace_results.append((ts_name, total_mb, 0, 0))  # Oracle 23ai 临时表空间使用率需要特殊查询
            except:
                continue
        
        for ts in temp_tablespace_results:
            temp_sql = """
            INSERT INTO oracle_temp_tablespace(
                tags, host, port, service_name, temptablespace_name,
                total_size, used_size, percent_used, check_time
            ) VALUES (
                '{}', '{}', {}, '{}', '{}',
                {}, {}, {}, '{}'
            )
            """.format(
                tags, host, port, service_name, ts[0],
                ts[1], ts[2], ts[3], check_time
            )
            mysql_exec(temp_sql)
        
        archive_table(tags, 'oracle_temp_tablespace')
        checklog.logger.info('{}:临时表空间信息采集完成'.format(tags))
        
        # 5. Undo 表空间 - 简化查询
        clear_table(tags, 'oracle_undo_tablespace')
        
        cursor.execute("SELECT tablespace_name FROM dba_tablespaces WHERE contents = 'UNDO'")
        undo_tablespace_names = [row[0] for row in cursor.fetchall()]
        
        undo_tablespace_results = []
        for ts_name in undo_tablespace_names:
            try:
                cursor.execute(f"SELECT NVL(SUM(bytes)/1024/1024, 0) FROM dba_data_files WHERE tablespace_name = '{ts_name}'")
                total_mb = round(float(cursor.fetchone()[0]), 2)
                
                cursor.execute(f"SELECT NVL(SUM(bytes)/1024/1024, 0) FROM dba_free_space WHERE tablespace_name = '{ts_name}'")
                free_mb = round(float(cursor.fetchone()[0]), 2)
                
                used_mb = round(total_mb - free_mb, 2)
                used_percent = round((used_mb / total_mb * 100) if total_mb > 0 else 0, 2)
                
                undo_tablespace_results.append((ts_name, total_mb, used_mb, used_percent))
            except:
                continue
        
        for ts in undo_tablespace_results:
            undo_sql = """
            INSERT INTO oracle_undo_tablespace(
                tags, host, port, service_name, undotablespace_name,
                total_size, used_size, percent_used, check_time
            ) VALUES (
                '{}', '{}', {}, '{}', '{}',
                {}, {}, {}, '{}'
            )
            """.format(
                tags, host, port, service_name, ts[0],
                ts[1], ts[2], ts[3], check_time
            )
            mysql_exec(undo_sql)
        
        archive_table(tags, 'oracle_undo_tablespace')
        checklog.logger.info('{}:Undo 表空间信息采集完成'.format(tags))
        
        # 6. 控制文件
        try:
            clear_table(tags, 'oracle_controlfile')
            cursor.execute("SELECT name, block_size FROM v$controlfile")
            controlfile_results = cursor.fetchall()
            for cf in controlfile_results:
                control_sql = """
                INSERT INTO oracle_controlfile(
                    tags, host, port, service_name, name, size, check_time
                ) VALUES (
                    '{}', '{}', {}, '{}', '{}', {}, '{}'
                )
                """.format(tags, host, port, service_name, cf[0], cf[1], check_time)
                mysql_exec(control_sql)
            checklog.logger.info('{}:控制文件信息采集完成 ({} 个)'.format(tags, len(controlfile_results)))
        except Exception as e:
            checklog.logger.warning('{}:控制文件采集失败: {}'.format(tags, e))
        
        # 7. 重做日志
        try:
            clear_table(tags, 'oracle_redolog')
            cursor.execute("""
                SELECT l.group#, l.thread#, 'ONLINE' as type, l.sequence#, 
                       l.bytes/1024/1024 as size_mb, l.archived, l.status, m.member
                FROM v$log l, v$logfile m
                WHERE l.group# = m.group#
            """)
            redolog_results = cursor.fetchall()
            for rl in redolog_results:
                redo_sql = """
                INSERT INTO oracle_redolog(
                    tags, host, port, service_name, group_no, thread_no, type,
                    sequence_no, size, archived, status, member, check_time
                ) VALUES (
                    '{}', '{}', {}, '{}', {}, {}, '{}',
                    {}, {}, '{}', '{}', '{}', '{}'
                )
                """.format(tags, host, port, service_name, rl[0], rl[1], rl[2],
                          rl[3], rl[4], rl[5], rl[6], rl[7], check_time)
                mysql_exec(redo_sql)
            checklog.logger.info('{}:重做日志信息采集完成 ({} 个)'.format(tags, len(redolog_results)))
        except Exception as e:
            checklog.logger.warning('{}:重做日志采集失败: {}'.format(tags, e))
        
        # 8. 告警日志采集
        try:
            from check.oracle_logparser import get_oracle_alert
            # 注意：linux_params 可能为 None（本地 Docker 部署）
            linux_params_for_log = {
                'hostname': oracle_params.get('user_os', ''),
                'port': oracle_params.get('sshport_os', 22),
                'username': oracle_params.get('user_os', ''),
                'password': oracle_params.get('password_os', '')
            } if oracle_params.get('user_os') else None
            
            get_oracle_alert(tags, db_conn, oracle_params, linux_params_for_log)
        except Exception as e:
            checklog.logger.warning('{}:Oracle 告警日志采集失败: {}'.format(tags, str(e)))
        
        cursor.close()
        db_conn.close()
        
        checklog.logger.info('{}:Oracle 简化版监控完成'.format(tags))
        
    except Exception as e:
        checklog.logger.error('{}:Oracle 监控失败: {}'.format(tags, str(e)))
        # 记录失败状态
        clear_table(tags, 'oracle_stat')
        sql = "insert into oracle_stat(tags,host,port,service_name,status,check_time) values('{}','{}',{},'{}',1,'{}')".format(
            tags, host, port, service_name, check_time)
        mysql_exec(sql)
        archive_table(tags, 'oracle_stat')


if __name__ == '__main__':
    # 测试
    import django
    import os
    os.environ['DJANGO_SETTINGS_MODULE'] = 'db_monitor.settings_docker'
    django.setup()
    
    params = {
        'host': '127.0.0.1',
        'port': 1521,
        'service_name': 'free',
        'user': 'sys',
        'password': 'oracle',
        'service_name_cdb': 'free',
        'user_cdb': 'sys',
        'password_cdb': 'oracle'
    }
    
    check_oracle_simple('oracle-docker', params)

