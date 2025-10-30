# coding:utf-8
from django.shortcuts import render
from django.views import View


class DashboardView(View):
    """简易 Dashboard 视图"""
    
    def get(self, request):
        return render(request, 'dashboard.html')

