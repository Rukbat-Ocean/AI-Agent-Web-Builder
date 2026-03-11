from flask import Flask, request, render_template, session, redirect, url_for
from db import EngineDatabase
import sqlite3

app = Flask(__name__, static_folder='static', static_url_path='/static')

app.config['SECRET_KEY'] = 'e44b58e70a92f0c72c9d749603d65a6e877e5e34b071a938'

db = EngineDatabase()
db.init_default_users()

@app.route('/')
def index():
    if 'username' in session:
        return redirect(url_for('navigation'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        # verify
        user = db.verify_user(username, password)
        if user:
            session['user_id'] = user[0]
            session['username'] = user[1]
            session['role_id'] = user[2]
            return redirect(url_for('navigation'))
        else:
            error = '用户名或密码错误，请重试'
    
    return render_template('index.html', error = error)

@app.route('/navigation')
def navigation():
    # check if login
    if 'username' not in session:
        return redirect(url_for('login'))
    
    role_id = session.get('role_id')
    # 从数据库查询当前角色的权限列表，例如 ['/user', '/admin']
    permissions = db.get_permissions_by_role(role_id) if role_id is not None else []

    # 传给模板，用于控制导航上是否显示对应入口
    can_user = '/user' in permissions
    can_admin = '/admin' in permissions
    
    return render_template(
        'navigation.html',
        username=session['username'],
        can_user=can_user,
        can_admin=can_admin
    )

@app.route('/user')
def user():
    if "username" not in session:
        return redirect(url_for("login"))
    return render_template("user.html", username=session["username"])

@app.route("/admin", methods=["GET", "POST"])
def admin():
    if "username" not in session:
        return redirect(url_for("login"))

    current_role_id = session.get("role_id")
    current_perms = (
        db.get_permissions_by_role(current_role_id) if current_role_id is not None else []
    )

    # 只有有 /admin 权限的角色才能访问
    if "/admin" not in current_perms:
        return "无访问权限", 403

    # 处理各种表单操作
    if request.method == "POST":
        action = request.form.get("action", "")
        if action == "update_user":
            try:
                user_id = int(request.form.get("user_id", "0"))
                username = request.form.get("username", "").strip()
                role_id = int(request.form.get("role_id", "0"))
            except ValueError:
                user_id = 0
                role_id = 0
                username = ""
            if user_id > 0 and role_id > 0 and username:
                db.update_user(user_id, username, role_id)

        elif action == "add_user":
            username = request.form.get("username_new", "").strip()
            password = request.form.get("password_new", "").strip()
            try:
                role_id = int(request.form.get("role_id_new", "0"))
            except ValueError:
                role_id = 0
            if username and password and role_id > 0:
                db.create_user(username, password, role_id)

        elif action == "add_role":
            role_name = request.form.get("role_name_new", "").strip()
            if role_name:
                db.create_role(role_name)

        elif action == "toggle_permission":
            try:
                role_id = int(request.form.get("role_id", "0"))
                perm_id = int(request.form.get("perm_id", "0"))
            except ValueError:
                role_id = 0
                perm_id = 0
            if role_id > 0 and perm_id > 0:
                db.toggle_role_permission(role_id, perm_id)

        # POST -> 重定向，避免刷新重复提交
        return redirect(url_for("admin"))

    # GET：渲染页面
    users = db.get_all_users_with_roles()
    roles, permissions, role_permissions = db.get_roles_permissions_matrix()

    return render_template(
        "admin.html",
        username=session["username"],
        users=users,
        roles=roles,
        permissions=permissions,
        role_permissions=role_permissions,
    )



@app.route('/logout')
def logout():
    session.pop('user_id', None)
    session.pop('username', None)
    session.pop('role_id', None)
    return redirect(url_for('login'))



if __name__ == '__main__':
    # 开启 debug=True 后，文件改动会自动触发热重载
    app.run(port=5000, debug=True)


