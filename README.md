# 报告解读服务

基于 FastAPI 的检测报告解读后端。前端传入当前报告后，服务先生成总览，再支持围绕该报告多轮追问。

## 已实现能力

- 接收一份报告中的金木水火土五型完整内容、占比和共用舌象
- 打开助手时按 `reportId` 生成或返回同一段对话
- 总览按占比分配篇幅，五型都会解读
- 追问支持多轮记忆
- 与报告无关的问题返回兜底话术
- 总览商品只介绍各型 `recommendText` 对应的锅
- 仅当用户问到锅以外的商品或菜品时，才提示点击页面上的【查看商品/菜品信息】
- 支持一次性返回和流式返回
- 对话同时写入 Redis 和 MySQL

## 启动前配置

复制 `.env.example` 为 `.env`，填写：

- Redis：`REDIS_HOST`、`REDIS_PORT`、`REDIS_PASSWORD`
- MySQL：`MYSQL_HOST`、`MYSQL_PORT`、`MYSQL_USER`、`MYSQL_PASSWORD`、`MYSQL_DATABASE`
- 模型：`LLM_BASE_URL`、`LLM_MODEL`，云端通常还要填 `LLM_API_KEY`；本地模型一般可不填 Key

MySQL 可先执行 `sql/init.sql`。服务启动时也会自动建表。

安装依赖并启动：

```bash
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## 接口

### 健康检查

`GET /health`

### 打开总览

`POST /api/report-interpret/overview`

```json
{
  "reportId": "report-001",
  "tongue": "舌色淡红，苔状斑驳苔",
  "solarTerm": "冬至",
  "region": "华东长江以北",
  "stream": false,
  "types": [
    {
      "typeCode": 2,
      "typeName": "水型",
      "ratio": 39,
      "feature": "总体特征",
      "embody": "养护方向",
      "viscera": "内脏",
      "mood": "情绪",
      "physique": "形体",
      "extra": "其他表现",
      "recommendText": "该型对应锅介绍"
    }
  ]
}
```

`types` 必须传满 5 型。`solarTerm`（节气）、`region`（地区）为选填预留字段，当前不参与解读。`stream=true` 时返回 SSE。

第一次打开返回 `mode=overview`；同一 `reportId` 再次打开返回 `mode=history`。

### 追问

`POST /api/report-interpret/chat`

```json
{
  "reportId": "report-001",
  "question": "水型的养护方向是什么？",
  "stream": false
}
```

追问前需要先成功调用过总览接口。

## 说明

- 模型走通用 OpenAI 兼容接口，通过 `LLM_BASE_URL`、`LLM_MODEL`、`LLM_API_KEY` 切换本地或任意云端服务，不绑定某一家厂商
- Redis 对话默认缓存 24 小时，过期后会从 MySQL 回填
- `solarTerm`（节气）、`region`（地区）为选填预留字段，会随报告保存，当前暂不参与提示词解读
- 五行通识知识背景完整版见 `docs/five-elements-knowledge.md`；运行时仅在用户问及五行、资料来源或某一型含义时，按需注入精简知识卡（`app/core/knowledge.py`），总览不注入
- 文档中的原文出处链接仅供开发者核对，对话中如需说明出处只写篇名，不提供链接
- 总览以“根据您的AI辨体报告”开场；追问直接回答，不重复这句开场
