# -*- coding: utf-8 -*-
"""
校园二手物品交易平台 - 主应用入口
========================================
分层结构：
- config.py    全局配置
- models.py    数据库连接 + 通用查询方法
- init_db.py   一键初始化数据库（运行：python init_db.py）
- app.py       路由层（5 大 Feature）
- templates/   原生 HTML 模板
- static/      CSS / JS / 图片资源

启动：
1. pip install -r requirements.txt
2. python init_db.py     # 首次运行需要初始化数据库
3. python app.py         # 默认 http://127.0.0.1:5000

内置账号：
- 管理员: admin / admin123
- 普通用户: 1001 / 123456, 1002 / 123456
"""
import os
import re
import uuid
import time
from functools import wraps

from flask import (
    Flask, render_template, request, redirect, url_for, session,
    flash, jsonify, abort, send_from_directory
)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

import config
from models import get_db, close_db, query_db, execute_db


# ---------------------------------------------------------------
# 应用初始化
# ---------------------------------------------------------------
app = Flask(__name__)
app.config.from_object(config)
app.teardown_appcontext(close_db)


# ---------------------------------------------------------------
# 通用工具函数
# ---------------------------------------------------------------
def allowed_file(filename: str) -> bool:
    """校验上传文件扩展名是否合法"""
    return ('.' in filename and
            filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS'])


def current_user():
    """根据 session 取出当前登录用户（含管理员），未登录返回 None"""
    uid = session.get('user_id')
    if not uid:
        return None
    return query_db('SELECT * FROM user WHERE id = ?', (uid,), one=True)


def login_required(f):
    """登录拦截装饰器：未登录跳转登录页"""
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get('user_id'):
            flash('请先登录', 'warning')
            return redirect(url_for('login', next=request.path))
        # 检查账号是否被封禁
        u = current_user()
        if u and u['status'] == 'banned':
            session.clear()
            flash('账号已被封禁，无法继续操作', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return wrapper


def admin_required(f):
    """管理员专属拦截"""
    @wraps(f)
    def wrapper(*args, **kwargs):
        u = current_user()
        if not u or u['role'] != 'admin':
            flash('仅管理员可访问该页面', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return wrapper


@app.context_processor
def inject_user():
    """模板全局注入 current_user，便于导航栏渲染"""
    return {'current_user': current_user()}


@app.errorhandler(413)
def too_large(e):
    """超过 MAX_CONTENT_LENGTH 时统一提示"""
    flash('文件过大，最大支持 2MB', 'error')
    return redirect(request.referrer or url_for('index'))


# ===============================================================
# Feature1 ：用户账号模块
# ===============================================================
@app.route('/register', methods=['GET', 'POST'])
def register():
    """新用户注册：学号+昵称+密码（密码 >= 6 位，学号唯一）"""
    if request.method == 'POST':
        student_id = (request.form.get('student_id') or '').strip()
        nickname = (request.form.get('nickname') or '').strip()
        password = request.form.get('password') or ''
        password2 = request.form.get('password2') or ''

        # ----- 后端校验 -----
        if not re.fullmatch(r'[A-Za-z0-9]{2,20}', student_id):
            flash('学号格式不正确（2-20 位字母或数字）', 'error')
            return render_template('register.html')
        if not nickname or len(nickname) > 20:
            flash('昵称不能为空且不超过 20 字', 'error')
            return render_template('register.html')
        if len(password) < 6:
            flash('密码长度不能少于 6 位', 'error')
            return render_template('register.html')
        if password != password2:
            flash('两次密码不一致', 'error')
            return render_template('register.html')

        # 学号唯一性
        exist = query_db('SELECT id FROM user WHERE student_id = ?',
                         (student_id,), one=True)
        if exist:
            flash('该学号已注册', 'error')
            return render_template('register.html')

        execute_db(
            'INSERT INTO user (student_id, nickname, password) VALUES (?, ?, ?)',
            (student_id, nickname, generate_password_hash(password))
        )
        flash('注册成功，请登录', 'success')
        return redirect(url_for('login'))

    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    """统一登录入口（普通用户与管理员共用，按 role 跳转不同页面）"""
    if request.method == 'POST':
        student_id = (request.form.get('student_id') or '').strip()
        password = request.form.get('password') or ''

        if not student_id or not password:
            flash('学号和密码不能为空', 'error')
            return render_template('login.html')

        u = query_db('SELECT * FROM user WHERE student_id = ?',
                     (student_id,), one=True)
        if not u or not check_password_hash(u['password'], password):
            flash('学号或密码错误', 'error')
            return render_template('login.html')
        if u['status'] == 'banned':
            flash('该账号已被封禁', 'error')
            return render_template('login.html')

        # 写入会话
        session.clear()
        session['user_id'] = u['id']
        session['role'] = u['role']
        flash('登录成功', 'success')

        # 管理员入口直接进后台
        if u['role'] == 'admin':
            return redirect(url_for('admin_audit'))
        # 跳回 next
        next_url = request.args.get('next') or url_for('index')
        return redirect(next_url)

    return render_template('login.html')


@app.route('/logout')
def logout():
    """退出登录：清空会话"""
    session.clear()
    flash('已退出登录', 'success')
    return redirect(url_for('index'))


@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    """个人中心：修改昵称 + 上传头像 + 查看我的发布/订单/收藏入口"""
    user = current_user()
    if request.method == 'POST':
        nickname = (request.form.get('nickname') or '').strip()
        if not nickname or len(nickname) > 20:
            flash('昵称不能为空且不超过 20 字', 'error')
            return redirect(url_for('profile'))

        avatar_path = user['avatar']
        file = request.files.get('avatar')
        if file and file.filename:
            if not allowed_file(file.filename):
                flash('头像仅支持 jpg/png 格式', 'error')
                return redirect(url_for('profile'))
            # 重命名防冲突
            ext = file.filename.rsplit('.', 1)[1].lower()
            fname = f"u{user['id']}_{int(time.time())}.{ext}"
            save_path = os.path.join(app.config['AVATAR_FOLDER'], fname)
            file.save(save_path)
            avatar_path = f'images/avatars/{fname}'

        execute_db('UPDATE user SET nickname = ?, avatar = ? WHERE id = ?',
                   (nickname, avatar_path, user['id']))
        flash('资料更新成功', 'success')
        return redirect(url_for('profile'))

    # 我的发布
    my_goods = query_db(
        'SELECT * FROM goods WHERE seller_id = ? ORDER BY id DESC',
        (user['id'],)
    )
    return render_template('profile.html', user=user, my_goods=my_goods)


# ===============================================================
# Feature2 ：商品发布与展示
# ===============================================================
CATEGORIES = ['图书教材', '电子数码', '生活用品', '服装鞋帽', '运动器材', '其他']


@app.route('/')
def index():
    """首页：分页展示已审核通过且上架中的商品，支持关键词搜索（Feature3）"""
    keyword = (request.args.get('q') or '').strip()
    page = max(int(request.args.get('page', 1)), 1)
    page_size = app.config['PAGE_SIZE']

    base_sql = ("FROM goods WHERE audit_status = 'approved' "
                "AND shelf_status = 'on'")
    args = []
    if keyword:
        base_sql += ' AND (name LIKE ? OR description LIKE ?)'
        like = f'%{keyword}%'
        args += [like, like]

    total = query_db(f'SELECT COUNT(*) AS c {base_sql}', args, one=True)['c']
    rows = query_db(
        f'SELECT * {base_sql} ORDER BY id DESC LIMIT ? OFFSET ?',
        args + [page_size, (page - 1) * page_size]
    )
    total_pages = max((total + page_size - 1) // page_size, 1)
    return render_template(
        'index.html',
        goods_list=rows, keyword=keyword,
        page=page, total_pages=total_pages, total=total
    )


@app.route('/goods/publish', methods=['GET', 'POST'])
@login_required
def publish_goods():
    """发布二手商品：表单 + 图片上传，进入待审核队列"""
    if request.method == 'POST':
        name = (request.form.get('name') or '').strip()
        category = (request.form.get('category') or '').strip()
        price_raw = (request.form.get('price') or '').strip()
        description = (request.form.get('description') or '').strip()

        # ----- 后端校验 -----
        if not name or len(name) > 50:
            flash('商品名称必填，且不超过 50 字', 'error')
            return render_template('publish.html', categories=CATEGORIES)
        if category not in CATEGORIES:
            flash('请选择有效的分类', 'error')
            return render_template('publish.html', categories=CATEGORIES)
        try:
            price = float(price_raw)
            if price < 0 or price > 999999:
                raise ValueError
        except ValueError:
            flash('售价需为 0~999999 之间的数字', 'error')
            return render_template('publish.html', categories=CATEGORIES)
        if not description or len(description) > 500:
            flash('商品描述必填，且不超过 500 字', 'error')
            return render_template('publish.html', categories=CATEGORIES)

        # ----- 图片处理 -----
        image_path = ''
        file = request.files.get('image')
        if file and file.filename:
            if not allowed_file(file.filename):
                flash('图片仅支持 jpg/png 格式', 'error')
                return render_template('publish.html', categories=CATEGORIES)
            ext = file.filename.rsplit('.', 1)[1].lower()
            fname = f"g_{uuid.uuid4().hex[:12]}.{ext}"
            save_path = os.path.join(app.config['UPLOAD_FOLDER'], fname)
            file.save(save_path)
            image_path = f'images/{fname}'

        execute_db(
            """INSERT INTO goods
               (seller_id, name, category, price, description, image, audit_status)
               VALUES (?, ?, ?, ?, ?, ?, 'pending')""",
            (session['user_id'], name, category, price, description, image_path)
        )
        flash('发布成功，等待管理员审核', 'success')
        return redirect(url_for('profile'))

    return render_template('publish.html', categories=CATEGORIES)


@app.route('/goods/<int:gid>')
def goods_detail(gid):
    """商品详情页"""
    g_row = query_db(
        """SELECT goods.*, user.nickname AS seller_name, user.student_id AS seller_sid
           FROM goods JOIN user ON goods.seller_id = user.id
           WHERE goods.id = ?""",
        (gid,), one=True
    )
    if not g_row:
        abort(404)

    # 非卖家/管理员且商品未通过审核或已下架，则不允许查看
    u = current_user()
    is_owner = u and u['id'] == g_row['seller_id']
    is_admin = u and u['role'] == 'admin'
    if not (is_owner or is_admin):
        if g_row['audit_status'] != 'approved' or g_row['shelf_status'] != 'on':
            abort(404)

    # 是否已收藏
    collected = False
    if u:
        c = query_db(
            'SELECT id FROM collection WHERE user_id = ? AND goods_id = ?',
            (u['id'], gid), one=True
        )
        collected = bool(c)

    return render_template('detail.html', goods=g_row, collected=collected)


# ===============================================================
# Feature3 ：收藏（搜索已在 index 实现）
# ===============================================================
@app.route('/collection/toggle/<int:gid>', methods=['POST'])
@login_required
def toggle_collection(gid):
    """收藏 / 取消收藏（同一接口切换）"""
    user = current_user()
    g_row = query_db('SELECT id FROM goods WHERE id = ?', (gid,), one=True)
    if not g_row:
        return jsonify({'ok': False, 'msg': '商品不存在'}), 404

    exist = query_db(
        'SELECT id FROM collection WHERE user_id = ? AND goods_id = ?',
        (user['id'], gid), one=True
    )
    if exist:
        execute_db('DELETE FROM collection WHERE id = ?', (exist['id'],))
        return jsonify({'ok': True, 'collected': False, 'msg': '已取消收藏'})
    else:
        execute_db(
            'INSERT INTO collection (user_id, goods_id) VALUES (?, ?)',
            (user['id'], gid)
        )
        return jsonify({'ok': True, 'collected': True, 'msg': '收藏成功'})


@app.route('/collection')
@login_required
def my_collection():
    """我的收藏列表"""
    rows = query_db(
        """SELECT goods.*, collection.created_at AS fav_at
           FROM collection
           JOIN goods ON collection.goods_id = goods.id
           WHERE collection.user_id = ?
           ORDER BY collection.id DESC""",
        (session['user_id'],)
    )
    return render_template('collection.html', goods_list=rows)


# ===============================================================
# Feature4 ：交易订单
# ===============================================================
ORDER_STATUS_TEXT = {
    'pending': '待沟通',
    'trading': '交易中',
    'done': '已完成',
    'canceled': '已取消',
}


@app.route('/order/create/<int:gid>', methods=['POST'])
@login_required
def create_order(gid):
    """提交购买订单：买家选定商品生成唯一订单"""
    user = current_user()
    g_row = query_db('SELECT * FROM goods WHERE id = ?', (gid,), one=True)
    if not g_row:
        flash('商品不存在', 'error')
        return redirect(url_for('index'))
    if g_row['audit_status'] != 'approved' or g_row['shelf_status'] != 'on':
        flash('商品不可购买', 'error')
        return redirect(url_for('index'))
    if g_row['seller_id'] == user['id']:
        flash('不能购买自己的商品', 'error')
        return redirect(url_for('goods_detail', gid=gid))

    # 唯一订单号：时间戳 + uuid
    order_no = f"O{int(time.time())}{uuid.uuid4().hex[:6].upper()}"
    execute_db(
        """INSERT INTO "order" (order_no, goods_id, buyer_id, seller_id, status)
           VALUES (?, ?, ?, ?, 'pending')""",
        (order_no, gid, user['id'], g_row['seller_id'])
    )
    flash(f'下单成功，订单号 {order_no}', 'success')
    return redirect(url_for('my_orders'))


@app.route('/orders')
@login_required
def my_orders():
    """我的订单：买家与卖家两个 tab"""
    uid = session['user_id']
    buy_orders = query_db(
        """SELECT o.*, g.name AS goods_name, g.image AS goods_image,
                  u.nickname AS seller_name
             FROM "order" o
             JOIN goods g ON o.goods_id = g.id
             JOIN user u ON o.seller_id = u.id
            WHERE o.buyer_id = ?
            ORDER BY o.id DESC""",
        (uid,)
    )
    sell_orders = query_db(
        """SELECT o.*, g.name AS goods_name, g.image AS goods_image,
                  u.nickname AS buyer_name
             FROM "order" o
             JOIN goods g ON o.goods_id = g.id
             JOIN user u ON o.buyer_id = u.id
            WHERE o.seller_id = ?
            ORDER BY o.id DESC""",
        (uid,)
    )
    return render_template(
        'orders.html',
        buy_orders=buy_orders, sell_orders=sell_orders,
        STATUS_TEXT=ORDER_STATUS_TEXT
    )


@app.route('/order/<int:oid>/update', methods=['POST'])
@login_required
def update_order(oid):
    """更新订单状态：仅买卖双方可操作"""
    new_status = request.form.get('status')
    if new_status not in ORDER_STATUS_TEXT:
        flash('非法订单状态', 'error')
        return redirect(url_for('my_orders'))

    o = query_db('SELECT * FROM "order" WHERE id = ?', (oid,), one=True)
    if not o:
        abort(404)
    uid = session['user_id']
    if uid not in (o['buyer_id'], o['seller_id']):
        flash('无权操作该订单', 'error')
        return redirect(url_for('my_orders'))

    execute_db('UPDATE "order" SET status = ? WHERE id = ?', (new_status, oid))
    flash(f'订单状态已更新为：{ORDER_STATUS_TEXT[new_status]}', 'success')
    return redirect(url_for('my_orders'))


# ===============================================================
# 举报商品（普通用户提交，管理员处理）
# ===============================================================
@app.route('/goods/<int:gid>/report', methods=['POST'])
@login_required
def report_goods(gid):
    reason = (request.form.get('reason') or '').strip()
    if not reason or len(reason) > 200:
        flash('举报原因必填且不超过 200 字', 'error')
        return redirect(url_for('goods_detail', gid=gid))
    g_row = query_db('SELECT id FROM goods WHERE id = ?', (gid,), one=True)
    if not g_row:
        abort(404)
    execute_db(
        'INSERT INTO report (reporter_id, goods_id, reason) VALUES (?, ?, ?)',
        (session['user_id'], gid, reason)
    )
    flash('举报已提交，等待管理员处理', 'success')
    return redirect(url_for('goods_detail', gid=gid))


# ===============================================================
# Feature5 ：管理员后台
# ===============================================================
@app.route('/admin')
@admin_required
def admin_home():
    return redirect(url_for('admin_audit'))


@app.route('/admin/audit')
@admin_required
def admin_audit():
    """商品审核列表（默认显示待审核）"""
    status = request.args.get('status', 'pending')
    if status not in ('pending', 'approved', 'rejected'):
        status = 'pending'
    rows = query_db(
        """SELECT g.*, u.nickname AS seller_name, u.student_id AS seller_sid
             FROM goods g JOIN user u ON g.seller_id = u.id
            WHERE g.audit_status = ?
            ORDER BY g.id DESC""",
        (status,)
    )
    return render_template('admin_audit.html', goods_list=rows, status=status)


@app.route('/admin/audit/<int:gid>', methods=['POST'])
@admin_required
def admin_audit_action(gid):
    """通过 / 驳回商品审核"""
    action = request.form.get('action')
    reason = (request.form.get('reason') or '').strip()
    g_row = query_db('SELECT id FROM goods WHERE id = ?', (gid,), one=True)
    if not g_row:
        abort(404)
    if action == 'approve':
        execute_db(
            "UPDATE goods SET audit_status='approved', reject_reason='' WHERE id = ?",
            (gid,)
        )
        flash('已通过该商品', 'success')
    elif action == 'reject':
        if not reason:
            flash('驳回必须填写原因', 'error')
            return redirect(url_for('admin_audit'))
        execute_db(
            "UPDATE goods SET audit_status='rejected', reject_reason=? WHERE id = ?",
            (reason, gid)
        )
        flash('已驳回该商品并反馈原因', 'success')
    else:
        flash('未知操作', 'error')
    return redirect(url_for('admin_audit'))


@app.route('/admin/reports')
@admin_required
def admin_reports():
    """举报工单列表"""
    rows = query_db(
        """SELECT r.*, g.name AS goods_name, g.shelf_status AS goods_shelf,
                  u.nickname AS reporter_name, u.student_id AS reporter_sid,
                  s.id AS seller_uid, s.nickname AS seller_name,
                  s.status AS seller_status
             FROM report r
             JOIN goods g ON r.goods_id = g.id
             JOIN user u  ON r.reporter_id = u.id
             JOIN user s  ON g.seller_id = s.id
            ORDER BY r.id DESC"""
    )
    return render_template('admin_reports.html', reports=rows)


@app.route('/admin/reports/<int:rid>', methods=['POST'])
@admin_required
def admin_handle_report(rid):
    """处理举报：下架商品 / 封禁卖家 / 标记已处理"""
    action = request.form.get('action')
    note = (request.form.get('note') or '').strip()

    rep = query_db('SELECT * FROM report WHERE id = ?', (rid,), one=True)
    if not rep:
        abort(404)
    g_row = query_db('SELECT * FROM goods WHERE id = ?',
                     (rep['goods_id'],), one=True)

    if action == 'offshelf' and g_row:
        execute_db("UPDATE goods SET shelf_status='off' WHERE id = ?",
                   (g_row['id'],))
        flash('已下架违规商品', 'success')
    elif action == 'ban' and g_row:
        execute_db("UPDATE user SET status='banned' WHERE id = ?",
                   (g_row['seller_id'],))
        flash('已封禁该卖家账号', 'success')
    elif action == 'close':
        pass
    else:
        flash('未知操作', 'error')
        return redirect(url_for('admin_reports'))

    execute_db(
        "UPDATE report SET status='handled', handle_note=? WHERE id = ?",
        (note or action, rid)
    )
    return redirect(url_for('admin_reports'))


# ---------------------------------------------------------------
# 404 兜底
# ---------------------------------------------------------------
@app.errorhandler(404)
def page_not_found(e):
    return render_template('404.html'), 404


# ---------------------------------------------------------------
# 启动入口
# ---------------------------------------------------------------
if __name__ == '__main__':
    # 若数据库不存在则提示先初始化
    if not os.path.exists(config.DATABASE):
        print('[提示] 数据库不存在，请先执行: python init_db.py')
    app.run(host='127.0.0.1', port=5000, debug=True)
