#【图片处理】
# 使用 VLM 带有图像处理的多模态模型解释解读图片内容
# 安装： pip install langchain-text-splitters

import os,base64
from dotenv import load_dotenv
from openai import OpenAI
from minio import Minio
from minio.error import S3Error
load_dotenv()



image_path=r"D:\Coding Work\RAG\myrag\knowledge_base\output\万用表RS-12的使用\auto\images\f179d9399297a15b5d4e764602734c25302eec0b528b231f0e455ca9c76dce0b.jpg"


# 读取图片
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
        "localhost:9000",#端口9001是网页，9000才是API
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
