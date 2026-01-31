import subprocess
import logging
import threading
import time
from typing import Optional
from utils.system_utils import run_system_command, check_systemd_inhibit_available


logger = logging.getLogger(__name__)


class ScreenManager:
    """屏幕管理器，负责防止屏幕熄灭"""
    
    def __init__(self, use_systemd_inhibit: bool = True):
        self.use_systemd_inhibit = use_systemd_inhibit
        self.inhibit_process: Optional[subprocess.Popen] = None
        self.keep_alive_thread: Optional[threading.Thread] = None
        self.stop_keep_alive = threading.Event()
        
    def start_inhibit(self):
        """启动systemd-inhibit来防止系统睡眠"""
        if not self.use_systemd_inhibit:
            logger.info("未启用systemd-inhibit")
            return

        if not check_systemd_inhibit_available():
            logger.warning("systemd-inhibit不可用，尝试其他方法防止屏幕熄灭")
            self._start_keep_alive_thread()
            return

        try:
            # 使用systemd-inhibit运行一个阻塞进程，使用正确的参数
            cmd = ['systemd-inhibit', '--what=sleep:idle:shutdown', '--mode=block', 'sleep', 'infinity']
            self.inhibit_process = subprocess.Popen(cmd)
            logger.info("systemd-inhibit已启动，防止系统睡眠、空闲和关机")
        except Exception as e:
            logger.error(f"启动systemd-inhibit失败: {e}")
            # 如果systemd-inhibit失败，回退到其他方法
            self._start_keep_alive_thread()
    
    def _start_keep_alive_thread(self):
        """启动保活线程，定期发送信号防止屏幕熄灭"""
        if self.keep_alive_thread is None or not self.keep_alive_thread.is_alive():
            self.stop_keep_alive = threading.Event()
            self.keep_alive_thread = threading.Thread(target=self._keep_screen_alive, daemon=True)
            self.keep_alive_thread.start()
            logger.info("屏幕保活线程已启动")
    
    def _keep_screen_alive(self):
        """通过定期执行命令保持屏幕活跃"""
        while not self.stop_keep_alive.wait(60):  # 每分钟执行一次
            try:
                # 在Wayland环境下，可能需要使用不同的命令
                # 尝试使用swaymsg（如果使用sway）或其它方式
                import os
                if os.getenv('WAYLAND_DISPLAY'):
                    # 对于Wayland，可能需要特定的命令
                    # 这里使用一个通用的方法：更新活动时间
                    subprocess.run(['loginctl', 'lock-sessions'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    subprocess.run(['loginctl', 'unlock-sessions'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                else:
                    # 对于X11，可以使用xset
                    subprocess.run(['xset', 'dpms', 'force', 'on'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except Exception as e:
                logger.warning(f"执行屏幕保活命令时出错: {e}")
    
    def stop_inhibit(self):
        """停止inhibit进程"""
        if self.inhibit_process:
            try:
                self.inhibit_process.terminate()
                self.inhibit_process.wait(timeout=5)
                logger.info("systemd-inhibit已停止")
            except subprocess.TimeoutExpired:
                self.inhibit_process.kill()
                logger.warning("systemd-inhibit强制终止")
            finally:
                self.inhibit_process = None
                
        if self.keep_alive_thread and self.keep_alive_thread.is_alive():
            self.stop_keep_alive.set()
            logger.info("屏幕保活线程已停止")
    
    def ensure_screen_on(self):
        """确保屏幕处于开启状态"""
        try:
            # 在Wayland环境下，可能需要特定的命令来唤醒屏幕
            import os
            if os.getenv('WAYLAND_DISPLAY'):
                # 对于Plasma Wayland，尝试使用dbus命令
                subprocess.run([
                    'dbus-send', 
                    '--print-reply', 
                    '--dest=org.kde.KWin', 
                    '/org/kde/KWin/Effect', 
                    'org.kde.KWin.Effect.loadEffect',
                    'string="login"'
                ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            else:
                # 对于X11环境
                subprocess.run(['xset', 'dpms', 'force', 'on'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception as e:
            logger.warning(f"尝试唤醒屏幕时出错: {e}")