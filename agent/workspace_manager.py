# agent/workspace_manager.py
import re
import os
import sqlite3

class WorkspaceManager:
    def __init__(self, base_dir):
        self.base_dir = base_dir
        self.preview_db_path = os.path.join(base_dir, 'eng_preview.db')
        self.real_db_path = os.path.join(base_dir, 'eng.db')
        
        # 统一状态管理，替代以前游离在外的全局字典
        self.cache = {
            'sql': '',
            'route_code': '',
            'new_url': '',
            'nav_card': ''
        }

    def parse_reply(self, reply_text):
        """核心解析器：将 Markdown 分解为字典，方便未来无限扩展"""
        blocks = {}
        standard_tags = ['SQL', 'PYTHON', 'NAVIGATION']
        for tag in standard_tags:
            pattern = re.compile(rf'### {tag}.*?```.*?\n(.*?)```', re.DOTALL | re.IGNORECASE)
            match = pattern.search(reply_text)
            blocks[tag] = match.group(1).strip() if match else ''

        html_match = re.search(r'### HTML:\s*(.*?\.html).*?```.*?\n(.*?)```', reply_text, re.DOTALL | re.IGNORECASE)
        if html_match:
            blocks['HTML_FILENAME'] = html_match.group(1).strip()
            blocks['HTML_CONTENT'] = html_match.group(2).strip()
        else:
            blocks['HTML_FILENAME'], blocks['HTML_CONTENT'] = '', ''

        return blocks

    def apply_to_sandbox(self, reply_text):
        """执行沙盒生命周期"""
        blocks = self.parse_reply(reply_text)
        
        # 1. 缓存将被合并的数据
        self.cache['sql'] = blocks['SQL']
        self.cache['nav_card'] = blocks['NAVIGATION']
        
        # 2. 执行沙盒 SQL
        if blocks['SQL']:
            self._execute_sql(self.preview_db_path, blocks['SQL'])

        # 3. 处理 Python 蓝图代码 (挂载上帝模式)
        if blocks['PYTHON']:
            self._process_and_write_blueprint(blocks['PYTHON'])

        # 4. 写入 HTML
        if blocks['HTML_FILENAME'] and blocks['HTML_CONTENT']:
            html_path = os.path.join(self.base_dir, 'templates', blocks['HTML_FILENAME'])
            with open(html_path, 'w', encoding='utf-8') as f:
                f.write(blocks['HTML_CONTENT'])

    def _process_and_write_blueprint(self, python_code):
        """专门处理蓝图文件的字符串魔改"""
        # 修正数据库路径
        python_code = python_code.replace("db = EngineDatabase()", f"db = EngineDatabase(r'{self.preview_db_path}')")
        python_code = python_code.replace("db = EngineDatabase('eng_preview.db')", f"db = EngineDatabase(r'{self.preview_db_path}')")
        
        # 提取纯净路由至合并缓存
        route_match = re.search(r'(@preview_bp\.route.*)', python_code, re.DOTALL)
        if route_match:
            self.cache['route_code'] = route_match.group(1).replace('@preview_bp.route', '@app.route')
            
        url_match = re.search(r"@preview_bp\.route\(['\"]([^'\"]+)['\"]", python_code)
        if url_match:
            self.cache['new_url'] = url_match.group(1)

        # 破解沙盒鉴权 (上帝模式)
        lines = python_code.split('\n')
        for i, line in enumerate(lines):
            if 'not in current_perms' in line and '无访问权限' in line:
                lines[i] = line.replace('return', 'pass # return')
        python_code = '\n'.join(lines)

        # 注入安全 Header 并写入沙盒
        safe_header = f"""import sys\nimport os\nimport sqlite3\nfrom flask import Blueprint, render_template, session, request, redirect, url_for\n\nBASE_DIR = r'{self.base_dir}'\nif BASE_DIR not in sys.path:\n    sys.path.append(BASE_DIR)\n\nfrom db import EngineDatabase\n"""
        bp_path = os.path.join(self.base_dir, 'agent', 'preview_bp.py')
        with open(bp_path, 'w', encoding='utf-8') as f:
            f.write(safe_header + "\n" + python_code)

    def merge_to_main(self):
        """执行主工程合并生命周期"""
        if not self.cache.get('route_code'):
            raise ValueError('缓存中没有可合并的代码。请先让 Agent 生成代码。')

        conn = sqlite3.connect(self.real_db_path)
        
        # 1. 跑 SQL
        if self.cache['sql']:
            conn.executescript(self.cache['sql'])
            
        # 2. 贴路由 (智能插入到 if __name__ 之前)
        main_py_path = os.path.join(self.base_dir, 'main.py')
        
        # 先读取主文件所有内容
        with open(main_py_path, 'r', encoding='utf-8') as f:
            main_content = f.read()

        # 智能寻找程序入口点
        insert_marker = "if __name__"
        if insert_marker in main_content:
            # 从后往前切一刀，把新路由塞在入口的前面
            parts = main_content.rsplit(insert_marker, 1) 
            new_main_content = f"{parts[0]}\n# === 🚀 AI Agent 自动合并的路由 ===\n{self.cache['route_code']}\n\n{insert_marker}{parts[1]}"
        else:
            # 如果没找到入口点，就老老实实放最后
            new_main_content = f"{main_content}\n\n# === 🚀 AI Agent 自动合并的路由 ===\n{self.cache['route_code']}\n"

        # 覆写保存
        with open(main_py_path, 'w', encoding='utf-8') as f:
            f.write(new_main_content)
            
        # 3. 赋权限
        new_url = self.cache['new_url']
        if new_url:
            conn.execute("INSERT OR IGNORE INTO permission (permission_name) VALUES (?)", (new_url,))
            perm_id = conn.execute("SELECT id FROM permission WHERE permission_name=?", (new_url,)).fetchone()[0]
            admin_role = conn.execute("SELECT id FROM role WHERE role_name='admin'").fetchone()
            if admin_role:
                conn.execute("INSERT OR IGNORE INTO role_permission (role_id, permission_id) VALUES (?, ?)", (admin_role[0], perm_id))
        conn.commit()
        conn.close()

        # 4. 插导航栏
        if self.cache['nav_card']:
            nav_path = os.path.join(self.base_dir, 'templates', 'navigation.html')
            with open(nav_path, 'r', encoding='utf-8') as f:
                nav_content = f.read()
            pattern = re.compile(r'(\s*</div>\s*</div>\s*</body>)', re.IGNORECASE)
            nav_content = pattern.sub(f'\n            {self.cache["nav_card"]}\\1', nav_content)
            with open(nav_path, 'w', encoding='utf-8') as f:
                f.write(nav_content)

        # 5. 用完即清空缓存
        self.cache = {k: '' for k in self.cache}

    def delete_module(self, url):
        """外科手术式删除：清理数据库、路由、前端卡片及模板文件"""
        # 补齐前导斜杠，并去除多余的空白和可能携带的误导性文字
        url = url.strip()
        if not url.startswith('/'):
            url = '/' + url
            
        deleted_html_file = None
        logs = []

        # 1. 从真实数据库中剥夺权限
        try:
            conn = sqlite3.connect(self.real_db_path)
            cursor = conn.cursor()
            cursor.execute("SELECT id FROM permission WHERE permission_name=?", (url,))
            row = cursor.fetchone()
            if row:
                perm_id = row[0]
                cursor.execute("DELETE FROM role_permission WHERE permission_id=?", (perm_id,))
                cursor.execute("DELETE FROM permission WHERE id=?", (perm_id,))
                logs.append(f"✅ 数据库权限 ({url}) 已清除")
            else:
                logs.append(f"ℹ️ 数据库跳过：未找到 ({url}) 的记录")
            conn.commit()
            conn.close()
        except Exception as e:
            logs.append(f"⚠️ 数据库清理出错: {e}")

        # 2. 从 main.py 中切除路由逻辑
        main_py_path = os.path.join(self.base_dir, 'main.py')
        if os.path.exists(main_py_path):
            with open(main_py_path, 'r', encoding='utf-8') as f:
                main_content = f.read()

            # 增强版正则表达式：容错率极高，忽略空格、换行差异，精准定位路由块
            pattern_str = r'(?:\s*# === 🚀 AI Agent 自动合并的路由 ===\s*)?' + r'@app\.route\([\'"]' + re.escape(url) + r'[\'"].*?(?=\n\s*@app\.route|\n\s*if __name__|\Z)'
            pattern = re.compile(pattern_str, re.DOTALL)
            match = pattern.search(main_content)
            
            if match:
                chunk = match.group(0)
                # 顺藤摸瓜：找出它调用的 HTML 模板名字 (包容各种引号和空格写法)
                html_match = re.search(r"render_template\(\s*['\"]([^'\"]+\.html)['\"]", chunk)
                if html_match:
                    deleted_html_file = html_match.group(1)
                
                # 切除该段代码
                main_content = pattern.sub('\n\n', main_content)
                with open(main_py_path, 'w', encoding='utf-8') as f:
                    f.write(main_content)
                logs.append(f"✅ 后端路由代码 ({url}) 已切除")
            else:
                logs.append(f"ℹ️ 后端跳过：main.py 中未找到 ({url}) 的路由")

        # 3. 从 navigation.html 拔出导航卡片
        nav_path = os.path.join(self.base_dir, 'templates', 'navigation.html')
        if os.path.exists(nav_path):
            with open(nav_path, 'r', encoding='utf-8') as f:
                nav_content = f.read()
            
            card_pattern = re.compile(r'\s*<a href="[''"]?' + re.escape(url) + r'[''"]?".*?</a>', re.DOTALL | re.IGNORECASE)
            if card_pattern.search(nav_content):
                nav_content = card_pattern.sub('', nav_content)
                with open(nav_path, 'w', encoding='utf-8') as f:
                    f.write(nav_content)
                logs.append(f"✅ 前端导航卡片 ({url}) 已移除")
            else:
                logs.append(f"ℹ️ 前端跳过：未找到 ({url}) 的卡片")

        # 4. 彻底销毁被遗弃的 HTML 文件
        if deleted_html_file:
            html_path = os.path.join(self.base_dir, 'templates', deleted_html_file)
            if os.path.exists(html_path):
                os.remove(html_path)
                logs.append(f"✅ 模板文件 ({deleted_html_file}) 已物理销毁")
            else:
                logs.append(f"ℹ️ 文件跳过：({deleted_html_file}) 不存在")

        return "### 🗑️ 模块删除执行报告\n\n" + "\n\n".join(logs) + "\n\n**主服务器已自动热重载生效！**"
    def _execute_sql(self, db_path, sql):
        try:
            conn = sqlite3.connect(db_path)
            conn.executescript(sql)
            conn.commit()
            conn.close()
        except Exception as e:
            print(f"⚠️ 数据库执行失败: {e}")