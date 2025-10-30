#!/usr/bin/env python
# encoding:utf-8
"""
手动触发数据采集脚本
使用方法：
    source .venv/bin/activate
    export DJANGO_SETTINGS_MODULE=db_monitor.settings_docker
    python 手动采集.py
"""

import os
import django

# 设置 Django 环境
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'db_monitor.settings_docker')
django.setup()

from check.maincheck import checkall

if __name__ == '__main__':
    print("开始手动采集所有监控数据...")
    try:
        checkall()
        print("✅ 采集完成！")
        print("请刷新前端页面查看数据")
    except Exception as e:
        print(f"❌ 采集出错：{e}")
        import traceback
        traceback.print_exc()

