# -*- coding: utf-8 -*-
"""
Oracle 简化版 API - 适配 23ai
不依赖复杂的存储过程
"""

from django.http import HttpResponse
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.renderers import JSONRenderer
from utils.oracle_base import OracleBase
from .serializers import OracleTopSqlSerializer
import json


def get_oracle_params(tags):
    """获取 Oracle 连接参数"""
    from utils.tools import mysql_query
    sql = """
        SELECT host, port, service_name, db_user, db_password
        FROM oracle_list
        WHERE tags = '{}'
    """.format(tags)
    result = mysql_query(sql)
    if result:
        return {
            'host': result[0][0],
            'port': result[0][1],
            'service_name': result[0][2],
            'user': result[0][3],
            'password': result[0][4],
            'service_name_cdb': result[0][2],
            'user_cdb': result[0][3],
            'password_cdb': result[0][4]
        }
    return None


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def ApiOracleTopSqlSimple(request):
    """
    简化版 Top SQL - 直接查询系统视图
    type: cpu/phys/logic
    """
    tags = request.GET.get('tags')
    sql_type = request.GET.get('type', 'cpu')
    
    oracle_params = get_oracle_params(tags)
    if not oracle_params:
        return HttpResponse(json.dumps({'error': 'Oracle instance not found'}), 
                          content_type='application/json')
    
    try:
        db_conn = OracleBase(oracle_params).connection()
        cursor = db_conn.cursor()
        
        # 根据类型选择不同的排序
        if sql_type == 'cpu':
            # Top CPU SQL
            sql = """
                SELECT 
                    ROUND(cpu_time/1000000, 2) as cpu_seconds,
                    sql_id,
                    executions,
                    ROUND(elapsed_time/1000000, 2) as elapsed_seconds,
                    ROUND(disk_reads, 2) as disk_reads,
                    ROUND(buffer_gets, 2) as buffer_gets,
                    ROUND(rows_processed, 2) as rows_processed,
                    ROUND(cpu_time/DECODE(executions, 0, 1, executions)/1000, 2) as avg_cpu_ms,
                    ROUND(elapsed_time/DECODE(executions, 0, 1, executions)/1000, 2) as avg_elapsed_ms,
                    parsing_schema_name as schema_name,
                    module,
                    SUBSTR(sql_text, 1, 100) as sql_text
                FROM v$sql
                WHERE executions > 0
                AND parsing_schema_name NOT IN ('SYS', 'SYSTEM')
                ORDER BY cpu_time DESC
                FETCH FIRST 20 ROWS ONLY
            """
        elif sql_type == 'phys':
            # Top Physical Reads SQL
            sql = """
                SELECT 
                    ROUND(disk_reads, 2) as disk_reads,
                    sql_id,
                    executions,
                    ROUND(buffer_gets, 2) as buffer_gets,
                    ROUND(cpu_time/1000000, 2) as cpu_seconds,
                    ROUND(elapsed_time/1000000, 2) as elapsed_seconds,
                    ROUND(rows_processed, 2) as rows_processed,
                    ROUND(disk_reads/DECODE(executions, 0, 1, executions), 2) as avg_disk_reads,
                    ROUND(buffer_gets/DECODE(executions, 0, 1, executions), 2) as avg_buffer_gets,
                    parsing_schema_name as schema_name,
                    module,
                    SUBSTR(sql_text, 1, 100) as sql_text
                FROM v$sql
                WHERE executions > 0
                AND parsing_schema_name NOT IN ('SYS', 'SYSTEM')
                ORDER BY disk_reads DESC
                FETCH FIRST 20 ROWS ONLY
            """
        else:  # logic
            # Top Logical Reads SQL
            sql = """
                SELECT 
                    ROUND(buffer_gets, 2) as buffer_gets,
                    sql_id,
                    executions,
                    ROUND(disk_reads, 2) as disk_reads,
                    ROUND(cpu_time/1000000, 2) as cpu_seconds,
                    ROUND(elapsed_time/1000000, 2) as elapsed_seconds,
                    ROUND(rows_processed, 2) as rows_processed,
                    ROUND(buffer_gets/DECODE(executions, 0, 1, executions), 2) as avg_buffer_gets,
                    ROUND(disk_reads/DECODE(executions, 0, 1, executions), 2) as avg_disk_reads,
                    parsing_schema_name as schema_name,
                    module,
                    SUBSTR(sql_text, 1, 100) as sql_text
                FROM v$sql
                WHERE executions > 0
                AND parsing_schema_name NOT IN ('SYS', 'SYSTEM')
                ORDER BY buffer_gets DESC
                FETCH FIRST 20 ROWS ONLY
            """
        
        cursor.execute(sql)
        results = cursor.fetchall()
        
        # 转换为前端期望的格式
        formatted_results = []
        
        # 添加表头
        if sql_type == 'cpu':
            header = {
                'COL1': 'CPU Time(s)',
                'COL2': 'SQL ID',
                'COL3': 'Executions',
                'COL4': 'Elapsed(s)',
                'COL5': 'Disk Reads',
                'COL6': 'Buffer Gets',
                'COL7': 'Rows',
                'COL8': 'Avg CPU(ms)',
                'COL9': 'Avg Elapsed(ms)',
                'COL10': 'Schema',
                'COL11': 'Module',
                'COL12': 'SQL Text'
            }
        elif sql_type == 'phys':
            header = {
                'COL1': 'Disk Reads',
                'COL2': 'SQL ID',
                'COL3': 'Executions',
                'COL4': 'Buffer Gets',
                'COL5': 'CPU(s)',
                'COL6': 'Elapsed(s)',
                'COL7': 'Rows',
                'COL8': 'Avg Disk',
                'COL9': 'Avg Buffer',
                'COL10': 'Schema',
                'COL11': 'Module',
                'COL12': 'SQL Text'
            }
        else:
            header = {
                'COL1': 'Buffer Gets',
                'COL2': 'SQL ID',
                'COL3': 'Executions',
                'COL4': 'Disk Reads',
                'COL5': 'CPU(s)',
                'COL6': 'Elapsed(s)',
                'COL7': 'Rows',
                'COL8': 'Avg Buffer',
                'COL9': 'Avg Disk',
                'COL10': 'Schema',
                'COL11': 'Module',
                'COL12': 'SQL Text'
            }
        
        formatted_results.append(header)
        
        # 添加数据行
        for row in results:
            data_row = {
                'COL1': str(row[0]) if row[0] is not None else '0',
                'COL2': str(row[1]) if row[1] is not None else '',
                'COL3': str(row[2]) if row[2] is not None else '0',
                'COL4': str(row[3]) if row[3] is not None else '0',
                'COL5': str(row[4]) if row[4] is not None else '0',
                'COL6': str(row[5]) if row[5] is not None else '0',
                'COL7': str(row[6]) if row[6] is not None else '0',
                'COL8': str(row[7]) if row[7] is not None else '0',
                'COL9': str(row[8]) if row[8] is not None else '0',
                'COL10': str(row[9]) if row[9] is not None else '',
                'COL11': str(row[10]) if row[10] is not None else '',
                'COL12': str(row[11]) if row[11] is not None else ''
            }
            formatted_results.append(data_row)
        
        cursor.close()
        db_conn.close()
        
        serializer = OracleTopSqlSerializer(formatted_results, many=True)
        snap_json = JSONRenderer().render(serializer.data)
        return HttpResponse(snap_json)
        
    except Exception as e:
        error_msg = {'error': str(e)}
        return HttpResponse(json.dumps(error_msg), content_type='application/json')

