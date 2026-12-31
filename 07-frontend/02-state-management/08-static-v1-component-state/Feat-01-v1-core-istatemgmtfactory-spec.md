# 特性规格

> Func-07-02-08-Feat-01 静态 V1 核心机制与 IStateMgmtFactory 工厂：固化 ArkUI 静态前端（ArkTS 1.2 / arkoala / Panda VM）V1 状态管理「装饰变量 + BackingValue 元数据」范式的公共基线——`DecoratedVariableBase`/`DecoratedV1VariableBase` 装饰变量基类（varName/owningComponent 簿记、`__registerStateVariables__Internal` 组件注册、函数值校验）、`DecoratorBackingValue` 值域（`FactoryInternal.mkDecoratorValue` 构造 + MutableStateMeta 依赖元数据）、`STATE_MGMT_FACTORY` 单例工厂（UIPlugin 编译产物经 `makeXxx` 创建各 `IDecoratedV1Variable` 实例、11 种源类型分发的 `makeLink`）、`registerWatchToSource` 源订阅弱引用通道、渲染相位常量与冻结挂起行为。具体装饰器（@State/@Prop/@PropRef/@Link/@Provide/@Consume/@ObjectLink/@Watch）的行为规格归 Feat-02~06。

## 概述

| 属性 | 值 |
|------|-----|
| 特性名称 | V1 核心机制与 IStateMgmtFactory 工厂 |
| 特性编号 | Func-07-02-08-Feat-01 |
| 所属 Epic | 无（已有实现补录） |
| 优先级 | P0 |
| 目标版本 | 静态范式 API 23 起（`@since 23 static`）；`resetOnReuse` 族 `@since 26.0.0 static` |
| SIG 归属 | ArkUI SIG |
| 状态 | Baselined |
| 复杂度 | 高 |

本特性是静态前端 V1 状态管理的核心基座：每个 V1 装饰变量在编译期由 UIPlugin 降级为 `__backing_<var>` 字段 + `STATE_MGMT_FACTORY.makeXxx(...)` 工厂调用，运行时创建对应 `IDecoratedV1Variable` 实现类。与动态前端（ArkTS 1.1 `declarative_frontend/state_mgmt`）的「属性包装对象 + elmtId 依赖追踪」范式不同，静态侧采用「装饰变量（`DecoratedVariableBase` 家族）+ `IMutableStateMeta` per-property 元数据」范式：`@State`/`@Provide`/`@ObjectLink` 的值存于 `DecoratorBackingValue`（内含 MutableStateMeta），`@Link` 无自有 meta（读写穿透源变量），`@Consume` 无 backing（直接代理 `@Provide` 源）。实现主体位于 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/`；SDK 公共声明为 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets`（经 `@ohos.arkui.stateManagement.static.d.ets` barrel 重导出）。

---

## 本次变更范围（Delta）

本规格为已有实现补录：将已合入主线的静态 V1 核心机制固化为可追溯的验收规格。

| 类型 | 内容 | 说明 |
|------|------|------|
| ADDED | `STATE_MGMT_FACTORY` 单例与 `IStateMgmtFactory` 工厂契约 | `@since 23 static`，见 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1136`、`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1145-1528` |
| ADDED | `DecoratedVariableBase`/`DecoratedV1VariableBase` 装饰变量基类 | varName/owningComponent 簿记、组件注册、观测对象簿记、函数值校验，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:58-325` |
| ADDED | `DecoratorBackingValue` 值域与 `FactoryInternal` 内部工厂 | `mkDecoratorValue`/`mkMutableStateMeta`/`mkInteropDecoratorValue`，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/backingValue.ts:26-92`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/iFactoryInternal.ts:28-44` |
| ADDED | `makeLink` 11 种源类型分发 | State/Prop/PropRef/Link/ObjectLink/Provide/Consume/StorageLink/LocalStorageLink/StoragePropRef/LocalStoragePropRef，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateMgmtFactory.ts:175-270` |
| ADDED | `registerWatchToSource` 源订阅与冻结挂起 | 弱引用 watch 通道 + `StateUpdateLoop.addFreezeTask`，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:287-305`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateUpdateLoop.ts:32-57` |

---

## 输入文档

| 序号 | 文档 | 来源 | 关键内容 |
|------|------|------|----------|
| 1 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:631-717` | `IDecoratedVariable`/`IDecoratedV1Variable`/`IDecoratedReadableVariable`/`IDecoratedMutableVariable`/`IDecoratedUpdatableVariable` 接口族（@since 23 static） |
| 2 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1130-1528` | `STATE_MGMT_FACTORY` 常量与 `IStateMgmtFactory` 工厂方法全集 |
| 3 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1033-1088` | `IObserve`/`OBSERVE`/`RenderIdType` 声明 |
| 4 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts` | 装饰变量基类与源订阅通道 |
| 5 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateMgmtFactory.ts` | `__StateMgmtFactoryImpl` 工厂实现 |
| 6 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/backingValue.ts` | `DecoratorBackingValue` 值域 |
| 7 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeSingleton.ts` | 相位常量与依赖记录判定 |
| 8 | 编译产物样本 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginState.ts:122-160` | UIPlugin 降级形态（`_backing_stateA` + `makeState` 工厂调用） |
| 9 | 单元测试 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginState.ts` | @State 创建/watch/fireChange 计数回归 |

---

## 用户故事

### US-1: 工厂创建契约（编译期降级 → 运行时实例）

**作为** 静态前端框架开发者
**我想要** UIPlugin 编译产物对每个 V1 装饰变量生成统一的工厂调用形态
**以便** 装饰变量实例的创建、宿主注册与值校验行为确定可预期

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-1.1 | WHEN 编译器（UIPlugin）处理 `@State`/`@Prop`/`@PropRef`/`@Link`/`@Provide`/`@Consume`/`@ObjectLink` 装饰的成员 THEN 产物生成 `__backing_<var>` 形式的字段初始化，经 `STATE_MGMT_FACTORY.makeXxx(owner, varName, ...)` 创建对应 `IDecoratedV1Variable` 实现类实例（样本见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginState.ts:148-155`） | 正常 |
| AC-1.2 | WHEN 装饰变量实例构造完成 THEN 基类构造器调用 `registerToOwningView()`，经 `owningComponent.__registerStateVariables__Internal(this)` 登记到宿主组件状态变量注册表（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:116-118`） | 正常 |
| AC-1.3 | WHEN `@State`/`@PropRef`/`@Provide` 工厂路径或 `set`/`resetOnReuse` 收到函数类型的值 THEN `checkValueIsNotFunction` 抛出 TypeError（错误消息含组件名、装饰器名、变量名与 'not function' 校验说明，`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:307-324`） | 异常 |
| AC-1.4 | WHEN `makeLink` 收到 11 种受支持源类型（State/Prop/PropRef/Link/ObjectLink/Provide/Consume/StorageLink/LocalStorageLink/StoragePropRef/LocalStoragePropRef）之外的源 THEN 抛出 Error `'inValid Link source'`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateMgmtFactory.ts:269`） | 异常 |
| AC-1.5 | WHEN 工厂创建 `@State`/`@Prop`/`@PropRef`/`@Provide`/`@ObjectLink` 变量且初始值为对象 THEN 初始值统一经 `uiUtils.makeV1Observed` 包装（浅观测路径）；初始值为动态前端对象（`isDynamicObject`）时改走 `getObservedObject` + `mkInteropDecoratorValue` 互操作值域（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateMgmtFactory.ts:148-173`） | 正常 |

### US-2: BackingValue 值域与依赖元数据

**作为** 静态前端框架开发者
**我想要** @State/@Provide/@ObjectLink 的值域行为（读写、静默写、无校验写）与依赖元数据的挂接方式确定
**以便** 具体装饰器规格（Feat-02/04/05）可在此基线上引用统一语义

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-2.1 | WHEN `DecoratorBackingValue` 构造 THEN 经 `FactoryInternal.mkMutableStateMeta(propertyName, this)` 创建依赖元数据（BackingValue 自身作为 wildcard LSV 反目标以 WeakRef 捕获），值存私有字段（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/backingValue.ts:31-38`） | 正常 |
| AC-2.2 | WHEN `get(shouldAddRef)` 以 true 调用 THEN 执行 `metaDependency_.addRef()` 记录依赖后返回当前值；false 时直接返回值（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/backingValue.ts:43-48`） | 正常 |
| AC-2.3 | WHEN `set(newValue)` 且值严格不等（!==）且通过 `isValueValid` 校验 THEN 写入值、`fireChange()` 通知并返回 true；值相等或校验失败返回 false 不通知（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/backingValue.ts:50-63`） | 正常 |
| AC-2.4 | WHEN `setSilently(newValue)` 调用 THEN 仅校验并写入值，不 fireChange（源值域更新语义，`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/backingValue.ts:64-68`）；WHEN `setNoCheck(newValue)` 调用 THEN 无 !== 判定直接写入并 fireChange（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/backingValue.ts:69-73`） | 边界 |

### US-3: 源订阅与冻结挂起

**作为** 静态前端框架开发者
**我想要** 下游装饰变量（@Link/@Consume）对上游源的订阅与冻结组件的 watch 挂起语义确定
**以便** 跨变量同步（Feat-03/04）与 @Watch（Feat-06）复用同一通道且无泄漏

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-3.1 | WHEN `registerWatchToSource(watchOwner)` 被调用 THEN 为源变量注册以 `WeakRef(watchOwner)` 捕获的 watch 闭包：源 fireChange 时执行 `watchOwner.execWatchFuncs()`；watchOwner 已被 GC 时闭包就地从 `_watchFuncs` 移除自身（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:287-305`） | 正常 |
| AC-3.2 | WHEN `execWatchFuncs` 执行且宿主组件存在但 `__isViewActive__Internal()` 为 false THEN 经 `StateUpdateLoop.addFreezeTask(peerId, watchId)` 挂起，组件激活时由 `consumeFreezeTasks` 补执行；宿主激活时立即遍历 `_watchFuncs` 执行（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:273-285`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateUpdateLoop.ts:46-57`） | 边界 |

### US-4: 相位门控与生命周期清理

**作为** 静态前端框架开发者
**我想要** 渲染相位常量、依赖记录相位分支与装饰变量删除清理行为固化
**以便** 依赖记录只在渲染期发生且变量销毁不残留注册

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-4.1 | WHEN 渲染期读取装饰变量值 THEN `shouldAddRef()` 以 `OBSERVE.renderingComponent > 0` 判定（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:96-98`）；`ObserveSingleton.shouldAddRef(renderId)` 在 V1 相位（=1）额外要求宿主 renderId 与当前 renderingId 一致，V2 相位（≥2）恒记录（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeSingleton.ts:118-123`） | 正常 |
| AC-4.2 | WHEN `MutableStateMeta.addRef` 在相位 ≤ RenderingComponent(0) 且未启用动态兼容 hook 时调用 THEN 直接返回不记录依赖；相位 ≥ RenderingMonitor(3) 时走 `bindingRefs_` WeakRef 双向绑定；组件相位（1~2）读取引擎 MutableState 值注册 IncrementalNode 依赖（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts:132-153`） | 边界 |
| AC-4.3 | WHEN `MutableStateMeta.fireChange` 在 @Computed 求值期（相位 = 4）被触发 THEN 抛出运行时异常 `'Attempt to modify state variables from @Computed function'`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts:155-159`） | 异常 |
| AC-4.4 | WHEN 装饰变量 `aboutToBeDeletedInternal()` 被调用 THEN 基类清理 `owningComponent_` 引用；V1 基类额外清空 `_watchFuncs` 全部 WatchFunc 并从 `WatchFunc.watchId2WatchFunc` 静态映射移除（含 `onObservedObjectChangeExecWatchFuncs_`），各派生类覆写补充解除观测对象注册（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:110-114`、`:186-198`） | 恢复 |
| AC-4.5 | WHEN 装饰变量初始化/值变更/删除触及观测对象 THEN 经 `registerToObservedObject`/`unregisterFromObservedObject`/`updateObservedObjectRegistration` 维护 `ObservedObjectRegistry` 双向簿记（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:125-152`） | 正常 |

---

## 验收追溯

| AC编号 | 关联规则 | 关联 Task | 验证方式 | 证据 |
|--------|----------|----------|----------|------|
| AC-1.1 | R-1 | 已有实现补录 | 单元测试（Panda SDK） | 见验证映射 VM-1 |
| AC-1.2 | R-2 | 已有实现补录 | 代码走查 | 见验证映射 VM-2 |
| AC-1.3 | R-3 | 已有实现补录 | 单元测试（异常路径） | 见验证映射 VM-3 |
| AC-1.4 | R-4 | 已有实现补录 | 单元测试（异常路径） | 见验证映射 VM-3 |
| AC-1.5 | R-5 | 已有实现补录 | 代码走查 | 见验证映射 VM-2 |
| AC-2.1 | R-6 | 已有实现补录 | 代码走查 | 见验证映射 VM-4 |
| AC-2.2 | R-7 | 已有实现补录 | 单元测试（addRef 计数） | 见验证映射 VM-4 |
| AC-2.3 | R-8 | 已有实现补录 | 单元测试（fireChange 计数） | 见验证映射 VM-5 |
| AC-2.4 | R-9 | 已有实现补录 | 单元测试 + 代码走查 | 见验证映射 VM-5 |
| AC-3.1 | R-10 | 已有实现补录 | 代码走查 | 见验证映射 VM-6 |
| AC-3.2 | R-11 | 已有实现补录 | 代码走查 | 见验证映射 VM-6 |
| AC-4.1 | R-12 | 已有实现补录 | 单元测试（相位/renderId 匹配） | 见验证映射 VM-7 |
| AC-4.2 | R-13 | 已有实现补录 | 单元测试（addRef 计数） | 见验证映射 VM-7 |
| AC-4.3 | R-14 | 已有实现补录 | 单元测试（异常路径） | 见验证映射 VM-3 |
| AC-4.4 | R-15 | 已有实现补录 | 代码走查 | 见验证映射 VM-6 |
| AC-4.5 | R-16 | 已有实现补录 | 代码走查 | 见验证映射 VM-6 |

---

## 规则定义

> 类型标签：**行为**（正常路径下的系统行为）、**边界**（输入/状态的临界点）、**异常**（非法输入或异常状态的处理）、**恢复**（系统异常后的恢复策略）。

| 规则ID | 类型 | 触发条件 | 预期行为 | 边界/约束 | 关联AC |
|--------|------|----------|----------|-----------|--------|
| R-1 | 行为 | UIPlugin 编译 V1 装饰变量 | 生成 `__backing_<var>` 字段 + `STATE_MGMT_FACTORY.makeXxx(owner, varName, ...)` 工厂调用，运行时创建对应 `IDecoratedV1Variable` 实例（降级形态样本 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginState.ts:148-155`） | 工厂实例类型由装饰器种类唯一决定；编译产物形态不在本仓（编译器实现） | AC-1.1 |
| R-2 | 行为 | 装饰变量实例构造 | `registerToOwningView()` 经 `owningComponent.__registerStateVariables__Internal(this)` 登记（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:116-118`；宿主方法 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets:285`） | owningComponent 为 undefined（makeStaticLocal 等无宿主场景）时跳过注册 | AC-1.2 |
| R-3 | 异常 | 装饰变量收到函数类型值 | `checkValueIsNotFunction` 抛 TypeError，消息含组件名/装饰器/变量名（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:307-324`） | JSON.stringify 序列化失败（循环引用）时 try/catch 吞掉附加信息仍抛出 | AC-1.3 |
| R-4 | 异常 | `makeLink` 源类型不在 11 种受支持类型内 | 抛 Error `'inValid Link source'`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateMgmtFactory.ts:269`） | 11 种类型经 `StateMgmtTool.isIXxxDecoratedVariable` 运行时类型守卫逐一判定；LocalStoragePropRef 走 instanceof 判定（:261） | AC-1.4 |
| R-5 | 行为 | 工厂创建对象型初始值的装饰变量 | `uiUtils.makeV1Observed` 浅观测包装（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateMgmtFactory.ts:154`、`:163`、`:172`、`:488`、`:503`）；动态前端对象（isDynamicObject）走 `getObservedObject` + `mkInteropDecoratorValue`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorState.ts:52-57`） | 互操作值域的完整契约归 07-02-14 | AC-1.5 |
| R-6 | 行为 | DecoratorBackingValue 构造 | `FactoryInternal.mkMutableStateMeta(propertyName, this)` 创建 meta（BackingValue 自身为 wildcard LSV 反目标，WeakRef 捕获）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/backingValue.ts:31-38`） | 反目标语义：无用户 lambda 返回 BackingValue，防通配 Monitor 幻影回调 | AC-2.1 |
| R-7 | 行为 | BackingValue.get(shouldAddRef=true) | `metaDependency_.addRef()` 记录依赖后返回值（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/backingValue.ts:43-48`） | addRef 相位分支语义见 R-13 | AC-2.2 |
| R-8 | 行为 | BackingValue.set(newValue) | 严格 !== 且 isValueValid 通过：写值 + fireChange + 返回 true；否则返回 false（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/backingValue.ts:50-63`） | isValueValid 基线恒 true（派生类可覆写校验） | AC-2.3 |
| R-9 | 边界 | setSilently / setNoCheck | setSilently 仅写值不通知（@Prop 源值域更新用）；setNoCheck 无判定写入并 fireChange（装饰变量 set 主路径用）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/backingValue.ts:64-73`） | setNoCheck 的 !== 判定由调用方（装饰变量 set）先行完成 | AC-2.4 |
| R-10 | 行为 | registerWatchToSource(watchOwner) | 创建 WeakRef 捕获的 watch 闭包注册到源 `_watchFuncs`：源变更执行 `watchOwner.execWatchFuncs()`；watchOwner GC 后闭包移除自身（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:287-305`） | 入参非 DecoratedV1VariableBase 抛 SyntaxError('syntax error')（:288-290） | AC-3.1 |
| R-11 | 边界 | execWatchFuncs 在宿主组件非激活态执行 | `StateUpdateLoop.addFreezeTask(getUniqueId(), watchId)` 挂起，激活时 `consumeFreezeTasks(peerId)` 补执行（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:273-285`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateUpdateLoop.ts:32-57`） | 复用清理 `clearFreezeTaskWhenReuse`（:58-60）归 07-03-07 复用规格承接 | AC-3.2 |
| R-12 | 行为 | 渲染期读取装饰变量 | 基类 `shouldAddRef()` 以 `OBSERVE.renderingComponent > 0` 判定；`ObserveSingleton.shouldAddRef` V1 相位要求 renderId === renderingId（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:96-98`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeSingleton.ts:118-123`） | 相位常量 -1~5 定义 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeSingleton.ts:37-43` | AC-4.1 |
| R-13 | 边界 | MutableStateMeta.addRef 相位分支 | ≤0 且无动态兼容 hook：直接返回；≥3：bindingRefs_ WeakRef 双向绑定；1~2：读取引擎 MutableState 值注册 IncrementalNode（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts:132-153`） | hasFired 在 addRef 时复位（:147-149） | AC-4.2 |
| R-14 | 异常 | @Computed 求值期（相位=4）触发 fireChange | 抛 `'Attempt to modify state variables from @Computed function'` 运行时异常（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts:155-159`） | 运行时 Error，非错误码 | AC-4.3 |
| R-15 | 恢复 | 装饰变量删除（aboutToBeDeletedInternal） | 基类清 owningComponent_；V1 基类清空 _watchFuncs 并从 watchId2WatchFunc 移除；派生类覆写解除观测对象注册（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:110-114`、`:186-198`） | WatchFunc 静态映射的 GC 兜底见 Feat-06 R 规则 | AC-4.4 |
| R-16 | 行为 | 装饰变量值触及观测对象 | register/unregister/update 三入口维护 ObservedObjectRegistry 簿记（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:125-152`） | 注册项类型/DFX 语义归 07-02-09 观测对象域承接 | AC-4.5 |

---

## 验证映射

| 编号 | 对应规格项 | 验证方式 | 验证重点 |
|------|------------|----------|----------|
| VM-1 | R-1 / AC-1.1 | 单元测试（Panda SDK） | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginState.ts:122-160`（EntryComponent 降级形态：`_backing_stateA` 字段 + `makeState<ClassA>` 工厂调用 + watchFunc 注册），经 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/Makefile:143-163` make 链路运行 |
| VM-2 | R-2、R-5 / AC-1.2、AC-1.5 | 代码走查 | `decoratorBase.ts:116-118` 注册链路走查至 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets:285`；`stateMgmtFactory.ts:148-173` makeV1Observed 包装与 isDynamicObject 互操作分支走查 |
| VM-3 | R-3、R-4、R-14 / AC-1.3、AC-1.4、AC-4.3 | 单元测试（异常路径）+ 代码走查 | `decoratorBase.ts:307-324`（函数值 TypeError）、`stateMgmtFactory.ts:269`（inValid Link source）、`mutableStateMeta.ts:155-159`（@Computed 写异常）；现无专用 ut，规划于测试补录任务新增 |
| VM-4 | R-6、R-7 / AC-2.1、AC-2.2 | 单元测试（addRef 计数）+ 代码走查 | `backingValue.ts:31-48` meta 挂接与 get(addRef) 分支；`uipluginState.ts:187-233` StateTracker fireChange/addRef 计数佐证 |
| VM-5 | R-8、R-9 / AC-2.3、AC-2.4 | 单元测试（fireChange 计数） | `uipluginState.ts:233`（'Assign to: FireChange, expect 1'）覆盖 set→fireChange 主路径；setSilently/setNoCheck 分支走查 `backingValue.ts:64-73` |
| VM-6 | R-10、R-11、R-15、R-16 / AC-3.1、AC-3.2、AC-4.4、AC-4.5 | 代码走查 | `decoratorBase.ts:287-305` 弱引用订阅闭包、`:273-285` 冻结挂起、`:110-114`/`:186-198` 删除清理、`:125-152` 观测对象簿记；冻结补执行链路 `stateUpdateLoop.ts:46-57` |
| VM-7 | R-12、R-13 / AC-4.1、AC-4.2 | 单元测试（相位/renderId 匹配） | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginObservedObject3.ts:429-480`（V1 renderId 匹配与 V2 全局记录计数用例）；相位常量走查 `observeSingleton.ts:37-43` |

---

## API 变更分析

### 新增 API

| API 名称 | 开放范围 | 入参概要 | 返回值 | 错误码范围 | 功能描述 | 关联 AC |
|----------|----------|----------|--------|------------|----------|---------|
| `STATE_MGMT_FACTORY` | Public（ArkTS 常量契约，@kit ArkUI） | 无（常量） | `IStateMgmtFactory` 单例 | N/A | 装饰变量实例工厂：UIPlugin 编译产物经其 `makeXxx` 方法创建各装饰变量实现（`@since 23 static`，`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1136`） | AC-1.1、AC-1.4 |
| `IStateMgmtFactory`（makeState/makePropRef/makeLink/makeProvide/makeConsume/makeObjectLink 等工厂方法族） | Public（ArkTS 接口契约，@kit ArkUI） | owner/varName/initValue 或 source/provideAlias 等 | 对应 `IXxxDecoratedVariable<T>` 实例 | N/A（非法 Link 源抛运行时 Error） | 装饰变量创建工厂契约（`@since 23 static`，`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1145-1528`） | AC-1.1、AC-1.4、AC-1.5 |
| `IDecoratedV1Variable.registerWatchToSource` | Public（ArkTS 接口契约，@kit ArkUI） | `decoratedVar: IDecoratedV1Variable<T>` | void | N/A | 向源变量注册本变量的 watch 订阅（`@since 23 static`，`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:656-667`） | AC-3.1 |
| `IObserve`/`OBSERVE`（renderingComponent/renderingId/shouldAddRef） | Public（ArkTS 常量契约，@kit ArkUI） | `shouldAddRef(iObjectsRenderId: RenderIdType)` | boolean | N/A | 渲染相位与依赖记录判定单例（`@since 23 static`，`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1040-1079`） | AC-4.1 |

> `DecoratorBackingValue`、`FactoryInternal`（mkDecoratorValue/mkMutableStateMeta/mkInteropDecoratorValue）、`StateUpdateLoop` 为仓内运行时契约，公共 SDK 未声明，以仓内声明为准（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/backingValue.ts:26`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/iFactoryInternal.ts:28-44`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateUpdateLoop.ts:20`）。

### 变更/废弃 API

| API 名称 | 变更类型 | 影响场景 | 迁移指引 | 关联 AC |
|----------|----------|----------|----------|---------|
| 无 | 无 | 本特性为已有实现补录，未变更或废弃既有 API | N/A | N/A |

---

## 接口规格

### 接口定义

**[ArkTS 常量] STATE_MGMT_FACTORY**

| 属性 | 值 |
|------|-----|
| 函数签名 | `export declare const STATE_MGMT_FACTORY: IStateMgmtFactory` |
| 返回值 | `IStateMgmtFactory` — 工厂单例（实现 `__StateMgmtFactoryImpl`，`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateMgmtFactory.ts:82`） |
| 开放范围 | Public（ArkTS 契约，@kit ArkUI；声明见 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1136`） |
| 错误码 | N/A（makeLink 非法源抛运行时 Error） |
| 关联 AC | AC-1.1、AC-1.4、AC-1.5 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| （常量） | — | — | — | 单例；UIPlugin 产物与运行时代码共用同一实例 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | makeState(owner, varName, initValue, watchFunc?) | 创建 `StateDecoratedVariable`（初始值经 makeV1Observed 包装） | AC-1.1、AC-1.5 |
| 2 | makeLink(owner, varName, source, watchFunc?) 且 source 为 11 种受支持类型 | 按 `StateMgmtTool` 类型守卫分发到 makeLinkOnXxx，创建 `LinkDecoratedVariable` 并注册源 watch | AC-1.1 |
| 3 | makeLink 的 source 为其余任意值 | 抛 Error 'inValid Link source' | AC-1.4 |
| 4 | makeProvide/makeConsume/makeObjectLink | 创建对应装饰变量实例（详见 Feat-04/05） | AC-1.1 |

**[ArkTS 接口] IDecoratedV1Variable.registerWatchToSource**

| 属性 | 值 |
|------|-----|
| 函数签名 | `registerWatchToSource(decoratedVar: IDecoratedV1Variable<T>): void`（SDK 契约）；实现返回 WatchIdType（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:287-305`） |
| 返回值 | void（SDK 契约）；仓内实现返回 watchId 供 resetOnReuse 解绑 |
| 开放范围 | Public（ArkTS 契约；声明见 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:656-667`） |
| 错误码 | N/A（入参非 DecoratedV1VariableBase 抛 SyntaxError） |
| 关联 AC | AC-3.1 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| decoratedVar | IDecoratedV1Variable&lt;T&gt; | 是 | 无 | 须为 DecoratedV1VariableBase 派生实例，否则抛 SyntaxError('syntax error') |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | 下游变量（@Link/@Consume）构造时调用 | 源 `_watchFuncs` 注册弱引用闭包，源变更执行下游 execWatchFuncs | AC-3.1 |
| 2 | 源变更时下游已 GC | 闭包就地从源 _watchFuncs 移除自身 | AC-3.1 |

**[仓内运行时] DecoratorBackingValue.get/set/setSilently/setNoCheck**

| 属性 | 值 |
|------|-----|
| 函数签名 | `get(shouldAddRef: boolean): T`；`set(newValue: T): boolean`；`setSilently(newValue: T): void`；`setNoCheck(newValue: T): void` |
| 返回值 | T / boolean（set 返回是否实际写入并通知）/ void |
| 开放范围 | InnerApi（仓内运行时契约；`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/backingValue.ts:26-92`） |
| 错误码 | N/A |
| 关联 AC | AC-2.2、AC-2.3、AC-2.4 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| shouldAddRef | boolean | 是 | 无 | true 时渲染期依赖记录 |
| newValue | T | 是 | 无 | set 走 !== + isValueValid 判定；setNoCheck 绕过判定 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | get(true) 在渲染相位 | addRef 后返回值 | AC-2.2 |
| 2 | set 值不等且校验通过 | 写入 + fireChange + 返回 true | AC-2.3 |
| 3 | set 值相等 | 返回 false 不通知 | AC-2.3 |
| 4 | setSilently | 仅写值（源值域更新） | AC-2.4 |
| 5 | setNoCheck | 无判定写入 + fireChange | AC-2.4 |

---

## 兼容性声明

- **已有 API 行为变更:** 否。本特性为已有实现补录，无既有 API 行为变化。
- **配置文件格式变更:** 否。
- **数据存储格式变更:** 否。装饰变量与元数据为运行时内存结构，不持久化。
- **最低支持版本:** 静态范式 API 23（`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1136`、`:1145`、`:656`、`:1040` 均标注 `@since 23 static`）；`IStateDecoratedVariable`/`IPropRefDecoratedVariable`/`ILinkDecoratedVariable`/`IProvideDecoratedVariable`/`IConsumeDecoratedVariable`/`IObjectLinkDecoratedVariable` 的 `resetOnReuse` 方法 `@since 26.0.0 static`（`:754-756` 等）。
- **API 版本号策略:** 工厂与接口族按静态范式标注 `@since 23 static`；复用重置族按 `@since 26.0.0 static` 标注。
- **与动态前端（07-02-01）的范式差异:** 动态侧为 `ObservedPropertyPU`/`SynchedPropertyXxxPU` 属性包装对象 + elmtId 依赖追踪；静态侧为装饰变量 + BackingValue 元数据 + `STATE_MGMT_FACTORY` 工厂分发。两端源码语义对齐，实现通道独立；跨前端对象互操作经 07-02-14 契约承接。
- **公共 SDK 未声明的仓内契约:** `DecoratorBackingValue`、`FactoryInternal`、`StateUpdateLoop` 为公共 SDK 未声明的仓内运行时 API，以仓内声明为准（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/backingValue.ts:26`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/iFactoryInternal.ts:28-44`）。

---

## 架构约束

| 关键约束 | 约束说明 | 影响 AC |
|----------|----------|---------|
| 装饰变量+元数据范式 | @State/@Provide/@ObjectLink 值存 DecoratorBackingValue；@Link 无自有 meta（读写穿透源）；@Consume 无 backing（代理 @Provide） | AC-1.1、AC-2.1 |
| 工厂单一入口 | 所有 V1 装饰变量实例经 `STATE_MGMT_FACTORY.makeXxx` 创建；makeLink 按 11 种源类型分发 | AC-1.1、AC-1.4 |
| 相位门控 | 依赖记录仅在渲染相位发生（renderingComponent > 0），V1 相位要求 renderId 一致 | AC-4.1、AC-4.2 |
| 弱引用生命周期 | 源订阅闭包与 WatchFunc 静态映射均以 WeakRef/FinalizationRegistry 管理，无强引用泄漏 | AC-3.1、AC-4.4 |
| 值校验前置 | 函数值校验在工厂构造与 set/resetOnReuse 路径统一执行 | AC-1.3 |
| 互操作边界 | 动态对象入静态装饰变量走 `mkInteropDecoratorValue` 值域；完整互操作契约归 07-02-14 | AC-1.5 |

---

## 非功能性需求

| 类型 | 指标/阈值 | 验证方式 | 证据 |
|------|-----------|----------|------|
| 性能 | 非渲染期 addRef 零开销返回；工厂 makeV1Observed 仅浅包装（无递归深拷贝） | 代码走查 + 单元测试计数 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts:133-137`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/uiUtilsImpl.ts:147-165` |
| 内存 | 源订阅闭包弱引用捕获；WatchFunc 经 watchId2WatchFunc(ConcurrentHashMap<WeakRef>) + FinalizationRegistry 自动回收 | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:292`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorWatch.ts:20-31` |
| 可靠性 | 装饰变量删除清理链完整（owningComponent/watch/观测对象注册），防残留注册 | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:110-114`、`:186-198` |
| 可观测性 | get/set/update 触发 StateMgmtDFX.functionTrace（enableDebug 开关）；getTraceInfo 含 varName/组件/shouldAddRef/相位 | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:84-94` |
| 可测试性 | Panda SDK make 链路运行 uipluginState 系列回归；StateTracker 计数器验证 addRef/fireChange 次数 | 单元测试 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/Makefile:143-163`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginState.ts:233` |

---

## 多设备适配声明

| 设备类型 | 行为差异 | 规格/约束 | 验证方式 | 证据 |
|----------|----------|-----------|----------|------|
| 手机 | 基准形态 | 工厂与基类行为与设备形态无关 | 公共用例 | 无 |
| 平板 | 无行为差异 | 与手机共用同一链路与契约 | 公共用例 | 无 |
| 折叠屏 | 无行为差异 | 相位与依赖记录不随折叠态变化 | 公共用例 | 无 |

---

## 全局特性影响

| 特性 | 适用？ | 结论 | 关联场景 |
|------|--------|------|----------|
| 无障碍 | 否 | 装饰变量基类不参与无障碍树构建 | N/A |
| 大字体 | 否 | 核心机制与字体缩放无关 | N/A |
| 深色模式 | 否 | 核心机制与深浅色模式无关 | N/A |
| 多窗口/分屏 | 否 | 相位由组件 build 驱动，与窗口数量无关 | N/A |
| 多用户 | 否 | 工厂与基类为应用进程内结构 | N/A |
| 版本升级 | 是 | 静态范式自 API 23 提供工厂契约；resetOnReuse 族 API 26.0.0 起 | AC-1.1 |
| 生态兼容 | 是 | 与动态前端 V1（07-02-01）语义对齐、通道独立；互操作经 07-02-14 | AC-1.5 |

---

## Spec 自审清单

- [x] 全文未出现任何占位符标记
- [x] 所有 AC 使用 WHEN/THEN 格式，可独立测试
- [x] 范围边界明确（核心机制与工厂归本特性；具体装饰器行为归 Feat-02~06）
- [x] 无语义模糊表述
- [x] AC 与规则表交叉一致（每个 AC 至少关联一条规则，每条规则至少关联一个 AC）
- [x] 规则表每条通过 5 项质量检查

---

## context-references

```yaml
context-queries:
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "arkoala stateManagement DecoratedV1VariableBase registerWatchToSource weak ref watch closure"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "STATE_MGMT_FACTORY makeLink source type dispatch StateMgmtTool isIStateDecoratedVariable"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "DecoratorBackingValue mkMutableStateMeta setSilently setNoCheck fireChange"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "ObserveSingleton renderingComponent phase constants addFreezeTask consumeFreezeTasks"
```

**关键文档：**

- `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1130-1528`：STATE_MGMT_FACTORY 与 IStateMgmtFactory 工厂契约。
- `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:631-717`：装饰变量接口族。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts`：装饰变量基类全量实现。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateMgmtFactory.ts`：工厂实现与 makeLink 分发。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/backingValue.ts`：值域实现。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginState.ts`：降级形态与计数回归。
