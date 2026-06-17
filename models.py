# -*- coding: utf-8 -*-
"""
数据访问层：封装 SQLite 连接与通用查询方法
- get_db()        : 获取当前请求绑定的数据库连接
- close_db()      : 请求结束时关闭连接
- query_db()/execute_db() : 通用查询/执行函数
所有路由层均通过本模块访问数据库，保持分层清晰。
"""
import sqlite3
from flask import g, current_app


def get_db():
    """
    获取数据库连接（基于 Flask 的 g 对象，确保单次请求复用同一连接）
    sqlite3.Row 让查询结果可像字典一样访问
    """
    if 'db' not in g:
        g.db = sqlite3.connect(current_app.config['DATABASE'])
        g.db.row_factory = sqlite3.Row
        # 启用外键约束（SQLite 默认关闭）
        g.db.execute('PRAGMA foreign_keys = ON;')
    return g.db


def close_db(e=None):
    """请求结束自动关闭连接，由 app.teardown_appcontext 注册"""
    db = g.pop('db', None)
    if db is not None:
        db.close()


def query_db(sql, args=(), one=False):
    """
    通用查询：返回 Row 列表，one=True 时返回单条
    """
    cur = get_db().execute(sql, args)
    rv = cur.fetchall()
    cur.close()
    return (rv[0] if rv else None) if one else rv


def execute_db(sql, args=()):
    """
    通用执行（INSERT/UPDATE/DELETE），自动 commit，返回 lastrowid
    """
    db = get_db()
    cur = db.execute(sql, args)
    db.commit()
    last_id = cur.lastrowid
    cur.close()
    return last_id
