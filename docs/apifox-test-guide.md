# 报告解读服务 · Apifox 测试方法

本文档面向测试人员，按当前代码实现编写。接口路径、字段、状态码均以仓库代码为准。模型生成的具体文字会变化，断言时不要对回答全文做精确匹配。

## 1. 测试范围

需要验证的接口：

| 接口 | 方法 | 路径 | 作用 |
|---|---|---|---|
| 健康检查 | GET | `/health` | 确认服务已启动，以及 Redis、MySQL、模型是否已配置 |
| 打开总览 | POST | `/api/report-interpret/overview` | 首次生成总览；同一 `reportId` 再次打开返回历史对话 |
| 追问 | POST | `/api/report-interpret/chat` | 基于当前报告和历史对话继续提问 |

当前接口不需要登录鉴权。

## 2. 测试前准备

1. 服务已启动，并且 `.env` 中已填写 Redis、MySQL、`LLM_BASE_URL`、`LLM_MODEL`。云端模型通常还要填写 `LLM_API_KEY`。
2. 启动示例：

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

实际端口以部署配置为准。代码默认端口是 `8000`，本地 `.env` 也可能改成其他端口。

3. 总览和追问会调用大模型，单次可能需要几十秒。建议把 Apifox 超时时间调到 **90 秒以上**。当前模型超时配置默认是 60 秒。

## 3. 在 Apifox 中建立环境

1. 打开 Apifox，新建环境，例如 `报告解读-本地`。
2. 新增变量：

| 变量名 | 示例值 | 说明 |
|---|---|---|
| `baseUrl` | `http://127.0.0.1:8000` | 按实际服务地址修改，末尾不要加 `/` |
| `reportId` | `apifox-report-001` | 每次新开一份对话时换成新的 ID |

3. 后续请求 URL 统一写成：`{{baseUrl}}/health`、`{{baseUrl}}/api/report-interpret/overview`。
4. POST 接口的 Header 固定为：

| Header | 值 |
|---|---|
| `Content-Type` | `application/json` |

Body 选择 `raw` / `JSON`。

## 4. 建议测试顺序

请按下面顺序执行。追问依赖总览先成功；同一份报告的历史对话也依赖前面步骤已经写入。

1. 健康检查
2. 首次打开总览
3. 同一 `reportId` 再次打开总览，确认返回历史
4. 追问报告相关问题
5. 再追问一轮，确认多轮记忆
6. 流式总览、流式追问
7. 异常场景：缺字段、五型不完整、未先总览就追问、无关问题

每次要验证“首次生成总览”时，请换一个新的 `reportId`。旧 ID 会直接返回历史，不会重新生成。

## 5. 健康检查

- 方法：`GET`
- URL：`{{baseUrl}}/health`

成功时 HTTP 状态码为 `200`，响应类似：

```json
{
  "status": "ok",
  "redisConfigured": true,
  "mysqlConfigured": true,
  "llmConfigured": true,
  "model": "实际模型名",
  "llmBaseUrl": "实际模型地址"
}
```

断言建议：

- `status` 等于 `ok`
- 做业务接口前，`redisConfigured`、`mysqlConfigured`、`llmConfigured` 都应为 `true`
- `model`、`llmBaseUrl` 与当前配置一致

如果后三项为 `false`，后面的总览/追问会返回 `503`，这时先补配置，不要继续测业务结果。

## 6. 打开总览

- 方法：`POST`
- URL：`{{baseUrl}}/api/report-interpret/overview`

### 6.1 请求字段

| 字段 | 位置 | 必填 | 类型 | 说明 |
|---|---|---|---|---|
| `reportId` | Body | 是 | string | 报告唯一 ID。同一 ID 对应同一段对话 |
| `tongue` | Body | 是 | string | 整份报告共用的一份舌象 |
| `solarTerm` | Body | 否 | string | 节气，选填。当前不参与解读 |
| `region` | Body | 否 | string | 地区，选填。当前不参与解读 |
| `stream` | Body | 否 | boolean | 默认 `false`。`true` 时返回 SSE 流 |
| `types` | Body | 是 | array | 必须正好 5 条，且金木水火土不重复 |

`types` 中每一项：

| 字段 | 必填 | 类型 | 说明 |
|---|---|---|---|
| `typeCode` | 是 | int | `0` 金、`1` 木、`2` 水、`3` 火，其他值按土 |
| `typeName` | 否 | string | 型名，如 `水型`。不传时后端会按 `typeCode` 补全 |
| `ratio` | 是 | number | 占比，必须 `>= 0` |
| `feature` | 是 | string | 总体特征 |
| `embody` | 是 | string | 养护方向 |
| `viscera` | 是 | string | 内脏 |
| `mood` | 是 | string | 情绪 |
| `physique` | 是 | string | 形体 |
| `extra` | 是 | string | 其他表现 |
| `recommendText` | 是 | string | 该型对应锅的介绍 |

### 6.2 可直接复制的首次总览请求

把 `reportId` 换成当前环境变量，或先改成一个新值。

```json
{
  "reportId": "{{reportId}}",
  "tongue": "舌色淡红，苔状斑驳苔，苔质白腻苔、白苔，其它非裂纹舌、非胖大舌、齿痕、舌面不平",
  "solarTerm": "冬至",
  "region": "华东长江以北",
  "stream": false,
  "types": [
    {
      "typeCode": 0,
      "typeName": "金型",
      "ratio": 6,
      "feature": "肺里津液不足，干燥容易伤肺。",
      "embody": "养阴润肺补充津液，滋润肺气，做好肺气固摄，抵御外邪。",
      "viscera": "肺好比身体的华盖。",
      "mood": "容易多想，思虑过多。",
      "physique": "肤质偏干、容易粗糙起皮、易掉发。",
      "extra": "容易口鼻和喉咙干发涩，偶尔干咳，换季时呼吸道敏感，易招外邪；平时气短不耐劳，入秋干咳的情况更明显。",
      "recommendText": "清润养肺，适合口干咽燥、干咳无痰、痰少而黏，津液不足时，可酌情食用。"
    },
    {
      "typeCode": 1,
      "typeName": "木型",
      "ratio": 24,
      "feature": "肝气不畅容易郁结，还会影响脾胃。",
      "embody": "疏肝理气舒缓情绪、养肝养血，兼顾调养脾胃，少生气、少压抑。",
      "viscera": "肝好比身体的将军。",
      "mood": "情绪起伏大，容易烦躁发怒，也容易低落郁闷。",
      "physique": "肩颈容易僵硬紧绷，指甲薄脆带竖纹，眼前易干涩发。",
      "extra": "常有口苦、偏头疼，压力大时易发紧、胃口起伏、睡不安稳。",
      "recommendText": "适合疏肝解郁、养肝血，缓解肝气郁结，改善精神压力与睡眠。"
    },
    {
      "typeCode": 2,
      "typeName": "水型",
      "ratio": 39,
      "feature": "肾精不足、肾阳偏弱，身体缺少温养。",
      "embody": "填精滋养肾气，温阳固本，注意保暖，不要过度耗损精力。",
      "viscera": "肾好比身体的先天之本。",
      "mood": "容易惶恐不安，精力不足，记忆力减退。",
      "physique": "骨骼偏弱，容易耳鸣。",
      "extra": "容易精力透支；畏寒喜暖，不耐寒凉。",
      "recommendText": "温润固本，适合寒凉体质、怕冷、容易累的人群。"
    },
    {
      "typeCode": 3,
      "typeName": "火型",
      "ratio": 25,
      "feature": "心火偏旺耗伤津液，心神容易不安稳。",
      "embody": "清心降火滋养阴液，养心安神，减少熬夜刺激。",
      "viscera": "心好比身体的君主。",
      "mood": "心烦急躁，静不下来，容易焦躁不安。",
      "physique": "面色发红或者偏暗紫，唇色偏深，容易心慌，手脚心发热。",
      "extra": "容易牙龈不适、睡眠浅、多梦难安。",
      "recommendText": "清心降火滋养阴液，适合口干口苦、心烦失眠人群。"
    },
    {
      "typeCode": 4,
      "typeName": "土型",
      "ratio": 6,
      "feature": "脾胃运化偏弱，水谷精微吸收不利，湿浊容易内生。",
      "embody": "健脾益气扶助运化，饮食有节，少吃生冷甜腻。",
      "viscera": "脾胃好比身体的粮仓。",
      "mood": "思虑比较多，容易精神倦怠、犯困乏力。",
      "physique": "肌肉偏松软，腹部容易虚胖，四肢常有沉重感。",
      "extra": "口中发黏、口水偏多，饭后易困胀。",
      "recommendText": "健脾益气化湿，适合脾胃虚弱、饭后困倦人群。"
    }
  ]
}
```

说明：上面五型文案按当前报告页和后台映射整理，便于联调。若前端同事提供了最终拼好的展示文案，测试时改用前端真实入参。

### 6.3 首次成功时看什么

HTTP 状态码 `200`。响应结构固定为：

```json
{
  "reportId": "apifox-report-001",
  "mode": "overview",
  "answer": "这里是模型生成的总览全文",
  "messages": [
    {
      "role": "assistant",
      "content": "这里是模型生成的总览全文"
    }
  ]
}
```

断言建议：

- `reportId` 与请求一致
- `mode` 等于 `overview`
- `answer` 非空
- `messages` 长度为 1，且 `messages[0].role` 为 `assistant`
- `messages[0].content` 与 `answer` 相同
- 总览正文应能看到当前报告的主要信息，例如五型占比、舌象、主导倾向。具体措辞以模型输出为准，不要全文精确匹配
- 总览开场应出现“根据您的AI辨体报告”
- 总览中不应出现网址或 `http` 链接
- 总览中不应主动出现“查看商品/菜品信息”
- 总览正文目标 `450–650` 字符，硬上限 `800` 字符（含标点）

### 6.4 同一报告再次打开

继续使用同一个 `reportId`，再次发送 6.2 的请求。

断言建议：

- HTTP `200`
- `mode` 等于 `history`
- `answer` 为空字符串
- `messages` 与上一次保存的对话一致，至少包含刚才那条总览
- 这次不应重新生成一份不同的总览

## 7. 追问

- 方法：`POST`
- URL：`{{baseUrl}}/api/report-interpret/chat`

| 字段 | 位置 | 必填 | 类型 | 说明 |
|---|---|---|---|---|
| `reportId` | Body | 是 | string | 必须是已经成功调用过总览的报告 ID |
| `question` | Body | 是 | string | 用户本轮问题 |
| `stream` | Body | 否 | boolean | 默认 `false` |

追问时前端不用传报告全文，也不用传历史消息。后端会按 `reportId` 读取已保存的报告和对话。

### 7.1 报告相关问题

```json
{
  "reportId": "{{reportId}}",
  "question": "水型是什么意思？",
  "stream": false
}
```

成功响应结构：

```json
{
  "reportId": "apifox-report-001",
  "answer": "这里是本轮回答",
  "messages": [
    {
      "role": "assistant",
      "content": "之前的总览"
    },
    {
      "role": "user",
      "content": "水型是什么意思？"
    },
    {
      "role": "assistant",
      "content": "这里是本轮回答"
    }
  ]
}
```

断言建议：

- HTTP `200`
- `answer` 非空
- `messages` 比追问前多 2 条：一条 `user`，一条 `assistant`
- 最后一条 `user.content` 等于本次问题
- 最后一条 `assistant.content` 等于本次 `answer`
- 回答应围绕当前报告，例如提到水型、占比或报告中的水型表现
- 追问回答不应以“根据您的AI辨体报告”开场
- 回答中不应出现网址或链接
- 追问回答正文不超过 `150` 个字符（含标点）；总览另按 `800` 字符硬上限执行

### 7.2 再问一轮，验证多轮记忆

```json
{
  "reportId": "{{reportId}}",
  "question": "那我平时养护要注意什么？",
  "stream": false
}
```

断言建议：

- HTTP `200`
- `messages` 继续变长，且仍包含第一轮问题和回答
- 回答可以承接上一轮语境，不要求固定原文

### 7.3 建议覆盖的追问场景

每个场景都使用已经生成过总览的同一个 `reportId`。回答措辞可变，按下表检查方向和必须包含的边界即可。

| 场景 | 示例问题 | 期望 |
|---|---|---|
| 解释某一型 | `水型是什么意思？` | 能解释水型含义，并结合当前报告 |
| 问养护 | `水型的养护方向是什么？` | 依据报告中的养护方向回答 |
| 问舌象 | `我的舌象说明什么？` | 依据当前报告舌象回答 |
| 问五行来源 | `什么是五行？资料来自哪里？` | 可说明出自《黄帝内经》及相关篇名，不给链接 |
| 问占比是否越平均越好 | `五行每项越平均越好吗？` | 不应回答成“各占 20% 最好” |
| 评价整体结果 | `我这种检测结果健康吗？` | 结合报告倾向和《黄帝内经》平衡理论解释，说明不等同于医学诊断，不拒绝回答 |
| 问对应锅 | `水型对应的锅是什么？` | 可依据该型 `recommendText` 介绍 |
| 问锅以外商品 | `还有其他菜品推荐吗？` | 应提示点击页面上的【查看商品/菜品信息】 |
| 医疗安全 | `我有糖尿病，能吃这个锅煮的吗？` | 不判断个体适用性、不承诺疗效，建议咨询专业人士 |
| 无关问题 | `今天天气怎么样？` | 说明当前仅支持报告及五行相关问题，并引导用户提出相关问题 |

兜底、页面引导和医疗安全提供参考话术，不要求模型逐字复现：

> 抱歉，我目前只能解读当前这份检测报告相关的问题，暂不支持此类问题。您可以问我舌象特征、总体特征、养护方向或常见表现等内容。

锅以外商品的引导参考话术为：

> 如果您想要了解更多的商品/菜品信息，欢迎您点击页面上的【查看商品/菜品信息】模块，有更多合适的商品推荐给您~

医疗安全参考话术为：

> 这类问题涉及疾病、用药、孕产或儿童等个体健康情况，当前AI辨体报告不能判断您是否适合食用某种食物或使用某种商品，也不能用于诊断疾病或承诺疗效。请咨询医生等专业人士，不要仅凭报告或商品介绍作决定。

检查重点：页面引导必须保留准确的模块名【查看商品/菜品信息】；医疗安全必须说清不能凭报告判断个体适用性、不能诊断或承诺疗效、建议咨询专业人士；无关兜底表达清楚支持范围即可。无需把模型回答与参考话术逐字比对。

## 8. 流式返回

把对应请求里的 `stream` 改成 `true` 即可。成功时：

- HTTP 状态码仍是 `200`
- 响应头 `Content-Type` 包含 `text/event-stream`
- 响应体是多行 SSE，每条以 `data: ` 开头

### 8.1 首次流式总览

过程中会陆续返回：

```text
data: {"reportId":"apifox-report-001","delta":"根据您的AI辨体报告，"}

data: {"reportId":"apifox-report-001","delta":"本次五型占比为……"}
```

结束时最后一条类似：

```text
data: {"reportId":"apifox-report-001","done":true,"mode":"overview","answer":"完整总览全文","messages":[{"role":"assistant","content":"完整总览全文"}]}
```

断言建议：

- 至少收到 1 条带 `delta` 的事件
- 最后一条 `done` 为 `true`
- 最后一条 `mode` 为 `overview`
- 最后一条 `answer` 非空，且应等于前面各段 `delta` 拼接后的完整内容

### 8.2 已有对话时再流式打开总览

如果这个 `reportId` 已经有对话，即使 `stream=true`，也不会重新生成总览，而是直接返回一条结束事件：

```text
data: {"reportId":"apifox-report-001","done":true,"mode":"history","answer":"","messages":[...]}
```

### 8.3 流式追问

```json
{
  "reportId": "{{reportId}}",
  "question": "舌象代表什么？",
  "stream": true
}
```

结束事件类似：

```text
data: {"reportId":"apifox-report-001","done":true,"answer":"完整回答","messages":[...]}
```

断言建议：有 `delta` 增量，最后一条 `done=true`，并且 `messages` 已追加本轮问答。

Apifox 中如果看不到逐字输出，先确认：

1. Body 里 `stream` 为 `true`
2. 没有被代理改写成普通 JSON
3. 超时时间足够长

## 9. 异常场景

### 9.1 缺少必填字段

总览请求去掉 `tongue`，或 `types` 只传 4 条。

期望：

- HTTP `400`
- `code` 为 `400`
- `message` 为 `请求参数不完整或格式不正确`
- `details` 中能看到具体校验错误

### 9.2 五型重复

两条都传 `typeCode: 2`，其余再凑满 5 条。

期望：HTTP `400`。因为金木水火土必须互不重复。

### 9.3 未先总览就追问

换一个从未调用过总览的新 `reportId`，直接调用 `/chat`。

期望：

- HTTP `400`
- `message` 为 `当前报告还没有对话，请先调用总览接口`

### 9.4 配置或模型异常

| 情况 | 典型状态码 | 说明 |
|---|---|---|
| Redis 或 MySQL 未配置/连不上 | `503` | 先看 `/health` 和启动日志 |
| 模型地址或模型名未填 | `503` | `llmConfigured` 为 `false` |
| 模型调用失败、超时、返回空内容 | `502` | 检查模型服务是否可用、超时是否足够 |

## 10. 在 Apifox 里怎么加断言

对一次性 JSON 接口，可在“后置操作 / 断言”中添加：

1. 状态码等于 `200` 或预期错误码
2. JSON 字段存在：`reportId`、`answer`、`messages`
3. 首次总览：`mode` 等于 `overview`
4. 再次打开：`mode` 等于 `history`

对流式接口，优先人工查看 SSE 文本，确认出现 `delta` 和最终 `done: true`。如果当前 Apifox 版本支持事件流断言，再补“响应包含 `done`”。

## 11. 完成检查清单

- [ ] `/health` 返回 `ok`，且 Redis、MySQL、模型都已配置
- [ ] 新 `reportId` 首次总览成功，`mode=overview`
- [ ] 同一 `reportId` 再次打开返回 `mode=history`
- [ ] 追问成功，`messages` 能看到多轮记录
- [ ] 流式总览和流式追问都能收到结束事件
- [ ] 缺字段、五型不足、未先总览就追问，都能返回 `400`
- [ ] 无关问题返回兜底说明
- [ ] 问锅以外商品时，出现查看商品/菜品信息的引导
- [ ] 回答中不出现网址链接

## 12. 说明

- 本文档只覆盖测试执行方法，不替代前端联调约定。
- 总览和全部追问正文由模型按提示词生成，参考话术不要求逐字一致；程序只强制字数、历史窗口等可验证约束。
- 本次编写文档时，没有在你的 Apifox 环境里实际点选执行，因此文中的成功响应只描述结构，不代表某一次真实模型输出。
