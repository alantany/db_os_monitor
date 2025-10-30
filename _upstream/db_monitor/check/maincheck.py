# encoding:utf-8

# 条件导入 Oracle 模块（使用简化版）
try:
    from check.check_oracle_simple import check_oracle_simple as check_oracle
    ORACLE_AVAILABLE = True
except ImportError:
    ORACLE_AVAILABLE = False
    print("Warning: cx_Oracle not available, Oracle monitoring disabled")

from check.check_linux import check_linux
from check.check_mysql import check_mysql
from check.check_redis import check_redis
from check.alarm import check_alarm
from utils.tools import clear_table,archive_table,mysql_query
from multiprocessing import Process

def checkall():
    # all minitoring servers
    linux_list = mysql_query('select tags,host,sshport,user,password from linux_list')
    oracle_list = mysql_query(
        'select t1.tags,t1.host,t1.port,t1.service_name,t1.db_user,t1.db_password,t1.db_user_cdb,t1.db_password_cdb,t1.service_name_cdb,'
        't2.user,t2.password,t2.sshport,t1.db_version from oracle_list t1 left join linux_list t2  on t1.linux_tags=t2.tags ')

    mysql_list = mysql_query(
        'select t1.tags,t1.host,t1.port,t1.db_user,t1.db_password,t2.user,t2.password,t2.sshport,t1.db_version'
        ' from mysql_list t1 left join linux_list t2 on t1.linux_tags=t2.tags')

    redis_list = mysql_query(
        'select t1.tags,t1.host,t1.port,t1.redis_version,t1.password,t2.user,t2.password,t2.sshport'
        ' from redis_list t1 left join linux_list t2 on t1.linux_tags=t2.tags')

    # check_linux
    # 注意：在 Celery 环境中直接执行而不创建子进程
    if linux_list:
        for each in linux_list:
            tags = each[0]
            linux_params = {
                'hostname': each[1],
                'port': each[2],
                'username':  each[3],
                'password': each[4]
            }
            try:
                check_linux(tags, linux_params)
            except Exception as e:
                print(f"Linux check failed for {tags}: {e}")

    if oracle_list and ORACLE_AVAILABLE:
        for each in oracle_list:
            tags = each[0]
            oracle_params = {
                'host': each[1],
                'port': each[2],
                'service_name': each[3],
                'user': each[4],
                'password': each[5],
                'user_cdb': each[6],
                'password_cdb': each[7],
                'service_name_cdb': each[8],
                'user_os': each[9],
                'password_os': each[10],
                'sshport_os': each[11],
                'db_version': each[12]
            }
            try:
                check_oracle(tags, oracle_params)
            except Exception as e:
                print(f"Oracle check failed for {tags}: {e}")

    if mysql_list:
        for each in mysql_list:
            tags = each[0]
            mysql_params = {
                'host': each[1],
                'port': each[2],
                'user': each[3],
                'password': each[4],
                'user_os': each[5],
                'password_os': each[6],
                'sshport_os':each[7]
            }
            try:
                check_mysql(tags, mysql_params)
            except Exception as e:
                print(f"MySQL check failed for {tags}: {e}")

    if redis_list:
        for each in redis_list:
            tags = each[0]
            redis_params = {
                'host': each[1],
                'port': each[2],
                'version': each[3],
                'password': each[4],
                'user_os': each[5],
                'password_os': each[6],
                'sshport_os':each[7]            }
            try:
                check_redis(tags, redis_params)
            except Exception as e:
                print(f"Redis check failed for {tags}: {e}")

    # 告警
    check_alarm()



