# encoding:utf-8

import cx_Oracle
import subprocess
import os

class DockerOracleConnection:
    """模拟 cx_Oracle 连接对象，通过 Docker 执行 SQL"""
    def __init__(self, container_name, user, password, service_name):
        self.container_name = container_name
        self.user = user
        self.password = password
        self.service_name = service_name
        self.as_sysdba = (user.lower() == 'sys')
    
    def cursor(self):
        return DockerOracleCursor(self.container_name, self.user, self.password, self.as_sysdba)
    
    def close(self):
        pass  # Docker 方式无需关闭连接


class DockerOracleCursor:
    """模拟 cx_Oracle cursor 对象"""
    def __init__(self, container_name, user, password, as_sysdba=False):
        self.container_name = container_name
        self.user = user
        self.password = password
        self.as_sysdba = as_sysdba
        self.description = None
        self._results = []
    
    def execute(self, sql):
        """执行 SQL 查询"""
        # 构造 SQL*Plus 命令
        sqlplus_cmd = f"{self.user}/{self.password}"
        if self.as_sysdba:
            sqlplus_cmd += " as sysdba"
        
        # 确保 SQL 以分号结尾
        sql = sql.strip()
        if not sql.endswith(';'):
            sql += ';'
        
        # 构造完整的 SQL
        full_sql = f"""
SET PAGESIZE 50000
SET FEEDBACK OFF
SET HEADING ON
SET LINESIZE 32767
SET TRIMSPOOL ON
SET TRIMOUT ON
SET TAB OFF
SET COLSEP '|'
{sql}
EXIT;
"""
        
        try:
            # 执行 docker exec
            result = subprocess.run(
                ['docker', 'exec', '-i', self.container_name, 'sqlplus', '-S', sqlplus_cmd],
                input=full_sql,
                capture_output=True,
                text=True,
                timeout=30
            )
            
            # 解析输出
            output = result.stdout.strip()
            if not output or 'ORA-' in output or 'SP2-' in output:
                self._results = []
                self.description = None
                return 0
            
            # 按行分割
            lines = [line for line in output.split('\n') if line.strip() and not line.strip().startswith('-')]
            
            if len(lines) < 1:
                self._results = []
                self.description = None
                return 0
            
            # 第一行是列名
            header = lines[0]
            columns = [col.strip() for col in header.split('|')]
            
            # 构造 description（cx_Oracle 格式）
            self.description = [(col, None, None, None, None, None, None) for col in columns]
            
            # 解析数据行
            self._results = []
            for line in lines[1:]:
                if line.strip():
                    # 转换数据类型：尝试将数字字符串转换为数字
                    row_data = []
                    for col in line.split('|'):
                        col = col.strip()
                        if not col:
                            row_data.append(None)
                        else:
                            # 尝试转换为数字
                            try:
                                # 尝试整数
                                if '.' not in col:
                                    row_data.append(int(col))
                                else:
                                    # 尝试浮点数
                                    row_data.append(float(col))
                            except (ValueError, TypeError):
                                # 保持为字符串
                                row_data.append(col)
                    self._results.append(tuple(row_data))
            
            return len(self._results)
            
        except subprocess.TimeoutExpired:
            print(f"SQL执行超时: {sql[:100]}...")
            self._results = []
            return 0
        except Exception as e:
            print(f"SQL执行失败: {e}")
            self._results = []
            return 0
    
    def fetchall(self):
        """获取所有结果"""
        return self._results
    
    def fetchone(self):
        """获取一行结果"""
        if self._results:
            return self._results[0]
        return None
    
    def close(self):
        pass


class OracleBase(object):
    def __init__(self, params):
        self.params = params
        self.host = self.params['host']
        self.port = self.params['port']
        self.service_name = self.params['service_name']
        self.user = self.params['user']
        self.password = self.params['password']
        self.service_name_cdb = self.params.get('service_name_cdb', self.service_name)
        self.user_cdb = self.params.get('user_cdb', self.user)
        self.password_cdb = self.params.get('password_cdb', self.password)
        
        # 检测是否应该使用 Docker 模式
        self.use_docker = self._should_use_docker()

    def _should_use_docker(self):
        """检测是否应该使用 Docker 模式"""
        # 如果是本地连接且有 Docker 容器在运行
        if self.host in ['127.0.0.1', 'localhost']:
            try:
                result = subprocess.run(
                    ['docker', 'ps', '--format', '{{.Names}}'],
                    capture_output=True,
                    text=True,
                    timeout=5
                )
                containers = result.stdout.strip().split('\n')
                # 查找 Oracle 容器
                for container in containers:
                    if 'oracle' in container.lower():
                        return True
            except:
                pass
        return False

    def connection(self):
        """创建数据库连接"""
        if self.use_docker:
            # 使用 Docker 模式
            try:
                # 查找 Oracle 容器名
                result = subprocess.run(
                    ['docker', 'ps', '--filter', 'ancestor=container-registry.oracle.com/database/free', '--format', '{{.Names}}'],
                    capture_output=True,
                    text=True,
                    timeout=5
                )
                container_name = result.stdout.strip().split('\n')[0]
                if not container_name:
                    # 尝试通过名称模糊匹配
                    result = subprocess.run(
                        ['docker', 'ps', '--format', '{{.Names}}'],
                        capture_output=True,
                        text=True,
                        timeout=5
                    )
                    containers = result.stdout.strip().split('\n')
                    for c in containers:
                        if 'oracle' in c.lower():
                            container_name = c
                            break
                
                if container_name:
                    print(f'Using Docker mode for Oracle connection: {container_name}')
                    return DockerOracleConnection(container_name, self.user, self.password, self.service_name)
            except Exception as e:
                print(f'Docker mode failed, falling back to cx_Oracle: {e}')
        
        # 使用标准 cx_Oracle
        oracle_url = '{}:{}/{}'.format(self.host, self.port, self.service_name)
        try:
            conn = cx_Oracle.connect(self.user, self.password, oracle_url)
            return conn
        except Exception as e:
            print('oracle connect error:{}'.format(e))

    def connection_cdb(self):
        """创建 CDB 数据库连接（对于 Oracle 23ai Free，与普通连接相同）"""
        if self.use_docker:
            # Docker 模式：Oracle 23ai Free 不区分 PDB/CDB
            return self.connection()
        
        # 标准模式
        oracle_url = cx_Oracle.makedsn(self.host, self.port, self.service_name_cdb)
        try:
            conn = cx_Oracle.connect(self.user_cdb, self.password_cdb, oracle_url)
            return conn
        except Exception as e:
            print('oracle connect error:{}'.format(e))

    def query_all(self,sql,db_conn=None):
        if not db_conn:
            db_conn = self.connection()
        try:
            cur = db_conn.cursor()
            cur.execute(sql)
            res = cur.fetchall()
            return res
        except Exception as e:
            print('oracle query error:{}'.format(e))

    def query_one(self,sql,db_conn=None):
        if not db_conn:
            db_conn = self.connection()
        try:
            cur = db_conn.cursor()
            cur.execute(sql)
            res = cur.fetchone()
            return res
        except Exception as e:
            print('oracle query error:{}'.format(e))

    def django_query(self,sql,db_conn=None):
        if not db_conn:
            db_conn = self.connection()
        try:
            cursor = db_conn.cursor()
            count = cursor.execute(sql)
            if count == 0:
                result = 0
            else:
                desc = cursor.description
                return [
                    dict(zip([col[0] for col in desc], row))
                    for row in cursor.fetchall()
                ]
            cursor.close()
        except Exception as e:
            print('oracle query error:{}'.format(e))

    def call_proc(self,proc,db_conn=None):
        if not db_conn:
            db_conn = self.connection()
        try:
            cursor = db_conn.cursor()
            cursor.callproc(proc)
            cursor.close()
        except Exception as e:
            print('oracle query error:{}'.format(e))

def get_connection(params):
    host = params['host']
    port = params['port']
    service_name = params['service_name']
    user = params['user']
    password = params['password']
    oracle_url = '{}:{}/{}'.format(host,port,service_name)
    try:
        conn = cx_Oracle.connect(user, password, oracle_url)
        return conn
    except Exception as e:
        print('oracle connect error:{}'.format(e))

def get_connection_cdb(params):
    host = params['host']
    port = params['port']
    service_name = params['service_name_cdb']
    user = params['user_cdb']
    password = params['password_cdb']
    oracle_url = '{}:{}/{}'.format(host,port,service_name)
    try:
        conn = cx_Oracle.connect(user, password, oracle_url)
        return conn
    except Exception as e:
        print('oracle connect error:{}'.format(e))

def query_all(db_conn,sql):
    try:
        cur = db_conn.cursor()
        cur.execute(sql)
        res = cur.fetchall()
        return res
    except Exception as e:
        print('oracle query error:{}'.format(e))

def query_one(db_conn,sql):
    try:
        cur = db_conn.cursor()
        cur.execute(sql)
        res = cur.fetchone()
        return res
    except Exception as e:
        print('oracle query error:{}'.format(e))
