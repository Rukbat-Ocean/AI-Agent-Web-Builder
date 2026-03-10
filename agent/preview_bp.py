import sys
import os
import sqlite3
from flask import Blueprint, render_template, session, request, redirect, url_for

BASE_DIR = r'd:\Study\Engine\db_toy_model'
if BASE_DIR not in sys.path:
    sys.path.append(BASE_DIR)

from db import EngineDatabase

from flask import Blueprint, render_template

# 必须声明 Blueprint，绝对不能写 app = Flask(__name__)
preview_bp = Blueprint('preview_bp', __name__)

@preview_bp.route('/test', methods=['GET'])
def test_view():
    # 不需要鉴权和数据库操作
    return render_template('test.html')