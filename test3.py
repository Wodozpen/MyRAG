import asyncio
import threading
import time
import uvicorn
from fastapi import FastAPI
app = FastAPI()

@app.get('/health')
async def health():
    return {'status': 'ok', 'thread': threading.get_ident()}


@app.get('/sync') # 1秒, fastapi天生具有多线程能力
def sync_api():
    time.sleep(1)
    return {'kind': 'sync', 'thread': threading.get_ident()}
@app.get('/async')  # 1秒， 在同一个线程中的，通过event loop实现异步
async def async_api():
    await asyncio.sleep(1)
    return {'kind': 'async', 'thread': threading.get_ident()}

@app.get('/bad-async') # 5秒， 在同一个线程中的，如果出现阻塞过程，通过event loop无法实现异步
async def bad_async_api():
    time.sleep(1)
    return {'kind': 'bad-async', 'thread': threading.get_ident()}

def blocking_task():
    time.sleep(5)
    return threading.get_ident()

@app.get('/good-async') # 1秒， 在同一个线程中的，如果出现阻塞过程，还想通过event loop实现异步，可以将该阻塞过程放在一个新的线程中
async def bad_async_api():
    loop_thread = threading.get_ident()
    worker_thread = await asyncio.to_thread(blocking_task)
    return {'loop_thread': loop_thread, 'worker_thread': worker_thread}

if __name__ == '__main__':
    uvicorn.run(app, host='127.0.0.1', port=8088)