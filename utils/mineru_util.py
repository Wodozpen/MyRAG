import sys,time,subprocess,logging
from pathlib import Path

PROJECT_PATH= Path(__file__).resolve().parent.parent
sys.path.insert(0,str(PROJECT_PATH))


# 日志模块
from utils.logging_util import setup_logging
logger=logging.getLogger(__file__)
setup_logging()

def execute_mineru(pdf_path_obj:Path,output_dir_obj:Path)->int:
    if not Path(pdf_path_obj).exists():
        print(f"警告：文件不存在：{pdf_path_obj}")
        print("请修改为有效的pdf路径")
    else:
        pdf_path_obj=Path(pdf_path_obj)
        if not pdf_path_obj.exists():
             print(f"警告：文件不存在：{pdf_path_obj}")
             print(f"文件不存在：{pdf_path_obj}")

    output_dir_obj=Path(output_dir_obj)

    cmd=[
        "mineru",
        "-p", str(pdf_path_obj),
        "-o", str(output_dir_obj),
        "-b","pipeline"
    ]

    start_ts=time.time()

        # 创建子线程
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,     #获取子进程标准输出
        stderr=subprocess.STDOUT,   #将子进程错误合并到标准输出里面
        text=True,                  #字符串文本格式
        encoding="utf-8",           #编码
        errors="replace",           #错误替换
        bufsize=1                   #缓冲区 1字节    
    )

    # 输出日志
    for line in proc.stdout:
        logger.debug(f"[mineru]{line.rstrip()}")

    return_code=proc.wait()

    elapsed=time.time() - start_ts

    if return_code==0:
        logger.info(f"转换完成，耗时多少{elapsed:.2f}")
    else:
        logger.error("转换失败")


    return return_code


def _get_output_path(pdf_path_obj:Path,output_dir_obj:Path)->int:
    file_stem=pdf_path_obj.stem 
    md_path=output_dir_obj/file_stem/"auto"/f"{file_stem}.md"
    return str(md_path)

if __name__=="__main__":
    pdf_path=Path(r"D:\Coding Work\RAG\myrag\knowledge_base\万用表RS-12的使用.pdf")
    output_path=Path(r"D:\Coding Work\RAG\myrag\knowledge_base\output")
    code=execute_mineru(pdf_path,output_path)
    if code==0:
        md_path=_get_output_path(pdf_path,output_path)
        logger.info(f"转换成功，markdown文件路径{md_path}") 
