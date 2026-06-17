# 校园二手物品交易平台 MVP

基于 **Python Flask + SQLite** 的最简可运行版本，覆盖账号、发布、检索、收藏、订单、后台审核等完整闭环。

## 目录结构

```
.
├── app.py              # 主应用：所有路由（5 大 Feature）
├── config.py           # 全局配置
├── models.py           # 数据访问层（DB 连接 / 通用查询）
├── init_db.py          # 一键初始化数据库 + 写入种子数据
├── requirements.txt    # 依赖
├── data.db             # SQLite 数据库文件（运行 init_db.py 后生成）
├── static/
│   ├── css/style.css   # 原生 CSS
│   ├── js/main.js      # 原生 JS（含表单前端校验）
│   └── images/         # 商品图 / 头像（持久化文件存储）
└── templates/          # Jinja2 原生 HTML 模板
    ├── base.html
    ├── index.html
    ├── register.html / login.html / profile.html
    ├── publish.html / detail.html / collection.html / orders.html
    ├── admin_audit.html / admin_reports.html
    └── 404.html
```

## 一键运行

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 初始化数据库（首次或重置）
python init_db.py

# 3. 启动
python app.py
# 访问 http://127.0.0.1:5000
```

## 内置账号

| 角色 | 学号 | 密码 |
|---|---|---|
| 管理员 | `admin` | `admin123` |
| 学生 1 | `1001` | `123456` |
| 学生 2 | `1002` | `123456` |

## 数据表（自动建表）

| 表 | 关键字段 | 说明 |
|---|---|---|
| `user` | id, student_id (唯一), nickname, password (哈希), avatar, role, status | 师生 + 管理员 |
| `goods` | id, seller_id→user.id, name, category, price, description, image, audit_status (pending/approved/rejected), reject_reason, shelf_status (on/off) | 商品 |
| `order` | id, order_no (唯一), goods_id→goods.id, buyer_id→user.id, seller_id→user.id, status (pending/trading/done/canceled) | 订单 |
| `collection` | id, user_id→user.id, goods_id→goods.id, UNIQUE(user_id, goods_id) | 收藏 |
| `report` | id, reporter_id, goods_id, reason, status, handle_note | 举报工单 |

## 功能对齐 User Story

- **Feature1 用户账号**：注册（学号唯一 + 密码 ≥ 6 位）、登录、退出、修改昵称/头像；未登录拦截发布、订单、后台。
- **Feature2 商品发布与展示**：发布进入待审核队列；图片上传到 `static/images/`，DB 仅存路径；首页分页只展示 approved + on；详情页含完整信息。
- **Feature3 检索收藏**：首页关键词模糊匹配 name/description；无匹配给出提示；收藏 / 取消收藏（异步），个人中心查看。
- **Feature4 交易订单**：买家下单生成唯一 order_no；买卖双方同一订单查看；状态：待沟通 / 交易中 / 已完成 / 已取消。
- **Feature5 管理员后台**：管理员专属拦截（基于 `role='admin'`）；商品通过/驳回（含驳回原因反馈）；举报工单：下架商品 / 封禁卖家。

## 校验

- 前端：`static/js/main.js` 通用规则引擎（`data-rule="required|minlen:6|equalto:..."`）。
- 后端：所有路由对学号格式、长度、价格范围、文件扩展名、文件大小（2MB，413 兜底）、唯一性等做二次校验。

## 注意事项

- 重启程序数据不丢失：业务数据 → `data.db`；图片/头像 → `static/images/`。
- 文件大小上限可在 `config.py` 的 `MAX_CONTENT_LENGTH` 调整。
- 默认管理员角色由 `init_db.py` 写入；普通注册用户均为 `role='user'`，无后台权限。
