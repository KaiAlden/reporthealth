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
- 五行通识知识背景完整版见 `docs/five-elements-knowledge.md`，只作人工维护和核对底稿；运行时由常驻核心理论基线和按问题命中的精简知识卡组成，整篇文档不会直接发给模型
- 文档中的原文出处链接仅供开发者核对，对话中如需说明出处只写篇名，不提供链接
- 总览以“根据您的AI辨体报告”开场；追问直接回答，不重复这句开场

## 追问策略

- 追问只调用一次模型，不使用意图标签或独立分类请求。模型按提示词内部判断问题类型并直接作答，不把分类名称写给用户。
- 提示词按“报告事实与解读、整体评价、饮食或商品推荐、其他商品引导、医疗安全、无关兜底”说明不同情况的回答边界。整体评价结合报告倾向和《黄帝内经》平衡理论，不按医疗安全问题拒绝回答。
- 页面引导、医疗安全、无关问题只提供参考话术，不要求逐字复现：页面引导必须保留模块名【查看商品/菜品信息】；医疗安全必须说清不能凭报告判断个体适用性、不能诊断或承诺疗效、建议咨询专业人士；无关兜底允许自然表述。
- 理论资料分三层：`docs/five-elements-knowledge.md` 为权威底稿，常驻核心理论基线为共同原则，`app/core/knowledge.py` 的详情卡片按问题注入，整篇文档和出处链接不会进入提示词。总览不注入追问理论卡。
- 除总览外，追问正文统一限制为最多 `150` 字符（含标点）。流式输出达到上限时立即停止读取上游，非流式与落库内容同样受限。可把 `LLM_CHAT_MODEL` 设为更快的模型专用于追问；留空则沿用 `LLM_MODEL`。
- 追问默认最多输出 `450` token（仅限制追问，不限制总览），并只携带最近 `8` 条历史消息；可在 `.env` 用 `LLM_CHAT_MAX_TOKENS`、`CHAT_HISTORY_MESSAGES` 调整。`max_tokens` 是 API 层的宽松保险，用户看到的正文仍受 `150` 字符限制。
- 上线前需要用真实模型回归整体评价、具体疾病适用性、锅推荐、其他菜品和无关问题等场景，确认意图判断、引用篇名和字数限制。

## 总览长度策略

- 总览正文目标 `450–650` 字符，硬上限 `800` 字符（含标点），不再一边写一边无限制展开。
- 分块预算：开头与占比总括 60、舌象 50、主导型 150、每个兼夹型 80、每个轻度型 40、综合养护 80、结尾 25 字符。商品介绍概括一句并入各型，不另设汇总段。
- 流式总览按完整句子推送；超过硬上限时优先停在最后一个完整句子，若单句本身就超限才用省略号兜底。非流式返回和落库的总览同样受限，超限后立即停止读取上游。

## 请求日志

- 每个 `overview` / `chat` 请求结束时写入项目根目录的 `log/app.log` 和 `log/error.log`，不再向终端输出请求 JSON 摘要（Uvicorn 自身的启动和访问日志不受影响）。`app.log` 记录全部请求摘要，`error.log` 只记录 `ERROR` 及以上并附带异常栈。
- 两个文件均在服务器本地时间每天午夜切换到新文件，保留最近 `30` 天；文件写入使用队列和后台线程，不在请求链路同步写磁盘。日志目录已加入 `.gitignore`，文件日志无法初始化时丢弃请求摘要且不影响服务。
- 日志只保存运行元数据：`request_id`、路由、是否流式、模式、耗时、首段输出时间、输出字符数、是否触发字符上限、模型名、`finish_reason`、token 用量（供应商返回时）、状态和错误类型。`reportId` 只记录 SHA-256 短摘要。
- 不记录报告、问题、回答、提示词、API Key 或其他敏感内容。日志配置见 `app/core/observability.py`，由应用启动时的 lifespan 开启、关闭时排空队列。
