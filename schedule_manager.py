import logging
import threading
import time
from typing import List, Callable, Optional
from datetime import datetime, timedelta
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger


logger = logging.getLogger(__name__)


class ScheduleManager:
    """调度管理器，负责内容切换的定时任务"""
    
    def __init__(self, switch_callback: Callable[[str], bool], display_duration: int = 30):
        self.switch_callback = switch_callback
        self.display_duration = display_duration
        self.scheduler = BackgroundScheduler()
        self.content_list: List[str] = []
        self.current_index = 0
        self.is_running = False
        
    def set_content_list(self, content_list: List[str]):
        """设置要展示的内容列表"""
        self.content_list = content_list
        logger.info(f"内容列表已设置，共{len(content_list)}个项目")
        
    def start_scheduling(self):
        """开始调度"""
        if not self.content_list:
            logger.warning("内容列表为空，无法开始调度")
            return False
            
        if self.is_running:
            logger.info("调度已在运行")
            return True
            
        # 添加轮播任务
        self.scheduler.add_job(
            self._switch_content,
            trigger=IntervalTrigger(seconds=self.display_duration),
            id='content_switch',
            name='切换展示内容',
            replace_existing=True
        )
        
        self.scheduler.start()
        self.is_running = True
        
        # 立即显示第一个内容
        if self.content_list:
            self._switch_content()
        
        logger.info(f"内容轮播已启动，每{self.display_duration}秒切换一次")
        return True
    
    def stop_scheduling(self):
        """停止调度"""
        if self.scheduler.running:
            self.scheduler.shutdown()
            self.is_running = False
            logger.info("内容轮播已停止")
    
    def _switch_content(self):
        """切换到下一个内容"""
        if not self.content_list:
            logger.warning("内容列表为空，无法切换内容")
            return
            
        # 获取下一个内容
        next_url = self.content_list[self.current_index]
        
        logger.info(f"切换到内容: {next_url} (第{self.current_index + 1}/{len(self.content_list)}个)")
        
        # 调用回调函数切换内容
        success = self.switch_callback(next_url)
        
        if success:
            # 更新索引到下一个内容
            self.current_index = (self.current_index + 1) % len(self.content_list)
        else:
            logger.error(f"切换内容失败: {next_url}")
    
    def update_display_duration(self, new_duration: int):
        """更新显示时长"""
        if new_duration <= 0:
            logger.error("显示时长必须大于0")
            return False
            
        self.display_duration = new_duration
        
        # 重新安排任务
        if self.is_running:
            self.scheduler.reschedule_job(
                'content_switch',
                trigger=IntervalTrigger(seconds=self.display_duration)
            )
            logger.info(f"显示时长已更新为{self.display_duration}秒")
        
        return True
    
    def get_current_content_info(self) -> dict:
        """获取当前内容信息"""
        if not self.content_list:
            return {
                "current_index": -1,
                "total_items": 0,
                "current_content": None,
                "next_switch_in": 0
            }
        
        # 计算下次切换剩余时间
        job = self.scheduler.get_job('content_switch')
        if job:
            # 获取下次运行时间
            next_run_time = job.next_run_time
            if next_run_time:
                # 确保两个datetime对象具有相同的timezone信息
                now = datetime.now(next_run_time.tzinfo) if next_run_time.tzinfo else datetime.now()
                seconds_remaining = (next_run_time - now).total_seconds()
            else:
                seconds_remaining = 0
        else:
            seconds_remaining = 0
            
        return {
            "current_index": self.current_index,
            "total_items": len(self.content_list),
            "current_content": self.content_list[self.current_index] if self.content_list else None,
            "next_switch_in": max(0, int(seconds_remaining))
        }