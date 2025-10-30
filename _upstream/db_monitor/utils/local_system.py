# encoding:utf-8
"""
本地系统信息采集工具
用于在单机部署环境下直接采集本机系统信息，避免 SSH 连接
"""

import subprocess
import platform
import os
import re


def is_local_host(host):
    """
    判断是否是本地主机
    
    Args:
        host: 主机地址
        
    Returns:
        bool: 是否是本地主机
    """
    return host in ['127.0.0.1', 'localhost', '::1']


def run_command(cmd, shell=False):
    """
    执行本地命令
    
    Args:
        cmd: 命令（字符串或列表）
        shell: 是否使用 shell 执行
        
    Returns:
        (stdout, stderr, returncode): 命令输出和返回码
    """
    try:
        if isinstance(cmd, str) and not shell:
            cmd = cmd.split()
        
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=10,
            shell=shell
        )
        return result.stdout, result.stderr, result.returncode
    except Exception as e:
        return '', str(e), -1


def get_system_info():
    """
    获取系统基础信息
    
    Returns:
        dict: 系统信息
    """
    info = {
        'hostname': platform.node(),
        'system': platform.system(),  # Darwin, Linux, Windows
        'release': platform.release(),
        'version': platform.version(),
        'machine': platform.machine(),  # x86_64, arm64
        'processor': platform.processor(),
    }
    return info


def get_cpu_info_macos():
    """
    获取 macOS CPU 信息
    
    Returns:
        dict: CPU 信息
    """
    info = {}
    
    # CPU 型号
    stdout, _, _ = run_command('sysctl -n machdep.cpu.brand_string')
    info['cpu_model'] = stdout.strip()
    
    # CPU 核心数
    stdout, _, _ = run_command('sysctl -n hw.physicalcpu')
    info['cpu_cores'] = stdout.strip()
    
    # CPU 逻辑核心数
    stdout, _, _ = run_command('sysctl -n hw.logicalcpu')
    info['cpu_threads'] = stdout.strip()
    
    # CPU 频率（Hz）
    stdout, _, _ = run_command('sysctl -n hw.cpufrequency')
    if stdout.strip():
        freq_hz = int(stdout.strip())
        info['cpu_speed'] = f"{freq_hz / 1e9:.2f} GHz"
    else:
        info['cpu_speed'] = 'Unknown'
    
    return info


def get_cpu_usage_macos():
    """
    获取 macOS CPU 使用率
    
    Returns:
        dict: CPU 使用情况
    """
    # 使用 top 命令获取 CPU 使用率
    stdout, _, _ = run_command('top -l 1 -n 0', shell=True)
    
    info = {
        'cpu_user': 0.0,
        'cpu_sys': 0.0,
        'cpu_idle': 0.0,
        'cpu_used': 0.0
    }
    
    # 解析输出
    # CPU usage: 2.56% user, 8.97% sys, 88.46% idle
    cpu_line = [line for line in stdout.split('\n') if 'CPU usage' in line]
    if cpu_line:
        match = re.search(r'(\d+\.\d+)%\s+user,\s+(\d+\.\d+)%\s+sys,\s+(\d+\.\d+)%\s+idle', cpu_line[0])
        if match:
            info['cpu_user'] = float(match.group(1))
            info['cpu_sys'] = float(match.group(2))
            info['cpu_idle'] = float(match.group(3))
            info['cpu_used'] = 100.0 - info['cpu_idle']
    
    # Load average
    stdout, _, _ = run_command('sysctl -n vm.loadavg')
    # 输出格式: { 1.23 2.34 3.45 }
    if stdout.strip():
        loads = re.findall(r'[\d.]+', stdout)
        if len(loads) >= 3:
            info['load1'] = float(loads[0])
            info['load5'] = float(loads[1])
            info['load15'] = float(loads[2])
    
    return info


def get_memory_info_macos():
    """
    获取 macOS 内存信息
    
    Returns:
        dict: 内存信息
    """
    info = {}
    
    # 总内存（字节）
    stdout, _, _ = run_command('sysctl -n hw.memsize')
    if stdout.strip():
        mem_bytes = int(stdout.strip())
        info['memtotal'] = mem_bytes / (1024 ** 3)  # GB
        info['memtotal_mb'] = mem_bytes / (1024 ** 2)  # MB
    
    # 使用 vm_stat 获取内存使用情况
    stdout, _, _ = run_command('vm_stat')
    
    page_size = 4096  # macOS 默认页大小
    
    # 解析 vm_stat 输出
    pages_free = 0
    pages_active = 0
    pages_inactive = 0
    pages_speculative = 0
    pages_wired = 0
    
    for line in stdout.split('\n'):
        if 'Pages free' in line:
            pages_free = int(re.search(r'(\d+)', line).group(1))
        elif 'Pages active' in line:
            pages_active = int(re.search(r'(\d+)', line).group(1))
        elif 'Pages inactive' in line:
            pages_inactive = int(re.search(r'(\d+)', line).group(1))
        elif 'Pages speculative' in line:
            pages_speculative = int(re.search(r'(\d+)', line).group(1))
        elif 'Pages wired down' in line:
            pages_wired = int(re.search(r'(\d+)', line).group(1))
    
    # 计算内存使用
    mem_used_bytes = (pages_active + pages_wired) * page_size
    mem_free_bytes = (pages_free + pages_speculative) * page_size
    
    info['mem_used'] = (mem_used_bytes / mem_bytes) * 100 if 'memtotal' in info else 0
    info['mem_used_mb'] = mem_used_bytes / (1024 ** 2)
    info['mem_free'] = (mem_free_bytes / mem_bytes) * 100 if 'memtotal' in info else 0
    info['mem_cache'] = (pages_inactive * page_size / mem_bytes) * 100 if 'memtotal' in info else 0
    
    # Swap 信息
    stdout, _, _ = run_command('sysctl -n vm.swapusage')
    # 输出格式: total = 2048.00M  used = 123.45M  free = 1924.55M
    if stdout.strip():
        match = re.search(r'total\s*=\s*([\d.]+)([MG])\s+used\s*=\s*([\d.]+)([MG])\s+free\s*=\s*([\d.]+)([MG])', stdout)
        if match:
            swap_total = float(match.group(1))
            swap_used = float(match.group(3))
            swap_free = float(match.group(5))
            
            # 转换为百分比
            if swap_total > 0:
                info['swap_used'] = (swap_used / swap_total) * 100
                info['swap_free'] = (swap_free / swap_total) * 100
            else:
                info['swap_used'] = 0
                info['swap_free'] = 100
    
    return info


def get_disk_info_macos():
    """
    获取 macOS 磁盘信息
    
    Returns:
        dict: 磁盘信息
    """
    stdout, _, _ = run_command('df -h /')
    
    info = {}
    
    lines = stdout.strip().split('\n')
    if len(lines) >= 2:
        # 第二行是根分区信息
        parts = lines[1].split()
        if len(parts) >= 5:
            info['disk_total'] = parts[1]
            info['disk_used'] = parts[2]
            info['disk_free'] = parts[3]
            info['disk_used_percent'] = parts[4].rstrip('%')
    
    return info


def get_network_info_macos():
    """
    获取 macOS 网络信息
    
    Returns:
        dict: 网络信息
    """
    stdout, _, _ = run_command('netstat -ib')
    
    info = {
        'recv_bytes': 0,
        'send_bytes': 0
    }
    
    # 解析网络接口统计
    # 跳过lo0（回环接口），统计en0等物理接口
    for line in stdout.split('\n')[1:]:  # 跳过表头
        if not line.strip():
            continue
        parts = line.split()
        if len(parts) >= 10 and parts[0].startswith('en'):
            try:
                info['recv_bytes'] += int(parts[6])
                info['send_bytes'] += int(parts[9])
            except (ValueError, IndexError):
                continue
    
    # 转换为 KB/s (需要两次采集计算差值，这里先返回总量)
    info['recv_kbps'] = 0  # 需要时间差计算
    info['send_kbps'] = 0
    
    return info


def get_process_info_macos():
    """
    获取 macOS 进程信息
    
    Returns:
        dict: 进程信息
    """
    stdout, _, _ = run_command('ps aux')
    
    lines = stdout.strip().split('\n')
    
    info = {
        'process_total': len(lines) - 1,  # 减去表头
        'proc_running': 0,
        'proc_sleeping': 0,
        'proc_zombie': 0
    }
    
    # macOS ps 命令的 STAT 列格式不同，简化处理
    # 可以用 top 获取更准确的信息
    stdout, _, _ = run_command('top -l 1 -n 0 | grep "Processes:"', shell=True)
    # 输出: Processes: 456 total, 3 running, 453 sleeping, 1823 threads
    if stdout.strip():
        match = re.search(r'(\d+)\s+total,\s+(\d+)\s+running', stdout)
        if match:
            info['process_total'] = int(match.group(1))
            info['proc_running'] = int(match.group(2))
    
    return info


def get_disk_usage_macos():
    """
    获取 macOS 磁盘使用率信息
    
    Returns:
        list: 磁盘使用率列表，每个元素是 (dev, total_size, used_size, free_size, used_percent, mount_point)
    """
    stdout, _, _ = run_command('df -h')
    
    disk_list = []
    
    if not stdout.strip():
        return disk_list
    
    lines = stdout.strip().split('\n')
    
    # 跳过表头
    for line in lines[1:]:
        if not line.strip():
            continue
        
        parts = line.split()
        if len(parts) < 5:
            continue
        
        # macOS df -h 输出格式：
        # Filesystem            Size    Used   Avail Capacity iused ifree %iused  Mounted on
        # /dev/disk3s1s1       460Gi    10Gi    34Gi    24%    426k  361M    0%   /
        # devfs                219Ki   219Ki     0Bi   100%     757     0  100%   /dev
        
        filesystem = parts[0]
        size = parts[1]
        used = parts[2]
        avail = parts[3]
        capacity = parts[4].rstrip('%')
        
        # 挂载点可能在最后几个字段中
        mount_point = ' '.join(parts[9:]) if len(parts) > 9 else (parts[8] if len(parts) > 8 else '')
        
        # 提取设备名（如 disk3s1s1）
        if filesystem.startswith('/dev/'):
            dev = filesystem.replace('/dev/', '')
        else:
            dev = filesystem
        
        # 转换大小（GB）
        def parse_size(size_str):
            """解析大小字符串，如 '500Gi', '200G', '0Bi'"""
            size_str = size_str.upper().strip()
            
            # 处理特殊情况：0B, 0Bi, 0Ki, 0Mi, 0Gi
            if '0B' in size_str or size_str == '0':
                return 0.0
            
            # 使用正则表达式匹配数值和单位
            import re
            
            # 匹配格式：数字 + 单位（Gi, GB, Mi, MB, Ki, KB, Bi, B）
            match = re.match(r'^([\d.]+)(GI|GB|G|MI|MB|M|KI|KB|K|BI|B)?$', size_str)
            if match:
                num_str = match.group(1)
                unit = match.group(2) if match.group(2) else ''
                
                try:
                    num = float(num_str)
                except ValueError:
                    return 0.0
                
                if unit in ['GI', 'GB', 'G']:
                    return num
                elif unit in ['MI', 'MB', 'M']:
                    return num / 1024
                elif unit in ['KI', 'KB', 'K']:
                    return num / (1024 * 1024)
                elif unit in ['BI', 'B']:
                    return num / (1024 * 1024 * 1024)
                else:
                    # 没有单位，假设是 GB
                    return num
            else:
                # 无法解析，返回 0
                return 0.0
        
        total_size_gb = parse_size(size)
        used_size_gb = parse_size(used)
        free_size_gb = parse_size(avail)
        
        try:
            used_percent = float(capacity)
        except ValueError:
            used_percent = 0.0
        
        disk_list.append((
            dev,
            total_size_gb * 1024,  # 转换为 MB（与 Linux 格式一致）
            used_size_gb * 1024,
            free_size_gb * 1024,
            used_percent,
            mount_point
        ))
    
    return disk_list


def get_disk_io_macos():
    """
    获取 macOS 磁盘 IO 统计信息
    使用 iostat 命令采集
    
    Returns:
        list: 磁盘 IO 统计列表，每个元素是一个字典
    """
    import time
    
    # macOS iostat 格式：
    #              disk0               disk1
    #    KB/t  tps  MB/s     KB/t  tps  MB/s
    #   16.85  376  6.18    49.00    0  0.00
    
    # 使用 -w 1 采集两次，获取差值
    stdout, _, _ = run_command('iostat -d -w 1 -c 2')
    
    io_stats = []
    
    if not stdout.strip():
        return io_stats
    
    lines = stdout.strip().split('\n')
    
    if len(lines) < 3:
        return io_stats
    
    # 第一行：设备名称
    header_line = lines[0]
    devices = []
    for col in header_line.strip().split():
        if col.startswith('disk'):
            devices.append(col)
    
    if not devices:
        return io_stats
    
    # 第三行：第一次采集的平均值（跳过第二行标题）
    # 第四行：第二次采集的平均值（当前值）
    if len(lines) >= 4:
        # 使用第二次采集的数据（第四行）
        data_line = lines[3]
    elif len(lines) >= 3:
        # 只有一次采集（第三行）
        data_line = lines[2]
    else:
        return io_stats
    
    # 解析数据行
    parts = data_line.strip().split()
    
    # 每3列一组（KB/t, tps, MB/s）
    for i, dev in enumerate(devices):
        if i * 3 + 2 < len(parts):
            try:
                kb_per_transfer = float(parts[i * 3])
                tps = float(parts[i * 3 + 1])  # 每秒传输次数（IOPS）
                mb_per_sec = float(parts[i * 3 + 2])  # 每秒 MB
                
                # macOS iostat 不区分读写，我们需要估算
                # 假设读写各占一半（实际可以根据磁盘写入模式调整）
                rd_s = max(0, tps / 2)  # 每秒读请求数
                wr_s = max(0, tps / 2)  # 每秒写请求数
                rd_m_s = max(0, mb_per_sec / 2)  # 每秒读 MB
                wr_m_s = max(0, mb_per_sec / 2)  # 每秒写 MB
                rd_avgkb = kb_per_transfer if rd_s > 0 else 0
                wr_avgkb = kb_per_transfer if wr_s > 0 else 0
                io_s = tps  # IOPS（总传输次数）
                
                # 估算繁忙度（基于 IOPS，简单估算）
                busy = min(100, max(0, (tps / 100) * 10))  # 简单估算
                
                io_stats.append({
                    'dev': dev,
                    'rd_s': round(rd_s, 2),
                    'rd_avgkb': round(rd_avgkb, 2),
                    'rd_m_s': round(rd_m_s, 2),
                    'rd_mrg_s': 0,  # macOS 不支持
                    'rd_cnc': 0,  # macOS 不支持
                    'rd_rt': 0,  # macOS 不支持
                    'wr_s': round(wr_s, 2),
                    'wr_avgkb': round(wr_avgkb, 2),
                    'wr_m_s': round(wr_m_s, 2),
                    'wr_mrg_s': 0,  # macOS 不支持
                    'wr_cnc': 0,  # macOS 不支持
                    'wr_rt': 0,  # macOS 不支持
                    'busy': round(busy, 2),
                    'in_prg': 0,  # macOS 不支持
                    'io_s': round(io_s, 2),
                    'qtime': 0,  # macOS 不支持
                    'stime': 0,  # macOS 不支持
                })
            except (ValueError, IndexError) as e:
                # 跳过解析失败的行
                continue
    
    return io_stats


def get_local_system_stats():
    """
    获取本地系统完整监控数据（macOS）
    
    Returns:
        dict: 完整的系统监控数据
    """
    if platform.system() != 'Darwin':
        raise NotImplementedError(f"Unsupported system: {platform.system()}")
    
    stats = {}
    
    # 基础信息
    stats.update(get_system_info())
    
    # CPU 信息
    stats.update(get_cpu_info_macos())
    stats.update(get_cpu_usage_macos())
    
    # 内存信息
    stats.update(get_memory_info_macos())
    
    # 磁盘信息
    stats.update(get_disk_info_macos())
    
    # 网络信息
    stats.update(get_network_info_macos())
    
    # 进程信息
    stats.update(get_process_info_macos())
    
    # 运行天数
    stdout, _, _ = run_command('sysctl -n kern.boottime')
    # 输出: { sec = 1698649200, usec = 0 } Mon Oct 30 02:00:00 2023
    if stdout.strip():
        match = re.search(r'sec\s*=\s*(\d+)', stdout)
        if match:
            boot_time = int(match.group(1))
            import time
            uptime_seconds = time.time() - boot_time
            stats['updays'] = uptime_seconds / 86400
    
    return stats


if __name__ == '__main__':
    # 测试代码
    print("=== 系统信息 ===")
    print(f"是否本地主机(127.0.0.1): {is_local_host('127.0.0.1')}")
    print(f"是否本地主机(192.168.1.1): {is_local_host('192.168.1.1')}")
    
    print("\n=== 完整监控数据 ===")
    try:
        stats = get_local_system_stats()
        for key, value in sorted(stats.items()):
            print(f"{key:20s}: {value}")
    except Exception as e:
        print(f"错误: {e}")

