# -*- coding: utf-8 -*-
"""
项目全局配置
- DATABASE: SQLite 数据库文件路径
- SECRET_KEY: Flask 会话密钥
- UPLOAD_FOLDER: 商品图片保存路径
- AVATAR_FOLDER: 用户头像保存路径
- ALLOWED_EXTENSIONS: 允许上传的图片扩展名
- MAX_CONTENT_LENGTH: 上传文件大小限制（字节）
- ADMIN_ACCOUNTS: 管理员学号白名单（仅这些学号可登录后台）
"""
import os

# 项目根目录
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# SQLite 数据库文件
DATABASE = os.path.join(BASE_DIR, 'data.db')

# Flask 会话密钥（生产环境请改为随机字符串）
SECRET_KEY = 'campus-trade-mvp-secret-key-2026'

# 商品图片上传目录
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'images')

# 用户头像上传目录
AVATAR_FOLDER = os.path.join(BASE_DIR, 'static', 'images', 'avatars')

# 允许上传的图片扩展名
ALLOWED_EXTENSIONS = {'jpg', 'jpeg', 'png'}

# 单个文件最大 2MB
MAX_CONTENT_LENGTH = 2 * 1024 * 1024

# 默认管理员学号（在 init_db 时会创建管理员账号 admin/admin123）
ADMIN_ACCOUNTS = {'admin'}

# 分页大小
PAGE_SIZE = 8
