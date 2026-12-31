# 特性规格

> Func-07-02-08-Feat-06 @Watch 变更回调：固化静态前端 V1 @Watch 的基础设施与触发契约——`WatchFunc` 的原子 id 分配 + `watchId2WatchFunc` ConcurrentHashMap 弱引用映射 + `FinalizationRegistry` 自动 GC 清理、`SubscribedWatches` 订阅者集合（lazy delete 死订阅）、`execWatchFuncs` 的冻结挂起路径（`StateUpdateLoop.addFreezeTask`）、@Watch 的注册入口（构造期 watchFunc / addWatch）与触发源（装饰变量 set / 对象属性变更 / 存储联动）。

## 概述

| 属性 | 值 |
|------|-----|
| 特性名称 | @Watch 变更回调 |
| 特性编号 | Func-07-02-08-Feat-06 |
| 所属 Epic | 无（已有实现补录） |
| 优先级 | P1 |
| 目标版本 | 静态范式 API 23 起（`@since 23 static`） |
| SIG 归属 | ArkUI SIG |
| 状态 | Baselined |
| 复杂度 | 简单 |

@Watch 为 V1 装饰变量附加变更回调：回调以 `WatchFuncType (propertyName: string) => void` 形式声明，经 `WatchFunc` 包装注册到变量的 `_watchFuncs` Map。触发源有三类——装饰变量本地 set（execWatchFuncs）、持有观测对象的属性级变更（对象 `ISubscribedWatches` 通道转发）、源变量变更传播（registerWatchToSource 订阅闭包）。基础设施以并发安全（AtomicInt + ConcurrentHashMap）与 GC 安全（FinalizationRegistry）为设计目标。实现位于 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorWatch.ts` 与 `decoratorBase.ts`；SDK 公共声明 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:253-272`（@Watch）、`:1617-1684`（WatchFuncType/WatchIdType/IWatchSubscriberRegister/ISubscribedWatches）。

---

## 本次变更范围（Delta）

本规格为已有实现补录：将已合入主线的静态 @Watch 基础设施固化为可追溯的验收规格。

| 类型 | 内容 | 说明 |
|------|------|------|
| ADDED | @Watch 公共声明与 WatchFuncType 契约 | 回调签名 `(propertyName: string) => void`，见 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:253-272`、`:1617-1624` |
| ADDED | WatchFunc 并发安全 id 与弱引用映射 | AtomicInt fetchAdd + ConcurrentHashMap&lt;WeakRef&gt; + FinalizationRegistry，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorWatch.ts:20-60` |
| ADDED | SubscribedWatches 订阅者集合 | add/remove/executeOnSubscribingWatches 与 lazy delete，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorWatch.ts:90-110` |
| ADDED | 冻结挂起与补执行 | execWatchFuncs 冻结路径 + consumeFreezeTasks，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:273-285`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateUpdateLoop.ts:46-57` |

---

## 输入文档

| 序号 | 文档 | 来源 | 关键内容 |
|------|------|------|----------|
| 1 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:253-272` | @Watch 装饰器声明（callback: string，@since 23 static） |
| 2 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1617-1684` | WatchFuncType/WatchIdType/IWatchSubscriberRegister/ISubscribedWatches 契约 |
| 3 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1169-1177` | `IStateMgmtFactory.makeSubscribedWatches` 工厂 |
| 4 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorWatch.ts` | WatchFunc/SubscribedWatches 全量实现 |
| 5 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:163-305` | _watchFuncs 管理/addWatch/execWatchFuncs/registerWatchToSource |
| 6 | 单元测试 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginState.ts:122-243` | @State @Watch 注册与触发（set 与对象属性两路径） |

---

## 用户故事

### US-1: 回调注册与触发

**作为** 应用开发者
**我想要** @Watch 回调的注册入口与触发时机确定
**以便** 状态变更的业务响应可靠执行

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-1.1 | WHEN 装饰变量构造携带 watchFunc（编译产物由 @Watch(callback) 降级传入） THEN `WatchFunc` 实例创建并以原子自增 id 为键存入 `_watchFuncs` Map（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:172-184`） | 正常 |
| AC-1.2 | WHEN 装饰变量本地 set 实际生效（值不等且通过校验） THEN `execWatchFuncs()` 遍历 `_watchFuncs` 执行全部 WatchFunc（以变量名 propertyName 为参）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:273-285`；触发点 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorState.ts:114`） | 正常 |
| AC-1.3 | WHEN 持有的观测对象执行属性赋值 THEN 对象 `executeOnSubscribingWatches(propName)` 经本变量注册的 `onObservedObjectChangeExecWatchFuncs_` 触发 `execWatchFuncs`（以变更属性名为参）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:183`；对象侧样本 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginState.ts:85-112`） | 正常 |
| AC-1.4 | WHEN 源变量变更且下游变量经 `registerWatchToSource` 订阅 THEN 源 fireChange 传播执行下游 `execWatchFuncs`（传播闭包以空 propertyName 调用）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:294-301`） | 正常 |
| AC-1.5 | WHEN `addWatch(watchFunc)` 追加注册 THEN 新 WatchFunc 加入 `_watchFuncs`；WHEN `removeWatch(watchId)` THEN 对应条目删除并返回是否成功（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:221-235`） | 正常 |

### US-2: 并发与生命周期安全

**作为** 静态前端框架开发者
**我想要** WatchFunc 的 id 分配、静态映射与 GC 清理在并发与生命周期维度确定
**以便** 多线程构建路径下无 id 竞争、无映射泄漏

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-2.1 | WHEN WatchFunc 构造 THEN id 经 `AtomicInt.fetchAdd(1)` 原子分配（起始值 1）；实例以 WeakRef 存入静态 `watchId2WatchFunc`（ConcurrentHashMap），并向 `FinalizationRegistry` 注册（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorWatch.ts:22-31`、`:53-60`） | 正常 |
| AC-2.2 | WHEN WatchFunc 实例被 GC THEN FinalizationRegistry 回调从 `watchId2WatchFunc` 删除其 id 条目（防映射随时间增长）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorWatch.ts:26-31`） | 恢复 |
| AC-2.3 | WHEN `SubscribedWatches.executeOnSubscribingWatches(propName)` 执行 THEN 逐订阅者调 `WatchFunc.execWatchById`；返回 false（id 已被 GC 清理）时从 `subscribers_` 集合 lazy delete（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorWatch.ts:98-109`） | 边界 |
| AC-2.4 | WHEN `WatchFunc.setFunc(newFunc)` 调用 THEN 回调函数被替换（id 与注册关系不变）——服务于 mkProp 派生场景的闭包重绑定（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorWatch.ts:69-73`；消费点 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorState.ts:146-158`） | 正常 |
| AC-2.5 | WHEN 装饰变量删除 THEN `aboutToBeDeletedInternal` 清空 `_watchFuncs` 并逐条从 `watchId2WatchFunc` 移除、置空回调（aboutToBeDeleted）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:186-198`） | 恢复 |

### US-3: 冻结组件的挂起与补执行

**作为** 应用开发者
**我想要** 冻结（非激活）组件的 @Watch 回调延迟到激活后执行
**以便** 不可见组件不消耗回调开销且激活后不丢单次变更通知

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-3.1 | WHEN `execWatchFuncs` 执行且宿主组件存在但 `__isViewActive__Internal()` 为 false THEN 以 `(getUniqueId(), watchId)` 为键经 `StateUpdateLoop.addFreezeTask` 挂起（onObservedObjectChangeExecWatchFuncs_ 的 id）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:273-276`） | 边界 |
| AC-3.2 | WHEN 冻结组件激活 THEN `consumeFreezeTasks(peerId)` 补执行挂起的 watch（以空 propertyName 调用，属性名不影响实际回调参数语义的注释固化）；执行后清空任务集（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateUpdateLoop.ts:46-57`） | 恢复 |
| AC-3.3 | WHEN 复用组件时存在残留冻结任务 THEN `clearFreezeTaskWhenReuse(peerId)` 清空该组件挂起集（防止旧实例回调串扰）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateUpdateLoop.ts:58-60`） | 恢复 |

---

## 验收追溯

| AC编号 | 关联规则 | 关联 Task | 验证方式 | 证据 |
|--------|----------|----------|----------|------|
| AC-1.1 | R-1 | 已有实现补录 | 单元测试（watch 注册） | 见验证映射 VM-1 |
| AC-1.2 | R-2 | 已有实现补录 | 单元测试（set 触发计数） | 见验证映射 VM-1 |
| AC-1.3 | R-3 | 已有实现补录 | 单元测试（对象属性触发） | 见验证映射 VM-1 |
| AC-1.4 | R-4 | 已有实现补录 | 代码走查 | 见验证映射 VM-2 |
| AC-1.5 | R-5 | 已有实现补录 | 代码走查 | 见验证映射 VM-2 |
| AC-2.1 | R-6 | 已有实现补录 | 代码走查 | 见验证映射 VM-2 |
| AC-2.2 | R-7 | 已有实现补录 | 代码走查 | 见验证映射 VM-3 |
| AC-2.3 | R-8 | 已有实现补录 | 代码走查 | 见验证映射 VM-3 |
| AC-2.4 | R-9 | 已有实现补录 | 代码走查 | 见验证映射 VM-2 |
| AC-2.5 | R-10 | 已有实现补录 | 代码走查 | 见验证映射 VM-2 |
| AC-3.1 | R-11 | 已有实现补录 | 代码走查 | 见验证映射 VM-4 |
| AC-3.2 | R-12 | 已有实现补录 | 代码走查 + 设备走查 | 见验证映射 VM-4 |
| AC-3.3 | R-13 | 已有实现补录 | 代码走查 | 见验证映射 VM-4 |

---

## 规则定义

> 类型标签：**行为**（正常路径下的系统行为）、**边界**（输入/状态的临界点）、**异常**（非法输入或异常状态的处理）、**恢复**（系统异常后的恢复策略）。

| 规则ID | 类型 | 触发条件 | 预期行为 | 边界/约束 | 关联AC |
|--------|------|----------|----------|-----------|--------|
| R-1 | 行为 | 构造携带 watchFunc | WatchFunc 创建并以原子 id 为键入 `_watchFuncs` Map（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:172-184`） | 每变量可持多个 watch（Map 结构）；@Watch 装饰器声明单回调名（SDK `:262-272`） | AC-1.1 |
| R-2 | 行为 | 装饰变量本地 set 生效 | execWatchFuncs 以变量名为参遍历执行全部 WatchFunc（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:273-285`） | resetOnReuse 路径不触发（复用静默，Feat-02/04/05） | AC-1.2 |
| R-3 | 行为 | 持有观测对象属性赋值 | 对象 executeOnSubscribingWatches(propName) → 本变量 onObservedObjectChangeExecWatchFuncs_ → execWatchFuncs（变更属性名为参）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:183`、`:238-250`） | 对象须实现 IWatchSubscriberRegister 或其 Proxy handler 实现（观测对象范式归 07-02-09） | AC-1.3 |
| R-4 | 行为 | 源变量变更传播 | registerWatchToSource 闭包以空参调用下游 execWatchFuncs；下游 GC 后闭包自移除（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:294-301`） | 传播闭包经 setFunc 重绑定（mkProp 场景，R-9） | AC-1.4 |
| R-5 | 行为 | addWatch/removeWatch | Map 增删；removeWatch 返回删除是否成功（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:221-235`） | removeWatch 为 resetOnReuse 解绑旧源 watch 的底层入口（Feat-03/04） | AC-1.5 |
| R-6 | 行为 | WatchFunc 构造 | AtomicInt fetchAdd 原子 id（起始 1）+ ConcurrentHashMap WeakRef 映射 + FinalizationRegistry 注册（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorWatch.ts:20-31`、`:53-60`） | 并发安全设计面向并行 build 路径（注释 :21-25） | AC-2.1 |
| R-7 | 恢复 | WatchFunc 实例 GC | FinalizationRegistry 回调删除 watchId2WatchFunc 条目（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorWatch.ts:26-31`） | 静态映射不随时间增长（防泄漏注释 :28） | AC-2.2 |
| R-8 | 边界 | executeOnSubscribingWatches 遍历死 id | execWatchById 返回 false 时 subscribers_ lazy delete（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorWatch.ts:98-109`） | 集合空时跳过（:99） | AC-2.3 |
| R-9 | 行为 | setFunc 替换回调 | func_ 引用替换，id/注册关系不变（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorWatch.ts:69-73`） | 消费点 mkProp（`decoratorState.ts:146-158`） | AC-2.4 |
| R-10 | 恢复 | 变量删除 | 清空 _watchFuncs + 逐条移除静态映射 + aboutToBeDeleted 置空回调（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:186-198`） | 显式删除先于 GC 兜底 | AC-2.5 |
| R-11 | 边界 | 冻结组件 execWatchFuncs | addFreezeTask(getUniqueId(), watchId) 挂起（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:273-276`） | 宿主不存在（无 owningComponent）时直接执行（:274 分支） | AC-3.1 |
| R-12 | 恢复 | 冻结组件激活 | consumeFreezeTasks 以空 propertyName 补执行并清空（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateUpdateLoop.ts:46-57`） | 冻结语义完整契约归 07-03-04 自定义组件冻结域 | AC-3.2 |
| R-13 | 恢复 | 复用时清残留冻结任务 | clearFreezeTaskWhenReuse 清空该 peerId 挂起集（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateUpdateLoop.ts:58-60`） | 与 GlobalReusePool 复用流程联动（07-03-07） | AC-3.3 |

---

## 验证映射

| 编号 | 对应规格项 | 验证方式 | 验证重点 |
|------|------------|----------|----------|
| VM-1 | R-1、R-2、R-3 / AC-1.1、AC-1.2、AC-1.3 | 单元测试（Panda SDK） | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginState.ts:136-155`（watchFunc 注册 + makeState 携带）、`:236-243`（Test 7：set 触发一次 + @Observed 属性变更触发一次的计数断言），经 `tests/Makefile:143-163` 运行 |
| VM-2 | R-4、R-5、R-6、R-9、R-10 / AC-1.4、AC-1.5、AC-2.1、AC-2.4、AC-2.5 | 代码走查 | `decoratorBase.ts:221-305`（addWatch/removeWatch/传播闭包/删除清理）与 `decoratorWatch.ts:20-87`（原子 id/映射/setFunc）走查 |
| VM-3 | R-7、R-8 / AC-2.2、AC-2.3 | 代码走查 + GC 行为分析 | `decoratorWatch.ts:26-31`（FinalizationRegistry）与 `:98-109`（lazy delete）；现无专用 GC ut，测试补录任务承接 |
| VM-4 | R-11、R-12、R-13 / AC-3.1、AC-3.2、AC-3.3 | 代码走查 + 设备走查 | `decoratorBase.ts:273-285` 挂起路径与 `stateUpdateLoop.ts:32-60`（addFreezeTask/consumeFreezeTasks/clearFreezeTaskWhenReuse）补执行链路；冻结完整语义归 07-03-04 域用例承接 |

---

## API 变更分析

### 新增 API

| API 名称 | 开放范围 | 入参概要 | 返回值 | 错误码范围 | 功能描述 | 关联 AC |
|----------|----------|----------|--------|------------|----------|---------|
| `Watch`（@Watch 装饰器） | Public（ArkTS 属性装饰器契约，@kit ArkUI） | `callback: string` | 装饰属性（编译期绑定回调方法名） | N/A | 监听状态变量变更（`@since 23 static`，`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:253-272`） | AC-1.1、AC-1.2 |
| `WatchFuncType` | Public（ArkTS 类型契约） | `(propertyName: string) => void` | void | N/A | 回调函数类型（`@since 23 static`，`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1617-1624`） | AC-1.2、AC-1.3 |
| `IWatchSubscriberRegister` | Public（ArkTS 接口契约） | `addWatchSubscriber(watchId)`/`removeWatchSubscriber(watchId)` | void/boolean | N/A | 观测对象的 watch 订阅注册接口（`@since 23 static`，`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1636-1664`） | AC-1.3、AC-2.3 |
| `ISubscribedWatches` | Public（ArkTS 接口契约） | `executeOnSubscribingWatches(propertyName)` | void | N/A | 订阅集合执行接口（`@since 23 static`，`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1666-1684`） | AC-2.3 |
| `IStateMgmtFactory.makeSubscribedWatches` | Public（ArkTS 工厂契约） | 无 | `ISubscribedWatches` | N/A | 创建订阅集合（`@since 23 static`，`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1169-1177`） | AC-1.3 |

### 变更/废弃 API

| API 名称 | 变更类型 | 影响场景 | 迁移指引 | 关联 AC |
|----------|----------|----------|----------|---------|
| 无 | 无 | 本特性为已有实现补录，未变更或废弃既有 API | N/A | N/A |

---

## 接口规格

### 接口定义

**[ArkTS 装饰器] Watch**

| 属性 | 值 |
|------|-----|
| 函数签名 | `@Retention({policy: "SOURCE"}) export declare @interface Watch { callback: string; }` |
| 返回值 | 编译期绑定回调方法名（构造期以 WatchFuncType 传入工厂） |
| 开放范围 | Public（ArkTS 契约，@kit ArkUI；声明见 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:253-272`） |
| 错误码 | N/A |
| 关联 AC | AC-1.1、AC-1.2 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| callback | string | 是 | 无 | 宿主组件的方法名，签名须匹配 WatchFuncType |
| 装饰目标 | 组件状态属性 | 是 | 无 | 适用全部 V1 装饰变量（@State/@Prop/@PropRef/@Link/@Provide/@Consume/@ObjectLink 及存储联动） |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | 变量本地 set 生效 | 回调以变量名执行一次 | AC-1.2 |
| 2 | 持有对象属性赋值 | 回调以属性名执行一次 | AC-1.3 |
| 3 | 源变量变更（@Link/@Consume 下游） | 回调以空参执行一次 | AC-1.4 |
| 4 | 组件冻结期变更 | 挂起，激活后补执行一次 | AC-3.1、AC-3.2 |

**[仓内运行时] WatchFunc（id/映射/清理）**

| 属性 | 值 |
|------|-----|
| 函数签名 | `class WatchFunc { constructor(func: WatchFuncType); id(): WatchIdType; setFunc(newFunc); registerMeTo(obj: IWatchSubscriberRegister); unregisterMeFrom(obj); execute(propertyName: string); aboutToBeDeleted(); static execWatchById(watchId, propertyName): boolean }` |
| 返回值 | id 为原子分配正整数；execWatchById 返回是否找到并执行 |
| 开放范围 | InnerApi（仓内运行时契约；`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorWatch.ts:20-87`） |
| 错误码 | N/A |
| 关联 AC | AC-2.1、AC-2.2、AC-2.4 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| func | WatchFuncType | 是 | 无 | 回调闭包；aboutToBeDeleted 后置空 |
| propertyName | string | execute 必填 | 无 | 冻结补执行路径传空串 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | 构造 | 原子 id + WeakRef 入静态映射 + Finalizer 注册 | AC-2.1 |
| 2 | 实例 GC | 映射条目自动删除 | AC-2.2 |
| 3 | setFunc | 回调替换（id 不变） | AC-2.4 |
| 4 | execWatchById 未命中 | 返回 false（触发调用方 lazy delete） | AC-2.3 |

---

## 兼容性声明

- **已有 API 行为变更:** 否。本特性为已有实现补录，无既有 API 行为变化。
- **配置文件格式变更:** 否。
- **数据存储格式变更:** 否。
- **最低支持版本:** 静态范式 API 23（@Watch/WatchFuncType/IWatchSubscriberRegister/ISubscribedWatches/makeSubscribedWatches `@since 23 static`，`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:259`、`:1622`、`:1641`、`:1673`、`:1173`）。动态范式 @Watch API 8 起（07-02-01 基线对照）。
- **API 版本号策略:** 按静态范式标注。
- **与动态前端（07-02-01）的语义对齐:** 触发语义一致（set 一次回调、冻结挂起补执行一次）；实现差异——静态侧 WatchFunc 为独立并发安全基础设施（AtomicInt/ConcurrentHashMap/FinalizationRegistry），动态侧回调直接内联于 ObservedPropertyPU 通知链；冻结挂起实现分别为 FreezeTask 队列（静态）与 delayedNotification_ 三态机（动态）。
- **触发参数差异:** 源传播与冻结补执行路径以空 propertyName 调用（注释声明属性名不影响回调语义，`stateUpdateLoop.ts:51-53`）；本地 set 与对象属性路径携带实际名称。

---

## 架构约束

| 关键约束 | 约束说明 | 影响 AC |
|----------|----------|---------|
| 并发安全 | id 分配原子化、静态映射并发容器（并行 build 路径安全） | AC-2.1 |
| GC 安全 | 双层回收（显式删除 + FinalizationRegistry 兜底 + lazy delete） | AC-2.2、AC-2.3、AC-2.5 |
| 复用静默联动 | resetOnReuse 不触发 watch；复用清理冻结任务防串扰 | AC-3.3 |
| 冻结语义边界 | 挂起/补执行的完整契约归 07-03-04；本域仅固化 watch 通道行为 | AC-3.1、AC-3.2 |
| 多回调结构 | _watchFuncs 为 Map（每变量多 watch：@Watch + 存储联动/传播闭包） | AC-1.1 |

---

## 非功能性需求

| 类型 | 指标/阈值 | 验证方式 | 证据 |
|------|-----------|----------|------|
| 性能 | id 分配无锁原子操作；静态映射并发容器读写无全局锁 | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorWatch.ts:22-25` |
| 内存 | 弱引用映射 + FinalizationRegistry：实例 GC 后映射条目自动回收；订阅集合 lazy delete | 代码走查 + GC 行为分析 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorWatch.ts:26-31`、`:98-109` |
| 可靠性 | 冻结补执行保证不丢单次变更通知；复用清理防旧实例串扰 | 代码走查 + 设备走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateUpdateLoop.ts:46-60` |
| 可观测性 | watchId2WatchFunc 静态映射可用于运行时检查注册与清理（调试入口） | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorWatch.ts:24` |
| 可测试性 | uipluginState Test 7 覆盖 set/对象属性双路径触发计数 | 单元测试 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginState.ts:236-243` |

---

## 多设备适配声明

| 设备类型 | 行为差异 | 规格/约束 | 验证方式 | 证据 |
|----------|----------|-----------|----------|------|
| 手机 | 基准形态 | 回调行为与设备形态无关 | 公共用例 | 无 |
| 平板 | 无行为差异 | 与手机共用同一链路与契约 | 公共用例 | 无 |
| 折叠屏 | 无行为差异 | 冻结挂起不随折叠态变化 | 公共用例 | 无 |

---

## 全局特性影响

| 特性 | 适用？ | 结论 | 关联场景 |
|------|--------|------|----------|
| 无障碍 | 否 | 回调不直接参与无障碍树构建 | N/A |
| 大字体 | 否 | 回调行为与字体缩放无关 | N/A |
| 深色模式 | 否 | 回调行为与深浅色模式无关 | N/A |
| 多窗口/分屏 | 否 | 冻结态由组件可见性驱动（与窗口管理间接相关但语义归 07-03-04） | N/A |
| 多用户 | 否 | 映射为应用进程内结构 | N/A |
| 版本升级 | 是 | @Watch 自 API 23 提供 | AC-1.1 |
| 生态兼容 | 是 | 与动态前端 @Watch 语义对齐；并发安全基础设施为静态侧实现细节 | AC-2.1 |

---

## Spec 自审清单

- [x] 全文未出现任何占位符标记
- [x] 所有 AC 使用 WHEN/THEN 格式，可独立测试
- [x] 范围边界明确（@Watch 通道归本特性；冻结完整契约归 07-03-04；观测对象范式归 07-02-09；V2 @Monitor/@SyncMonitor 归 07-02-11）
- [x] 无语义模糊表述
- [x] AC 与规则表交叉一致（每个 AC 至少关联一条规则，每条规则至少关联一个 AC）
- [x] 规则表每条通过 5 项质量检查

---

## context-references

```yaml
context-queries:
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "arkoala WatchFunc AtomicInt watchId2WatchFunc ConcurrentHashMap FinalizationRegistry"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "SubscribedWatches executeOnSubscribingWatches lazy delete watch subscriber"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "execWatchFuncs addFreezeTask consumeFreezeTasks clearFreezeTaskWhenReuse freeze watch"
```

**关键文档：**

- `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:253-272`：@Watch 声明。
- `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1617-1684`：回调类型与订阅接口契约。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorWatch.ts`：基础设施实现。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateUpdateLoop.ts`：冻结任务队列。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginState.ts`：触发路径回归。
