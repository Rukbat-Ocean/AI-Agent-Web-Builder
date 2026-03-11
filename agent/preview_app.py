# agent/preview_app.py
from flask import Flask, session, request
import shutil
import os
import sys
import traceback

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(BASE_DIR)

from db import EngineDatabase

# =====================================================================
# 🚀【黑科技：上帝模式】
# 我们创造一个“黑洞列表”，无论 AI 生成的代码检查什么 URL 权限，它都返回 True
# =====================================================================
class GodModeList(list):
    def __contains__(self, item):
        return True  # 霸道放行：任何 URL 都在我的权限列表中！

# 拦截原生的数据库权限查询方法，替换为我们的上帝模式
def bypass_permissions(self, role_id):
    return GodModeList()

EngineDatabase.get_permissions_by_role = bypass_permissions
# =====================================================================

# 仅当沙盒数据库【不存在】时才从主库复制一份
# 绝对不能在热重载时覆盖，否则 Agent 刚写入的业务表会被清空！
real_db_path = os.path.join(BASE_DIR, 'eng.db')
preview_db_path = os.path.join(BASE_DIR, 'eng_preview.db')
if os.path.exists(real_db_path) and not os.path.exists(preview_db_path):
    shutil.copy2(real_db_path, preview_db_path)

app = Flask(__name__, 
            template_folder=os.path.join(BASE_DIR, 'templates'),
            static_folder=os.path.join(BASE_DIR, 'static'))
app.config['SECRET_KEY'] = 'preview_secret_key'

# 尝试挂载 AI 生成的蓝图
try:
    from preview_bp import preview_bp
    app.register_blueprint(preview_bp)
    print("🚀 已成功挂载预览蓝图！")
except Exception as e:
    print("⚠️ 目前尚未生成可用蓝图，或生成代码存在语法错误（详见下方）：")
    traceback.print_exc()

# 【沙盒专用虚拟用户】自动把预览请求伪装成最高管理员登录
@app.before_request
def auto_login_sandbox():
    session['username'] = 'SandboxAdmin (预览体验官)'
    session['role_id'] = 999  # 随便给个极高的虚拟 ID

# 存根兜底：防止被 url_for('login') 等主系统专属路由甩出去导致报错
@app.route('/login')
def login_stub():
    return "<h3>⚠️ 跳转 /login 成功</h3><p>沙盒环境下无需真实登录。若要返回请使用浏览器的后退按钮。</p>"

@app.route('/navigation')
def nav_stub():
    return "<h3>⚠️ 跳转 /navigation 成功</h3><p>沙盒环境下主导航不可用。若要返回请使用浏览器的后退按钮。</p>"

@app.route('/')
def preview_index():
    return "<h2>这是预览服务器 (Port 5002)。请在 Agent (Port 5001) 中生成代码，然后在此页面的地址栏加上你新生成的 URL 测试。</h2>"

if __name__ == '__main__':
    app.run(port=5002, debug=True, use_reloader=True)