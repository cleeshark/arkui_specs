# 特性规格

> Func-07-02-11-Feat-01 V2 核心机制（DecoratedV2VariableBase + StateUpdateLoop + autoProxyObject）：固化静态前端 V2 状态管理核心基座的行为契约——`DecoratedV2VariableBase` 基类（abstract resetOnReuse、基类空 get/set）、`DecoratorBackingValue` 值域复用、`StateUpdateLoop` 一次性延迟任务队列（syncMode 同步模式 + canRequestFrame 帧去重 + queueIdleTask 空闲调度）、`uiUtils.autoProxyObject` 自动代理（@Local/@Param 系 set/update 的观测安装）、V2 依赖记录范式（无 renderId 匹配 + builtinContainersAddRefLength LENGTH 键 + @Computed 相位下限 RenderingComponentV2）、工厂 V2 路径（makeLocal/makeStaticLocal/makeParam/makeParamOnce/makeProvider/makeConsumer/makeComputed/makeMonitor/makeSyncMonitor）。

## 概述

| 属性 | 值 |
|------|-----|
| 特性名称 | V2 核心机制（DecoratedV2VariableBase + StateUpdateLoop + autoProxyObject） |
| 特性编号 | Func-07-02-11-Feat-01 |
| 所属 Epic | 无（已有实现补录） |
| 优先级 | P0 |
| 目标版本 | 静态范式 API 23 起（`@since 23 static`）；MakeMonitorOptions `@since 24 static`；SyncMonitor `@since 26.0.0 static` |
| SIG 归属 | ArkUI SIG |
| 状态 | Baselined |
| 复杂度 | 高 |

静态 V2 核心与动态侧 V2（getter/setter + 全局 ObserveV2 + trackInternal）根本不同：采用「`DecoratedV2VariableBase` 装饰变量 + `StateUpdateLoop` 延迟合并 + `autoProxyObject` 自动代理」范式。@Local/@Param/@ParamOnce/@Provider/@Consumer 的值域复用 V1 的 `DecoratorBackingValue`；@Computed/@Monitor 为独立 tracked-ref 类（ID 段路由，归 Feat-03/04）。实现位于 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:327-343`、`base/stateUpdateLoop.ts`、`base/uiUtilsImpl.ts:167-184`；SDK 声明 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:919-953`（V2 接口族）与工厂方法。

---

## 本次变更范围（Delta）

本规格为已有实现补录：将已合入主线的静态 V2 核心基座行为固化为可追溯的验收规格。

| 类型 | 内容 | 说明 |
|------|------|------|
| ADDED | DecoratedV2VariableBase 基类与 V2 工厂路径 | abstract resetOnReuse + makeLocal/makeStaticLocal/makeParam/makeParamOnce/makeProvider/makeConsumer/makeComputed/makeMonitor/makeSyncMonitor，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:327-343`、`base/stateMgmtFactory.ts:105-146`、`:617-669` |
| ADDED | StateUpdateLoop 延迟队列 | 一次性任务队列 + syncMode + FreezeTask + canRequestFrame + queueIdleTask，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateUpdateLoop.ts:20-83` |
| ADDED | autoProxyObject 自动代理 | V2 set/update 路径的观测安装（内置容器包装），见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/uiUtilsImpl.ts:167-184` |
| ADDED | V2 依赖记录范式 | shouldAddRef + builtinContainersAddRefLength + selfTrack（无 V1 renderId 匹配与 watch 迁移），见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLocal.ts:38-47` |

---

## 输入文档

| 序号 | 文档 | 来源 | 关键内容 |
|------|------|------|----------|
| 1 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:919-953` | `IDecoratedV2Variable`（resetOnReuse）与 `ILocalDecoratedVariable`/`IParamDecoratedVariable`/`IParamOnceDecoratedVariable` 接口 |
| 2 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1350-1468` | makeLocal/makeStaticLocal/makeParam/makeParamOnce/makeProvider/makeConsumer/makeComputed/makeMonitor 工厂契约 |
| 3 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:327-343` | DecoratedV2VariableBase |
| 4 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateUpdateLoop.ts` | 延迟队列全量实现 |
| 5 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/uiUtilsImpl.ts:121-184` | makeObservedEntrance/autoProxyObject |
| 6 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateMgmtFactory.ts:105-146`、`:617-669` | V2 工厂路径 |
| 7 | 知识库 | `docs/kb/frontend/state_management/static-v2-core.md` | V2 核心路由 |

---

## 用户故事

### US-1: V2 装饰变量基类与工厂

**作为** 静态前端框架开发者
**我想要** V2 装饰变量的基类契约与工厂创建路径确定
**以便** 全部 V2 装饰器（Feat-02~04）共享统一基线

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-1.1 | WHEN 工厂创建 V2 组件级装饰变量（makeLocal/makeParam/makeParamOnce/makeProvider/makeConsumer） THEN 初始值统一经 `uiUtils.autoProxyObject(initValue)` 包装（对象观测自动安装；非对象/已观测/非内置类型原样返回）；`makeStaticLocal` 的 owner 为 undefined（无宿主注册）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateMgmtFactory.ts:105-146`） | 正常 |
| AC-1.2 | WHEN V2 装饰变量实例构造 THEN `DecoratedV2VariableBase` 继承 `DecoratedVariableBase` 基类簿记（varName/owningComponent/trackingDFXMeta/registerToOwningView），`resetOnReuse(newValue)` 为 abstract（派生类各自实现——非静默语义见 Feat-02）；基类 get/set 为空实现（派生类必覆写）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:327-343`） | 正常 |
| AC-1.3 | WHEN `makeComputed(computedCallback, computeName)` 调用 THEN 创建 `ComputedDecoratedVariable`（无宿主语义）；`makeMonitor(pathInfos, monitorCallback, owner?/options?)` 双重载按第三参形态（IVariableOwner 或 MakeMonitorOptions）分发；`makeSyncMonitor` 以 isSynchronous=true 创建（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateMgmtFactory.ts:617-669`） | 正常 |

### US-2: StateUpdateLoop 延迟队列

**作为** 静态前端框架开发者
**我想要** V2 延迟更新队列的消费语义与帧去重行为确定
**以便** @Param.update 等延迟路径行为可预期

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-2.1 | WHEN `StateUpdateLoop.add(callback)` 调用 THEN syncMode=false 时回调入 callbacks 队列（消费点 `consume()` 一次性 FIFO 执行并清空）；syncMode=true 时回调同步立即执行（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateUpdateLoop.ts:25-31`、`:40-45`） | 正常 |
| AC-2.2 | WHEN `execTaskInSyncMode(task)` 执行 THEN syncMode 置 true → 执行 task → 复位 false（任务内全部 add 同步执行，异常不复位风险由调用方保证）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateUpdateLoop.ts:65-69`） | 边界 |
| AC-2.3 | WHEN `canRequestFrame` 为 true 且 fireChange 请求帧 THEN 经 `ArkUIAniModule._CustomNode_RequestFrame()` 请求渲染帧后置 false（同帧去重——每帧在 ArkUIEntry.enter 复位）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts:176-179`、`stateUpdateLoop.ts:24`） | 正常 |
| AC-2.4 | WHEN `queueIdleTask(callback)` 调用 THEN 经 koalaui `scheduleCallback` 调度（preRender Promise 解析消费）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateUpdateLoop.ts:80-82`） | 正常 |
| AC-2.5 | WHEN FreezeTask 相关操作（addFreezeTask/consumeFreezeTasks/clearFreezeTaskWhenReuse）调用 THEN 按 peerId 组织的挂起 watch 集合语义与 V1 共享（07-02-08 Feat-06 R-11、R-12、R-13 基线）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateUpdateLoop.ts:32-60`） | 正常 |

### US-3: autoProxyObject 自动代理与 V2 依赖记录

**作为** 应用开发者
**我想要** V2 装饰变量赋值时对象观测自动安装且读取依赖记录语义确定
**以便** V2 组件状态无需手工包装即可观测

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-3.1 | WHEN `autoProxyObject(value)` 调用 THEN 非对象/null 返回原值；动态对象先 `getRawObject` 解包；已观测（ObservedBuiltIn/ObserveWrappedBase）或非内置类型返回原值；Array/Map/Set/Date 按类名派发包装为 `Wrapped*`（allowDeep=true、isAPI=false）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/uiUtilsImpl.ts:167-184`） | 正常 |
| AC-3.2 | WHEN V2 装饰变量渲染期读取（get） THEN `shouldAddRef()`（renderingComponent > 0）门控 backing 读取 + `builtinContainersAddRefLength(value)`（内置容器 OB_LENGTH 依赖）+ `selfTrack()`（DFX 追踪）——**无** V1 的 renderId 匹配与 addV1InnerRef（V2 相位由引擎天然隔离）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLocal.ts:38-47`、`base/uiUtilsImpl.ts:245-249`） | 正常 |
| AC-3.3 | WHEN V2 装饰变量 set 新值 THEN 动态 V2 对象经 `isDynamicObject`/`getV2ObservedObject` 走 `mkInteropV2DecoratorValue` 互操作值域（值域级桥接，完整契约归 07-02-14）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLocal.ts:27-32`、`:57-59`） | 边界 |
| AC-3.4 | WHEN @Computed 渲染期读取依赖 THEN 其 `shouldAddRef` 要求 `renderingComponent >= RenderingComponentV2`（V1 相位不记录 @Computed 依赖）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorComputed.ts:90-92`） | 边界 |

---

## 验收追溯

| AC编号 | 关联规则 | 关联 Task | 验证方式 | 证据 |
|--------|----------|----------|----------|------|
| AC-1.1 | R-1 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-1.2 | R-2 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-1.3 | R-3 | 已有实现补录 | 单元测试（Computed/Monitor 系列） | 见验证映射 VM-2 |
| AC-2.1 | R-4 | 已有实现补录 | 单元测试（延迟路径） | 见验证映射 VM-3 |
| AC-2.2 | R-5 | 已有实现补录 | 代码走查 | 见验证映射 VM-3 |
| AC-2.3 | R-6 | 已有实现补录 | 单元测试（fireChange 计数） | 见验证映射 VM-3 |
| AC-2.4 | R-7 | 已有实现补录 | 代码走查 | 见验证映射 VM-3 |
| AC-2.5 | R-8 | 已有实现补录 | 代码走查 | 见验证映射 VM-3 |
| AC-3.1 | R-9 | 已有实现补录 | 单元测试（包装行为） | 见验证映射 VM-4 |
| AC-3.2 | R-10 | 已有实现补录 | 单元测试（addRef 计数） | 见验证映射 VM-4 |
| AC-3.3 | R-11 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-3.4 | R-12 | 已有实现补录 | 单元测试（相位用例） | 见验证映射 VM-2 |

---

## 规则定义

> 类型标签：**行为**（正常路径下的系统行为）、**边界**（输入/状态的临界点）、**异常**（非法输入或异常状态的处理）、**恢复**（系统异常后的恢复策略）。

| 规则ID | 类型 | 触发条件 | 预期行为 | 边界/约束 | 关联AC |
|--------|------|----------|----------|-----------|--------|
| R-1 | 行为 | V2 工厂创建组件级变量 | 初始值统一 `autoProxyObject` 包装（makeLocal :105-107/makeStaticLocal :108-110/makeParam :112-114/makeParamOnce :116-118/makeProvider :120-132/makeConsumer :134-146）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateMgmtFactory.ts:105-146`） | makeStaticLocal 无 owner（模块级静态 @Local）；makeConsumer 兼容 dynamic 对象分支 | AC-1.1 |
| R-2 | 行为 | DecoratedV2VariableBase | 继承基类簿记；resetOnReuse 为 abstract（非静默——派生类触发 fireChange，见 Feat-02 R 表）；get/set 空实现（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:327-343`） | 与 V1 基类差异：无 _watchFuncs/registerWatchToSource（V2 无 V1 watch 通道） | AC-1.2 |
| R-3 | 行为 | makeComputed/makeMonitor/makeSyncMonitor | Computed 无宿主创建（setOwner 后注册）；Monitor 双重载（owner 直传或 MakeMonitorOptions{owner, functionName}）；SyncMonitor 强制 isSynchronous=true（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateMgmtFactory.ts:617-669`） | MakeMonitorOptions @since 24 static；SyncMonitor @since 26.0.0 static | AC-1.3 |
| R-4 | 行为 | StateUpdateLoop.add | syncMode=false 入队（consume 一次性 FIFO 清空）；true 同步执行（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateUpdateLoop.ts:25-31`、`:40-45`） | 消费点由帧循环驱动（ArkUIEntry） | AC-2.1 |
| R-5 | 边界 | execTaskInSyncMode | syncMode 置 true→task→复位（任务内全部 add 同步）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateUpdateLoop.ts:65-69`） | task 抛异常时 syncMode 不复位（调用方契约） | AC-2.2 |
| R-6 | 行为 | 帧请求 | canRequestFrame=true 时 `_CustomNode_RequestFrame()` + 置 false（同帧去重；ArkUIEntry.enter 每帧复位）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts:176-179`） | 一次逻辑变更一帧契约（07-02-12 R-12 同源） | AC-2.3 |
| R-7 | 行为 | queueIdleTask | 经 koalaui scheduleCallback 调度（preRender Promise 解析消费）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateUpdateLoop.ts:80-82`） | 未来可替换为真 idle 优先级队列（API 不变注释） | AC-2.4 |
| R-8 | 行为 | FreezeTask 族 | addFreezeTask/consumeFreezeTasks/clearFreezeTaskWhenReuse 与 V1 共享（07-02-08 Feat-06 R-11、R-12、R-13）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateUpdateLoop.ts:32-60`） | V2 装饰变量 execWatchFuncs 不存在——FreezeTask 仅 V1 watch 用 | AC-2.5 |
| R-9 | 行为 | autoProxyObject | 非对象/null 原值；动态对象 getRawObject 解包；已观测/非内置原值；内置四类派发包装（allowDeep=true、isAPI=false）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/uiUtilsImpl.ts:167-184`） | 与 makeV1Observed（浅/false）差异：V2 恒深恒新实例；派发表 :131-141 | AC-3.1 |
| R-10 | 行为 | V2 get 依赖记录 | shouldAddRef + builtinContainersAddRefLength（OB_LENGTH）+ selfTrack；无 renderId 匹配/addV1InnerRef（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLocal.ts:38-47`） | V1 对照：三重记录 + ANY_KEY（07-02-08 Feat-02 R-1） | AC-3.2 |
| R-11 | 边界 | 动态 V2 对象入静态变量 | isDynamicObject → getV2ObservedObject + mkInteropV2DecoratorValue 互操作值域（构造/set 双路径）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLocal.ts:27-32`、`:57-59`） | 完整互操作契约归 07-02-14 | AC-3.3 |
| R-12 | 边界 | @Computed 依赖记录相位 | shouldAddRef 要求 ≥ RenderingComponentV2（V1 相位不记录）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorComputed.ts:90-92`） | 其余 V2 装饰变量 get 用通用 > 0 判定 | AC-3.4 |

---

## 验证映射

| 编号 | 对应规格项 | 验证方式 | 验证重点 |
|------|------------|----------|----------|
| VM-1 | R-1、R-2、R-11 / AC-1.1、AC-1.2、AC-3.3 | 代码走查 | 工厂路径（`stateMgmtFactory.ts:105-146`、`:617-669`）、基类（`decoratorBase.ts:327-343`）、互操作分支（`decoratorLocal.ts:27-32`） |
| VM-2 | R-3、R-12 / AC-1.3、AC-3.4 | 单元测试（Panda SDK） | `tests/uipluginComputed.ts`、`tests/uipluginMonitor*` 系列（Monitor/Computed 行为回归）；相位用例 `uipluginObservedObject3.ts:448-457`（V2 相位记录佐证），经 `tests/Makefile:143-163` 运行 |
| VM-3 | R-4、R-5、R-6、R-7、R-8 / AC-2.1、AC-2.2、AC-2.3、AC-2.4、AC-2.5 | 单元测试 + 代码走查 | `stateUpdateLoop.ts:20-83` 全量走查；延迟路径经 uiplugin 存储系列（StateUpdateLoop 消费点）佐证 |
| VM-4 | R-9、R-10 / AC-3.1、AC-3.2 | 单元测试（Panda SDK） | `tests/uipluginUiUtils.ts`（autoProxyObject 包装行为）；V2 addRef 计数经 `uipluginObservedObject3.ts:448-457` 佐证 |

---

## API 变更分析

### 新增 API

| API 名称 | 开放范围 | 入参概要 | 返回值 | 错误码范围 | 功能描述 | 关联 AC |
|----------|----------|----------|--------|------------|----------|---------|
| `IStateMgmtFactory.makeLocal/makeStaticLocal/makeParam/makeParamOnce/makeProvider/makeConsumer` | Public（ArkTS 工厂契约，@kit ArkUI） | owner(可选)/varName/initValue(/alias) | 对应 V2 装饰变量 | N/A | V2 组件级变量创建（@since 23 static，`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1350-1430`） | AC-1.1 |
| `IStateMgmtFactory.makeComputed` | Public（ArkTS 工厂契约） | computedCallback/computeName | `IComputedDecoratedVariable<T>` | N/A | 计算属性创建（@since 23 static，`:1432-1442`） | AC-1.3 |
| `IStateMgmtFactory.makeMonitor`（双 overload） | Public（ArkTS 工厂契约） | pathInfos/monitorCallback/owner? 或 options? | `IMonitorDecoratedVariable` | N/A | 监听创建（@since 23 static；options 重载 @since 24 static，`:1444-1468`） | AC-1.3 |
| `IStateMgmtFactory.makeSyncMonitor` | Public（ArkTS 工厂契约） | pathInfos/monitorCallback/options? | `IMonitorDecoratedVariable` | N/A | 同步监听创建（@since 26.0.0 static，`:1502-1513`） | AC-1.3 |
| `IDecoratedV2Variable.resetOnReuse` | Public（ArkTS 接口契约） | newValue: T | void | N/A | V2 复用重置（@since 23 static，`:1537-1548`） | AC-1.2 |

> `DecoratedV2VariableBase`、`StateUpdateLoop`、`uiUtils.autoProxyObject`、`FactoryInternal.mkInteropV2DecoratorValue` 为仓内运行时契约（公共 SDK 未声明）。

### 变更/废弃 API

| API 名称 | 变更类型 | 影响场景 | 迁移指引 | 关联 AC |
|----------|----------|----------|----------|---------|
| 无 | 无 | 本特性为已有实现补录，未变更或废弃既有 API | N/A | N/A |

---

## 接口规格

### 接口定义

**[ArkTS 工厂] IStateMgmtFactory.makeLocal（V2 族代表）**

| 属性 | 值 |
|------|-----|
| 函数签名 | `makeLocal<T>(owner: IVariableOwner, varName: string, localInitValue: T): ILocalDecoratedVariable<T>`；`makeStaticLocal<T>(varName: string, localInitValue: T): ILocalDecoratedVariable<T>` |
| 返回值 | `ILocalDecoratedVariable<T>` — @Local 变量实例 |
| 开放范围 | Public（ArkTS 契约，@kit ArkUI；声明见 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1350-1373`） |
| 错误码 | N/A |
| 关联 AC | AC-1.1、AC-3.1 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| owner | IVariableOwner | makeLocal 必填 / makeStaticLocal 无 | 无 | makeStaticLocal 为模块级静态 @Local（无宿主注册） |
| varName | string | 是 | 无 | 变量名（簿记与 DFX） |
| localInitValue | T | 是 | 无 | 经 autoProxyObject 包装 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | 对象初始值 | autoProxyObject 观测安装 | AC-3.1 |
| 2 | 非对象/已观测/非内置 | 原样返回 | AC-3.1 |
| 3 | 动态 V2 对象 | 互操作值域 | AC-3.3 |

**[仓内运行时] StateUpdateLoop**

| 属性 | 值 |
|------|-----|
| 函数签名 | `static add(callback): void; static consume(): void; static execTaskInSyncMode(task): void; static queueIdleTask(callback): void; static addFreezeTask/consumeFreezeTasks/clearFreezeTaskWhenReuse` |
| 返回值 | void |
| 开放范围 | InnerApi（仓内契约；`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateUpdateLoop.ts:20`） |
| 错误码 | N/A |
| 关联 AC | AC-2.1、AC-2.2、AC-2.3、AC-2.4、AC-2.5 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| callback | () => void | 是 | 无 | 延迟/同步/空闲回调 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | add（async 模式） | 入队，consume 一次性执行 | AC-2.1 |
| 2 | add（syncMode） | 立即执行 | AC-2.1 |
| 3 | queueIdleTask | scheduleCallback 调度 | AC-2.4 |

---

## 兼容性声明

- **已有 API 行为变更:** 否。本特性为已有实现补录，无既有 API 行为变化。
- **配置文件格式变更:** 否。
- **数据存储格式变更:** 否。
- **最低支持版本:** V2 接口族与工厂 `@since 23 static`（`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:919-953`、`:1350-1442`）；MakeMonitorOptions 重载 `@since 24 static`（`:1462-1468`）；makeSyncMonitor `@since 26.0.0 static`（`:1507-1513`）。动态范式 @Local/@Param/@Computed/@Monitor API 12 起（07-02-04 基线对照）。
- **API 版本号策略:** 按静态范式标注。
- **与动态前端（07-02-04）的范式差异:** 动态侧 V2 为「getter/setter + 全局 ObserveV2 单例 + trackInternal 运行时安装」；静态侧为「DecoratedV2VariableBase + BackingValue 元数据 + autoProxyObject/编译降级」。依赖记录差异——动态侧 V2 任意渲染期恒记录，静态侧 V2 无 renderId 匹配（引擎天然隔离）但 @Computed 有相位下限。
- **与 V1（07-02-08）的基座差异:** V2 基类无 _watchFuncs/registerWatchToSource（无 V1 watch 通道）；resetOnReuse 非静默（V1 全族静默）；get 依赖记录为 LENGTH 键二重（V1 为 ANY_KEY 三重）。

---

## 架构约束

| 关键约束 | 约束说明 | 影响 AC |
|----------|----------|---------|
| 工厂统一入口 | V2 变量全部经 makeXxx 创建（autoProxyObject 统一包装） | AC-1.1 |
| 基类无 watch 通道 | V2 依赖记录靠 MutableStateMeta/引擎（非 V1 watch 闭包） | AC-1.2、AC-3.2 |
| 延迟队列语义 | syncMode/async 双态 + 帧去重 | AC-2.1、AC-2.2、AC-2.3 |
| 复用非静默 | resetOnReuse 派生类触发通知（与 V1 体系差异） | AC-1.2 |
| 互操作值域 | 动态 V2 对象经 mkInteropV2DecoratorValue（契约归 07-02-14） | AC-3.3 |
| @Computed 相位下限 | ≥ RenderingComponentV2 才记录依赖 | AC-3.4 |

---

## 非功能性需求

| 类型 | 指标/阈值 | 验证方式 | 证据 |
|------|-----------|----------|------|
| 性能 | autoProxyObject 仅内置四类包装（普通对象零开销）；延迟队列合并同帧多次更新 | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/uiUtilsImpl.ts:174-176` |
| 内存 | 基类簿记复用 V1（trackingDFXMeta 等）；tracked-ref 弱引用注册 | 代码走查 | `decoratorBase.ts:58-77` |
| 可靠性 | 延迟队列一次性消费防重放；帧去重防风暴 | 代码走查 | `stateUpdateLoop.ts:40-45` |
| 可观测性 | get/set 触发 StateMgmtDFX.functionTrace（'Local'/'Param' 等前缀） | 代码走查 | `decoratorLocal.ts:39`、`:51` |
| 可测试性 | uipluginComputed/uipluginMonitor*/uipluginUiUtils 系列（Panda SDK 链路） | 单元测试 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/Makefile:143-163` |

---

## 多设备适配声明

| 设备类型 | 行为差异 | 规格/约束 | 验证方式 | 证据 |
|----------|----------|-----------|----------|------|
| 手机 | 基准形态 | 核心机制与设备形态无关 | 公共用例 | 无 |
| 平板 | 无行为差异 | 与手机共用同一链路与契约 | 公共用例 | 无 |
| 折叠屏 | 无行为差异 | 核心行为不随折叠态变化 | 公共用例 | 无 |

---

## 全局特性影响

| 特性 | 适用？ | 结论 | 关联场景 |
|------|--------|------|----------|
| 无障碍 | 否 | 核心机制不直接参与无障碍树构建 | N/A |
| 大字体 | 否 | 核心机制与字体缩放无关 | N/A |
| 深色模式 | 否 | 核心机制与深浅色模式无关 | N/A |
| 多窗口/分屏 | 否 | 相位由组件 build 驱动 | N/A |
| 多用户 | 否 | 进程内结构 | N/A |
| 版本升级 | 是 | V2 接口自 API 23；MakeMonitorOptions API 24；SyncMonitor API 26.0.0 | AC-1.3 |
| 生态兼容 | 是 | 与动态前端 V2 语义对齐（范式差异显式记录） | 全局 |

---

## Spec 自审清单

- [x] 全文未出现任何占位符标记
- [x] 所有 AC 使用 WHEN/THEN 格式，可独立测试
- [x] 范围边界明确（核心基座归本特性；具体装饰器归 Feat-02/03/04；V2 数据对象归 07-02-12；互操作归 07-02-14）
- [x] 无语义模糊表述
- [x] AC 与规则表交叉一致（每个 AC 至少关联一条规则，每条规则至少关联一个 AC）
- [x] 规则表每条通过 5 项质量检查

---

## context-references

```yaml
context-queries:
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "arkoala DecoratedV2VariableBase abstract resetOnReuse StateUpdateLoop syncMode canRequestFrame"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "autoProxyObject V2 makeLocal makeStaticLocal makeParam initial value wrapping Wrapped"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "builtinContainersAddRefLength V2 dependency recording no renderId matching Computed phase threshold"
```

**关键文档：**

- `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:919-953`：V2 接口族。
- `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1350-1513`：V2 工厂契约。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:327-343`：V2 基类。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateUpdateLoop.ts`：延迟队列。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/uiUtilsImpl.ts:121-184`：转换入口。
