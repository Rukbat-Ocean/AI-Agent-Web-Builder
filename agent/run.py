# run.py
import sys
from agent_core import CodeGenAgent

def main():
    print("="*50)
    print("🚀 db_toy_model 智能代码生成 Agent 已启动")
    print("模型: qwen3:4b (本地 Ollama)")
    print("输入 'quit' 或 'exit' 退出，输入 'reset' 清空对话上下文。")
    print("="*50)

    # 实例化 Agent
    agent = CodeGenAgent()

    while True:
        try:
            user_input = input("\n[你]: ")
            if user_input.lower() in ['quit', 'exit']:
                print("👋 拜拜！")
                break
            if user_input.lower() == 'reset':
                agent.reset_context()
                print("🔄 对话上下文已重置。")
                continue
            
            if not user_input.strip():
                continue

            print("[Agent 思考中...]")
            reply = agent.chat(user_input)
            
            print("\n[Agent]:")
            print(reply)
            
        except KeyboardInterrupt:
            print("\n👋 拜拜！")
            sys.exit(0)

if __name__ == "__main__":
    main()