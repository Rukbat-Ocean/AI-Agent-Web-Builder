# agent/agent_app.py
from flask import Flask, render_template, request, jsonify
from agent_core import CodeGenAgent, CodeReviewAgent
from workspace_manager import WorkspaceManager
import os
import traceback
import re

app = Flask(__name__)

# 实例化 Agent 引擎和工作区管家
agent = CodeGenAgent(model_name="qwen-max")
reviewer = CodeReviewAgent(model_name="qwen-max")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
workspace = WorkspaceManager(BASE_DIR)

@app.route('/')
def index():
    return render_template('agent_ui.html')

@app.route('/chat', methods=['POST'])
def chat():
    user_message = request.json.get('message', '').strip()
    if not user_message:
        return jsonify({'error': '内容不能为空'}), 400
    if user_message.lower() == 'reset':
        agent.reset_context()
        return jsonify({'reply': '🔄 对话上下文已重置。'})

    print(f"\n[用户请求]: {user_message}")
    
    # 步骤 1：Generator 生成草稿
    print("🤖 Generator 正在生成代码草稿...")
    draft_reply = agent.chat(user_message)
    
    # 步骤 2：Refiner 自动审查与修复
    print("🛠️ Refiner 正在检查并自动修复代码...")
    final_reply = reviewer.review(draft_reply)
    
    # 如果修复器崩溃，回退使用草稿
    if not final_reply or len(final_reply) < 50:
        print("⚠️ Refiner 异常，回退使用原始草稿")
        final_reply = draft_reply
    else:
        print("✅ 修复完成！")

    # 步骤 2.5：【新增拦截器】检查是否触发了物理删除任务
    delete_match = re.search(r'### DELETE_TASK\s*\n(.*?)(?:\n|$)', final_reply, re.IGNORECASE)
    if delete_match:
        url_to_delete = delete_match.group(1).strip()
        print(f"🗑️ 收到删除指令，正在摧毁模块: {url_to_delete}")
        try:
            delete_report = workspace.delete_module(url_to_delete)
            return jsonify({'reply': delete_report})
        except Exception as e:
            traceback.print_exc()
            return jsonify({'reply': f'⚠️ 执行删除时发生异常: {str(e)}'})

    # 步骤 3：交由工作区管家写入沙盒
    try:
        workspace.apply_to_sandbox(final_reply)
    except Exception as e:
        print("⚠️ 工作区解析/写入沙盒时出错:")
        traceback.print_exc()
        # 🚀 必须把这句话加上，这样如果 SQL 挂了，你会在网页直接看到大红叉！
        return jsonify({'reply': f'### ❌ 沙盒部署发生致命错误\n\n```text\n{str(e)}\n```'})

    return jsonify({'reply': final_reply})

@app.route('/merge', methods=['POST'])
def merge_to_main():
    try:
        # 交由工作区管家执行合并操作
        workspace.merge_to_main()
        reply_msg = '🎉 **太棒了！合并成功！**\n\n- SQL 已执行\n- 路由已追加\n- Admin 权限已分配\n- 🚀 **主导航页已自动增加入口！**\n\n请在 [5000 端口系统](http://127.0.0.1:5000/navigation) 中体验！'
        return jsonify({'status': 'success', 'reply': reply_msg})
    except ValueError as ve:
        # 捕获缓存为空的友好提示
        return jsonify({'status': 'error', 'reply': f'⚠️ {str(ve)}'})
    except Exception as e:
        return jsonify({'status': 'error', 'reply': f'⚠️ 合并底层执行失败: {str(e)}'})

if __name__ == '__main__':
    # 禁用热重载防缓存丢失
    app.run(port=5001, debug=True, use_reloader=False)