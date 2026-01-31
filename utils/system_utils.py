import subprocess
import logging
from typing import Optional, List
from pathlib import Path


logger = logging.getLogger(__name__)


def check_chromium_installed(chromium_path: str = "/usr/bin/chromium") -> bool:
    """检查Chromium是否已安装"""
    try:
        result = subprocess.run([chromium_path, "--version"], 
                              capture_output=True, text=True, timeout=5)
        return result.returncode == 0
    except FileNotFoundError:
        logger.error(f"Chromium未找到: {chromium_path}")
        return False
    except Exception as e:
        logger.error(f"检查Chromium版本时出错: {e}")
        return False


def get_system_info() -> dict:
    """获取系统信息"""
    import psutil
    import platform
    
    try:
        # CPU信息
        cpu_percent = psutil.cpu_percent(interval=1)
        cpu_count = psutil.cpu_count()
        
        # 内存信息
        memory = psutil.virtual_memory()
        memory_used_gb = round(memory.used / (1024**3), 2)
        memory_total_gb = round(memory.total / (1024**3), 2)
        memory_percent = memory.percent
        
        # 磁盘信息
        disk_usage = psutil.disk_usage('/')
        disk_used_gb = round(disk_usage.used / (1024**3), 2)
        disk_total_gb = round(disk_usage.total / (1024**3), 2)
        disk_percent = disk_usage.percent
        
        # 系统信息
        system_info = {
            "platform": platform.system(),
            "platform_release": platform.release(),
            "platform_version": platform.version(),
            "architecture": platform.architecture()[0],
            "hostname": platform.node(),
            "processor": platform.processor(),
            "cpu_count": cpu_count,
            "cpu_percent": cpu_percent,
            "memory_used_gb": memory_used_gb,
            "memory_total_gb": memory_total_gb,
            "memory_percent": memory_percent,
            "disk_used_gb": disk_used_gb,
            "disk_total_gb": disk_total_gb,
            "disk_percent": disk_percent,
        }
        
        return system_info
    except Exception as e:
        logger.error(f"获取系统信息时出错: {e}")
        return {}


def run_system_command(command: List[str], timeout: int = 30) -> tuple[bool, str]:
    """运行系统命令"""
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout
        )
        success = result.returncode == 0
        output = result.stdout if success else result.stderr
        return success, output
    except subprocess.TimeoutExpired:
        logger.error(f"命令超时: {' '.join(command)}")
        return False, "命令执行超时"
    except Exception as e:
        logger.error(f"执行命令时出错: {e}")
        return False, str(e)


def check_systemd_inhibit_available() -> bool:
    """检查systemd-inhibit是否可用"""
    try:
        result = subprocess.run(['systemd-inhibit', '--help'], 
                              capture_output=True, text=True, timeout=5)
        return result.returncode == 0
    except FileNotFoundError:
        logger.warning("systemd-inhibit未找到，请确保systemd已安装")
        return False
    except Exception as e:
        logger.error(f"检查systemd-inhibit时出错: {e}")
        return False