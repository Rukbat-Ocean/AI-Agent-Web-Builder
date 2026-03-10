# run_all.py
import subprocess
import time
import webbrowser
import sys
import os

def main():
    print("="*50)
    print("🚀 正在启动 db_toy_model 三核沙盒开发环境...")
    print("="*50)

    # 确保在正确的目录下执行
    base_dir = os.path.dirname(os.path.abspath(__file__))
    agent_dir = os.path.join(base_dir, 'agent')

    # 1. 启动主服务器 (Port 5000)
    main_proc = subprocess.Popen([sys.executable, 'main.py'], cwd=base_dir)
    print("✅ 主服务器启动中 (Port 5000)...")

    # 2. 启动 Agent 对话服务器 (Port 5001)
    agent_proc = subprocess.Popen([sys.executable, 'agent_app.py'], cwd=agent_dir)
    print("✅ AI Agent 服务器启动中 (Port 5001)...")

    # 3. 启动预览服务器 (Port 5002)
    preview_proc = subprocess.Popen([sys.executable, 'preview_app.py'], cwd=agent_dir)
    print("✅ 预览沙盒服务器启动中 (Port 5002)...")

    # 等待服务器启动完成
    time.sleep(3)

    # 自动打开三个浏览器窗口
    webbrowser.open('http://127.0.0.1:5000') # 主项目
    webbrowser.open('http://127.0.0.1:5002') # 预览沙盒
    webbrowser.open('http://127.0.0.1:5001') # AI 交互面板

    try:
        # 保持主进程运行
        main_proc.wait()
    except KeyboardInterrupt:
        print("\n🛑 正在关闭所有服务...")
        main_proc.terminate()
        agent_proc.terminate()
        preview_proc.terminate()
        print("👋 拜拜！")

if __name__ == '__main__':
    main()