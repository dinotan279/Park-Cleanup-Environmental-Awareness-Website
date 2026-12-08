# Design：Tech Stack 和 Database

> 状态：建议稿，等团队确认。

## 1. Tech Stack

| 部分 | 选择 | 原因 |
|---|---|---|
| Backend | Python + Flask | 简单，适合初学者 |
| Database | SQLite | 一个文件，不用安装服务器 |
| Frontend | HTML + Jinja + Bootstrap | 不用另外学 React，支持手机 |
| Charts | Chart.js | 容易做折线图、柱状图、饼图 |

作业没有规定语言。

### 登录和公开上线

网站会公开上线，所以登录属于 MVP（README 原本放在 Phase 3）。

- 访客不用登录：可以看首页、记录、图表和教育内容。
- 组员登录后：才可以新增、修改、删除记录和地点。
- 不开放注册，组员账号由团队自己用指令建立。
- 用 Flask-Login 处理登录，密码只存 hash（`werkzeug.security`），表单用 Flask-WTF 防 CSRF。
- `SECRET_KEY` 和密码不可以写进代码或上传到 GitHub。
- 上线时关闭 Flask debug mode，并使用 HTTPS。

Hosting 还没决定。选择时要确认它会长期保存文件，否则 SQLite 的数据可能在重启后消失。

## 2. ERD

```mermaid
erDiagram
    USER {
        int user_id PK
        text username UK
        text password_hash
    }
    AREA ||--o{ CLEANUP_RECORD : has
    AREA {
        int area_id PK
        text name UK
    }
    CLEANUP_RECORD {
        int record_id PK
        int area_id FK
        text cleanup_date
        int volunteers
        int total_items
        real plastic_weight
        real paper_weight
        real metal_weight
        real other_weight
        int cleanliness_score
        text weather
        text ground_condition
        text notes
    }
```

一个 area 可以有多条 cleanup record，每条 record 只属于一个 area。

### 照片（Before / After）

每条 record 最多一张 before 和一张 after 照片，存在 `record_photo` 表（`record_id`、`kind`、`filename`，见 `schema.sql`）。照片文件放在 `instance/uploads/`，不上传到 GitHub，备份时要和数据库一起备份。上传时缩小到最长边 1600px，并去掉 GPS 等信息。

## 3. SQL Schema

```sql
CREATE TABLE user (
    user_id       INTEGER PRIMARY KEY,
    username      TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL
);

CREATE TABLE area (
    area_id INTEGER PRIMARY KEY,
    name    TEXT NOT NULL UNIQUE
);

CREATE TABLE cleanup_record (
    record_id         INTEGER PRIMARY KEY,
    area_id           INTEGER NOT NULL REFERENCES area(area_id),
    cleanup_date      TEXT    NOT NULL,  -- YYYY-MM-DD
    volunteers        INTEGER NOT NULL CHECK (volunteers >= 1),
    total_items       INTEGER NOT NULL CHECK (total_items >= 0),
    plastic_weight    REAL    NOT NULL DEFAULT 0 CHECK (plastic_weight >= 0), -- kg
    paper_weight      REAL    NOT NULL DEFAULT 0 CHECK (paper_weight >= 0),
    metal_weight      REAL    NOT NULL DEFAULT 0 CHECK (metal_weight >= 0),
    other_weight      REAL    NOT NULL DEFAULT 0 CHECK (other_weight >= 0),
    cleanliness_score INTEGER NOT NULL CHECK (cleanliness_score BETWEEN 1 AND 10),
    weather           TEXT    CHECK (weather IN ('Sunny','Cloudy','Rainy')),
    ground_condition  TEXT    CHECK (ground_condition IN ('Dry','Wet')),
    notes             TEXT
);
```

注意：

- SQLite 每次连接都要执行 `PRAGMA foreign_keys = ON`，foreign key 才会生效。
- SQLite 的字段类型不严格，日期格式和数字类型也要在 Flask 里检查。

## 4. 字段说明

| 字段 | 说明 | 必填 |
|---|---|---|
| `area_id` | 清理的地点 | 是 |
| `cleanup_date` | 清理日期 | 是 |
| `volunteers` | 参与人数，至少 1 | 是 |
| `total_items` | 垃圾件数 | 是 |
| `plastic_weight`、`paper_weight`、`metal_weight`、`other_weight` | 各类垃圾重量（kg），默认 0 | 是 |
| `cleanliness_score` | 清洁度 1–10 | 是 |
| `weather` | Sunny / Cloudy / Rainy | 否 |
| `ground_condition` | Dry / Wet | 否 |
| `notes` | 备注 | 否 |

## 5. 和 README 原提议的不同

- 不存 `total_weight`：由四种垃圾重量相加得出，避免数字对不上。
- `area` 独立成一个 table：避免同一地点有不同拼法。
- 不建 `EnvironmentalContent`：MVP 的教育内容直接写在网页里。

## 6. 待确认

- [ ] 清洁度评分标准（建议见下面）
- [ ] Hosting 平台

### 清洁度评分（建议，未确认）

每次在**开始清理之前**打分，这样分数代表该地点平时的状况。

| 分数 | 状况 |
|---|---|
| 9–10 | 几乎看不到垃圾 |
| 7–8 | 少量零散垃圾 |
| 5–6 | 多处可见垃圾 |
| 3–4 | 垃圾很多，有成堆的地方 |
| 1–2 | 到处都是垃圾 |
