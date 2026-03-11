import sys
import os
import sqlite3
from flask import Blueprint, render_template, session, request, redirect, url_for

BASE_DIR = r'd:\Study\Engine\db_toy_model'
if BASE_DIR not in sys.path:
    sys.path.append(BASE_DIR)

class _SandboxDB:
    """轻量沙盒数据库代理，直连 eng_preview.db，接口与 EngineDatabase 兼容"""
    def __init__(self, db_path):
        self._db_path = db_path
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self.cursor = self._conn.cursor()

    def execute(self, sql, params=()):
        self.cursor.execute(sql, params)
        self._conn.commit()
        return self.cursor

db = _SandboxDB(r'd:\Study\Engine\db_toy_model\eng_preview.db')

from flask import Blueprint, render_template



preview_bp = Blueprint('library_bp', __name__)

@preview_bp.route('/lib/')
def show_library():
    db.cursor.execute("SELECT * FROM library")
    books = db.cursor.fetchall()
    return render_template('library.html', books=books)