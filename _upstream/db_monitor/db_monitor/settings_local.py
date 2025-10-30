from .settings import *

# 本地开发使用 SQLite，避免安装 MySQL/Oracle 客户端
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR + '/db_local.sqlite3',
    }
}

# 关闭邮件发送（本地环境）
IS_SEND_EAMIL = 0

# 若需要可选地禁用跨进程组件，保留默认即可
# 可通过如下命令指定使用本地设置：
#   DJANGO_SETTINGS_MODULE=db_monitor.settings_local python manage.py runserver 0.0.0.0:8000


