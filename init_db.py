# -*- coding: utf-8 -*-
"""
一键初始化数据库脚本
运行方式：python init_db.py
- 自动创建 data.db
- 建表：user / goods / "order" / collection / report
- 内置一个管理员账号：学号 admin / 密码 admin123
- 内置若干测试商品分类与示例数据（可按需删改）
"""
import os
import sqlite3
from werkzeug.security import generate_password_hash

import config

# ---------- DDL：四张核心表 + 举报工单表 ----------
SCHEMA_SQL = r"""
PRAGMA foreign_keys = ON;

-- 用户表：在校师生 + 管理员
DROP TABLE IF EXISTS user;
CREATE TABLE user (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,         -- 主键
    student_id  TEXT NOT NULL UNIQUE,                      -- 学号，唯一
    nickname    TEXT NOT NULL,                             -- 昵称
    password    TEXT NOT NULL,                             -- 密码哈希
    avatar      TEXT DEFAULT '',                           -- 头像相对路径
    role        TEXT NOT NULL DEFAULT 'user',              -- user / admin
    status      TEXT NOT NULL DEFAULT 'active',            -- active / banned
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 商品表：包含审核状态与上下架状态
DROP TABLE IF EXISTS goods;
CREATE TABLE goods (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    seller_id   INTEGER NOT NULL,                          -- 卖家 user.id
    name        TEXT NOT NULL,                             -- 商品名
    category    TEXT NOT NULL,                             -- 分类
    price       REAL NOT NULL,                             -- 售价
    description TEXT NOT NULL,                             -- 描述
    image       TEXT DEFAULT '',                           -- 图片相对路径
    -- 审核状态: pending / approved / rejected
    audit_status TEXT NOT NULL DEFAULT 'pending',
    reject_reason TEXT DEFAULT '',                         -- 驳回原因
    -- 上架状态: on / off （下架后不再展示）
    shelf_status TEXT NOT NULL DEFAULT 'on',
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (seller_id) REFERENCES user(id)
);

-- 订单表：order 是 SQL 关键字，建表与查询时用双引号转义
DROP TABLE IF EXISTS "order";
CREATE TABLE "order" (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    order_no    TEXT NOT NULL UNIQUE,                      -- 唯一订单号
    goods_id    INTEGER NOT NULL,
    buyer_id    INTEGER NOT NULL,
    seller_id   INTEGER NOT NULL,
    -- 订单状态: pending(待沟通) / trading(交易中) / done(已完成) / canceled(已取消)
    status      TEXT NOT NULL DEFAULT 'pending',
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (goods_id)  REFERENCES goods(id),
    FOREIGN KEY (buyer_id)  REFERENCES user(id),
    FOREIGN KEY (seller_id) REFERENCES user(id)
);

-- 收藏表：用户-商品关联
DROP TABLE IF EXISTS collection;
CREATE TABLE collection (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL,
    goods_id    INTEGER NOT NULL,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (user_id, goods_id),
    FOREIGN KEY (user_id)  REFERENCES user(id),
    FOREIGN KEY (goods_id) REFERENCES goods(id)
);

-- 举报工单表（管理员后台处理）
DROP TABLE IF EXISTS report;
CREATE TABLE report (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    reporter_id INTEGER NOT NULL,                          -- 举报人
    goods_id    INTEGER NOT NULL,                          -- 被举报商品
    reason      TEXT NOT NULL,                             -- 举报原因
    -- 状态: pending(待处理) / handled(已处理)
    status      TEXT NOT NULL DEFAULT 'pending',
    handle_note TEXT DEFAULT '',                           -- 处理备注
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (reporter_id) REFERENCES user(id),
    FOREIGN KEY (goods_id)    REFERENCES goods(id)
);
"""


def init_database():
    """初始化数据库 + 写入种子数据"""
    # 准备目录
    os.makedirs(config.UPLOAD_FOLDER, exist_ok=True)
    os.makedirs(config.AVATAR_FOLDER, exist_ok=True)

    # 若已存在则删除（一键重置）
    if os.path.exists(config.DATABASE):
        os.remove(config.DATABASE)

    conn = sqlite3.connect(config.DATABASE)
    conn.executescript(SCHEMA_SQL)

    # 内置管理员账号 admin / admin123
    admin_pwd = generate_password_hash('admin123')
    conn.execute(
        "INSERT INTO user (student_id, nickname, password, role) VALUES (?, ?, ?, 'admin')",
        ('admin', '系统管理员', admin_pwd)
    )

    # 两个示例普通用户：1001 / 1002，密码均为 123456
    user_pwd = generate_password_hash('123456')
    conn.execute(
        "INSERT INTO user (student_id, nickname, password) VALUES (?, ?, ?)",
        ('1001', '小明', user_pwd)
    )
    conn.execute(
        "INSERT INTO user (student_id, nickname, password) VALUES (?, ?, ?)",
        ('1002', '小红', user_pwd)
    )

    # 示例商品（已审核通过，便于首页直接看到效果）
    conn.execute(
        """INSERT INTO goods (seller_id, name, category, price, description, image, audit_status)
           VALUES (?, ?, ?, ?, ?, ?, 'approved')""",
        (2, '九成新高数教材', '图书教材', 15.0, '同济版高等数学，几乎全新，无笔记。', '')
    )
    conn.execute(
        """INSERT INTO goods (seller_id, name, category, price, description, image, audit_status)
           VALUES (?, ?, ?, ?, ?, ?, 'pending')""",
        (3, '小米台灯', '生活用品', 49.0, '小米米家护眼台灯一代，使用半年。', '')
    )

    conn.commit()
    conn.close()
    print('数据库初始化完成: ', config.DATABASE)
    print('管理员账号: admin / admin123')
    print('测试用户  : 1001 / 123456,  1002 / 123456')


if __name__ == '__main__':
    init_database()
