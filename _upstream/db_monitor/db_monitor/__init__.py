# coding:utf-8
from __future__ import absolute_import, unicode_literals

# 使用 PyMySQL 替代 mysqlclient
import pymysql
pymysql.install_as_MySQLdb()

# 伪装版本号以通过 Django 版本检查
pymysql.version_info = (1, 4, 0, "final", 0)
pymysql.__version__ = '1.4.0'

# 修复 PyMySQL 与 Django 2.2 在 Python 3+ 的兼容性问题
from django.db.backends.mysql.base import DatabaseWrapper
DatabaseWrapper.data_types = DatabaseWrapper.data_types.copy()
DatabaseWrapper.data_types['DateTimeField'] = 'datetime'

from django.db.backends.mysql import base
base.DatabaseOperations.last_executed_query = lambda self, cursor, sql, params: sql

# This will make sure the app is always imported when
# Django starts so that shared_task will use this app.
from .celery import app as celery_app

__all__ = ['celery_app']
