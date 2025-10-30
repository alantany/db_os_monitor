from .settings import *

# Docker 环境配置
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.mysql',
        'NAME': 'db_monitor',
        'USER': 'root',
        'PASSWORD': 'mysqld',
        'HOST': '127.0.0.1',
        'PORT': '3306',
    }
}

# Redis 配置
CELERY_RESULT_BACKEND = 'redis://localhost:6379/1'
CELERY_BROKER_URL = 'redis://localhost:6379/2'

# 邮件告警（开发期关闭）
IS_SEND_EAMIL = 0

