# 特性规格

> Func-07-03-07-Feat-03 静态全局复用池 GlobalReusePool：固化静态前端全局复用池的行为契约——`__backing_reusePool` 框架生成字段（makeGlobalReusePool 工厂 @since 26.0.0 static 创建 `GlobalReusePoolDecoratedVariable` 委托单例池）、`GlobalReusePool` 桶模型（classKey__reuseId 默认桶 INTERNAL_DEFAULT、DEFAULT_MAX_COUNT 100 / USER_MAX_COUNT_LIMIT 200 上限、activePools_ 静态追踪、owner 生命周期 isActive）、pop/push/peek/acceptsComponent 四操作、`getReusableInfo` 查询、`preRender` 预渲染（WrappedBuilder + Promise 经 queueIdleTask）、`CustomComponentContext.getReusePool` SDK 查询入口。

## 概述

| 属性 | 值 |
|------|-----|
| 特性名称 | 静态全局复用池 GlobalReusePool |
| 特性编号 | Func-07-03-07-Feat-03 |
| 所属 Epic | 无（已有实现补录） |
| 优先级 | P1 |
| 目标版本 | makeGlobalReusePool/IReusePool 族 `@since 26.0.0 static`；registerActiveAndInactiveCallback `@since 26.1.0 unpublished` |
| SIG 归属 | ArkUI SIG |
| 状态 | Baselined |
| 复杂度 | 标准 |

静态全局复用池以「框架生成字段 + 单例池委托」形态运行：`@Component`/`@ComponentV2` 声明 `reusePool`/`poolAccepts` 参数时，框架生成 `__backing_reusePool` 字段（`makeGlobalReusePool` 工厂创建 `GlobalReusePoolDecoratedVariable`——委托 `GlobalReusePoolRegistry.create` 产单例池并挂 owner）。池按 `classKey__reuseId` 桶组织（默认桶 INTERNAL_DEFAULT；每桶上限 DEFAULT_MAX_COUNT=100、用户上限 200）；pop/push/peek 四操作 + getReusableInfo 查询 + preRender 预渲染（Promise 异步）。实现位于 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorGlobalReusePool.ts:32-90`、`tools/globalReusePool.ts:73-657`。

---

## 本次变更范围（Delta）

本规格为已有实现补录：将已合入主线的静态全局复用池行为固化为可追溯的验收规格。

| 类型 | 内容 | 说明 |
|------|------|------|
| ADDED | __backing_reusePool 框架字段与委托变量 | makeGlobalReusePool 工厂 + GlobalReusePoolDecoratedVariable，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorGlobalReusePool.ts:32-90`、`base/stateMgmtFactory.ts:101-103` |
| ADDED | GlobalReusePool 桶模型与四操作 | classKey__reuseId 桶 + 上限 + activePools_ 追踪 + pop/push/peek/acceptsComponent，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/globalReusePool.ts:73-307` |
| ADDED | getReusableInfo 与 preRender | 池信息查询 + 预渲染（Promise + queueIdleTask），见 `tools/globalReusePool.ts:307+`、`decoratorGlobalReusePool.ts:75-81` |
| ADDED | CustomComponentContext.getReusePool SDK 入口 | IReusePool/IReusableInfo 契约，见 `interface/sdk-js/api/arkui/stateManagement/utils.static.d.ets:522-611` |

---

## 输入文档

| 序号 | 文档 | 来源 | 关键内容 |
|------|------|------|----------|
| 1 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1515-1527` | makeGlobalReusePool 工厂（@since 26.0.0 static） |
| 2 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/utils.static.d.ets:522-611` | IReusePool（getReusableInfo/preRender）/IReusableInfo（count/maxCount/reuseId） |
| 3 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorGlobalReusePool.ts` | 委托变量全量 |
| 4 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/globalReusePool.ts` | 池实现（657 行） |
| 5 | 知识库 | `docs/kb/frontend/state_management/static-custom-component.md` | 复用池路由 |

---

## 用户故事

### US-1: 池建立与归属

**作为** 使用组件复用的应用开发者
**我想要** 池的创建归属与激活判定行为确定
**以便** 跨组件共享复用池可靠

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-1.1 | WHEN 组件声明 reusePool/poolAccepts 参数（编译产物） THEN 框架生成 `__backing_reusePool` 字段并经 `STATE_MGMT_FACTORY.makeGlobalReusePool(ownership, poolAccepts, owningView)` 创建 `GlobalReusePoolDecoratedVariable`（构造期 `GlobalReusePoolRegistry.create` 产单例池 + owner 挂接 `___reusePool` + addOwner）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorGlobalReusePool.ts:32-49`、`base/stateMgmtFactory.ts:101-103`） | 正常 |
| AC-1.2 | WHEN 池的 owner 全部销毁 THEN `removeOwner` 使池失活（activePools_ 静态追踪集合移除；isActive 查询为 false）；owner 存活期间 isActive 为 true（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/globalReusePool.ts:116-216`、`decoratorGlobalReusePool.ts:85-89`） | 恢复 |
| AC-1.3 | WHEN `acceptsComponent(classKey)` 查询 THEN 按 poolAccepts 类名列表判定（声明期接受的组件类型才可入池）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/globalReusePool.ts:169`） | 正常 |

### US-2: 桶操作与查询

**作为** 应用开发者
**我想要** pop/push/peek 桶操作与信息查询行为确定
**以便** 复用实例的获取/回收语义明确

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-2.1 | WHEN `push(classKey, instance, reuseId?)` 调用 THEN 实例入 `classKey__reuseId`（缺省 INTERNAL_DEFAULT）桶；桶达上限时按池容量策略拒绝（DEFAULT_MAX_COUNT=100 默认上限；用户上限 USER_MAX_COUNT_LIMIT=200 钳制）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/globalReusePool.ts:34-40`、`:271-293`） | 正常 |
| AC-2.2 | WHEN `pop(classKey, reuseId?)` 调用 THEN 从对应桶弹出已回收实例（无可用返回 undefined）；弹出后 reuseId 重新记为 active（非默认桶）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/globalReusePool.ts:228-269`） | 正常 |
| AC-2.3 | WHEN `peek(classKey, reuseId?)` 调用 THEN 查看桶顶实例不移除（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/globalReusePool.ts:295-305`） | 正常 |
| AC-2.4 | WHEN `getReusableInfo(reusableComp, reuseId?)` 查询（IReusePool 契约 @since 26.0.0 static） THEN 返回该组件类的 IReusableInfo（count/maxCount/reuseId 桶信息；缺省 reuseId 合并默认桶或数组形态）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/globalReusePool.ts` getReusableInfo、`interface/sdk-js/api/arkui/stateManagement/utils.static.d.ets:561-599`） | 正常 |
| AC-2.5 | WHEN `CustomComponentContext.getReusePool()` 查询（UIUtils.getCustomComponentContext 派生） THEN 返回组件可用的 IReusePool（池归属判定）（`interface/sdk-js/api/arkui/stateManagement/utils.static.d.ets:601-633`、`decoratorGlobalReusePool.ts:75-77`） | 正常 |

### US-3: 预渲染

**作为** 追求首屏性能的应用开发者
**我想要** preRender 预创建复用实例的行为确定
**以便** 组件实际需要前预热池

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-3.1 | WHEN `preRender(builder, times)` 调用（IReusePool 契约 @since 26.0.0 static） THEN 经 WrappedBuilder 构建 n 个实例入池；返回 Promise（经 StateUpdateLoop.queueIdleTask 异步解析——同步构建循环结束后空闲回调）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorGlobalReusePool.ts:79-81`、`base/stateUpdateLoop.ts:71-82`、`interface/sdk-js/api/arkui/stateManagement/utils.static.d.ets:541-551`） | 正常 |
| AC-3.2 | WHEN 预渲染实例入池 THEN 经 pushPreRendered 通道（与常规 push 区分——探针日志 PUSH 记录）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/globalReusePool.ts:307+`） | 正常 |

---

## 验收追溯

| AC编号 | 关联规则 | 关联 Task | 验证方式 | 证据 |
|--------|----------|----------|----------|------|
| AC-1.1 | R-1 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-1.2 | R-2 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-1.3 | R-3 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-2.1 | R-4 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-2.2 | R-4 | 已有实现补录 | 代码走查 + 设备走查 | 见验证映射 VM-2 |
| AC-2.3 | R-4 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-2.4 | R-5 | 已有实现补录 | 代码走查 + 设备走查 | 见验证映射 VM-2 |
| AC-2.5 | R-6 | 已有实现补录 | SDK 走查 | 见验证映射 VM-1 |
| AC-3.1 | R-7 | 已有实现补录 | 代码走查 + 设备走查 | 见验证映射 VM-2 |
| AC-3.2 | R-8 | 已有实现补录 | 代码走查 | 见验证映射 VM-2 |

---

## 规则定义

> 类型标签：**行为**（正常路径下的系统行为）、**边界**（输入/状态的临界点）、**异常**（非法输入或异常状态的处理）、**恢复**（系统异常后的恢复策略）。

| 规则ID | 类型 | 触发条件 | 预期行为 | 边界/约束 | 关联AC |
|--------|------|----------|----------|-----------|--------|
| R-1 | 行为 | 组件声明 reusePool/poolAccepts | 框架生成 __backing_reusePool + makeGlobalReusePool 创建委托变量（GlobalReusePoolRegistry.create 单例池 + owner 挂接）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorGlobalReusePool.ts:32-49`） | makeGlobalReusePool @since 26.0.0 static（`decorator.static.d.ets:1515-1527`） | AC-1.1 |
| R-2 | 恢复 | owner 生命周期 | addOwner/removeOwner 维护归属；activePools_ 静态追踪；全部 owner 销毁则池失活（isActive false）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/globalReusePool.ts:113-216`、`decoratorGlobalReusePool.ts:85-89`） | 委托变量 aboutToBeDeletedInternal 触发 removeOwner | AC-1.2 |
| R-3 | 行为 | acceptsComponent(classKey) | 按 poolAccepts 类名列表判定（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/globalReusePool.ts:169`） | 声明期封闭集合 | AC-1.3 |
| R-4 | 行为 | pop/push/peek | classKey__reuseId 桶（缺省 INTERNAL_DEFAULT）；push 达上限拒绝（DEFAULT_MAX_COUNT=100/USER_MAX_COUNT_LIMIT=200）；pop 弹出并 reuseId 记 active；peek 不移除（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/globalReusePool.ts:34-40`、`:228-305`） | bucketKey 形态 :81 注释 | AC-2.1、AC-2.2、AC-2.3 |
| R-5 | 行为 | getReusableInfo | IReusableInfo（count/maxCount/reuseId）查询（`interface/sdk-js/api/arkui/stateManagement/utils.static.d.ets:561-599`、`tools/globalReusePool.ts` getReusableInfo） | @since 26.0.0 static | AC-2.4 |
| R-6 | 行为 | getReusePool 查询 | CustomComponentContext.getReusePool()（UIUtils.getCustomComponentContext 派生）返回可用池（`interface/sdk-js/api/arkui/stateManagement/utils.static.d.ets:601-633`） | 池归属判定 | AC-2.5 |
| R-7 | 行为 | preRender(builder, times) | WrappedBuilder 构建 n 实例入池；Promise 经 queueIdleTask（scheduleCallback）异步解析（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorGlobalReusePool.ts:79-81`、`base/stateUpdateLoop.ts:71-82`） | @since 26.0.0 static（`utils.static.d.ets:541-551`） | AC-3.1 |
| R-8 | 行为 | 预渲染入池 | pushPreRendered 通道（与常规 push 区分；探针日志）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/globalReusePool.ts:307+`） | 探针 'GlobalReuse: Pool PUSH' 日志（:291） | AC-3.2 |

---

## 验证映射

| 编号 | 对应规格项 | 验证方式 | 验证重点 |
|------|------------|----------|----------|
| VM-1 | R-1、R-2、R-3、R-4、R-6 / AC-1.1、AC-1.2、AC-1.3、AC-2.1、AC-2.3、AC-2.5 | 代码走查 + SDK 走查 | `decoratorGlobalReusePool.ts:32-90`（委托）+ `tools/globalReusePool.ts:34-305`（桶模型）+ `utils.static.d.ets:522-633`（SDK） |
| VM-2 | R-4、R-5、R-7、R-8 / AC-2.2、AC-2.4、AC-3.1、AC-3.2 | 代码走查 + 设备走查 | pop/push 探针日志（`globalReusePool.ts:291`）与 preRender Promise 链（`stateUpdateLoop.ts:71-82`）设备佐证 |

---

## API 变更分析

### 新增 API

| API 名称 | 开放范围 | 入参概要 | 返回值 | 错误码范围 | 功能描述 | 关联 AC |
|----------|----------|----------|--------|------------|----------|---------|
| `IStateMgmtFactory.makeGlobalReusePool` | Public（ArkTS 工厂契约，@kit ArkUI） | reusePool: ReusePoolOwnership/poolAccepts: Class[]/owningView | `IGlobalReusePoolVariable` | N/A | 池句柄创建（@since 26.0.0 static，`decorator.static.d.ets:1515-1527`） | AC-1.1 |
| `interface IReusePool`（getReusableInfo/preRender） | Public（ArkTS 接口契约） | getReusableInfo(reusableComp, reuseId?)/preRender(builder, times) | IReusableInfo[]/Promise&lt;void&gt; | N/A | 池查询与预渲染（@since 26.0.0 static，`utils.static.d.ets:522-551`） | AC-2.4、AC-3.1 |
| `interface IReusableInfo`（count/maxCount/reuseId） | Public（ArkTS 接口契约） | — | — | N/A | 桶信息（@since 26.0.0 static，`:561-599`） | AC-2.4 |
| `CustomComponentContext.getReusePool` | Public（ArkTS 接口契约） | — | `IReusePool \| undefined` | N/A | 池查询入口（`:601-633`） | AC-2.5 |
| `GlobalReusePoolDecoratedVariable`（pop/push/peek/acceptsComponent/isActive） | InnerApi（仓内契约） | classKey/instance/reuseId | Object/boolean | N/A | 委托操作（`decoratorGlobalReusePool.ts:32`） | AC-1.1、AC-1.2、AC-1.3、AC-2.1、AC-2.2、AC-2.3 |

### 变更/废弃 API

| API 名称 | 变更类型 | 影响场景 | 迁移指引 | 关联 AC |
|----------|----------|----------|----------|---------|
| 无 | 无 | 本特性为已有实现补录，未变更或废弃既有 API | N/A | N/A |

---

## 接口规格

### 接口定义

**[ArkTS 工厂] IStateMgmtFactory.makeGlobalReusePool**

| 属性 | 值 |
|------|-----|
| 函数签名 | `makeGlobalReusePool(reusePool: ReusePoolOwnership, poolAccepts: Class[], owningView: IVariableOwner): IGlobalReusePoolVariable;` |
| 返回值 | `IGlobalReusePoolVariable` — 池句柄（框架生成字段承载） |
| 开放范围 | Public（ArkTS 契约，@kit ArkUI；声明见 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1515-1527`） |
| 错误码 | N/A |
| 关联 AC | AC-1.1 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| reusePool | ReusePoolOwnership | 是 | 无 | 池归属形态 |
| poolAccepts | Class[] | 是 | 无 | 接受的组件类列表（类名封闭集合） |
| owningView | IVariableOwner | 是 | 无 | 宿主组件 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | 组件声明 reusePool | 框架生成字段 + 单例池创建 | AC-1.1 |
| 2 | owner 全销毁 | 池失活 | AC-1.2 |

**[ArkTS 接口] IReusePool**

| 属性 | 值 |
|------|-----|
| 函数签名 | `getReusableInfo(reusableComp: Class, reuseId?: string): IReusableInfo[] \| IReusableInfo \| undefined; preRender(builder: WrappedBuilder<CustomBuilder>, times: int): Promise<void>;` |
| 返回值 | 桶信息 / Promise |
| 开放范围 | Public（ArkTS 契约；声明见 `interface/sdk-js/api/arkui/stateManagement/utils.static.d.ets:522-551`，@since 26.0.0 static） |
| 错误码 | N/A |
| 关联 AC | AC-2.4、AC-3.1 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| reusableComp | Class | 是 | 无 | 组件类 |
| reuseId | string | 否 | 默认桶 | 复用标识 |
| times | int | preRender 必填 | 无 | 预创建数量 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | getReusableInfo 查询 | 返回桶信息 | AC-2.4 |
| 2 | preRender | 异步预创建入池 | AC-3.1 |

---

## 兼容性声明

- **已有 API 行为变更:** 否。本特性为已有实现补录，无既有 API 行为变化。
- **配置文件格式变更:** 否。
- **数据存储格式变更:** 否。
- **最低支持版本:** makeGlobalReusePool/IReusePool/IReusableInfo/CustomComponentContext.getReusePool `@since 26.0.0 static`（`decorator.static.d.ets:1515-1527`、`utils.static.d.ets:522-633`）；registerActiveAndInactiveCallback `@since 26.1.0 unpublished`（`:633`）。
- **API 版本号策略:** 按静态范式标注。
- **与动态前端（07-03-03）的语义对齐:** 复用/回收/preRender 语义一致；实现差异——静态侧全局池（跨组件树共享 + owner 归属 + activePools_ 追踪），动态侧重用池（RecycleManager 视图内 + reuseId 组织）；`resetOnReuse` 联动语义（V1 静默/V2 非静默）归 07-02-08/11（互指）。
- **@Reusable/@ReusableV2 装饰器公共契约:** 归 07-03-03 复用域（本域仅消费其复用回调通道）。

---

## 架构约束

| 关键约束 | 约束说明 | 影响 AC |
|----------|----------|---------|
| 框架生成字段 | __backing_reusePool（编译产物约定） | AC-1.1 |
| 委托单例池 | 装饰变量委托 Registry 产池 | AC-1.1 |
| owner 归属 | addOwner/removeOwner/isActive 生命周期联动 | AC-1.2 |
| 桶上限 | 默认 100/用户钳制 200 | AC-2.1 |
| 接受类封闭 | poolAccepts 类名集合 | AC-1.3 |
| 预渲染异步 | Promise 经 queueIdleTask | AC-3.1 |

---

## 非功能性需求

| 类型 | 指标/阈值 | 验证方式 | 证据 |
|------|-----------|----------|------|
| 性能 | preRender 空闲调度（不阻塞构建循环）；pop/push O(1) 桶操作 | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateUpdateLoop.ts:71-82` |
| 内存 | 桶上限钳制防池膨胀；owner 全销毁池失活可回收 | 代码走查 | `tools/globalReusePool.ts:34-40`、`:116-216` |
| 可靠性 | 复用链 resetOnReuse 单次语义（V1 静默防重复通知） | 代码走查 | `decoratorState.ts:179-198` |
| 可观测性 | 探针日志（Reset.PROBE/PUSH ENTRY/EXIT） | 设备走查 | `globalReusePool.ts:291`、`customComponent.ets:464` |
| 可测试性 | 池操作现依赖走查 + 探针 | 代码走查 + 设备走查 | `tools/globalReusePool.ts:73-657` |

---

## 多设备适配声明

| 设备类型 | 行为差异 | 规格/约束 | 验证方式 | 证据 |
|----------|----------|-----------|----------|------|
| 手机 | 基准形态 | 复用池语义与设备形态无关 | 公共用例 | 无 |
| 平板 | 无行为差异 | 与手机共用同一链路与契约 | 公共用例 | 无 |
| 折叠屏 | 无行为差异 | 复用行为不随折叠态变化 | 公共用例 | 无 |

---

## 全局特性影响

| 特性 | 适用？ | 结论 | 关联场景 |
|------|--------|------|----------|
| 无障碍 | 否 | 复用池不直接参与无障碍树构建 | N/A |
| 大字体 | 否 | 复用池与字体缩放无关 | N/A |
| 深色模式 | 否 | 复用池与深浅色模式无关 | N/A |
| 多窗口/分屏 | 否 | 池为全局/组件归属（窗口无关） | N/A |
| 多用户 | 否 | 进程内结构 | N/A |
| 版本升级 | 是 | 池 API 自 26.0.0 提供 | AC-1.1 |
| 生态兼容 | 是 | 与动态前端复用语义对齐（池形态差异显式记录） | 全局 |

---

## Spec 自审清单

- [x] 全文未出现任何占位符标记
- [x] 所有 AC 使用 WHEN/THEN 格式，可独立测试
- [x] 范围边界明确（全局池归本特性；@Reusable 装饰器契约归 07-03-03；resetOnReuse 语义归 07-02-08/11；复用触发链归 Feat-01）
- [x] 无语义模糊表述
- [x] AC 与规则表交叉一致（每个 AC 至少关联一条规则，每条规则至少关联一个 AC）
- [x] 规则表每条通过 5 项质量检查

---

## context-references

```yaml
context-queries:
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "arkoala GlobalReusePoolDecoratedVariable __backing_reusePool makeGlobalReusePool GlobalReusePoolRegistry create owner"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "GlobalReusePool bucketKey classKey reuseId INTERNAL_DEFAULT DEFAULT_MAX_COUNT USER_MAX_COUNT_LIMIT activePools pop push peek"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "IReusePool getReusableInfo preRender WrappedBuilder Promise queueIdleTask pushPreRendered"
```

**关键文档：**

- `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1515-1527`：makeGlobalReusePool 契约。
- `interface/sdk-js/api/arkui/stateManagement/utils.static.d.ets:522-633`：IReusePool/IReusableInfo/CustomComponentContext。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorGlobalReusePool.ts`：委托实现。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/globalReusePool.ts`：池实现。
- `docs/kb/frontend/state_management/static-custom-component.md`：复用池路由。
