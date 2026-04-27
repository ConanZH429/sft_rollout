import os
import re
import asyncio
import subprocess
import signal
import aiohttp
import time
from pathlib import Path

SERVER_SCRIPT_PATH = Path(__file__).parent / "start_proxy.py"

class LiteLLMServerManager:
    def __init__(self, server_script_path=SERVER_SCRIPT_PATH, port=4000, host="127.0.0.1"):
        """
        初始化 LiteLLM Server 管理器
        :param server_script_path: LiteLLM Server 脚本的绝对路径（如 "/home/user/litellm_server.py"）
        :param port: Server 监听端口（默认4000）
        :param host: Server 监听地址（默认127.0.0.1）
        """
        self.server_script = Path(server_script_path).absolute()
        self.port = port
        self.host = host
        self.server_process = None  # 保存 Server 子进程对象
        self.base_url = f"http://{self.host}:{self.port}/v1"
        self.server_ready_flag = asyncio.Event()  # 标记 Server 是否就绪
        self.server_logs = []  # 保存 Server 日志，用于匹配启动成功关键词
        self.started = False
        self.start_failed = False

    async def stop_port(self):
        try:
            # 1. 使用ss命令查询占用指定端口的进程（比netstat更快，现代Linux优先用）
            # ss -tulnp 输出格式示例：LISTEN 0      128          127.0.0.1:4000      0.0.0.0:*    users:(("python3",pid=1234,fd=3))
            cmd = f"ss -tulnp | grep '{self.host}:{self.port}'"
            result = subprocess.check_output(
                cmd, shell=True, text=True, stderr=subprocess.DEVNULL
            )
            
            # 2. 从输出中提取PID（正则匹配数字PID）
            pid_pattern = re.compile(r"pid=(\d+)")
            pid_match = pid_pattern.search(result)
            if not pid_match:
                return False
            
            pid = int(pid_match.group(1))
            print(f"发现进程PID {pid} 占用 {self.host}:{self.port}，准备杀死...")

            # 3. 杀死进程（先尝试温柔终止，失败则强制杀死）
            os.kill(pid, 15)  # SIGTERM 温柔终止
            # 验证进程是否还存在（可选，确保杀死）
            try:
                os.kill(pid, 0)  # 检查进程是否存活
                os.kill(pid, 9)  # 还活着就强制杀死（SIGKILL）
                print(f"进程PID {pid} 已被强制杀死")
            except OSError:
                print(f"进程PID {pid} 已被正常终止")
            
            return True

        except subprocess.CalledProcessError:
            # 命令返回非0，说明端口未被占用
            print(f"{self.host}:{self.port} 未被占用")
            return False
        except Exception as e:
            raise RuntimeError(f"操作失败：{str(e)}")
    
    async def start_server(self, save_folder):
        """异步启动 LiteLLM Server，后台持续运行"""
        # 停止占用端口
        await self.stop_port()
        
        if not self.server_script.exists():
            raise FileNotFoundError(f"LiteLLM Server 脚本不存在：{self.server_script}")

        # 启动 Server 子进程
        self.server_process = await asyncio.create_subprocess_exec(
            "python",
            str(self.server_script),
            "--host", self.host,
            "--port", str(self.port),
            "--trajectory_temp_save_folder", str(save_folder),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
            cwd=str(Path(__file__).parent.parent)
        )

        print(f"✅ LiteLLM Server 进程已启动（PID：{self.server_process.pid}）")
        print(f"🔗 Server 地址：{self.base_url}")

        # 实时打印日志 + 监听启动成功关键词
        async def print_and_monitor_logs():
            # 匹配 Uvicorn 启动成功的正则（兼容不同格式，如 127.0.0.1/0.0.0.0）
            ready_pattern = f"Uvicorn running on http://{self.host}:{self.port}"
            failed_pattern = "Application startup failed"
            
            while True:
                # 读取 stderr（Uvicorn 日志默认输出到 stderr）
                try:
                    # 关键修复：给 readline 加超时，让事件循环能切换任务
                    line_bytes = await asyncio.wait_for(
                        self.server_process.stdout.readline(),
                        timeout=0.1  # 短超时，确保事件循环能调度其他任务
                    )
                except asyncio.TimeoutError:
                    # 超时后检查进程是否存活，不退出循环
                    if self.server_process.returncode is not None:
                        break
                    continue
                
                if not line_bytes and self.server_process.returncode is not None:
                    break
                
                if line_bytes:
                    line = line_bytes.decode("utf-8", errors="ignore").rstrip()
                    self.server_logs.append(line)  # 保存日志
                    print(f"[LiteLLM Server] {line}")

                    # 匹配到启动成功关键词，标记就绪
                    if ready_pattern in line:
                        self.server_ready_flag.set()  # 触发就绪事件
                    
                    if failed_pattern in line:
                        self.start_failed = True
                        
        # 后台运行日志监听任务
        self.log_task = asyncio.create_task(print_and_monitor_logs())

    async def wait_server_ready(self, timeout=100):
        """等待 Server 启动就绪（直到匹配到 Uvicorn 启动成功日志）"""
        start_time = time.time()
        
        try:
            # 等待就绪事件触发，或超时
            await asyncio.wait_for(
                self.server_ready_flag.wait(),
                timeout=timeout
            )
            
            # 额外验证：确保端口能正常连接（可选，双重保障）
            # async with aiohttp.ClientSession() as session:
            #     async with session.get(f"http://{self.host}:{self.port}/health", timeout=100):
            #         pass
            
            print(f"✅ LiteLLM Server 就绪！（端口 {self.port} 已监听）")
            self.started = True
            return True

        except asyncio.TimeoutError:
            # 超时：打印日志便于排查
            print(f"❌ LiteLLM Server 启动超时（{timeout}秒）！")
            print(f"📜 最后10行日志：")
            for log_line in self.server_logs[-10:]:
                print(f"  {log_line}")
            
            # 停止进程并抛出异常
            await self.stop_server()
            raise TimeoutError(
                f"LiteLLM Server 启动超时，未检测到 'Uvicorn running on http://*:{self.port}' 日志"
            )
        except Exception as e:
            print(f"❌ 验证 Server 就绪时出错：{e}")
            await self.stop_server()
            raise

    
    async def stop_server(self):
        """停止 litellm server"""
        if not self.server_process or self.server_process.returncode is not None:
            print("ℹ️ LiteLLM Server 未运行或已退出")
            return

        pid = self.server_process.pid
        print(f"🛑 停止 LiteLLM Server（PID：{pid}）")

        # 步骤1：取消日志监听任务（核心！避免日志读取阻塞）
        if self.log_task and not self.log_task.done():
            self.log_task.cancel()
            try:
                await self.log_task
            except asyncio.CancelledError:
                print("ℹ️ 日志监听任务已取消")
            except Exception as e:
                print(f"⚠️  取消日志任务时出错：{e}")

        # 步骤2：先尝试温柔终止（SIGTERM）
        try:
            self.server_process.terminate()
            # 等待5秒，超时则强制杀死
            await asyncio.wait_for(self.server_process.wait(), timeout=5)
            print(f"✅ LiteLLM Server（PID：{pid}）已正常退出")
        except asyncio.TimeoutError:
            # 步骤3：温柔终止失败，强制杀死进程组（兜底）
            print(f"⚠️ 温柔终止超时，强制杀死进程（PID：{pid}）")
            try:
                if os.name != "nt":  # Linux/macOS：杀死整个进程组
                    os.killpg(os.getpgid(pid), signal.SIGKILL)
                else:  # Windows：直接杀死进程
                    self.server_process.kill()
                # 等待进程退出（最多2秒）
                await asyncio.wait_for(self.server_process.wait(), timeout=2)
                print(f"✅ LiteLLM Server（PID：{pid}）已强制杀死")
            except Exception as e:
                print(f"❌ 强制杀死进程失败：{e}")
                print(f"💡 请手动执行：kill -9 {pid}（Linux/macOS）或 taskkill /F /PID {pid}（Windows）")

        # 步骤4：重置状态
        self.server_process = None
        self.server_ready_flag.clear()
        self.server_logs.clear()
        self.log_task = None