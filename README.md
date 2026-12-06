# 校寻 · 校园官网搜索评测与分流

虚构的镜岚学院由 9 人网站运营组维护教务、设施和新闻页。学生常用 transcript request 找申请入口、用 lab access 找实验室门禁，旧站内搜索容易把新闻标题排在办事页之前。运营以前挑几个词手工对照线上列表，离线标签没有版本，灰度分组靠临时链接，试点期间常提前报出赢家。校寻为站务组保留冻结标签和检索语料，候选通过 nDCG 门槛后才能分流，再按匿名曝光与点击形成可复核结果。

## 启动

```sh
cp .env.example .env
docker compose up -d --build --wait
docker compose exec -T backend python -m scripts.seed_demo
curl http://127.0.0.1:18398/health
```

| 组件 | 地址或职责 |
|---|---|
| Nginx 网关 | `127.0.0.1:18398` |
| FastAPI / Python 3.11.2 | `127.0.0.1:19398`，接口契约 `GET /openapi.json` |
| PostgreSQL 16 | `127.0.0.1:17898`，保存评测和线上试点 |
| Python worker | 读取任务并执行离线评测 |
| Redis 7 | 维护 worker 心跳 |

源代码在 `backend/domain`，迁移在 `backend/migrations`。用宿主机的 PostgreSQL 和 Redis 开发时，在 `backend` 安装 `requirements.txt` 并执行 `uvicorn main:app --reload`，设置 `PROJECT_ID`、`DATABASE_URL`、`REDIS_URL` 和 `JWT_SECRET`。Compose 内可用 `GATEWAY_PORT`、`BACKEND_PORT` 和 `DB_PORT` 修改监听端口。生产关闭 `SEED_DEMO`，替换示例 JWT 和数据库口令。许可证见 `LICENSE`。

| 账号 | 演示密码 | 可操作范围 |
|---|---|---|
| viewer | `viewer-wangxu-demo` | 查看配置、标注、报告和分流结果 |
| operator | `operator-wangxu-demo` | 编辑标注，冻结语料，录入匿名曝光与点击 |
| admin | `admin-wangxu-demo` | 开启或结案分流实验，也可操作标注 |

调用 `POST /auth/login` 并提交 `{"username":"viewer","password":"viewer-wangxu-demo"}`，其他端点使用 Bearer JWT。例子使用合成访客键，不发送学号、地址或身份资料。

## 一天的工作剧本

1. 08:40，站务编辑打开冻结标注集 `student-services`，核对两个查询，每个有两条已分级页面。
2. 09:00，生成 `title-first` 与 `title-only-v2` 的离线评测，两个版本都把摘要内有办事关键词的页面漏掉。
3. 09:10，将 `service-summary` 对照 `title-first` 跑第二次评测。按 `GET /campus-search/evaluations/{id}` 复核候选 nDCG@2 为 1.0、基线约为 0.131。
4. 09:30，主管用 `POST /campus-search/experiments` 启动「办事入口测试」，设每组至少 8 位访客。若候选未高于基线，开流请求返回 409。
5. 10:20，网站后端提交匿名访客 `synthetic-visitor-000` 的 transcript request，记录分到的配置、排序与曝光。重复请求回同一曝光。
6. 11:10，候选组点击 /records/transcripts。点击必须指向该次曝光结果，旁路页面点击返回 409。
7. 11:45，当每组到 8 人后，主管核对对照 0/8、候选 8/8 的点击结果及 Wilson 区间并结案。旧曝光和点击保持可查，新的线上事件停止写入。

## 评测口径

检索对查询和页面的标题、摘要执行 NFKC 归一、大小写折叠和词项集合交集。标题命中数乘标题权重，摘要命中数乘摘要权重，合计后按分数降序、页面键升序排列。每条查询的 DCG@k 采用 `sum((2^grade - 1) / log2(rank + 1))`，rank 从 1 开始。以理想排序 DCG 归一得到 nDCG，各查询等权平均。冻结标注时固化语料和文档链接，此后新增页面只影响以后冻结的集合。

线上使用每实验独立随机盐和 HMAC-SHA256 的高位按一半流量分组，分配取决于实验和匿名访客键。每个访客只计一次搜索曝光和一次展示内点击。结案检查每臂样本量，只有两独立 Wilson 95% 区间分离才记赢家，区间重叠记 `inconclusive`。这套规则用于小型试点，结果解释以本次冻结语料和所采集访客为准。

标注状态 `editing / frozen` 出现在 `domain/contracts.py`、`020_judgment_suites.sql` 和 `suites.py`；线上 `running / closed` 及实验臂定义在 `domain/contracts.py`、`040_online_experiments.sql`、`assignment.py` 与 `experiments.py`。相同配置和标注可复验离线分数，同一实验的访客分流可稳定回放。

## 离线包

迎新咨询台断网时仍要搜办事页，因此从冻结语料里预先挑页装成离线包。

- 页面登记 `size_bytes`：`POST /campus-search/pages` 带上它，或用 `PATCH /campus-search/pages/{slug}` 后续调整。
- 每个问法登记咨询人次 `inquiry_count`：`POST /campus-search/suites/{code}/judgments` 的字段，同一问法多条标注只需在任一条上给出即可。
- 选页只看冻结语料（`suite_corpus`），冻结之后新增的页面不会混进旧包。容量按每页登记的大小累加，同一页面答多个问法只算一份。
- 排序配置取 `ranking_profiles` 的权重，用包内实际能搜到的页重算排序；优先让尽量多的问法能搜到有正等级标注的页，其次让尽量多的人第一条第命中该问法最高等级的页，再次按覆盖咨询人次、页数、占用字节做平局取舍。

接口：

| 方法 | 路径 | 作用 |
|---|---|---|
| `GET` | `/campus-search/suites/{code}/plan?profile=&capacity_bytes=` | 先看选中页、占用与两项覆盖率，不落库 |
| `POST` | `/campus-search/suites/{code}/bundles` | 依容量生成新版本，状态 `installing` |
| `GET` | `/campus-search/suites/{code}/bundles` | 列出该标注集各版本与安装进度 |
| `GET` | `/campus-search/bundles/{id}` | 单包详情，含每页 `installed_at` |
| `POST` | `/campus-search/bundles/{id}/install` | 装页；可带 `limit` 或 `page_slugs`（别名 `pages`、`max_pages`），缺省装完剩余 |
| `GET` | `/campus-search/suites/{code}/bundle` | 当前对外可查询的完整版本 |
| `GET` | `/campus-search/suites/{code}/search?query=` | 用当前完整版本搜索；也接受 `POST` 与 JSON `{query}` |
| `GET` | `/campus-search/bundles/{id}/search?query=` | 用指定已启用版本搜索；安装中返回 409 |

兼容别名：`/campus-search/offline-bundles`（列表、创建、详情、安装、按包搜索）与 `/campus-search/offline-search?suite_code=&query=`。创建时容量也接受 `capacity`，页面大小也接受 `size` / `bytes`，咨询人次也接受 `inquiries` / `consultations` / `visits`。

换包语义：新版本未装齐时为 `installing`，搜索继续命中旧 `ready` 版本；续装只补未装页，全部 `installed_at` 到位后才在同一事务里把旧版本标记 `retired`、新版本转为 `ready`。空计划（容量为零或无可用页）视为一次完整安装，建包即启用。已退役的版本仍可经 `/bundles/{id}/search` 查询，用于核对历史结果。每次搜索响应都带回 `bundle_id`、`version`（兼容字段 `bundle_version`）和命中页列表（`hits`、`top_hit`、`pages`）。


