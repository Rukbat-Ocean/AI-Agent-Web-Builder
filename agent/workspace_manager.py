# agent/workspace_manager.py
import re
import os
import sqlite3

class WorkspaceManager:
    def __init__(self, base_dir):
        self.base_dir = base_dir
        self.preview_db_path = os.path.join(base_dir, 'eng_preview.db')
        self.real_db_path = os.path.join(base_dir, 'eng.db')
        
        self.cache = {
            'sql': '',
            'route_code': '',
            'new_url': '',
            'nav_card': ''
        }

    def parse_reply(self, reply_text):
        """核心解析器：终极字符串匹配版，彻底抛弃脆弱的大段正则"""
        blocks = {'SQL': '', 'PYTHON': '', 'NAVIGATION': '', 'HTML_FILENAME': '', 'HTML_CONTENT': ''}

        def get_content(header):
            pattern = rf'###\s*{header}\b'
            match = re.search(pattern, reply_text, re.IGNORECASE)
            if not match: return ""
            start = match.end()
            next_match = re.search(r'###\s+[A-Z]', reply_text[start:])
            content = reply_text[start:start+next_match.start()] if next_match else reply_text[start:]
            content = content.strip()
            code_match = re.search(r'```[a-zA-Z]*\s*(.*?)```', content, re.DOTALL)
            return code_match.group(1).strip() if code_match else content

        blocks['SQL'] = get_content('SQL')
        blocks['PYTHON'] = get_content('PYTHON')
        blocks['NAVIGATION'] = get_content('NAVIGATION')
        
        html_match = re.search(r'###\s*HTML:\s*([^\n]+)', reply_text, re.IGNORECASE)
        if html_match:
            blocks['HTML_FILENAME'] = html_match.group(1).strip()
            start = html_match.end()
            next_match = re.search(r'###\s+[A-Z]', reply_text[start:])
            content = reply_text[start:start+next_match.start()] if next_match else reply_text[start:]
            content = content.strip()
            code_match = re.search(r'```[a-zA-Z]*\s*(.*?)```', content, re.DOTALL)
            blocks['HTML_CONTENT'] = code_match.group(1).strip() if code_match else content

        return blocks

    def apply_to_sandbox(self, reply_text):
        blocks = self.parse_reply(reply_text)
        self.cache['sql'] = blocks['SQL']
        self.cache['nav_card'] = blocks['NAVIGATION']
        
        if blocks['SQL']:
            self._execute_sql(self.preview_db_path, blocks['SQL'])

        if blocks['PYTHON']:
            self._process_and_write_blueprint(blocks['PYTHON'])

        if blocks['HTML_FILENAME'] and blocks['HTML_CONTENT']:
            html_path = os.path.join(self.base_dir, 'templates', blocks['HTML_FILENAME'])
            with open(html_path, 'w', encoding='utf-8') as f:
                f.write(blocks['HTML_CONTENT'])

    def _process_and_write_blueprint(self, python_code):
        # 暴力切除：无视开头结尾，只要出现统统删掉，彻底褫夺它连接数据库的权利！
        python_code = re.sub(r'from\s+db\s+import\s+EngineDatabase.*', '', python_code)
        python_code = re.sub(r'db\s*=\s*EngineDatabase\(.*?\)', '', python_code)

        route_match = re.search(r'(@\w+_bp\.route.*)', python_code, re.DOTALL)
        if route_match:
            raw_route = route_match.group(1)
            self.cache['route_code'] = re.sub(r'@\w+_bp\.route', '@app.route', raw_route)
            
        url_match = re.search(r"@\w+_bp\.route\(['\"]([^'\"]+)['\"]", python_code)
        if url_match:
            self.cache['new_url'] = url_match.group(1)

        python_code = re.sub(r'\b\w+_bp\s*=\s*Blueprint', 'preview_bp = Blueprint', python_code)
        python_code = re.sub(r'@\w+_bp\.route', '@preview_bp.route', python_code)

        lines = python_code.split('\n')
        for i, line in enumerate(lines):
            if 'not in current_perms' in line and '无访问权限' in line:
                lines[i] = line.replace('return', 'pass # return')
        python_code = '\n'.join(lines)

        # 强行注入沙盒绝对路径实例，AI 只能用这个 db
        # 直接用 sqlite3 原生连接，完全绕开父类 __init__ 的任何初始化逻辑，确保能读到沙盒数据
        safe_header = f"""import sys
import os
import sqlite3
from flask import Blueprint, render_template, session, request, redirect, url_for

BASE_DIR = r'{self.base_dir}'
if BASE_DIR not in sys.path:
    sys.path.append(BASE_DIR)

class _SandboxDB:
    \"\"\"轻量沙盒数据库代理，直连 eng_preview.db，接口与 EngineDatabase 兼容\"\"\"
    def __init__(self, db_path):
        self._db_path = db_path
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self.cursor = self._conn.cursor()

    def execute(self, sql, params=()):
        self.cursor.execute(sql, params)
        self._conn.commit()
        return self.cursor

db = _SandboxDB(r'{self.preview_db_path}')
"""

        bp_path = os.path.join(self.base_dir, 'agent', 'preview_bp.py')
        with open(bp_path, 'w', encoding='utf-8') as f:
            f.write(safe_header + "\n" + python_code)

    def merge_to_main(self):
        if not self.cache.get('route_code'):
            raise ValueError('缓存中没有可合并的代码。请先让 Agent 生成代码。')
        conn = sqlite3.connect(self.real_db_path)
        if self.cache['sql']:
            conn.executescript(self.cache['sql'])
        main_py_path = os.path.join(self.base_dir, 'main.py')
        with open(main_py_path, 'r', encoding='utf-8') as f:
            main_content = f.read()

        insert_marker = "if __name__"
        if insert_marker in main_content:
            parts = main_content.rsplit(insert_marker, 1) 
            new_main_content = f"{parts[0]}\n# === 🚀 AI Agent 自动合并的路由 ===\n{self.cache['route_code']}\n\n{insert_marker}{parts[1]}"
        else:
            new_main_content = f"{main_content}\n\n# === 🚀 AI Agent 自动合并的路由 ===\n{self.cache['route_code']}\n"
        with open(main_py_path, 'w', encoding='utf-8') as f:
            f.write(new_main_content)
            
        new_url = self.cache['new_url']
        if new_url:
            conn.execute("INSERT OR IGNORE INTO permission (permission_name) VALUES (?)", (new_url,))
            perm_id = conn.execute("SELECT id FROM permission WHERE permission_name=?", (new_url,)).fetchone()[0]
            all_roles = conn.execute("SELECT id FROM role").fetchall()
            for role in all_roles:
                conn.execute("INSERT OR IGNORE INTO role_permission (role_id, permission_id) VALUES (?, ?)", (role[0], perm_id))
        conn.commit()
        conn.close()

        if self.cache['nav_card']:
            nav_path = os.path.join(self.base_dir, 'templates', 'navigation.html')
            with open(nav_path, 'r', encoding='utf-8') as f:
                nav_content = f.read()
            pattern = re.compile(r'(\s*</div>\s*</div>\s*</body>)', re.IGNORECASE)
            nav_content = pattern.sub(f'\n            {self.cache["nav_card"]}\\1', nav_content)
            with open(nav_path, 'w', encoding='utf-8') as f:
                f.write(nav_content)
        self.cache = {k: '' for k in self.cache}

    def delete_module(self, url):
        url = url.strip()
        if not url.startswith('/'):
            url = '/' + url
            
        # 🚀 核心修复：抹平斜杠差异。我们同时准备带斜杠和不带斜杠的两个版本去匹配！
        if url != '/' and url.endswith('/'):
            url = url.rstrip('/')
        url_with_slash = url + '/'
            
        deleted_html_file = None
        logs = []

        try:
            conn = sqlite3.connect(self.real_db_path)
            cursor = conn.cursor()
            # 兼容查询：不管库里存的是 /lib 还是 /lib/，全抓出来！
            cursor.execute("SELECT id, permission_name FROM permission WHERE permission_name=? OR permission_name=?", (url, url_with_slash))
            row = cursor.fetchone()
            if row:
                perm_id = row[0]
                matched_perm = row[1]
                cursor.execute("DELETE FROM role_permission WHERE permission_id=?", (perm_id,))
                cursor.execute("DELETE FROM permission WHERE id=?", (perm_id,))
                logs.append(f"✅ 数据库权限 ({matched_perm}) 已清除")
            else:
                logs.append(f"ℹ️ 数据库跳过：未找到 ({url}) 或 ({url_with_slash}) 的记录")
            conn.commit()
            conn.close()
        except Exception as e:
            logs.append(f"⚠️ 数据库清理出错: {e}")

        main_py_path = os.path.join(self.base_dir, 'main.py')
        if os.path.exists(main_py_path):
            with open(main_py_path, 'r', encoding='utf-8') as f:
                main_content = f.read()

            # 🚀 正则修复：加了 /?，代表末尾有没有斜杠都能匹配上
            pattern_str = r'(?:\s*# === 🚀 AI Agent 自动合并的路由 ===\s*)?' + r'@app\.route\([\'"]' + re.escape(url) + r'/?[\'"].*?(?=\n\s*@app\.route|\n\s*if __name__|\Z)'
            pattern = re.compile(pattern_str, re.DOTALL)
            match = pattern.search(main_content)
            
            if match:
                chunk = match.group(0)
                html_match = re.search(r"render_template\(\s*['\"]([^'\"]+\.html)['\"]", chunk)
                if html_match:
                    deleted_html_file = html_match.group(1)
                
                main_content = pattern.sub('\n\n', main_content)
                with open(main_py_path, 'w', encoding='utf-8') as f:
                    f.write(main_content)
                logs.append(f"✅ 后端路由代码 ({url}) 已切除")
            else:
                logs.append(f"ℹ️ 后端跳过：main.py 中未找到 ({url}) 的路由")

        nav_path = os.path.join(self.base_dir, 'templates', 'navigation.html')
        if os.path.exists(nav_path):
            with open(nav_path, 'r', encoding='utf-8') as f:
                nav_content = f.read()
            
            # 🚀 正则修复：前端链接也是同样的道理，加了 /?
            card_pattern = re.compile(r'\s*<a href="[''"]?' + re.escape(url) + r'/?[''"]?".*?</a>', re.DOTALL | re.IGNORECASE)
            if card_pattern.search(nav_content):
                nav_content = card_pattern.sub('', nav_content)
                with open(nav_path, 'w', encoding='utf-8') as f:
                    f.write(nav_content)
                logs.append(f"✅ 前端导航卡片 ({url}) 已移除")
            else:
                logs.append(f"ℹ️ 前端跳过：未找到 ({url}) 的卡片")

        if deleted_html_file:
            html_path = os.path.join(self.base_dir, 'templates', deleted_html_file)
            if os.path.exists(html_path):
                os.remove(html_path)
                logs.append(f"✅ 模板文件 ({deleted_html_file}) 已物理销毁")
            else:
                logs.append(f"ℹ️ 文件跳过：({deleted_html_file}) 不存在")

        return "### 🗑️ 模块删除执行报告\n\n" + "\n\n".join(logs) + "\n\n**主服务器已自动热重载生效！**"

    def _execute_sql(self, db_path, sql):
        if not sql.strip():
            return
        try:
            conn = sqlite3.connect(db_path, timeout=10)
            conn.executescript(sql)
            conn.commit()
            conn.close()
            print("✅ SQL 执行成功！")
        except Exception as e:
            raise RuntimeError(f"SQL执行失败: {e}\n(可能是语法错误，或者数据库被锁定)")