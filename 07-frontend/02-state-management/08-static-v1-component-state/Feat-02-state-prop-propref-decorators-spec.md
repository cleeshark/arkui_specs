# 特性规格

> Func-07-02-08-Feat-02 @State/@Prop/@PropRef 组件内与父子单向同步：固化静态前端 V1 组件内状态变量与父子单向同步装饰器的行为契约——`@State`（本地值域 + 可从父初始化 + 本地 set 通知链 + `mkLink`/`mkProp` 派生工厂）、`@PropRef`（可变引用双向可见 + `isForceRender` 属性级强刷 + `__getCanUpdateStateVars__Internal` 更新门控）、`@Prop`（深拷贝单向同步 + 双值域（sourceValue/localValue）+ `StateUpdateLoop` 延迟更新 + `updateForStorage` 立即执行变体）。注意：`@Prop` 为仓内运行时契约（动态范式公共装饰器在静态 SDK 未声明），`@State`/`@PropRef` 为公共静态契约（`@since 23 static`）。

## 概述

| 属性 | 值 |
|------|-----|
| 特性名称 | @State/@Prop/@PropRef 组件内与父子单向同步 |
| 特性编号 | Func-07-02-08-Feat-02 |
| 所属 Epic | 无（已有实现补录） |
| 优先级 | P0 |
| 目标版本 | 静态范式 API 23 起（`@since 23 static`）；`resetOnReuse` `@since 26.0.0 static` |
| SIG 归属 | ArkUI SIG |
| 状态 | Baselined |
| 复杂度 | 标准 |

本特性覆盖静态前端 V1 组件内与父子单向同步的三类装饰变量：`@State` 持有本地值（`DecoratorBackingValue`），可从父组件初始化但从不被父更新，本地 set 触发通知链；`@PropRef` 持有可变引用（值修改对父可见，与 @Prop 的深拷贝隔离相反），对象属性级变更经 `needForceUpdateFunc` 订阅触发 `isForceRender` 强刷；`@Prop` 为深拷贝单向同步（本地 set 立即生效、父→子 update 经 `propDeepCopy` + `StateUpdateLoop` 延迟执行）。实现位于 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorState.ts`、`decoratorPropRef.ts`、`decoratorProp.ts`；SDK 公共声明 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:45-46`（@State）、`:59-60`（@PropRef）。

---

## 本次变更范围（Delta）

本规格为已有实现补录：将已合入主线的静态 V1 组件内/单向同步装饰变量行为固化为可追溯的验收规格。

| 类型 | 内容 | 说明 |
|------|------|------|
| ADDED | `@State` 公共声明与 `StateDecoratedVariable` 行为 | get/set 通知链、互操作分支、mkLink/mkProp 派生，见 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:45-46`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorState.ts:45-208` |
| ADDED | `@PropRef` 公共声明与 `PropRefDecoratedVariable` 行为 | isForceRender 强刷、canUpdateStateVars 门控、属性变更回调注册，见 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:59-60`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorPropRef.ts:30-209` |
| ADDED | `@Prop` 仓内实现与 `PropDecoratedVariable` 行为 | 深拷贝双值域、StateUpdateLoop 延迟更新、updateForStorage 变体，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorProp.ts:60-158`（公共静态 SDK 未声明 @Prop，见兼容性声明） |
| ADDED | `resetOnReuse` 静默重置语义 | @State/@PropRef 复用重置不触发 watch（@since 26.0.0 static），见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorState.ts:179-198`、`decoratorPropRef.ts:127-146` |

---

## 输入文档

| 序号 | 文档 | 来源 | 关键内容 |
|------|------|------|----------|
| 1 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:37-60` | @State/@PropRef 装饰器声明（@since 23 static）与 @PropRef「可变引用对父可见、建议深拷贝」语义说明 |
| 2 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:739-778` | `IStateDecoratedVariable`/`IPropRefDecoratedVariable` 接口（get/set/resetOnReuse 契约） |
| 3 | 仓内声明 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decorator.ts:134`、`:273-278` | `IPropDecoratedVariable` 接口与 `makeProp` 工厂（公共 SDK 未声明的仓内契约） |
| 4 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorState.ts` | StateDecoratedVariable 全量实现 |
| 5 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorPropRef.ts` | PropRefDecoratedVariable 全量实现 |
| 6 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorProp.ts` | PropDecoratedVariable 全量实现 |
| 7 | 单元测试 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginState.ts` | @State 创建/set/watch/计数回归 |

---

## 用户故事

### US-1: @State 组件内状态

**作为** 应用开发者
**我想要** @State 变量的读取依赖记录与赋值通知行为确定
**以便** 本地状态变更可靠驱动 UI 刷新

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-1.1 | WHEN 渲染期读取 @State 变量 THEN `get()` 以 `shouldAddRef()` 门控 `backing_.get`，并对值执行 `builtinContainersAddRefAnyKey`、`selfTrack()` 与 `ObservedObjectRegistry.addV1InnerRef` 三重补充依赖记录（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorState.ts:71-81`） | 正常 |
| AC-1.2 | WHEN 对 @State 赋新值（严格 !== 旧值） THEN 依次执行：函数值校验 → makeV1Observed 包装（动态对象走互操作分支）→ `backing_.setNoCheck` 写入 → watch 注册迁移（unregister 旧值/register 新值）→ ObservedObjectRegistry 更新 → `execWatchFuncs()` → 互操作 setProxyValue 回调（若安装）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorState.ts:89-118`） | 正常 |
| AC-1.3 | WHEN 对 @State 赋与旧值严格相等的值 THEN set 直接返回，无任何通知副作用（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorState.ts:92-94`） | 边界 |
| AC-1.4 | WHEN @State 构造初始值为动态前端对象 THEN 经 `getObservedObject` 解包后以 `mkInteropDecoratorValue` 构造互操作值域；set 新动态对象同样走互操作分支并触发 setProxyValue（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorState.ts:52-57`、`:98-103`） | 边界 |
| AC-1.5 | WHEN 复用组件重置 @State（`resetOnReuse(newValue)`） THEN 值迁移与 set 相同（含互操作分支与 setProxyValue），但**不执行** `execWatchFuncs`（静默重置，@since 26.0.0 static）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorState.ts:179-198`） | 边界 |
| AC-1.6 | WHEN LocalStorage 侧需要从 @State 派生联动变量 THEN `mkLink(varName)` 创建穿透本变量的 `LinkDecoratedVariable`、`mkProp(varName)` 创建深拷贝 Prop 并返回 `{prop, watchId}`（watch 闭包弱引用捕获 prop，prop 消亡后自动从 _watchFuncs 移除）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorState.ts:124-160`） | 正常 |

### US-2: @PropRef 可变引用同步

**作为** 应用开发者
**我想要** @PropRef 变量的引用修改对父组件可见，且对象属性级变更触发强制刷新
**以便** 免深拷贝开销的同时保证嵌套属性变更不丢更新

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-2.1 | WHEN @PropRef 构造 THEN `sourceValue`（源引用）与 `localValue`（BackingValue 值域）分离存储；构造注册 `needForceUpdateFunc`（置位 isForceRender 的空 watch）到初始值（若为对象）的 `ISubscribedWatches` 通道（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorPropRef.ts:35-54`） | 正常 |
| AC-2.2 | WHEN 本地 set 新值（!==） THEN 写 localValue（动态对象走互操作分支）、watch 注册迁移、Registry 更新、`execWatchFuncs`、setProxyValue；引用相等时不动作（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorPropRef.ts:68-92`） | 正常 |
| AC-2.3 | WHEN 父→子 `update(newValue)` 调用 THEN 先经 `owningComponent.__getCanUpdateStateVars__Internal()` 门控（false 时整体忽略）；sourceValue !== newValue **或** `isForceRender` 为 true 时执行值迁移（isForceRender 复位为 false）、watch 注册迁移、StateUpdateLoop 延迟执行 localValue.set + execWatchFuncs（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorPropRef.ts:94-125`） | 正常 |
| AC-2.4 | WHEN 持有的对象发生属性级变更（对象自身 executeOnSubscribingWatches 触发） THEN 已注册的 `needForceUpdateFunc` 置位 `isForceRender = true`，使得后续 `update` 即使传入相同引用也强制执行刷新（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorPropRef.ts:45-47`、`:100-101`） | 边界 |
| AC-2.5 | WHEN 值迁移发生（set/update/resetOnReuse） THEN `unregisterCallbackForPropertyChange(旧值)` + `registerCallbackForPropertyChange(新值)` 维护属性变更订阅（对象或其 Proxy handler 实现 ISubscribedWatches 时）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorPropRef.ts:148-178`） | 正常 |

### US-3: @Prop 深拷贝单向同步

**作为** 应用开发者
**我想要** @Prop 变量的本地修改与父→子同步均为深拷贝语义
**以便** 子组件对副本的修改不影响父源数据

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-3.1 | WHEN @Prop 构造 THEN 构造器对初始值执行 `propDeepCopy` 深拷贝存入 `__localValue`，原始引用存入 `__sourceValue`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorProp.ts:65-75`） | 正常 |
| AC-3.2 | WHEN 本地 set（!==） THEN 深拷贝语义的本地写入：makeV1Observed 包装后 `__localValue.set`，set 返回 true 时执行 setProxyValue 与 execWatchFuncs；值相等不动作（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorProp.ts:88-114`） | 正常 |
| AC-3.3 | WHEN 父→子 `update(newValue)` 且 sourceValue !== newValue THEN `__sourceValue.setSilently` 静默更新源值域，并经 `StateUpdateLoop.add` 延迟执行「深拷贝 + __localValue.set + execWatchFuncs」（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorProp.ts:117-130`） | 正常 |
| AC-3.4 | WHEN LocalStorage 联动路径调用 `updateForStorage(newValue)` THEN 与 update 语义相同但**立即执行**（不经 StateUpdateLoop 延迟），深拷贝后同步写入并执行 execWatchFuncs（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorProp.ts:132-141`） | 边界 |
| AC-3.5 | WHEN @Prop/@State 变量被删除（aboutToBeDeletedInternal） THEN 解除当前值在 ObservedObjectRegistry 的注册后走基类清理（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorState.ts:200-207`） | 恢复 |

---

## 验收追溯

| AC编号 | 关联规则 | 关联 Task | 验证方式 | 证据 |
|--------|----------|----------|----------|------|
| AC-1.1 | R-1 | 已有实现补录 | 单元测试（addRef 计数） | 见验证映射 VM-1 |
| AC-1.2 | R-2 | 已有实现补录 | 单元测试（fireChange/watch 计数） | 见验证映射 VM-1 |
| AC-1.3 | R-3 | 已有实现补录 | 单元测试（幂等赋值） | 见验证映射 VM-1 |
| AC-1.4 | R-4 | 已有实现补录 | 代码走查（互操作分支） | 见验证映射 VM-2 |
| AC-1.5 | R-5 | 已有实现补录 | 代码走查 + 单元测试 | 见验证映射 VM-3 |
| AC-1.6 | R-6 | 已有实现补录 | 代码走查 | 见验证映射 VM-2 |
| AC-2.1 | R-7 | 已有实现补录 | 代码走查 | 见验证映射 VM-4 |
| AC-2.2 | R-8 | 已有实现补录 | 代码走查 | 见验证映射 VM-4 |
| AC-2.3 | R-9 | 已有实现补录 | 代码走查 | 见验证映射 VM-4 |
| AC-2.4 | R-10 | 已有实现补录 | 代码走查 + 单元测试（uipluginState 对象属性变更路径） | 见验证映射 VM-1 |
| AC-2.5 | R-11 | 已有实现补录 | 代码走查 | 见验证映射 VM-4 |
| AC-3.1 | R-12 | 已有实现补录 | 代码走查 | 见验证映射 VM-5 |
| AC-3.2 | R-13 | 已有实现补录 | 代码走查 | 见验证映射 VM-5 |
| AC-3.3 | R-14 | 已有实现补录 | 代码走查 | 见验证映射 VM-5 |
| AC-3.4 | R-15 | 已有实现补录 | 代码走查 | 见验证映射 VM-5 |
| AC-3.5 | R-16 | 已有实现补录 | 代码走查 | 见验证映射 VM-2 |

---

## 规则定义

> 类型标签：**行为**（正常路径下的系统行为）、**边界**（输入/状态的临界点）、**异常**（非法输入或异常状态的处理）、**恢复**（系统异常后的恢复策略）。

| 规则ID | 类型 | 触发条件 | 预期行为 | 边界/约束 | 关联AC |
|--------|------|----------|----------|-----------|--------|
| R-1 | 行为 | 渲染期读取 @State | `get()` 三重依赖记录：backing_.get(shouldAddRef) + builtinContainersAddRefAnyKey + selfTrack + addV1InnerRef（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorState.ts:71-81`） | builtinContainersAddRefAnyKey 针对内置观测容器（Wrapped*）通配 key；addV1InnerRef 维护 Registry 内部引用计数 | AC-1.1 |
| R-2 | 行为 | @State set（!==） | 校验→包装→写值→watch 迁移→Registry 更新→execWatchFuncs→setProxyValue 全链执行（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorState.ts:89-118`） | rawGet 提供无依赖记录读取（:83-87） | AC-1.2 |
| R-3 | 边界 | @State set 值相等 | 直接返回不通知（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorState.ts:92-94`） | 比较语义为 ===；NaN 赋 NaN 视为不等仍通知 | AC-1.3 |
| R-4 | 边界 | @State 触及动态前端对象 | 构造/set 走 getObservedObject + mkInteropDecoratorValue/setProxyValue 互操作通道（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorState.ts:52-57`、`:98-103`） | 完整互操作契约归 07-02-14 | AC-1.4 |
| R-5 | 边界 | resetOnReuse 重置 @State | 值迁移同 set（含互操作/setProxyValue）但静默不执行 watch（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorState.ts:179-198`） | `@since 26.0.0 static`；与 GlobalReusePool 联动语义归 07-03-07 | AC-1.5 |
| R-6 | 行为 | mkLink/mkProp 派生 | mkLink 创建穿透本变量的 Link（sourceGet/sourceSet 闭包）；mkProp 深拷贝创建 Prop + 弱引用 watch（prop 消亡自动解绑）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorState.ts:124-160`） | 消费方为 LocalStorage（07-02-10） | AC-1.6 |
| R-7 | 行为 | @PropRef 构造 | sourceValue/localValue 双域分离；对象初始值注册 needForceUpdateFunc 与观测对象簿记（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorPropRef.ts:35-54`） | 动态对象走互操作值域（mkInteropDecoratorValue） | AC-2.1 |
| R-8 | 行为 | @PropRef 本地 set | !== 时写 localValue（互操作分支）+ watch 迁移 + Registry 更新 + execWatchFuncs + setProxyValue（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorPropRef.ts:68-92`） | fireChange 转发 localValue.fireChange（:192-199） | AC-2.2 |
| R-9 | 行为 | @PropRef 父→子 update | `__getCanUpdateStateVars__Internal()` false 时整体忽略；sourceValue !== newValue 或 isForceRender 时迁移 + StateUpdateLoop 延迟写入（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorPropRef.ts:94-125`） | isForceRender 消费后复位 false；延迟执行使赋值与刷新解耦 | AC-2.3 |
| R-10 | 边界 | 持有对象属性级变更 | needForceUpdateFunc 置位 isForceRender，相同引用的 update 也强制刷新（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorPropRef.ts:45-47`、`:100-101`） | 该机制是 @PropRef 免深拷贝仍不丢更新的补偿路径 | AC-2.4 |
| R-11 | 行为 | 值迁移（set/update/resetOnReuse） | register/unregisterCallbackForPropertyChange 维护对象属性变更订阅（值或其 Proxy handler 实现 ISubscribedWatches）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorPropRef.ts:148-178`） | 非对象值跳过 | AC-2.5 |
| R-12 | 行为 | @Prop 构造 | propDeepCopy 深拷贝存 __localValue；原始引用存 __sourceValue；初始值注册 watch（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorProp.ts:53-75`） | propDeepCopy 对 @Observed+@Track 对象按 @Track 属性生成 addRef（注释 :54-57） | AC-3.1 |
| R-13 | 行为 | @Prop 本地 set | !== 时 makeV1Observed 包装写 __localValue，set 成功触发 setProxyValue 与 execWatchFuncs（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorProp.ts:88-114`） | set 返回 false（值相等/校验失败）时不触发通知 | AC-3.2 |
| R-14 | 行为 | @Prop 父→子 update | sourceValue 静默更新 + StateUpdateLoop.add 延迟「深拷贝+写入+watch」（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorProp.ts:117-130`） | StateUpdateLoop.syncMode 为 true 时回调同步执行（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateUpdateLoop.ts:25-31`） | AC-3.3 |
| R-15 | 边界 | updateForStorage（LocalStorage 联动变体） | 与 update 同语义但立即执行深拷贝写入（无延迟队列）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorProp.ts:132-141`） | 消费方为 mkProp 派生的存储联动 Prop（07-02-10） | AC-3.4 |
| R-16 | 恢复 | @State/@PropRef 变量删除 | aboutToBeDeletedInternal 解除当前值 Registry 注册后走基类清理（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorState.ts:200-207`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorPropRef.ts:201-208`） | @Prop 未覆写删除清理（无 Registry 注册簿记） | AC-3.5 |

---

## 验证映射

| 编号 | 对应规格项 | 验证方式 | 验证重点 |
|------|------------|----------|----------|
| VM-1 | R-1、R-2、R-3、R-10 / AC-1.1、AC-1.2、AC-1.3、AC-2.4 | 单元测试（Panda SDK） | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginState.ts:223-243`（Assign to fireChange/watch 计数、@Observed 属性变更触发 @Watch 的对象属性路径），经 `tests/Makefile:143-163` 运行 |
| VM-2 | R-4、R-6、R-16 / AC-1.4、AC-1.6、AC-3.5 | 代码走查 | `decoratorState.ts:52-57`、`:98-103`（互操作分支）、`:124-160`（mkLink/mkProp 派生）、`:200-207`（删除清理） |
| VM-3 | R-5 / AC-1.5 | 代码走查 + 单元测试 | `decoratorState.ts:179-198` resetOnReuse 静默语义（注释 'intentionally do not execWatchFuncs() — reuse is silent'）；复用联动用例归 07-03-07 域测试承接 |
| VM-4 | R-7、R-8、R-9、R-11 / AC-2.1、AC-2.2、AC-2.3、AC-2.5 | 代码走查 | `decoratorPropRef.ts:30-209` 全量走查：双值域、canUpdateStateVars 门控、isForceRender 触发/复位、属性变更订阅迁移 |
| VM-5 | R-12、R-13、R-14、R-15 / AC-3.1、AC-3.2、AC-3.3、AC-3.4 | 代码走查 | `decoratorProp.ts:53-141` 全量走查：深拷贝构造、本地 set、延迟 update、立即 updateForStorage；StateUpdateLoop 消费链路 `stateUpdateLoop.ts:25-45` |

---

## API 变更分析

### 新增 API

| API 名称 | 开放范围 | 入参概要 | 返回值 | 错误码范围 | 功能描述 | 关联 AC |
|----------|----------|----------|--------|------------|----------|---------|
| `State`（@State 装饰器） | Public（ArkTS 属性装饰器契约，@kit ArkUI） | 无参数 | 装饰属性（编译期降级为 makeState 工厂调用） | N/A | 组件内状态变量：本地值域、可从父初始化、本地修改驱动 UI（`@since 23 static`，`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:45-46`） | AC-1.1、AC-1.2、AC-1.3、AC-1.4、AC-1.5 |
| `PropRef`（@PropRef 装饰器） | Public（ArkTS 属性装饰器契约，@kit ArkUI） | 无参数 | 装饰属性（编译期降级为 makePropRef 工厂调用） | N/A | 可变引用父子同步：对象修改对父可见、免深拷贝（`@since 23 static`，`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:59-60`） | AC-2.1、AC-2.2、AC-2.3、AC-2.4、AC-2.5 |
| `IStateDecoratedVariable.resetOnReuse` | Public（ArkTS 接口契约） | `newValue: T` | void | N/A | 复用组件时静默重置状态变量（`@since 26.0.0 static`，`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:746-757`） | AC-1.5 |
| `IPropRefDecoratedVariable.resetOnReuse` | Public（ArkTS 接口契约） | `newValue: T` | void | N/A | 复用组件时静默重置（`@since 26.0.0 static`，`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:766-778`） | AC-1.5 |

> `@Prop`（`PropDecoratedVariable`）与 `IStateMgmtFactory.makeProp` 为公共静态 SDK 未声明的仓内契约（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decorator.ts:134`、`:273-278`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorProp.ts:60`），服务于 LocalStorage mkProp 派生路径与互操作场景，见兼容性声明。

### 变更/废弃 API

| API 名称 | 变更类型 | 影响场景 | 迁移指引 | 关联 AC |
|----------|----------|----------|----------|---------|
| 无 | 无 | 本特性为已有实现补录，未变更或废弃既有 API | N/A | N/A |

---

## 接口规格

### 接口定义

**[ArkTS 装饰器] State**

| 属性 | 值 |
|------|-----|
| 函数签名 | `@Retention({policy: "SOURCE"}) export declare @interface State {}` |
| 返回值 | 编译期降级为 `__backing_<var>` + `STATE_MGMT_FACTORY.makeState(...)` 工厂调用 |
| 开放范围 | Public（ArkTS 契约，@kit ArkUI；声明见 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:45-46`） |
| 错误码 | N/A（函数值赋值抛 TypeError，见 R-3/Feat-01 R-3） |
| 关联 AC | AC-1.1、AC-1.2、AC-1.3、AC-1.4、AC-1.5 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| 装饰目标 | 组件属性 | 是 | 无 | 值不可为函数（构造/set/resetOnReuse 均校验）；可从父组件初始化但父更新不回传 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | 渲染期读取 | 三重依赖记录后返回值 | AC-1.1 |
| 2 | 赋不等新值 | 全通知链（写入/迁移/watch/proxy） | AC-1.2 |
| 3 | 赋相等值 | 不动作 | AC-1.3 |
| 4 | resetOnReuse | 静默值迁移 | AC-1.5 |

**[ArkTS 装饰器] PropRef**

| 属性 | 值 |
|------|-----|
| 函数签名 | `@Retention({policy: "SOURCE"}) export declare @interface PropRef {}` |
| 返回值 | 编译期降级为 `STATE_MGMT_FACTORY.makePropRef(...)` 工厂调用 |
| 开放范围 | Public（ArkTS 契约，@kit ArkUI；声明见 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:59-60`） |
| 错误码 | N/A |
| 关联 AC | AC-2.1、AC-2.2、AC-2.3、AC-2.4、AC-2.5 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| 装饰目标 | 组件属性 | 是 | 无 | 值不可为函数；对象引用修改对父可见（SDK 建议：防止父数据被改需开发者自行深拷贝） |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | 本地 set 不等值 | localValue 写入 + 通知链 | AC-2.2 |
| 2 | 父→子 update 且 canUpdateStateVars 为 true | 门控通过后延迟迁移（isForceRender 可强制） | AC-2.3 |
| 3 | 持有对象属性级变更 | isForceRender 置位，下次 update 强制刷新 | AC-2.4 |
| 4 | 父→子 update 且 canUpdateStateVars 为 false | 整体忽略 | AC-2.3 |

---

## 兼容性声明

- **已有 API 行为变更:** 否。本特性为已有实现补录，无既有 API 行为变化。
- **配置文件格式变更:** 否。
- **数据存储格式变更:** 否。
- **最低支持版本:** 静态范式 API 23（@State/@PropRef `@since 23 static`，`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:43`、`:57`）；`resetOnReuse` `@since 26.0.0 static`（`:754`、`:775`）。动态范式同名装饰器 @State/@Prop/@Link API 7 起、@PropRef 为静态范式新增（07-02-01 基线对照）。
- **API 版本号策略:** 装饰器按静态范式标注；@PropRef 在动态范式公共 SDK 无同名声明（静态范式新增装饰器）。
- **SDK 与源码偏差（显式记录）:** 公共静态 SDK 未声明 `@Prop` 装饰器与 `makeProp` 工厂方法（`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets` 全文检索无 `@interface Prop`/`makeProp`）；仓内 `decorator.ts:134`、`:273-278` 与 `stateMgmtFactory.ts:157-164` 提供完整实现。该偏差为有意的公共契约收敛（静态范式推荐 @PropRef / @ObjectLink 替代 @Prop 深拷贝语义），规格以仓内实现记录 @Prop 行为、开放范围标注 InnerApi。
- **与动态前端（07-02-01）的语义对齐:** @State 语义一致（本地状态驱动渲染）；@Prop 深拷贝单向同步语义一致但静态侧实现为双值域+延迟队列（动态侧为 ObservedPropertyPropertySimple 深拷贝）；@PropRef 为静态范式独有（动态范式无同名装饰器，语义最接近 @Prop 的非拷贝变体）。

---

## 架构约束

| 关键约束 | 约束说明 | 影响 AC |
|----------|----------|---------|
| 值域分离 | @PropRef sourceValue/localValue 双域、@Prop __sourceValue/__localValue 双域，同步方向由方法（set/update）决定 | AC-2.1、AC-3.1 |
| 更新门控 | @PropRef update 受 `__getCanUpdateStateVars__Internal` 门控（构造窗口外更新被拒） | AC-2.3 |
| 深拷贝语义 | @Prop 全路径 propDeepCopy；@PropRef 免拷贝靠 isForceRender 补偿属性级变更可见性 | AC-3.1、AC-2.4 |
| 延迟更新队列 | @Prop update 与 @PropRef update 经 StateUpdateLoop 延迟合并；updateForStorage 为立即变体 | AC-3.3、AC-3.4 |
| 互操作通道 | 动态对象值经 mkInteropDecoratorValue/setProxyValue 桥接（契约归 07-02-14） | AC-1.4 |
| 复用静默 | resetOnReuse 不触发 watch，复用重放语义归 07-03-07 | AC-1.5 |

---

## 非功能性需求

| 类型 | 指标/阈值 | 验证方式 | 证据 |
|------|-----------|----------|------|
| 性能 | @PropRef 免深拷贝（引用直存）；@Prop set 仅本地拷贝、父→子拷贝延迟到 StateUpdateLoop 消费点合并 | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorProp.ts:117-130` |
| 内存 | mkProp 派生 watch 弱引用捕获 Prop；@State/@PropRef Registry 簿记随删除清理 | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorState.ts:141-159` |
| 可靠性 | 值迁移路径 watch 注册迁移完整（unregister 旧 + register 新），防止属性变更订阅残留 | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorPropRef.ts:108-125` |
| 可观测性 | get/set/update/resetOnReuse 触发 StateMgmtDFX.functionTrace（enableDebug） | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorState.ts:72`、`:91` |
| 可测试性 | uipluginState 系列（makeState/watch 计数）经 Panda SDK make 链路回归 | 单元测试 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginState.ts:236-243` |

---

## 多设备适配声明

| 设备类型 | 行为差异 | 规格/约束 | 验证方式 | 证据 |
|----------|----------|-----------|----------|------|
| 手机 | 基准形态 | 同步语义与设备形态无关 | 公共用例 | 无 |
| 平板 | 无行为差异 | 与手机共用同一链路与契约 | 公共用例 | 无 |
| 折叠屏 | 无行为差异 | 同步与刷新行为不随折叠态变化 | 公共用例 | 无 |

---

## 全局特性影响

| 特性 | 适用？ | 结论 | 关联场景 |
|------|--------|------|----------|
| 无障碍 | 否 | 状态变量不直接参与无障碍树构建 | N/A |
| 大字体 | 否 | 同步语义与字体缩放无关 | N/A |
| 深色模式 | 否 | 同步语义与深浅色模式无关 | N/A |
| 多窗口/分屏 | 否 | 同步相位由组件 build 驱动 | N/A |
| 多用户 | 否 | 状态变量为应用进程内结构 | N/A |
| 版本升级 | 是 | @State/@PropRef 自 API 23 提供；resetOnReuse API 26.0.0 起 | AC-1.5 |
| 生态兼容 | 是 | 与动态前端 @State 语义对齐；@PropRef 为静态范式独有（迁移指引：动态 @Prop 读多写少场景可迁静态 @ObjectLink/@PropRef） | AC-2.4 |

---

## Spec 自审清单

- [x] 全文未出现任何占位符标记
- [x] 所有 AC 使用 WHEN/THEN 格式，可独立测试
- [x] 范围边界明确（@State/@Prop/@PropRef 归本特性；@Link 双向归 Feat-03；存储联动装饰器归 07-02-10）
- [x] 无语义模糊表述
- [x] AC 与规则表交叉一致（每个 AC 至少关联一条规则，每条规则至少关联一个 AC）
- [x] 规则表每条通过 5 项质量检查

---

## context-references

```yaml
context-queries:
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "arkoala StateDecoratedVariable get set builtinContainersAddRefAnyKey mkLink mkProp"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "PropRefDecoratedVariable isForceRender needForceUpdateFunc getCanUpdateStateVars"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "PropDecoratedVariable propDeepCopy sourceValue localValue updateForStorage StateUpdateLoop"
```

**关键文档：**

- `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:37-60`：@State/@PropRef 声明。
- `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:739-778`：接口契约与 resetOnReuse。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorState.ts`：@State 实现。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorPropRef.ts`：@PropRef 实现。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorProp.ts`：@Prop 实现。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginState.ts`：回归用例。
