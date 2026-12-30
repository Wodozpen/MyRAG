#【日志】
import logging
from pathlib import Path
from datetime import datetime

# 初始化日志
def setup_logging():
    """初始化日志"""
    # 目录
    LOG_DIR = Path(__file__).resolve().parent.parent / "logs"
    # 创建
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    # 文件名
    # -用日期：
    log_file = LOG_DIR / f"{datetime.now().strftime("%Y-%m-%d")}.log"
    # log_file = LOG_DIR / "rga.log"

    # 控制台处理
    console_handler = logging.StreamHandler()  #控制台输出
    console_handler.setLevel(logging.DEBUG)    #控制台要显示日志的级别

    # 文件处理
    file_handler = logging.FileHandler(
        filename=log_file,
        mode="a",#追加模式
        encoding="utf-8"
    )
    file_handler.setLevel(logging.WARN) #推荐警告及以上就要记录文件了

    # 日志配置
    logging.basicConfig(
        level=logging.DEBUG,
        # (时间，文件名，级别，信息)
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", 
        handlers=[
            console_handler,
            file_handler
        ]
    )

setup_logging()

# 获取一个日志对象
logger = logging.getLogger(__file__)