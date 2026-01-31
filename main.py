import asyncio
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Body, Request
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
import uvicorn
import sys
import os
import threading
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
import json

from config import load_config, DEFAULT_CONFIG
from kiosk_manager import KioskManager
from screen_manager import ScreenManager
from schedule_manager import ScheduleManager
from utils.system_utils import get_system_info


# 设置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


# 全局变量
kiosk_manager = None
screen_manager = None
schedule_manager = None
config = None
content_server = None
content_server_thread = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用程序生命周期管理"""
    global kiosk_manager, screen_manager, schedule_manager, config, content_server, content_server_thread

    # 加载配置
    config = load_config()
    logger.info(f"配置加载完成: 服务器将在 {config.host}:{config.port} 上运行")

    # 初始化组件
    kiosk_manager = KioskManager(
        chromium_path=config.chromium_path,
        chromium_args=config.chromium_args
    )

    screen_manager = ScreenManager(use_systemd_inhibit=config.use_systemd_inhibit)

    schedule_manager = ScheduleManager(
        switch_callback=lambda url: kiosk_manager.navigate_to(url),
        display_duration=config.display_duration
    )

    # 启动屏幕管理
    screen_manager.start_inhibit()

    # 启动内容文件HTTP服务器
    content_directories = set()  # 使用集合避免重复
    for path in config.content_list:
        if os.path.isabs(path):
            abs_path = path
        else:
            abs_path = os.path.join(config.content_directory, path)
        # 添加文件所在的目录
        content_directories.add(str(Path(abs_path).parent))

    # 如果有内容目录，启动HTTP服务器
    if content_directories:
        # 我们需要一个公共的父目录来服务所有内容
        # 为了简化，我们使用content_directory作为服务根目录
        serve_dir = os.path.expanduser(config.content_directory)
        if not os.path.exists(serve_dir):
            # 如果content_directory不存在，使用第一个内容文件的目录
            if content_directories:
                serve_dir = next(iter(content_directories))

        # 启动HTTP服务器来提供内容文件
        class ContentRequestHandler(SimpleHTTPRequestHandler):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, directory=serve_dir, **kwargs)

        content_server = HTTPServer(("127.0.0.1", 0), ContentRequestHandler)
        content_server_port = content_server.server_port
        content_server_thread = threading.Thread(target=content_server.serve_forever, daemon=True)
        content_server_thread.start()
        logger.info(f"内容文件HTTP服务器已启动，端口: {content_server_port}")
    else:
        content_server = None
        content_server_port = None
        logger.warning("没有配置内容列表，无法启动内容文件HTTP服务器")

    # 构造内容列表的URL版本（使用HTTP服务器）
    if config.content_list and content_server_port:
        processed_content_list = []
        for path in config.content_list:
            if os.path.isabs(path):
                abs_path = path
            else:
                abs_path = os.path.join(config.content_directory, path)
            abs_path = os.path.abspath(abs_path)
            # 计算相对于服务目录的路径
            rel_path = os.path.relpath(abs_path, serve_dir)
            content_url = f"http://127.0.0.1:{content_server_port}/{rel_path}"
            processed_content_list.append(content_url)
    else:
        processed_content_list = []

    # 启动Kiosk（显示revealdisplay.html页面）
    # 构造revealdisplay.html的URL，包含内容列表和显示时长参数
    if processed_content_list:
        # 将内容列表编码为URL参数
        import json
        import urllib.parse
        content_param = urllib.parse.quote(json.dumps(processed_content_list))

        # 处理内容时长：如果有单独的内容时长配置，则使用；否则使用全局时长
        if hasattr(config, 'content_durations') and config.content_durations:
            # 如果有单独的内容时长配置，使用它
            duration_param = json.dumps(config.content_durations)
        else:
            # 否则使用全局时长
            duration_param = config.display_duration

        # 构造revealdisplay.html的URL，带参数，包括内容服务器端口
        display_url = f"/static/revealdisplay.html?content={content_param}&duration={duration_param}&content_server_port={content_server_port}"
    else:
        logger.warning("没有配置内容列表，Kiosk将显示空白页面")
        display_url = "/static/revealdisplay.html"

    kiosk_manager.start_kiosk(f"http://localhost:{config.port}{display_url}")

    # 启动调度管理（如果启用）
    # 在新架构中，调度由revealdisplay.html页面内的JavaScript处理
    if config.enable_schedule and processed_content_list:
        schedule_manager.set_content_list(processed_content_list)
        # 不再启动定时调度，因为由前端JavaScript处理
        logger.info("内容列表已传递给前端，由JavaScript处理定时切换")

    yield  # 应用程序运行期间

    # 清理资源
    if schedule_manager:
        schedule_manager.stop_scheduling()

    if kiosk_manager:
        kiosk_manager.stop_kiosk()

    if screen_manager:
        screen_manager.stop_inhibit()

    # 关闭内容文件HTTP服务器
    if content_server:
        content_server.shutdown()
        content_server.server_close()
        logger.info("内容文件HTTP服务器已关闭")


# 创建FastAPI应用
app = FastAPI(
    title="内网信息展示机API",
    description="管理Chromium Kiosk模式展示本地HTML内容",
    version="1.0.0",
    lifespan=lifespan
)

# 挂载静态文件目录
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/")
async def dashboard():
    """返回管理面板页面"""
    from fastapi.responses import HTMLResponse
    import pathlib

    html_path = pathlib.Path("static/index.html")
    if html_path.exists():
        with open(html_path, 'r', encoding='utf-8') as f:
            html_content = f.read()
        return HTMLResponse(content=html_content)
    else:
        # 如果HTML文件不存在，返回JSON响应
        return {
            "message": "内网信息展示机API",
            "version": "1.0.0",
            "status": "running",
            "dashboard": "Management dashboard available at / when HTML file exists",
            "api": "See API endpoints at /api/status"
        }


@app.get("/api/")
async def api_root():
    """API根路径返回API信息"""
    return {
        "message": "内网信息展示机API",
        "version": "1.0.0",
        "status": "running"
    }


@app.get("/api/status")
async def get_status():
    """获取系统状态"""
    system_info = get_system_info()

    kiosk_status = {
        "is_running": kiosk_manager.is_kiosk_running() if kiosk_manager else False,
        "current_url": kiosk_manager.current_url if kiosk_manager else None
    }

    schedule_status = None
    if schedule_manager:
        schedule_status = schedule_manager.get_current_content_info()

    config_data = config.model_dump() if config else {}
    # 移除时间戳，因为我们现在使用简化的重启流程

    return {
        "system": system_info,
        "kiosk": kiosk_status,
        "schedule": schedule_status,
        "config": config_data,
        "initialized_components": {
            "kiosk_manager": kiosk_manager is not None,
            "screen_manager": screen_manager is not None,
            "schedule_manager": schedule_manager is not None,
            "config": config is not None
        }
    }


@app.post("/api/content/switch")
async def switch_content(request_data: dict = Body(...)):
    """手动切换到指定内容 - 在新架构中，此操作将通过前端JavaScript实现"""
    file_path = request_data.get("file_path", "")

    # 展开路径中的波浪号
    expanded_path = os.path.expanduser(file_path)

    if not os.path.exists(expanded_path):
        raise HTTPException(status_code=404, detail=f"文件不存在: {expanded_path}")

    if kiosk_manager:
        file_url = f"file://{os.path.abspath(expanded_path)}"
        # 在新架构中，我们记录切换请求，实际切换由前端处理
        success = kiosk_manager.navigate_to(file_url)
        if success:
            # 可以通过WebSocket或Server-Sent Events向前端发送消息
            # 或者更新某个状态，让前端定期检查
            logger.info(f"内容切换请求已记录: {file_url}")
            return {"message": f"切换请求已发送到前端: {file_url}", "success": True}
        else:
            raise HTTPException(status_code=500, detail="记录切换请求失败")
    else:
        raise HTTPException(status_code=500, detail="Kiosk管理器未初始化")


@app.post("/api/config/update")
async def update_config(request_data: dict = Body(...)):
    """更新配置文件，需要重启服务才能生效"""
    global config

    # 读取当前配置文件
    config_path = "config.yaml"
    import yaml

    if os.path.exists(config_path):
        with open(config_path, 'r', encoding='utf-8') as f:
            current_config = yaml.safe_load(f) or {}
    else:
        current_config = {}

    # 更新配置项
    if "content_list" in request_data:
        current_config["content_list"] = request_data["content_list"]
    if "display_duration" in request_data:
        current_config["display_duration"] = request_data["display_duration"]
    if "content_durations" in request_data:
        current_config["content_durations"] = request_data["content_durations"]
    if "enable_schedule" in request_data:
        current_config["enable_schedule"] = request_data["enable_schedule"]

    # 保存配置文件
    with open(config_path, 'w', encoding='utf-8') as f:
        yaml.dump(current_config, f, default_flow_style=False, allow_unicode=True)

    # 更新全局config对象
    config = load_config()

    return {
        "message": "配置已更新到YAML文件，请重启服务以应用更改",
        "needs_restart": True,
        "updated_fields": list(request_data.keys()),
        "content_list": current_config.get("content_list", []),
        "display_duration": current_config.get("display_duration", 60)
    }


@app.post("/api/schedule/update")
async def update_schedule(request_data: dict = Body(...)):
    """更新内容列表和显示时长 - 已弃用，请使用 /api/config/update 和重启服务"""
    return {
        "message": "此API已弃用，请使用 /api/config/update 更新配置，然后重启服务",
        "deprecated": True
    }


@app.post("/api/kiosk/restart")
async def restart_kiosk():
    """重启Kiosk浏览器"""
    if kiosk_manager:
        # 重新构建revealdisplay.html的URL
        config = load_config()  # 重新加载配置

        # 使用现有的内容HTTP服务器，而不是重启它
        global content_server, content_server_thread

        # 获取当前内容服务器的端口
        content_server_port = content_server.server_port if content_server else None

        # 如果内容服务器没有运行，启动它
        if not content_server:
            content_directories = set()
            for path in config.content_list:
                if os.path.isabs(path):
                    abs_path = path
                else:
                    abs_path = os.path.join(config.content_directory, path)
                content_directories.add(str(Path(abs_path).parent))

            if content_directories:
                serve_dir = os.path.expanduser(config.content_directory)
                if not os.path.exists(serve_dir):
                    if content_directories:
                        serve_dir = next(iter(content_directories))

                class ContentRequestHandler(SimpleHTTPRequestHandler):
                    def __init__(self, *args, **kwargs):
                        super().__init__(*args, directory=serve_dir, **kwargs)

                content_server = HTTPServer(("127.0.0.1", 0), ContentRequestHandler)
                content_server_port = content_server.server_port
                content_server_thread = threading.Thread(target=content_server.serve_forever, daemon=True)
                content_server_thread.start()
                logger.info(f'内容文件HTTP服务器已启动，端口: {content_server_port}')
            else:
                content_server = None
                content_server_port = None
                logger.warning('没有配置内容列表，无法启动内容文件HTTP服务器')
        else:
            # 如果内容服务器已经在运行，获取其端口
            content_server_port = content_server.server_port
            logger.info(f'使用现有的内容文件HTTP服务器，端口: {content_server_port}')

        # 构造内容列表的URL版本（使用HTTP服务器）
        if config.content_list and content_server_port:
            processed_content_list = []
            # 获取服务目录，这应该与lifespan函数中的一致
            serve_dir = os.path.expanduser(config.content_directory)
            if not os.path.exists(serve_dir):
                # 如果content_directory不存在，使用第一个内容文件的目录
                content_directories = set()
                for path in config.content_list:
                    if os.path.isabs(path):
                        abs_path = path
                    else:
                        abs_path = os.path.join(config.content_directory, path)
                    content_directories.add(str(Path(abs_path).parent))
                if content_directories:
                    serve_dir = next(iter(content_directories))

            for path in config.content_list:
                if os.path.isabs(path):
                    abs_path = path
                else:
                    abs_path = os.path.join(config.content_directory, path)
                abs_path = os.path.abspath(abs_path)
                # 计算相对于服务目录的路径
                rel_path = os.path.relpath(abs_path, serve_dir)
                content_url = f"http://127.0.0.1:{content_server_port}/{rel_path}"
                processed_content_list.append(content_url)
        else:
            processed_content_list = []

        # 构造revealdisplay.html的URL，包含内容列表和显示时长参数
        if processed_content_list:
            import json
            import urllib.parse
            content_param = urllib.parse.quote(json.dumps(processed_content_list))

            # 处理内容时长：如果有单独的内容时长配置，则使用；否则使用全局时长
            if hasattr(config, 'content_durations') and config.content_durations:
                # 如果有单独的内容时长配置，使用它
                duration_param = json.dumps(config.content_durations)
            else:
                # 否则使用全局时长
                duration_param = config.display_duration

            display_url = f"/static/revealdisplay.html?content={content_param}&duration={duration_param}&content_server_port={content_server_port}"
        else:
            logger.warning("没有配置内容列表，Kiosk将显示空白页面")
            display_url = "/static/revealdisplay.html"

        full_url = f"http://localhost:{config.port}{display_url}"
        kiosk_manager.restart_kiosk(full_url)
        return {"message": "Kiosk已重启", "success": True}
    else:
        raise HTTPException(status_code=500, detail="Kiosk管理器未初始化")


# 移除实时更新功能，使用简化的重启流程


@app.post("/api/screen/wake")
async def wake_screen() -> dict:
    """唤醒屏幕"""
    if screen_manager:
        screen_manager.ensure_screen_on()
        return {"message": "屏幕唤醒指令已发送", "success": True}
    else:
        raise HTTPException(status_code=500, detail="屏幕管理器未初始化")


@app.post("/api/service/stop")
async def stop_service():
    """停止服务（关闭Kiosk和清理资源）"""
    global kiosk_manager, screen_manager, schedule_manager

    try:
        if schedule_manager:
            schedule_manager.stop_scheduling()
            logger.info("调度管理器已停止")

        if kiosk_manager:
            kiosk_manager.stop_kiosk()
            logger.info("Kiosk管理器已停止")

        if screen_manager:
            screen_manager.stop_inhibit()
            logger.info("屏幕管理器已停止")

        return {"message": "服务已停止，所有资源已清理", "success": True}
    except Exception as e:
        logger.error(f"停止服务时发生错误: {e}")
        raise HTTPException(status_code=500, detail=f"停止服务失败: {str(e)}")


@app.post("/api/schedule/enable")
async def enable_schedule():
    """启用调度 - 在新架构中，此操作主要记录状态"""
    global config

    if schedule_manager and config and config.content_list:
        # 重新设置内容列表
        processed_content_list = []
        for path in config.content_list:
            abs_path = path if os.path.isabs(path) else os.path.join(config.content_directory, path)
            processed_content_list.append(f"file://{os.path.abspath(abs_path)}")

        schedule_manager.set_content_list(processed_content_list)
        # 在新架构中，调度由前端JavaScript处理，这里仅记录状态
        logger.info("调度已启用（由前端JavaScript处理）")

        return {"message": "调度已启用（由前端JavaScript处理）", "success": True}
    else:
        raise HTTPException(status_code=500, detail="无法启用调度")


@app.post("/api/schedule/disable")
async def disable_schedule():
    """禁用调度 - 在新架构中，此操作主要记录状态"""
    if schedule_manager:
        # 在新架构中，调度由前端JavaScript处理，这里仅记录状态
        logger.info("调度已禁用（需前端JavaScript配合）")
        return {"message": "调度已禁用（需前端JavaScript配合）", "success": True}
    else:
        raise HTTPException(status_code=500, detail="调度管理器未初始化")


@app.post("/api/service/restart")
async def restart_service():
    """重启服务"""
    try:
        # 先停止服务
        await stop_service()

        # 稍等一下
        import asyncio
        await asyncio.sleep(1)

        # 重新初始化组件
        global kiosk_manager, screen_manager, schedule_manager, config

        # 重新加载配置
        config = load_config()

        # 重新初始化组件
        kiosk_manager = KioskManager(
            chromium_path=config.chromium_path,
            chromium_args=config.chromium_args
        )

        screen_manager = ScreenManager(use_systemd_inhibit=config.use_systemd_inhibit)

        schedule_manager = ScheduleManager(
            switch_callback=lambda url: kiosk_manager.navigate_to(url),
            display_duration=config.display_duration
        )

        # 重启所有组件
        screen_manager.start_inhibit()

        # 启动内容HTTP服务器
        global content_server, content_server_thread

        # 先关闭现有的内容服务器
        if content_server:
            content_server.shutdown()
            content_server.server_close()
            logger.info('内容文件HTTP服务器已关闭')

        # 启动新的内容HTTP服务器
        content_directories = set()
        for path in config.content_list:
            if os.path.isabs(path):
                abs_path = path
            else:
                abs_path = os.path.join(config.content_directory, path)
            content_directories.add(str(Path(abs_path).parent))

        if content_directories:
            serve_dir = os.path.expanduser(config.content_directory)
            if not os.path.exists(serve_dir):
                if content_directories:
                    serve_dir = next(iter(content_directories))

            class ContentRequestHandler(SimpleHTTPRequestHandler):
                def __init__(self, *args, **kwargs):
                    super().__init__(*args, directory=serve_dir, **kwargs)

            content_server = HTTPServer(("127.0.0.1", 0), ContentRequestHandler)
            content_server_port = content_server.server_port
            content_server_thread = threading.Thread(target=content_server.serve_forever, daemon=True)
            content_server_thread.start()
            logger.info(f'内容文件HTTP服务器已启动，端口: {content_server_port}')
        else:
            content_server = None
            content_server_port = None
            logger.warning('没有配置内容列表，无法启动内容文件HTTP服务器')

        # 构造内容列表的URL版本（使用HTTP服务器）
        if config.content_list and content_server_port:
            processed_content_list = []
            for path in config.content_list:
                if os.path.isabs(path):
                    abs_path = path
                else:
                    abs_path = os.path.join(config.content_directory, path)
                abs_path = os.path.abspath(abs_path)
                # 计算相对于服务目录的路径
                rel_path = os.path.relpath(abs_path, serve_dir)
                content_url = f"http://127.0.0.1:{content_server_port}/{rel_path}"
                processed_content_list.append(content_url)
        else:
            processed_content_list = []

        # 启动Kiosk（显示revealdisplay.html页面）
        if processed_content_list:
            import json
            import urllib.parse
            content_param = urllib.parse.quote(json.dumps(processed_content_list))

            # 处理内容时长：如果有单独的内容时长配置，则使用；否则使用全局时长
            if hasattr(config, 'content_durations') and config.content_durations:
                # 如果有单独的内容时长配置，使用它
                duration_param = json.dumps(config.content_durations)
            else:
                # 否则使用全局时长
                duration_param = config.display_duration

            display_url = f"/static/revealdisplay.html?content={content_param}&duration={duration_param}&content_server_port={content_server_port}"
        else:
            display_url = "/static/revealdisplay.html"

        kiosk_manager.start_kiosk(f"http://localhost:{config.port}{display_url}")

        # 启动调度管理（如果启用）
        # 在新架构中，调度由revealdisplay.html页面内的JavaScript处理
        if config.enable_schedule and config.content_list and content_server_port:
            processed_content_list = []
            for path in config.content_list:
                if os.path.isabs(path):
                    abs_path = path
                else:
                    abs_path = os.path.join(config.content_directory, path)
                abs_path = os.path.abspath(abs_path)
                # 计算相对于服务目录的路径
                rel_path = os.path.relpath(abs_path, serve_dir)
                content_url = f"http://127.0.0.1:{content_server_port}/{rel_path}"
                processed_content_list.append(content_url)
            schedule_manager.set_content_list(processed_content_list)
            # 不再启动定时调度，因为由前端JavaScript处理
            logger.info("内容列表已传递给前端，由JavaScript处理定时切换")

        return {"message": "服务已重启", "success": True}
    except Exception as e:
        logger.error(f"重启服务时发生错误: {e}")
        raise HTTPException(status_code=500, detail=f"重启服务失败: {str(e)}")


def main():
    """主函数"""
    global config

    # 加载配置
    config = load_config()

    logger.info(f"启动内网信息展示机服务，监听 {config.host}:{config.port}")

    # 启动服务器
    uvicorn.run(
        "main:app",
        host=config.host,
        port=config.port,
        reload=False,  # 生产环境中不使用热重载
        log_level="info"
    )


if __name__ == "__main__":
    main()
