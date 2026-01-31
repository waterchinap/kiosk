import os
from typing import List, Dict, Any
from pydantic import BaseModel


class KioskConfig(BaseModel):
    """信息展示机配置"""
    # 服务器配置
    host: str = "0.0.0.0"
    port: int = 8000

    # 展示内容配置
    content_directory: str = "./static/html"
    content_list: List[str] = []
    content_durations: List[int] = []  # 每个内容的显示时长，如果为空则使用display_duration
    display_duration: int = 30  # 默认每个内容显示秒数

    # Chromium配置
    chromium_path: str = "/usr/bin/chromium"
    chromium_args: List[str] = [
        "--kiosk",
        "--disable-infobars",
        "--no-sandbox",
        "--disable-dev-shm-usage",
        "--disable-extensions",
        "--disable-plugins",
        "--disable-images",
        "--disable-javascript",
        "--start-maximized"
    ]

    # 屏幕管理配置
    use_systemd_inhibit: bool = True
    systemd_inhibit_args: List[str] = [
        "--what=sleep:idle:shutdown",
        "--mode=block"
    ]

    # 调度配置
    enable_schedule: bool = True
    schedule_timezone: str = "Asia/Shanghai"

    def expand_paths(self):
        """展开路径中的波浪号(~)"""
        self.content_directory = os.path.expanduser(self.content_directory)
        expanded_content_list = []
        for path in self.content_list:
            expanded_content_list.append(os.path.expanduser(path))
        self.content_list = expanded_content_list
        return self


def load_config(config_path: str = "config.yaml") -> KioskConfig:
    """从配置文件加载配置"""
    config_dict: Dict[str, Any] = {}

    # 如果配置文件存在，则读取它
    if os.path.exists(config_path):
        import yaml
        with open(config_path, 'r', encoding='utf-8') as f:
            config_dict = yaml.safe_load(f) or {}

    # 从环境变量覆盖配置
    env_overrides = {}
    for field_name in KioskConfig.__annotations__:
        env_var = f"KIOSK_{field_name.upper()}"
        if env_var in os.environ:
            env_value = os.environ[env_var]
            # 对于列表类型的环境变量，按逗号分割
            if field_name in ['content_list', 'chromium_args', 'systemd_inhibit_args']:
                env_overrides[field_name] = env_value.split(',')
            else:
                # 尝试转换为相应类型
                field_type = KioskConfig.__annotations__[field_name]
                if field_type == int:
                    env_overrides[field_name] = int(env_value)
                elif field_type == bool:
                    env_overrides[field_name] = env_value.lower() in ('true', '1', 'yes', 'on')
                else:
                    env_overrides[field_name] = env_value

    config_dict.update(env_overrides)

    # 创建配置对象并展开路径
    config = KioskConfig(**config_dict)
    return config.expand_paths()


# 默认配置实例
DEFAULT_CONFIG = KioskConfig()