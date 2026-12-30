
import sys,time,subprocess,logging
from pathlib import Path
import os,base64
from dotenv import load_dotenv
from openai import OpenAI
from minio import Minio
from minio.error import S3Error
load_dotenv()
import sys,time,subprocess,logging
from pathlib import Path

# 日志模块
from utils.logging_util import setup_logging
logger=logging.getLogger(__file__)
setup_logging()



image_path=r"D:\Coding Work\RAG\myrag\knowledge_base\output\万用表RS-12的使用\auto\images\f179d9399297a15b5d4e764602734c25302eec0b528b231f0e455ca9c76dce0b.jpg"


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



with open(image_path, "rb") as f:
    image_base64 = base64.b64encode( f.read() ).decode("utf-8")
    print(image_base64)


client=OpenAI(
    api_key=os.getenv("DASHSCOPE_API_KEY"),
    base_url=os.getenv("DASHSCOPE_BASE_URL")
)

doc_title="万用表RS-12的使用"
section_heading = ""
pre_text = """使用说明书
RS-12
编号: 123-1939
数字万用表"""
post_text=""


context_parts=[]

if section_heading:
    context_parts.append(f"所属章节标题：{section_heading}")
if pre_text:
    context_parts.append(f"图片上面的内容{pre_text}")
if post_text:
    context_parts.append(f"图片下面的内容{post_text}")

context_info="\n".join(context_parts) if context_parts else "没有上下文可用"

response=client.chat.completions.create(
    model="qwen3.8-flash",
    messages=[
        {
            "role":"user",
            "content":[
                {"type":"text","text":f"""
                    为当前文档中的图片生成简短的中文介绍，
                    背景信息：
                    1、所属标题:{doc_title}
                    2、图片上下文的内容{context_info}
                    结合图片内容和上下文信息，用中文简要总结该图片的内容。
                """
                },
                {"type":"image_url","image_url":f"data:image/jpeg;base64,{image_base64}"}
            ]
        }
    ],
    max_tokens=100

)
# 执行
image_desc = response.choices[0].message.content
print(image_desc)

# 图片入库
def entre_image(image_path):
    client=Minio(
        "localhost:9000",
        access_key="minioadmin",
        secret_key="minioadmin",
        secure=False
    )
    source_file=image_path

    bucket_name="my-test"

    destination_file="rs12.jpg"

    #访问
    found=client.bucket_exists(bucket_name)
    if not found:
        client.make_bucket(bucket_name)
    client.fput_object(bucket_name,destination_file,source_file)
    print("上传成功")

if __name__=="__main__":
    pdf_path=Path(r"D:\Coding Work\RAG\myrag\knowledge_base\万用表RS-12的使用.pdf")
    output_path=Path(r"D:\Coding Work\RAG\myrag\knowledge_base\output")
    code=execute_mineru(pdf_path,output_path)
    if code==0:
        logger.info("转换成功") 
        entre_image(image_path)

    
