#!/usr/bin/env python3
"""
启动 LiteLLM Proxy 并加载自定义轨迹日志 Callback
"""

import sys
import argparse
import litellm
litellm.ssl_verify = False

from trajectory_logger import TrajectoryLogger

def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", type=str, default="127.0.0.1")
    parser.add_argument("--port", type=str, default="4000")
    parser.add_argument("--trajectory_temp_save_folder", type=str)
    args = parser.parse_args()
    
    return args

if __name__ == "__main__":
    args = parse_args()
    config_path = "litellm_server/litellm.yaml"
    host = args.host
    port = args.port
    trajectory_temp_save_folder = args.trajectory_temp_save_folder
    
    trajectory_logger_instance = TrajectoryLogger(trajectory_temp_save_folder)

    litellm.callbacks.append(trajectory_logger_instance)
    
    print("=" * 60)
    print("[start_proxy] ✓ 已注册 TrajectoryLogger callback")
    print("=" * 60)
    
    print(f"[start_proxy] ✓ 配置文件: {config_path}")
    print(f"[start_proxy] ✓ host: {host}")
    print(f"[start_proxy] ✓ 监听端口: {port}")
    print("-" * 60)
    
    sys.argv = [
        "litellm",
        "--config", config_path,
        "--host", host,
        "--port", port,
    ]
    
    from litellm.proxy.proxy_cli import run_server
    run_server()