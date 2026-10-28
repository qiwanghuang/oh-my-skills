---
name: read-code-flow
description: 为理解特定业务需求/完整调用链路，在代码关键位置插入统一格式的 read-code 注释，按全局步骤编号把整条链路串起来，方便逐步阅读与检索。当用户要求"带我看某个业务的完整流程"、"给代码加流程注释"、"按步骤理解某需求怎么实现"时使用。
---

# read-code-flow

## 目标

把一个业务需求在代码中的完整执行链路，用统一格式的注释标记出来，让读者（或未来的自己）能按步骤编号一步步把流程看完，并且用业务名一键检索出该业务涉及的所有代码点。

## 注释格式

```text
// read-code：【业务名｜业务阶段 | 第N步/共M步】具体说明
```

各字段要求：

| 字段 | 规则 |
| --- | --- |
| `read-code` | 固定前缀，全小写（IDEA/VS Code 会像 TODO 一样高亮，便于在 TODO 面板浏览） |
| 业务名 | **同一个总业务的所有注释必须完全一致**（一字不差），方便全局检索；命名要短且唯一，如 `chat转发链路`、`视频任务链路` |
| 业务阶段 | 当前函数/代码块在这条业务里的阶段名，如 `入口路由`、`定价快照` |
| 第N步/共M步 | 全局步骤编号，按**请求实际执行顺序**编号，M 为该业务的总步骤数 |
| 具体说明 | 这一步做了什么、下一步/相关实现在哪里（写文件:行号或函数名） |

分隔符：业务名后是**全角** `｜`，业务阶段后是**半角** `|`。

## 硬性规则

1. **多业务共用同一函数/处理器时，每个业务新加一行注释，禁止追加到已有行。** 同一位置可以有多行 read-code，每行对应一个业务：

   ```go
   // read-code：【chat转发链路｜渠道选择与重试 | 第11步/共14步】...
   // read-code：【视频任务链路｜提交渠道选择 | 第3步/共9步】...
   func relayWithReliability(...) { ... }
   ```

2. **只加注释，不改任何逻辑**。插入位置在目标函数声明或关键语句的正上方；函数内部注释按所在代码块缩进对齐。

3. **顺序即执行顺序**：步骤编号必须反映运行时真实先后（路由 → 中间件 → controller → relay → service → model），不要按文件字母序或作者习惯排。

4. 改完注释后，对涉及文件做语法/格式校验：Go 项目用 `gofmt -e <files>`；前端项目用 `tsc -b` / `bun run typecheck` 或对应 ESLint 命令，确认没有破坏语法。

## 工作流程

1. 确定**业务名**和**总步骤数 M**（先梳理整条链路再动笔）。
2. 按执行顺序列出关键站点（路由注册、中间件、入口函数、校验、核心处理、出网、收尾/落库）。
3. 逐个站点插入 `read-code` 注释，描述里写清"这一步做什么 + 下一步去哪"。
4. 若某站点已有其他业务的 read-code，**新加一行**而不是拼接。
5. 校验语法，并全局搜索 `read-code：【业务名` 确认条数 = M、业务名完全一致。

## 示例

✅ 正确：

```go
// read-code：【chat转发链路｜定价快照 | 第9步/共14步】ModelPriceHelper 生成 PriceData 价格快照（倍率/单价/图片音频附加/tiered_expr），实现见 relay/helper/price.go:61；快照决定第10步预扣多少
priceData, err := helper.ModelPriceHelper(c, relayInfo, tokens, meta)
```

✅ 正确（多业务，各占一行）：

```go
// read-code：【chat转发链路｜上下文快照 | 第7步/共14步】...
// read-code：【图片生成链路｜上下文快照 | 第6步/共11步】...
func GenRelayInfo(...) (*RelayInfo, error) { ... }
```

✅ 正确（TypeScript，React 组件/函数上）：

```ts
// read-code：【控制台通知轮询｜数据获取 | 第2步/共5步】useNotifications 每 30s 拉取 /api/notifications?limit=20，返回后写入 zustand store
function useNotifications() { ... }
```

❌ 错误（追加到已有行 / 业务名不一致）：

```go
// read-code：【chat转发链路｜定价快照 | 第9步/共14步】... 图片链路这里也用这个函数
// read-code：【chat转发｜定价快照 | 第9步/共14步】...（业务名与同链路其他注释不一致）
```

## 检索

```bash
# 拉出某业务的全部注释（Go）
grep -rn "read-code：【业务名" --include="*.go" .

# 拉出某业务的全部注释（TypeScript/JavaScript，含 .ts .tsx .js .jsx）
grep -rn "read-code：【业务名" --include="*.ts" --include="*.tsx" --include="*.js" --include="*.jsx" .

# 校验步数连续性
grep -rho "第[0-9]*步/共[0-9]*步" --include="*.go" . | sort -u
```

## 语言适配

本规范与语言无关，只换注释前缀即可：

- Go/C/C++/Java/JavaScript/TypeScript（含 .ts/.tsx/.js/.jsx，JSX 中注意不要放在 JSX 元素内部）：`// read-code：【...】`
- Python/Shell：`# read-code：【...】`
- SQL：`-- read-code：【...】`
- HTML/Vue 模板：`<!-- read-code：【...】 -->`
