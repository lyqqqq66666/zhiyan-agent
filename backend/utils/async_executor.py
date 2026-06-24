"""
统一异步执行器 - 将同步CPU密集型操作放入线程池
用于解决后端分析服务阻塞问题

作者：后端优化
日期：2026-03-14
"""
import asyncio
from concurrent.futures import ThreadPoolExecutor
import logging

logger = logging.getLogger(__name__)

# 全局线程池 - 用于CPU密集型任务（如ML模型计算）
# max_workers=4 表示同时最多4个CPU密集型任务并行执行
_cpu_executor = ThreadPoolExecutor(
    max_workers=4, 
    thread_name_prefix="cpu_worker"
)

# 全局线程池 - 用于IO密集型任务（如文件读写、网络请求）
# max_workers=10 表示同时最多10个IO密集型任务并行执行
_io_executor = ThreadPoolExecutor(
    max_workers=10, 
    thread_name_prefix="io_worker"
)


async def run_in_cpu_thread(func, *args, **kwargs):
    """
    在线程池中执行CPU密集型任务
    
    使用场景：
    - BERT模型推理
    - sklearn聚类算法
    - statsmodels回归计算
    - 任何CPU密集型操作
    
    示例：
        async def analyze():
            def do_analysis():
                # 同步CPU密集型操作
                result = model.predict(data)
                return result
            
            # 在线程池中执行，不阻塞事件循环
            result = await run_in_cpu_thread(do_analysis)
    
    Args:
        func: 要执行的同步函数
        *args: 函数位置参数
        **kwargs: 函数关键字参数
        
    Returns:
        函数执行结果
    """
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(
        _cpu_executor, 
        lambda: func(*args, **kwargs)
    )


async def run_in_io_thread(func, *args, **kwargs):
    """
    在线程池中执行IO密集型任务
    
    使用场景：
    - 文件读写操作
    - 数据库查询（同步驱动）
    - 网络请求（同步库）
    
    示例：
        async def save_file():
            def do_save():
                with open('file.txt', 'w') as f:
                    f.write(data)
            
            await run_in_io_thread(do_save)
    
    Args:
        func: 要执行的同步函数
        *args: 函数位置参数
        **kwargs: 函数关键字参数
        
    Returns:
        函数执行结果
    """
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(
        _io_executor, 
        lambda: func(*args, **kwargs)
    )


def get_executor_status():
    """
    获取线程池状态（用于监控）
    
    Returns:
        dict: 包含线程池状态信息
    """
    return {
        "cpu_executor": {
            "max_workers": _cpu_executor._max_workers,
            "active_threads": len(_cpu_executor._threads)
        },
        "io_executor": {
            "max_workers": _io_executor._max_workers,
            "active_threads": len(_io_executor._threads)
        }
    }


# 优雅关闭线程池（在应用关闭时调用）
def shutdown_executors(wait=True):
    """
    关闭所有线程池
    
    Args:
        wait: 是否等待所有任务完成
    """
    logger.info("Shutting down thread pool executors...")
    _cpu_executor.shutdown(wait=wait)
    _io_executor.shutdown(wait=wait)
    logger.info("Thread pool executors shut down complete")
