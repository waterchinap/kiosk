import logging
import time
import subprocess
from typing import Optional, List
from pathlib import Path
from utils.system_utils import check_chromium_installed


logger = logging.getLogger(__name__)


class KioskManager:
    """Kiosk管理器，负责控制Chromium浏览器（使用系统命令启动）"""

    def __init__(self, chromium_path: str = "/usr/bin/chromium", chromium_args: Optional[List[str]] = None):
        self.chromium_path = chromium_path
        self.chromium_args = chromium_args or [
            "--kiosk",
            "--disable-infobars",
            "--no-sandbox",
            "--disable-dev-shm-usage",
            "--disable-extensions",
            "--disable-plugins"
        ]
        self.process: Optional[subprocess.Popen] = None
        self.current_url: Optional[str] = None
        self.is_running = False

    def start_kiosk(self, url: str = "about:blank") -> bool:
        """启动Kiosk模式的浏览器"""
        if not check_chromium_installed(self.chromium_path):
            logger.error(f"Chromium未安装或路径不正确: {self.chromium_path}")
            return False

        if self.is_running:
            logger.info("Kiosk已在运行，先停止当前实例")
            self.stop_kiosk()

        try:
            # 构建命令
            cmd = [self.chromium_path] + self.chromium_args + [url]

            # 启动浏览器进程
            self.process = subprocess.Popen(cmd)
            self.current_url = url
            self.is_running = True

            logger.info(f"Kiosk模式已启动，显示URL: {url}")
            return True
        except Exception as e:
            logger.error(f"启动Kiosk模式失败: {e}")
            self.is_running = False
            return False

    def stop_kiosk(self):
        """停止Kiosk模式的浏览器"""
        if self.process:
            try:
                logger.info("正在停止Kiosk浏览器...")
                self.process.terminate()
                try:
                    self.process.wait(timeout=5)  # 等待最多5秒
                except subprocess.TimeoutExpired:
                    logger.warning("浏览器进程未能正常退出，强制终止")
                    self.process.kill()
                logger.info("Kiosk浏览器已停止")
            except Exception as e:
                logger.error(f"停止浏览器时出错: {e}")
            finally:
                self.process = None
                self.is_running = False
                self.current_url = None

    def restart_kiosk(self, url: str):
        """重启Kiosk模式的浏览器"""
        self.stop_kiosk()
        time.sleep(1)  # 等待1秒确保进程完全关闭
        return self.start_kiosk(url)

    def navigate_to(self, url: str) -> bool:
        """
        导航到新URL - 在新架构中，此功能将通过JavaScript在页面内部实现，
        因此这里仅作记录当前URL，实际导航由revealdisplay.html页面处理
        """
        logger.info(f"收到导航请求到: {url}，实际导航将由revealdisplay.html页面处理")
        self.current_url = url
        return True

    def is_kiosk_running(self) -> bool:
        """检查Kiosk是否正在运行"""
        if self.process:
            # 检查进程是否仍在运行
            return self.process.poll() is None
        return False

    def update_content_list(self, content_list: List[str]) -> List[str]:
        """更新内容列表（目前只是验证路径存在性）"""
        valid_paths = []
        for path in content_list:
            if Path(path).exists():
                valid_paths.append(path)
            else:
                logger.warning(f"内容路径不存在: {path}")
        return valid_paths
