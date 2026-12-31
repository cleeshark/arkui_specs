# 特性规格

> Func-07-02-08-Feat-05 @ObjectLink 嵌套对象共享引用：固化静态前端 V1 @ObjectLink 装饰变量的行为契约——不可变从父接收（无本地 set）、父→子 `update` 的 `__getCanUpdateStateVars__Internal` 门控与 StateUpdateLoop 延迟写入、单层对象观测（`registerWatchForObservedObjectChanges` 属性级 watch 通道）、值迁移的 Registry 簿记、resetOnReuse 静默重置；ArkTS 1.2 扩展支持简单类型（承接动态侧 @Prop 只读场景迁移）。

## 概述

| 属性 | 值 |
|------|-----|
| 特性名称 | @ObjectLink 嵌套对象共享引用 |
| 特性编号 | Func-07-02-08-Feat-05 |
| 所属 Epic | 无（已有实现补录） |
| 优先级 | P1 |
| 目标版本 | 静态范式 API 23 起（`@since 23 static`）；`resetOnReuse` `@since 26.0.0 static` |
| SIG 归属 | ArkUI SIG |
| 状态 | Baselined |
| 复杂度 | 简单 |

@ObjectLink 在子组件接收父组件传递的共享对象引用并观察其**单层**属性变更：变量不可本地赋值（无 set 路径），父→子经 `update(newValue)` 更新（受更新门控 + 延迟队列）；对象属性级变更经 `ISubscribedWatches` 通道触发本变量 @Watch。与动态侧仅支持对象类型不同，静态侧同时支持简单类型（源码注释声明为承接 ArkTS 1.1 @Prop 只读场景的迁移路径）。实现位于 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorObjectLink.ts:40-115`；SDK 公共声明 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:97-106`（@ObjectLink）、`:861-880`（IObjectLinkDecoratedVariable）。

---

## 本次变更范围（Delta）

本规格为已有实现补录：将已合入主线的静态 @ObjectLink 行为固化为可追溯的验收规格。

| 类型 | 内容 | 说明 |
|------|------|------|
| ADDED | @ObjectLink 公共声明与不可变接收行为 | 无本地 set、父→子 update 门控 + 延迟写入，见 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:97-106`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorObjectLink.ts:40-93` |
| ADDED | 单层对象观测通道 | registerWatchForObservedObjectChanges 属性级 watch 订阅与迁移，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorObjectLink.ts:50`、`:82-92` |
| ADDED | 简单类型支持（静态侧扩展） | ArkTS 1.2 支持非对象类型（源码注释声明 @Prop 只读迁移路径），见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorObjectLink.ts:27-38` |
| ADDED | resetOnReuse 静默重置 | 值迁移不触发 watch（@since 26.0.0 static），见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorObjectLink.ts:95-105` |

---

## 输入文档

| 序号 | 文档 | 来源 | 关键内容 |
|------|------|------|----------|
| 1 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:97-106` | @ObjectLink 装饰器声明（观察嵌套 class 对象属性变更，@since 23 static） |
| 2 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:861-880` | `IObjectLinkDecoratedVariable` 接口（IDecoratedImmutableVariable + IDecoratedUpdatableVariable + resetOnReuse） |
| 3 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorObjectLink.ts` | ObjectLinkDecoratedVariable 全量实现 |
| 4 | 工厂源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateMgmtFactory.ts:482-489` | makeObjectLink 工厂（makeV1Observed 包装） |
| 5 | 基类源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:238-266` | registerWatchForObservedObjectChanges 通道 |
| 6 | 单元测试 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginState.ts:28-112` | ClassA 观测对象样本（IObservedObject + ISubscribedWatches 转发实现） |

---

## 用户故事

### US-1: 不可变接收与父→子更新

**作为** 应用开发者
**我想要** @ObjectLink 变量的只读语义与父→子更新行为确定
**以便** 子组件安全观察共享对象而写权保留在父组件

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-1.1 | WHEN 工厂创建 @ObjectLink THEN 值存 `DecoratorBackingValue`（mkDecoratorValue，父初始值经 `uiUtils.makeV1Observed` 包装），并向初始值注册属性级 watch 通道与 ObservedObjectRegistry 簿记（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateMgmtFactory.ts:482-489`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorObjectLink.ts:47-54`） | 正常 |
| AC-1.2 | WHEN 渲染期读取 @ObjectLink THEN get 以 shouldAddRef 门控 backing 读取，并对值执行 builtinContainersAddRefAnyKey/selfTrack/addV1InnerRef 补充依赖记录（与 @State get 同构）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorObjectLink.ts:60-71`） | 正常 |
| AC-1.3 | WHEN 父→子 `update(newValue)` 调用 THEN 值相等**或** `owningComponent.__getCanUpdateStateVars__Internal()` 为 false 时直接返回；否则经 `StateUpdateLoop.add` 延迟执行「makeV1Observed 包装 + backing_.set + watch 迁移 + Registry 更新 + execWatchFuncs」（set 返回 true 时才执行迁移与 watch）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorObjectLink.ts:75-93`） | 正常 |
| AC-1.4 | WHEN 对 @ObjectLink 声明本地赋值意图（SDK 契约层面） THEN 实现无本地 set 方法（`IObjectLinkDecoratedVariable extends IDecoratedImmutableVariable`，仅 get/update）——本地写路径不存在（`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:868-870`） | 边界 |
| AC-1.5 | WHEN @ObjectLink 收到简单类型值（number/string/boolean 等） THEN 构造与更新正常（静态侧扩展支持，动态侧仅对象类型）；观测通道对非对象值自动跳过（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorObjectLink.ts:27-38`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:239-241`） | 边界 |

### US-2: 属性级观测与生命周期

**作为** 应用开发者
**我想要** @ObjectLink 对共享对象单层属性变更的观测与变量删除清理行为确定
**以便** 对象内部属性修改正确触发本组件刷新且无注册残留

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-2.1 | WHEN 持有的观测对象执行属性赋值且对象实现 `ISubscribedWatches`（或其 Proxy handler 实现） THEN 对象自身 `executeOnSubscribingWatches(propName)` 触发本变量注册的 `onObservedObjectChangeExecWatchFuncs_` → `execWatchFuncs(varName)` 执行本变量 @Watch（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:183`、`:273-285`；对象侧样本 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginState.ts:85-112`） | 正常 |
| AC-2.2 | WHEN 父→子 update 实际写入（延迟回调内 set 成功） THEN watch 通道迁移（unregister 旧值/register 新值）与 ObservedObjectRegistry 更新随值迁移（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorObjectLink.ts:82-92`） | 正常 |
| AC-2.3 | WHEN `resetOnReuse(newValue)` 调用 THEN 值迁移（包装/watch 迁移/Registry 更新/backing_.set）静默执行，不触发 execWatchFuncs（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorObjectLink.ts:95-105`） | 边界 |
| AC-2.4 | WHEN @ObjectLink 变量删除（aboutToBeDeletedInternal） THEN 解除当前值 Registry 注册后走基类清理（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorObjectLink.ts:107-114`） | 恢复 |

---

## 验收追溯

| AC编号 | 关联规则 | 关联 Task | 验证方式 | 证据 |
|--------|----------|----------|----------|------|
| AC-1.1 | R-1 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-1.2 | R-2 | 已有实现补录 | 单元测试（addRef 计数） | 见验证映射 VM-2 |
| AC-1.3 | R-3 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-1.4 | R-4 | 已有实现补录 | SDK 声明走查 | 见验证映射 VM-3 |
| AC-1.5 | R-5 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-2.1 | R-6 | 已有实现补录 | 单元测试（@Watch 触发） | 见验证映射 VM-2 |
| AC-2.2 | R-7 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-2.3 | R-8 | 已有实现补录 | 代码走查 | 见验证映射 VM-4 |
| AC-2.4 | R-9 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |

---

## 规则定义

> 类型标签：**行为**（正常路径下的系统行为）、**边界**（输入/状态的临界点）、**异常**（非法输入或异常状态的处理）、**恢复**（系统异常后的恢复策略）。

| 规则ID | 类型 | 触发条件 | 预期行为 | 边界/约束 | 关联AC |
|--------|------|----------|----------|-----------|--------|
| R-1 | 行为 | @ObjectLink 构造 | mkDecoratorValue 值域 + 属性级 watch 注册 + Registry 簿记（初始值经工厂 makeV1Observed 包装）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateMgmtFactory.ts:482-489`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorObjectLink.ts:47-54`） | 工厂无互操作分支（动态对象经 makeV1Observed 的 getObservedObject 路径处理） | AC-1.1 |
| R-2 | 行为 | 渲染期读取 | shouldAddRef 门控 + builtinContainersAddRefAnyKey + selfTrack + addV1InnerRef（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorObjectLink.ts:60-71`） | 三重补充记录与 @State get 同构（Feat-02 R-1 对照） | AC-1.2 |
| R-3 | 行为 | 父→子 update | 值相等或 canUpdateStateVars 为 false：直接返回；否则 StateUpdateLoop 延迟「包装+写入+迁移+watch」（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorObjectLink.ts:75-93`） | StateUpdateLoop.syncMode=true 时同步执行（`stateUpdateLoop.ts:25-31`） | AC-1.3 |
| R-4 | 边界 | 本地写路径 | 接口契约不含 set（IDecoratedImmutableVariable 仅 get）；实现类无 set 方法（`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:868-870`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorObjectLink.ts:73`（注释）） | 作为 @Link 源时同样只读（Feat-03 R-4） | AC-1.4 |
| R-5 | 边界 | 简单类型值 | 构造/更新正常；watch 通道注册对非对象值跳过（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorObjectLink.ts:27-38`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:239-241`） | 动态侧 @ObjectLink 仅支持对象类型（07-02-01 基线差异） | AC-1.5 |
| R-6 | 行为 | 持有对象属性级变更 | 对象 executeOnSubscribingWatches(propName) 触发本变量注册的 watch 闭包 → execWatchFuncs 执行 @Watch（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:238-250`、`:273-285`） | 观测半径为单层（嵌套对象属性变更不经由本变量 watch；深层观测归 07-02-09 @Observed 范式） | AC-2.1 |
| R-7 | 行为 | update 实际写入 | 延迟回调内 backing_.set 成功才执行 watch 迁移与 Registry 更新（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorObjectLink.ts:82-92`） | set 失败（值相等）不迁移 | AC-2.2 |
| R-8 | 边界 | resetOnReuse | 值迁移静默执行（注释 'silent'），不执行 execWatchFuncs（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorObjectLink.ts:95-105`） | `@since 26.0.0 static` | AC-2.3 |
| R-9 | 恢复 | 变量删除 | 解除 Registry 注册后走基类清理（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorObjectLink.ts:107-114`） | 属性级 watch 由对象侧 FinalizationRegistry/弱引用兜底回收 | AC-2.4 |

---

## 验证映射

| 编号 | 对应规格项 | 验证方式 | 验证重点 |
|------|------------|----------|----------|
| VM-1 | R-1、R-3、R-5、R-7、R-9 / AC-1.1、AC-1.3、AC-1.5、AC-2.2、AC-2.4 | 代码走查 | `decoratorObjectLink.ts:40-115` 全量走查：构造/get/update/resetOnReuse/删除；工厂包装 `stateMgmtFactory.ts:482-489` |
| VM-2 | R-2、R-6 / AC-1.2、AC-2.1 | 单元测试（Panda SDK） | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginState.ts:241-243`（@Observed 属性变更触发 @Watch 的对象属性路径）；对象侧 ISubscribedWatches 转发样本 `:45-55`、`:85-112`；经 `tests/Makefile:143-163` 运行 |
| VM-3 | R-4 / AC-1.4 | SDK 声明走查 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:868-870` 接口族不含 set 的契约确认 |
| VM-4 | R-8 / AC-2.3 | 代码走查 | `decoratorObjectLink.ts:95-105` 静默语义；复用联动归 07-03-07 域用例承接 |

---

## API 变更分析

### 新增 API

| API 名称 | 开放范围 | 入参概要 | 返回值 | 错误码范围 | 功能描述 | 关联 AC |
|----------|----------|----------|--------|------------|----------|---------|
| `ObjectLink`（@ObjectLink 装饰器） | Public（ArkTS 属性装饰器契约，@kit ArkUI） | 无参数 | 装饰属性（编译期降级为 makeObjectLink 工厂调用） | N/A | 观察嵌套 class 对象属性变更（`@since 23 static`，`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:97-106`） | AC-1.1、AC-1.2、AC-1.3、AC-1.4、AC-1.5 |
| `IStateMgmtFactory.makeObjectLink` | Public（ArkTS 工厂契约） | owner/varName/initValue/watchFunc? | `IObjectLinkDecoratedVariable<T>` | N/A | 创建 @ObjectLink 变量（`@since 23 static`，`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1272-1285`） | AC-1.1 |
| `IDecoratedUpdatableVariable.update` | Public（ArkTS 接口契约） | `newValue: T` | void | N/A | 父→子更新入口（`@since 23 static`，`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:726-737`） | AC-1.3 |
| `IObjectLinkDecoratedVariable.resetOnReuse` | Public（ArkTS 接口契约） | `newValue: T` | void | N/A | 复用静默重置（`@since 26.0.0 static`，`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:876-880`） | AC-2.3 |

### 变更/废弃 API

| API 名称 | 变更类型 | 影响场景 | 迁移指引 | 关联 AC |
|----------|----------|----------|----------|---------|
| 无 | 无 | 本特性为已有实现补录，未变更或废弃既有 API | N/A | N/A |

---

## 接口规格

### 接口定义

**[ArkTS 装饰器] ObjectLink**

| 属性 | 值 |
|------|-----|
| 函数签名 | `@Retention({policy: "SOURCE"}) export declare @interface ObjectLink {}` |
| 返回值 | 编译期降级为 `STATE_MGMT_FACTORY.makeObjectLink(owner, varName, initValue, watchFunc?)` 工厂调用 |
| 开放范围 | Public（ArkTS 契约，@kit ArkUI；声明见 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:97-106`） |
| 错误码 | N/A |
| 关联 AC | AC-1.1、AC-1.2、AC-1.3、AC-1.4、AC-1.5 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| 装饰目标 | 组件属性 | 是 | 无 | 静态侧支持对象与简单类型；无本地 set（不可变接收）；须搭配 @Observed 类对象获得属性级观测 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | 渲染期读取 | 三重依赖记录后返回值 | AC-1.2 |
| 2 | 父→子 update（门控通过） | 延迟写入 + 迁移 + watch | AC-1.3 |
| 3 | update 且 canUpdateStateVars=false | 整体忽略 | AC-1.3 |
| 4 | 持有对象属性赋值 | 对象侧 watch 通道触发本变量 @Watch | AC-2.1 |
| 5 | resetOnReuse | 静默值迁移 | AC-2.3 |

---

## 兼容性声明

- **已有 API 行为变更:** 否。本特性为已有实现补录，无既有 API 行为变化。
- **配置文件格式变更:** 否。
- **数据存储格式变更:** 否。
- **最低支持版本:** 静态范式 API 23（@ObjectLink `@since 23 static`，`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:103`）；`resetOnReuse` `@since 26.0.0 static`（`:877`）。动态范式 @ObjectLink API 7 起（07-02-01 基线对照）。
- **API 版本号策略:** 按静态范式标注。
- **与动态前端（07-02-01）的语义对齐:** 单层观测 + 只读 + @Watch 语义一致；类型约束差异——动态侧仅对象类型，静态侧扩展简单类型（源码注释声明承接 @Prop 只读迁移，`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorObjectLink.ts:29-35`）。
- **观测半径差异:** 单层属性观测（嵌套深层观测须配合 @Observed 类装饰，归 07-02-09）；@Require 联动声明归 SDK 编译期契约（`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:274-283`）。

---

## 架构约束

| 关键约束 | 约束说明 | 影响 AC |
|----------|----------|---------|
| 不可变接收 | 接口契约无 set；作为 @Link 源时只读（Feat-03） | AC-1.4 |
| 更新门控 | update 受 `__getCanUpdateStateVars__Internal` 门控 | AC-1.3 |
| 延迟队列 | update 经 StateUpdateLoop 延迟合并（与 @Prop/@PropRef 共用队列） | AC-1.3 |
| 单层观测 | 属性级变更经对象自身 ISubscribedWatches 通道，深层观测归 07-02-09 | AC-2.1 |
| 复用静默 | resetOnReuse 不触发 watch | AC-2.3 |

---

## 非功能性需求

| 类型 | 指标/阈值 | 验证方式 | 证据 |
|------|-----------|----------|------|
| 性能 | 免深拷贝（共享引用直存）；update 延迟合并 | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorObjectLink.ts:75-93` |
| 内存 | 属性级 watch 弱引用 + FinalizationRegistry 兜底；删除清理解除 Registry | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorWatch.ts:26-31`、`decoratorObjectLink.ts:107-114` |
| 可靠性 | 迁移路径完整（watch/Registry 随值迁移） | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorObjectLink.ts:82-92` |
| 可观测性 | get/update/resetOnReuse 触发 StateMgmtDFX.functionTrace；GlobalReuse 探针日志 | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorObjectLink.ts:61`、`:96` |
| 可测试性 | uipluginState 对象属性路径用例覆盖 watch 触发 | 单元测试 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginState.ts:241-243` |

---

## 多设备适配声明

| 设备类型 | 行为差异 | 规格/约束 | 验证方式 | 证据 |
|----------|----------|-----------|----------|------|
| 手机 | 基准形态 | 观测语义与设备形态无关 | 公共用例 | 无 |
| 平板 | 无行为差异 | 与手机共用同一链路与契约 | 公共用例 | 无 |
| 折叠屏 | 无行为差异 | 观测行为不随折叠态变化 | 公共用例 | 无 |

---

## 全局特性影响

| 特性 | 适用？ | 结论 | 关联场景 |
|------|--------|------|----------|
| 无障碍 | 否 | 状态变量不直接参与无障碍树构建 | N/A |
| 大字体 | 否 | 观测语义与字体缩放无关 | N/A |
| 深色模式 | 否 | 观测语义与深浅色模式无关 | N/A |
| 多窗口/分屏 | 否 | 观测由组件树驱动 | N/A |
| 多用户 | 否 | 状态变量为应用进程内结构 | N/A |
| 版本升级 | 是 | @ObjectLink 自 API 23 提供；简单类型扩展为静态侧行为；resetOnReuse API 26.0.0 起 | AC-1.5、AC-2.3 |
| 生态兼容 | 是 | 与动态前端语义对齐；简单类型支持指引动态 @Prop 只读场景迁移 | AC-1.5 |

---

## Spec 自审清单

- [x] 全文未出现任何占位符标记
- [x] 所有 AC 使用 WHEN/THEN 格式，可独立测试
- [x] 范围边界明确（@ObjectLink 归本特性；@Observed/@Track 数据对象范式归 07-02-09；作为 @Link 源的行为归 Feat-03）
- [x] 无语义模糊表述
- [x] AC 与规则表交叉一致（每个 AC 至少关联一条规则，每条规则至少关联一个 AC）
- [x] 规则表每条通过 5 项质量检查

---

## context-references

```yaml
context-queries:
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "arkoala ObjectLinkDecoratedVariable update canUpdateStateVars StateUpdateLoop immutable"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "ObjectLink single level observation registerWatchForObservedObjectChanges ISubscribedWatches"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "ObjectLink simple types ArkTS 1.2 Prop readonly migration"
```

**关键文档：**

- `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:97-106`：@ObjectLink 声明。
- `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:861-880`：IObjectLinkDecoratedVariable。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorObjectLink.ts`：实现。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginState.ts`：对象属性 watch 路径回归。
