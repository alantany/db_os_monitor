#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
通过 Docker exec 执行 Oracle SQL 查询
绕过 cx_Oracle 和 Instant Client 依赖
"""
import subprocess
import json
import re

def execute_oracle_sql(sql, container_name="oracle-db", user="sys", password="oracle", as_sysdba=True):
    """
    通过 Docker exec 执行 SQL 查询
    
    Args:
        sql: SQL 语句
        container_name: Docker 容器名
        user: Oracle 用户名
        password: Oracle 密码
        as_sysdba: 是否以 SYSDBA 身份连接
    
    Returns:
        list: 查询结果（行列表）
    """
    # 构造 SQL*Plus 命令
    sqlplus_cmd = f"{user}/{password}"
    if as_sysdba:
        sqlplus_cmd += " as sysdba"
    
    # 构造完整的 SQL（设置输出格式）
    full_sql = f"""
SET PAGESIZE 0
SET FEEDBACK OFF
SET HEADING OFF
SET LINESIZE 32767
SET TRIMSPOOL ON
SET TRIMOUT ON
SET TAB OFF
{sql};
EXIT;
"""
    
    try:
        # 执行 docker exec
        result = subprocess.run(
            ['docker', 'exec', '-i', container_name, 'sqlplus', '-S', sqlplus_cmd],
            input=full_sql,
            capture_output=True,
            text=True,
            check=True
        )
        
        # 解析输出
        output = result.stdout.strip()
        if not output or output.startswith('ORA-') or output.startswith('SP2-'):
            return []
        
        # 按行分割
        lines = [line.strip() for line in output.split('\n') if line.strip()]
        return lines
        
    except subprocess.CalledProcessError as e:
        print(f"SQL执行失败: {e}")
        print(f"错误输出: {e.stderr}")
        return []
    except Exception as e:
        print(f"执行异常: {e}")
        return []


def execute_oracle_sql_with_columns(sql, container_name="oracle-db", user="sys", password="oracle", as_sysdba=True):
    """
    执行 SQL 并返回带列名的结果
    
    Returns:
        tuple: (columns, rows)
    """
    # 构造 SQL*Plus 命令
    sqlplus_cmd = f"{user}/{password}"
    if as_sysdba:
        sqlplus_cmd += " as sysdba"
    
    # 构造完整的 SQL（包含列名）
    full_sql = f"""
SET PAGESIZE 50000
SET FEEDBACK OFF
SET HEADING ON
SET LINESIZE 32767
SET TRIMSPOOL ON
SET TRIMOUT ON
SET TAB OFF
SET COLSEP '|'
{sql};
EXIT;
"""
    
    try:
        # 执行 docker exec
        result = subprocess.run(
            ['docker', 'exec', '-i', container_name, 'sqlplus', '-S', sqlplus_cmd],
            input=full_sql,
            capture_output=True,
            text=True,
            check=True
        )
        
        # 解析输出
        output = result.stdout.strip()
        if not output or output.startswith('ORA-') or output.startswith('SP2-'):
            return [], []
        
        # 按行分割
        lines = [line for line in output.split('\n') if line.strip() and not line.strip().startswith('-')]
        
        if len(lines) < 2:
            return [], []
        
        # 第一行是列名
        header = lines[0]
        columns = [col.strip() for col in header.split('|')]
        
        # 其余是数据
        rows = []
        for line in lines[1:]:
            if line.strip():
                row = [col.strip() for col in line.split('|')]
                rows.append(row)
        
        return columns, rows
        
    except subprocess.CalledProcessError as e:
        print(f"SQL执行失败: {e}")
        print(f"错误输出: {e.stderr}")
        return [], []
    except Exception as e:
        print(f"执行异常: {e}")
        return [], []


def test_oracle_connection(container_name="oracle-db"):
    """
    测试 Oracle 连接
    """
    print("📋 测试 Docker Oracle 连接...")
    print(f"容器: {container_name}")
    print()
    
    # 测试基本查询
    sql = "SELECT banner FROM v$version WHERE ROWNUM = 1"
    result = execute_oracle_sql(sql, container_name=container_name)
    
    if result:
        print(f"✅ Oracle 版本: {result[0]}")
        return True
    else:
        print("❌ 连接失败")
        return False


if __name__ == "__main__":
    # 测试连接
    if test_oracle_connection():
        print()
        print("📊 获取表空间信息...")
        columns, rows = execute_oracle_sql_with_columns(
            "SELECT tablespace_name, status FROM dba_tablespaces",
            container_name="oracle-db"
        )
        
        if rows:
            print(f"列名: {columns}")
            for row in rows:
                print(f"  {row}")

