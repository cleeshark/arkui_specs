# 特性规格

> Func-07-02-14-Feat-05 Builder 与 Binding 互操作：固化静态/动态前端 Builder 与绑定值跨范式传递的行为契约——`compatibleWrappedBuilder/compatibleWrappedBuilderInternal`（动态 Builder 包装入静态树）、`transferCompatibleBuilder/transferCompatibleUpdatableBuilder/unwrapTransferCompatibleUpdatableBuilder`（Builder 跨向传递与解包）、动态侧 10 个 `registerTransferCompatibleDynamicBuilderCallbackN` 变体回调装配、`registerMakeBuilderParameterStaticProxy`（Builder 参数静态代理注册）、`InteropTransferBinding/InteropTransferMutableBinding` 值代理承载、`BuilderLiteralInterfaceProxyHandler` 字面量代理。

## 概述

| 属性 | 值 |
|------|-----|
| 特性名称 | Builder 与 Binding 互操作 |
| 特性编号 | Func-07-02-14-Feat-05 |
| 所属 Epic | 无（已有实现补录） |
| 优先级 | P1 |
| 目标版本 | 引擎内部机制（不暴露公共 API） |
| SIG 归属 | ArkUI SIG |
| 状态 | Baselined |
| 复杂度 | 标准 |

Builder 互操作支持 @Builder 闭包跨范式传递：动态 Builder 包装入静态树（compatibleWrappedBuilder 族）；Builder 值经 transfer 族跨向传递（静态→动态/动态→静态/可更新变体）与解包（unwrap）；动态侧以 10 个变体回调（0~10 参数重载形态）承接 Builder 传递；Builder 参数经静态代理注册（registerMakeBuilderParameterStaticProxy）与 Binding 值代理（InteropTransferBinding 族）承载。实现位于 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:433-761`、`:405-412` 与 `component/builder.ets`（BuilderLiteralInterfaceProxyHandler）、`stateManagement/interop/interopBinding.ts`。

---

## 本次变更范围（Delta）

本规格为已有实现补录：将已合入主线的 Builder/Binding 互操作行为固化为可追溯的验收规格。

| 类型 | 内容 | 说明 |
|------|------|------|
| ADDED | compatibleWrappedBuilder 族 | 动态 Builder 包装入静态树，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:433-467` |
| ADDED | transfer 族三函数 | Builder 跨向传递与解包，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:569-730` |
| ADDED | 动态侧 10 变体回调装配 | registerTransferCompatibleDynamicBuilderCallback0~10，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:731-761` |
| ADDED | Builder 参数代理与值代理 | registerMakeBuilderParameterStaticProxy + InteropTransferBinding 族，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:402-409`、`stateManagement/interop/interopBinding.ts:5-58` |

---

## 输入文档

| 序号 | 文档 | 来源 | 关键内容 |
|------|------|------|----------|
| 1 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:402-467` | registerMakeBuilderParameterStaticProxy 与 compatibleWrappedBuilder 族 |
| 2 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:569-730` | transfer 族三函数 |
| 3 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:731-761` | 动态侧 10 变体回调 |
| 4 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/builder.ets` | BuilderLiteralInterfaceProxyHandler |
| 5 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopBinding.ts` | Binding 值代理 |
| 6 | 知识库 | `docs/kb/frontend/state_management/static-interop-bridge.md` | Builder 互操作路由 |

---

## 用户故事

### US-1: Builder 包装与传递

**作为** 混合范式应用开发者
**我想要** 动态 Builder 入静态树与 Builder 跨向传递行为确定
**以便** UI 构建块跨范式复用

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-1.1 | WHEN `compatibleWrappedBuilder(builder, ...args)` 调用 THEN 动态 Builder 与参数包装为静态树可消费形态（内部变体 compatibleWrappedBuilderInternal 支持可选参数尾态）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:433-467`） | 正常 |
| AC-1.2 | WHEN `transferCompatibleBuilder` 调用（静态→动态传递） THEN 静态侧 Builder 转为动态侧可执行形态（函数与参数跨向桥接）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:569-624`） | 正常 |
| AC-1.3 | WHEN `transferCompatibleUpdatableBuilder`/`unwrapTransferCompatibleUpdatableBuilder` 调用 THEN 可更新 Builder（含更新闭包）跨向传递与在目标侧解包还原（配对使用——传递后必须解包）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:625-730`） | 正常 |
| AC-1.4 | WHEN openInterop 装配 registertransferCompatibleDynamicBuilderCallback THEN 除主回调外向动态侧注册 10 个变体（registerTransferCompatibleDynamicBuilderCallback0~10——按参数数量分派的承接形态）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:731-761`） | 正常 |

### US-2: Builder 参数与 Binding 代理

**作为** 引擎开发者
**我想要** Builder 参数的静态代理与 Binding 值代理行为确定
**以便** Builder 参数与绑定值跨范式传递完整

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-2.1 | WHEN `registerMakeBuilderParameterStaticProxy` 装配（openInterop 序列） THEN 动态侧取得 Builder 参数的静态侧代理注册函数（静态状态变量绑定到动态 Builder 参数）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:402-409`） | 正常 |
| AC-2.2 | WHEN `InteropTransferBinding`（只读）承载动态 Binding THEN value 读取经 dynamicBinding.getProperty('value')（interopState 附加依赖记录使静态侧依赖收集生效）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopBinding.ts:37-58`） | 正常 |
| AC-2.3 | WHEN `InteropTransferMutableBinding`（可变）承载动态 Binding THEN value setter 经 setProperty('value', newValue) 回写动态侧（静态侧赋值对动态 Binding 可见）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopBinding.ts:5-35`） | 正常 |
| AC-2.4 | WHEN 动态 Builder 参数为对象字面量形态 THEN `BuilderLiteralInterfaceProxyHandler`（component/builder.ets）提供字面量代理（参数形态适配）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/builder.ets`、`interop.ets:65` 导入佐证） | 正常 |

---

## 验收追溯

| AC编号 | 关联规则 | 关联 Task | 验证方式 | 证据 |
|--------|----------|----------|----------|------|
| AC-1.1 | R-1 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-1.2 | R-2 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-1.3 | R-3 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-1.4 | R-4 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-2.1 | R-5 | 已有实现补录 | 代码走查 | 见验证映射 VM-2 |
| AC-2.2 | R-6 | 已有实现补录 | 代码走查 | 见验证映射 VM-2 |
| AC-2.3 | R-6 | 已有实现补录 | 代码走查 | 见验证映射 VM-2 |
| AC-2.4 | R-7 | 已有实现补录 | 代码走查 | 见验证映射 VM-2 |

---

## 规则定义

> 类型标签：**行为**（正常路径下的系统行为）、**边界**（输入/状态的临界点）、**异常**（非法输入或异常状态的处理）、**恢复**（系统异常后的恢复策略）。

| 规则ID | 类型 | 触发条件 | 预期行为 | 边界/约束 | 关联AC |
|--------|------|----------|----------|-----------|--------|
| R-1 | 行为 | compatibleWrappedBuilder(builder, ...args) | 动态 Builder + 参数包装为静态树可消费形态（Internal 变体支持可选尾参）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:433-467`） | 供静态树 build 中消费 | AC-1.1 |
| R-2 | 行为 | transferCompatibleBuilder | 静态 Builder → 动态可执行形态（函数与参数跨向桥接）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:569-624`） | 消费方为动态侧组件参数 | AC-1.2 |
| R-3 | 行为 | transferCompatibleUpdatableBuilder / unwrap | 可更新 Builder 跨向传递（含更新闭包）与目标侧解包还原——传递/解包配对契约（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:625-730`） | 配对缺失会产生不可更新残骸（KB 常见问题） | AC-1.3 |
| R-4 | 行为 | 动态侧 10 变体回调 | openInterop 装配主回调 + 10 变体（0~10 参数分派形态）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:731-761`） | 变体按参数数量分派（动态侧重载承接） | AC-1.4 |
| R-5 | 行为 | registerMakeBuilderParameterStaticProxy | 装配后动态侧取得 Builder 参数静态代理注册入口（静态变量绑定动态 Builder 参数）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:402-409`） | 全局函数缺失抛 Error（:407-409） | AC-2.1 |
| R-6 | 行为 | InteropTransferBinding 族 | 只读变体 value 读经 dynamicBinding 属性 + interopState 依赖；可变变体 setter 回写动态（父类占位抛 'not implemented' 强制代理路径）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopBinding.ts:5-58`） | 与 Feat-04 R-9 同源（值代理） | AC-2.2、AC-2.3 |
| R-7 | 行为 | BuilderLiteralInterfaceProxyHandler | 动态 Builder 参数对象字面量代理（参数形态适配）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/builder.ets`） | interop.ets:65 导入佐证消费关系 | AC-2.4 |

---

## 验证映射

| 编号 | 对应规格项 | 验证方式 | 验证重点 |
|------|------------|----------|----------|
| VM-1 | R-1、R-2、R-3、R-4 / AC-1.1、AC-1.2、AC-1.3、AC-1.4 | 代码走查 | `interop.ets:402-761` 全量（包装/传递/解包/变体装配） |
| VM-2 | R-5、R-6、R-7 / AC-2.1、AC-2.2、AC-2.3、AC-2.4 | 代码走查 + 互操作桩 | 参数代理注册（:405-412）与 `interopBinding.ts`/`builder.ets` 走查；mock 桩佐证 |

---

## API 变更分析

### 新增 API

| API 名称 | 开放范围 | 入参概要 | 返回值 | 错误码范围 | 功能描述 | 关联 AC |
|----------|----------|----------|--------|------------|----------|---------|
| 无公共 API | — | — | — | — | Builder 互操作为引擎内部机制；compatibleWrappedBuilder/transfer 族/InteropTransferBinding 均为仓内契约 | 全部 |

### 变更/废弃 API

| API 名称 | 变更类型 | 影响场景 | 迁移指引 | 关联 AC |
|----------|----------|----------|----------|---------|
| 无 | 无 | 本特性为已有实现补录，未变更或废弃既有 API | N/A | N/A |

---

## 接口规格

### 接口定义

**[仓内运行时] transferCompatibleUpdatableBuilder / unwrapTransferCompatibleUpdatableBuilder**

| 属性 | 值 |
|------|-----|
| 函数签名 | `transferCompatibleUpdatableBuilder<T>(...): ...; unwrapTransferCompatibleUpdatableBuilder<T>(...): ...;` |
| 返回值 | 可更新 Builder 跨向形态 / 目标侧还原形态 |
| 开放范围 | InnerApi（`interop.ets:625-730`） |
| 错误码 | N/A |
| 关联 AC | AC-1.3 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| builder | 可更新 Builder（含更新闭包） | 是 | 无 | 传递与解包必须配对使用 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | transfer 调用 | 静态→动态可更新形态 | AC-1.3 |
| 2 | unwrap 配对调用 | 目标侧还原（可执行 + 可更新） | AC-1.3 |
| 3 | 未配对 unwrap | 还原失败（残骸不可更新） | AC-1.3 |

**[仓内运行时] InteropTransferMutableBinding**

| 属性 | 值 |
|------|-----|
| 函数签名 | `class InteropTransferMutableBinding<T> extends MutableBinding<T> { get/set value; interopAddState(state); }` |
| 返回值 | T（value 属性） |
| 开放范围 | InnerApi（`interopBinding.ts:5`） |
| 错误码 | N/A（父类占位 getter/setter 抛 'not implemented'——强制代理路径） |
| 关联 AC | AC-2.3 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| dynamicBinding | ESValue | 是 | 无 | 动态侧 Binding 实例 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | value 读取 | dynamicBinding 属性读取 + 依赖记录 | AC-2.2 |
| 2 | value 赋值 | setProperty('value') 回写动态 | AC-2.3 |

---

## 兼容性声明

- **已有 API 行为变更:** 否。本特性为已有实现补录，无既有 API 行为变化。
- **配置文件格式变更:** 否。
- **数据存储格式变更:** 否。
- **最低支持版本:** 引擎内部机制（无公共 API）。
- **API 版本号策略:** 仓内契约。
- **配对契约（关键）:** `transferCompatibleUpdatableBuilder` 与 `unwrapTransferCompatibleUpdatableBuilder` 必须配对使用——传递未解包产生不可更新残骸（KB 常见问题定位条目固化）。
- **Binding 值代理与 Feat-04 的关系:** InteropTransferBinding 族为 Builder 参数通道的值代理形态（Feat-04 R-9 同源声明收口于本域语义）。

---

## 架构约束

| 关键约束 | 约束说明 | 影响 AC |
|----------|----------|---------|
| 配对传递/解包 | 可更新 Builder 必须配对 | AC-1.3 |
| 10 变体分派 | 动态侧按参数数量承接 | AC-1.4 |
| 代理强制路径 | Binding 父类占位抛错防直连 | AC-2.2、AC-2.3 |
| 参数静态代理 | registerMakeBuilderParameterStaticProxy 装配 | AC-2.1 |
| 字面量适配 | BuilderLiteralInterfaceProxyHandler | AC-2.4 |
| 闭包保留 | transfer 族保留更新闭包 | AC-1.3 |

---

## 非功能性需求

| 类型 | 指标/阈值 | 验证方式 | 证据 |
|------|-----------|----------|------|
| 性能 | 传递零拷贝（ESValue 引用形态）；变体按需分派 | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:731-761` |
| 内存 | Binding 代理弱依赖（interopState 附加记录） | 代码走查 | `interopBinding.ts:32-34` |
| 可靠性 | 配对契约显式化（未配对不可更新——快速暴露） | 代码走查 | `interop.ets:625-730` |
| 可观测性 | 装配失败 Error（registerMakeBuilderParameterStaticProxy） | 代码走查 | `interop.ets:404-406` |
| 可测试性 | mock 桩 + 代码走查（Builder 跨向链路） | 单元测试 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/mock/` |

---

## 多设备适配声明

| 设备类型 | 行为差异 | 规格/约束 | 验证方式 | 证据 |
|----------|----------|-----------|----------|------|
| 手机 | 基准形态 | Builder 互操作与设备形态无关 | 公共用例 | 无 |
| 平板 | 无行为差异 | 与手机共用同一链路与契约 | 公共用例 | 无 |
| 折叠屏 | 无行为差异 | Builder 互操作不随折叠态变化 | 公共用例 | 无 |

---

## 全局特性影响

| 特性 | 适用？ | 结论 | 关联场景 |
|------|--------|------|----------|
| 无障碍 | 否 | Builder 互操作不直接参与无障碍树构建 | N/A |
| 大字体 | 否 | Builder 互操作与字体缩放无关 | N/A |
| 深色模式 | 否 | Builder 互操作与深浅色模式无关（内容侧主题自理） | N/A |
| 多窗口/分屏 | 否 | 进程内传递 | N/A |
| 多用户 | 否 | 进程内结构 | N/A |
| 版本升级 | 是 | 引擎内部机制随版本演进 | 全局 |
| 生态兼容 | 是 | Builder UI 构建块跨范式复用通道 | 全局 |

---

## Spec 自审清单

- [x] 全文未出现任何占位符标记
- [x] 所有 AC 使用 WHEN/THEN 格式，可独立测试
- [x] 范围边界明确（Builder/Binding 互操作归本特性；状态代理归 Feat-04；基座归 Feat-01）
- [x] 无语义模糊表述
- [x] AC 与规则表交叉一致（每个 AC 至少关联一条规则，每条规则至少关联一个 AC）
- [x] 规则表每条通过 5 项质量检查

---

## context-references

```yaml
context-queries:
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "arkoala compatibleWrappedBuilder transferCompatibleBuilder transferCompatibleUpdatableBuilder unwrap pairing"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "registerTransferCompatibleDynamicBuilderCallback variants 0 to 10 parameter count dispatch"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "registerMakeBuilderParameterStaticProxy InteropTransferMutableBinding BuilderLiteralInterfaceProxyHandler"
```

**关键文档：**

- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:402-761`：Builder 互操作全量。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/builder.ets`：字面量代理。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopBinding.ts`：Binding 值代理。
- `docs/kb/frontend/state_management/static-interop-bridge.md`：Builder 互操作路由。
