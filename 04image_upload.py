#【如何将图片上传minio】

from minio import Minio
from minio.error import S3Error


# 封装方法
def main():
    client=Minio(
        "localhost:9000",#端口9001是网页，9000才是API
        access_key="minioadmin",
        secret_key="minioadmin",
        secure=False
    )
    source_file=r"D:\Coding Work\RAG\myrag\knowledge_base\output\万用表RS-12的使用\auto\images\f179d9399297a15b5d4e764602734c25302eec0b528b231f0e455ca9c76dce0b.jpg"

    bucket_name="my-test"

    destination_file="rs12.jpg"

    #访问
    found=client.bucket_exists(bucket_name)
    if not found:
        client.make_bucket(bucket_name)
    client.fput_object(bucket_name,destination_file,source_file)
    print("上传成功")

# 运行
if __name__=="__main__":
    try:
        main()
    except S3Error as ex:
        print(f"Error: {ex}")