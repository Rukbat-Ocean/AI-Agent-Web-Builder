import sqlite3

class EngineDatabase:
    def __init__(self, db_name='eng.db'):
        self.conn = sqlite3.connect(db_name, check_same_thread=False)
        self.cursor = self.conn.cursor()
        try:
            self.cursor.execute("PRAGMA foreign_keys = ON;")
        except sqlite3.Error:
            pass
        self.create_table()

    def create_table(self):
        try:
            # role 表
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS role (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    role_name TEXT NOT NULL UNIQUE
                );
            ''')

            # permission 表
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS permission (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    permission_name TEXT NOT NULL UNIQUE
                );
            ''')

            # role_permissions 表
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS role_permission (
                    role_id INTEGER NOT NULL,
                    permission_id INTEGER NOT NULL,
                    PRIMARY KEY (role_id, permission_id),
                    FOREIGN KEY (role_id) REFERENCES role(id) ON DELETE CASCADE,
                    FOREIGN KEY (permission_id) REFERENCES permission(id) ON DELETE CASCADE
                );
            ''')
            
            # users 表
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS user (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL UNIQUE,
                    password TEXT NOT NULL,
                    role_id INTEGER NOT NULL,
                    FOREIGN KEY (role_id) REFERENCES role(id) ON UPDATE CASCADE ON DELETE RESTRICT
                );
            ''')

            self.conn.commit()
            
        except sqlite3.Error as e:
            print(f"Error : {e}")

    # 初始化db
    def init_default_users(self):
        """
        初始化默认角色、权限和用户：
        - 角色：user / admin
        - 权限：/user, /admin
        - 默认用户：
            - 普通用户：Rukiana / 12345  -> 只有 /user
            - 管理员：  Rukie   / 12345  -> /user + /admin
        多次调用不会重复插入。
        """
        try:
            # 1. 插入角色
            self.cursor.execute(
                'INSERT OR IGNORE INTO role (role_name) VALUES (?)',
                ('user',)
            )
            self.cursor.execute(
                'INSERT OR IGNORE INTO role (role_name) VALUES (?)',
                ('admin',)
            )

            # 2. 查询角色 id
            self.cursor.execute(
                'SELECT id FROM role WHERE role_name=?',
                ('user',)
            )
            row = self.cursor.fetchone()
            user_role_id = row[0] if row else None

            self.cursor.execute(
                'SELECT id FROM role WHERE role_name=?',
                ('admin',)
            )
            row = self.cursor.fetchone()
            admin_role_id = row[0] if row else None

            # 3. 插入权限（对应 /user 和 /admin 页面）
            self.cursor.execute(
                'INSERT OR IGNORE INTO permission (permission_name) VALUES (?)',
                ('/user',)
            )
            self.cursor.execute(
                'INSERT OR IGNORE INTO permission (permission_name) VALUES (?)',
                ('/admin',)
            )

            # 4. 查询权限 id
            self.cursor.execute(
                'SELECT id FROM permission WHERE permission_name=?',
                ('/user',)
            )
            row = self.cursor.fetchone()
            perm_user_id = row[0] if row else None

            self.cursor.execute(
                'SELECT id FROM permission WHERE permission_name=?',
                ('/admin',)
            )
            row = self.cursor.fetchone()
            perm_admin_id = row[0] if row else None

            # 5. 角色-权限 关系
            # user 角色：只有 /user 页面
            if user_role_id is not None and perm_user_id is not None:
                self.cursor.execute(
                    '''
                    INSERT OR IGNORE INTO role_permission (role_id, permission_id)
                    VALUES (?, ?)
                    ''',
                    (user_role_id, perm_user_id)
                )

            # admin 角色：有 /user 和 /admin 页面
            if admin_role_id is not None and perm_user_id is not None:
                self.cursor.execute(
                    '''
                    INSERT OR IGNORE INTO role_permission (role_id, permission_id)
                    VALUES (?, ?)
                    ''',
                    (admin_role_id, perm_user_id)
                )

            if admin_role_id is not None and perm_admin_id is not None:
                self.cursor.execute(
                    '''
                    INSERT OR IGNORE INTO role_permission (role_id, permission_id)
                    VALUES (?, ?)
                    ''',
                    (admin_role_id, perm_admin_id)
                )

            # 6. 插入默认用户
            if user_role_id is not None:
                self.cursor.execute(
                    '''
                    INSERT OR IGNORE INTO user (username, password, role_id)
                    VALUES (?, ?, ?)
                    ''',
                    ('Rukiana', '12345', user_role_id)
                )

            if admin_role_id is not None:
                self.cursor.execute(
                    '''
                    INSERT OR IGNORE INTO user (username, password, role_id)
                    VALUES (?, ?, ?)
                    ''',
                    ('Rukie', '12345', admin_role_id)
                )

            self.conn.commit()
        except sqlite3.Error as e:
            print(f"Init default users error: {e}")

    # 登录相关
    def verify_user(self, username: str, password: str):
        """
        根据用户名和密码检查用户是否存在。
        存在则返回 (id, username, role_id) 元组；不存在返回 None。
        """
        try:
            self.cursor.execute(
                'SELECT id, username, role_id FROM user WHERE username=? AND password=?', (username, password)
            )
            return self.cursor.fetchone()
        except sqlite3.Error as e:
            print(f"Verify user error: {e}")
            return None

    def get_permissions_by_role(self, role_id: int):
        """
        根据角色 id 查询该角色拥有的所有权限名称（permission_name 列表）。
        """
        try:
            self.cursor.execute(
                '''
                SELECT p.permission_name
                FROM permission p
                JOIN role_permission rp ON p.id = rp.permission_id
                WHERE rp.role_id = ?
                ''',
                (role_id,)
            )
            rows = self.cursor.fetchall()
            return [row[0] for row in rows] if rows else []
        except sqlite3.Error as e:
            print(f"Get permissions error: {e}")
            return []
  
    def get_all_users_with_roles(self):
        """
        查询所有用户及其对应角色名称。
        返回列表：[{'id': ..., 'username': ..., 'password': ..., 'role_name': ...}, ...]
        """
        try:
            self.cursor.execute('''
                SELECT u.id, u.username, u.password, r.role_name
                FROM user u
                LEFT JOIN role r ON u.role_id = r.id
                ORDER BY u.id;
            ''')
            rows = self.cursor.fetchall()
            return [
                {
                    'id': row[0],
                    'username': row[1],
                    'password': row[2],
                    'role_name': row[3]
                }
                for row in rows
            ]
        except sqlite3.Error as e:
            print(f"Get users with roles error: {e}")
            return []

    def get_roles_permissions_matrix(self):
        """
        查询所有角色、权限以及角色-权限关系。
        返回: (roles, permissions, role_permissions)
        - roles: [{'id': ..., 'role_name': ...}, ...]
        - permissions: [{'id': ..., 'permission_name': ...}, ...]
        - role_permissions: dict，key 形如 "roleId-permId"，用于模板中判断
        """
        try:
            # 角色列表
            self.cursor.execute('SELECT id, role_name FROM role ORDER BY id;')
            roles_rows = self.cursor.fetchall()
            roles = [
                {'id': row[0], 'role_name': row[1]}
                for row in roles_rows
            ]

            # 权限列表
            self.cursor.execute('SELECT id, permission_name FROM permission ORDER BY id;')
            perm_rows = self.cursor.fetchall()
            permissions = [
                {'id': row[0], 'permission_name': row[1]}
                for row in perm_rows
            ]

            # 角色-权限关系
            self.cursor.execute('SELECT role_id, permission_id FROM role_permission;')
            rp_rows = self.cursor.fetchall()
            role_permissions = {
                f"{row[0]}-{row[1]}": True
                for row in rp_rows
            }

            return roles, permissions, role_permissions

        except sqlite3.Error as e:
            print(f"Get roles-permissions matrix error: {e}")
            return [], [], {}

    def update_user(self, user_id: int, username: str, role_id: int, password: str | None = None) -> bool:
        """
        更新用户信息。
        - 若 password 为空字符串或 None，则不改密码；
        - 否则同时更新用户名、密码和角色。
        """
        try:
            if password:
                self.cursor.execute(
                    "UPDATE user SET username = ?, password = ?, role_id = ? WHERE id = ?",
                    (username, password, role_id, user_id)
                )
            else:
                self.cursor.execute(
                    "UPDATE user SET username = ?, role_id = ? WHERE id = ?",
                    (username, role_id, user_id)
                )
            self.conn.commit()
            return True
        except sqlite3.Error as e:
            print(f"Update user error: {e}")
            return False

    def create_user(self, username: str, password: str, role_id: int) -> bool:
        """新建用户。"""
        try:
            self.cursor.execute(
                "INSERT INTO user (username, password, role_id) VALUES (?, ?, ?)",
                (username, password, role_id),
            )
            self.conn.commit()
            return True
        except sqlite3.Error as e:
            print(f"Create user error: {e}")
            return False
        
    def create_role(self, role_name: str):
        """新建角色，返回新角色 id。"""
        try:
            self.cursor.execute(
                "INSERT INTO role (role_name) VALUES (?)",
                (role_name,),
            )
            self.conn.commit()
            return self.cursor.lastrowid
        except sqlite3.Error as e:
            print(f"Create role error: {e}")
            return None

    def toggle_role_permission(self, role_id: int, perm_id: int) -> bool:
        """
        切换角色-权限关系：
        - 若本来存在，则删除，返回 False（表示现在“无权限”）
        - 若本来不存在，则插入，返回 True（表示现在“有权限”）
        """
        try:
            self.cursor.execute(
                "SELECT 1 FROM role_permission WHERE role_id=? AND permission_id=?",
                (role_id, perm_id),
            )
            row = self.cursor.fetchone()
            if row:
                # 已有权限 -> 删除
                self.cursor.execute(
                    "DELETE FROM role_permission WHERE role_id=? AND permission_id=?",
                    (role_id, perm_id),
                )
                self.conn.commit()
                return False
            else:
                # 没有权限 -> 新增
                self.cursor.execute(
                    "INSERT INTO role_permission (role_id, permission_id) VALUES (?, ?)",
                    (role_id, perm_id),
                )
                self.conn.commit()
                return True
        except sqlite3.Error as e:
            print(f"Toggle role_permission error: {e}")
            return False

    def close(self):
        self.cursor.close()
        self.conn.close()

