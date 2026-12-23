# 特性规格

> Func-07-02-12-Feat-01 静态前端 @ObservedV2/@Trace V2 可观察数据模型：固化 ArkTS 静态前端（ArkTS 1.2 / arkoala / Panda VM）下 `@ObservedV2`（类装饰器）与 `@Trace`（属性装饰器）的编译期 UIPlugin 降级契约（逐属性 `__backing_`/`__meta_` 骨架 + `STATE_MGMT_FACTORY.makeMutableStateMeta`）、渲染期依赖记录（`addRef` 相位分支）、变更通知（`fireChange` 脏路由 + 引擎失效 + 帧请求去重）、内置集合/接口对象观测包装（`WrappedArray`/`WrappedMap`/`WrappedSet`/`WrappedDate`/`InterfaceProxyHandler`）与深浅转换语义的行为规格。本域不直接复用动态前端的 `trackInternal`/`ObserveV2`（07-02-05 语义基线，两端行为对齐但实现通道独立）。

## 概述

| 属性 | 值 |
|------|-----|
| 特性名称 | @ObservedV2/@Trace V2 可观察数据模型（UIPlugin 转换 MutableStateMeta） |
| 特性编号 | Func-07-02-12-Feat-01 |
| 所属 Epic | 无（已有实现补录） |
| 优先级 | P0 |
| 目标版本 | 静态范式 API 23 起（`@since 23 static`）；动态范式同名装饰器 API 12 起（07-02-05 基线） |
| SIG 归属 | ArkUI SIG |
| 状态 | Baselined |
| 复杂度 | 高 |

本特性是 ArkUI 静态前端 V2 状态管理的数据对象级观察能力基座：应用侧以 `@ObservedV2` 装饰 class、`@Trace` 装饰其属性，编译器（UIPlugin）将源码降级为逐属性的后备字段 + 元数据骨架（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uiplugin_custom_arrays.ts:65-98` 给出降级形态样本）；运行时由 `MutableStateMeta`/`MutableKeyedStateMeta` 承接依赖记录与变更通知（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts:67`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts:214`），组件依赖注册到增量引擎，@Monitor/@Computed/PersistenceV2 依赖经 WeakRef 双向绑定脏路由（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts:132-153`）。SDK 公共声明为 `ObservedV2`（`interface/sdk-js/api/@internal/component/ets/common.d.ts:546`，动态范式）与静态范式声明 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:385`、`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:396`。

---

## 本次变更范围（Delta）

本规格为已有实现补录：将已合入静态前端的 V2 数据对象观测链路固化为可追溯的验收规格。

| 类型 | 内容 | 说明 |
|------|------|------|
| ADDED | 静态范式 `@ObservedV2`/`@Trace` 公共声明 | `@since 23 static`，见 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:377-396` |
| ADDED | UIPlugin 编译期降级契约 | @Trace 属性降级为 `__backing_<prop>` + `__meta_<prop>` + conditionalAddRef/fireChange 访问器，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uiplugin_custom_arrays.ts:79-98` |
| ADDED | `MutableStateMeta`/`MutableKeyedStateMeta` 运行时观测核心 | addRef/fireChange/fireChangeBatch 通道，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts:132-153`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts:236-257` |
| ADDED | 内置集合与接口对象观测包装 | WrappedArray/WrappedMap/WrappedSet/WrappedDate 与 InterfaceProxyHandler 代理 |
| ADDED | 观测转换入口与缓存 | `UIUtils.makeObserved`/`autoProxyObject`/`makeObservedEntrance` 三条转换路径 |

---

## 输入文档

| 序号 | 文档 | 来源 | 关键内容 |
|------|------|------|----------|
| 1 | SDK 声明（静态范式） | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:377-396` | @ObservedV2/@Trace 声明与 @since 23 static 标注 |
| 2 | SDK 声明（动态范式对照） | `interface/sdk-js/api/@internal/component/ets/common.d.ts:525-546` | ObservedV2 ClassDecorator 声明与语义说明 |
| 3 | SDK 声明（动态范式对照） | `interface/sdk-js/api/@internal/component/ets/common.d.ts:743-763` | Trace PropertyDecorator 声明；@Trace 须与 @ObservedV2 配合使用的约束 |
| 4 | 观测核心实现 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts` | MutableStateMeta/MutableKeyedStateMeta 全量实现 |
| 5 | 工厂与接口契约 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decorator.ts` | IMutableStateMeta/IMutableKeyedStateMeta/IStateMgmtFactory 契约 |
| 6 | 转换层实现 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/uiUtilsImpl.ts` | makeObserved/autoProxyObject/makeObservedEntrance |
| 7 | 代理实现 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/arkts/observeInterfaceProxy.ts` | InterfaceProxyHandler get/set/invoke 陷阱 |
| 8 | 渲染相位实现 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeSingleton.ts` | renderingComponent 相位与脏路由/帧循环 |
| 9 | 互操作边界 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:1328-1344` | enableCompatibleObservedV2ForStaticMeta 兼容通道 |
| 10 | 测试入口 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/Makefile:143-163` | Panda SDK 编译运行链路 |

---

## 用户故事

### US-1: 编译期转换契约（UIPlugin 降级形态）

**作为** 应用开发者
**我想要** 在静态前端用 `@ObservedV2` 装饰类、`@Trace` 装饰属性，由编译器（UIPlugin）降级为逐属性观测骨架
**以便** 无需编写运行时代码即可获得属性级观测能力，源码形态与动态前端保持一致

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-1.1 | WHEN @ObservedV2 类的 @Trace 属性被编译降级 THEN 每个属性生成 `__backing_<prop>` 后备字段与 `__meta_<prop>` 元数据，元数据经 `STATE_MGMT_FACTORY.makeMutableStateMeta(this, '<prop>')` 构造，宿主对象作为 wildcard LSV target 在构造期捕获并注册 ObservedObjectRegistry | 正常 |
| AC-1.2 | WHEN 降级后的属性 getter 被调用 THEN 先经 `conditionalAddRef`（以 `ObserveSingleton.instance.shouldAddRef(<renderId>)` 门控）调用 `__meta_<prop>.addRef()`，再返回后备值 | 正常 |
| AC-1.3 | WHEN 降级后的属性 setter 被调用且新值与后备值严格不等（!==）THEN 写后备值、调用 `__meta_<prop>.fireChange()` 并执行 `executeOnSubscribingWatches('<prop>')`；新值与后备值相等时不做任何通知 | 正常 |
| AC-1.4 | WHEN `UIUtils.makeObserved` 的入参是 @ObservedV2 类实例 THEN 原样返回（不做代理或包装，观测能力完全来自编译期降级骨架） | 边界 |
| AC-1.5 | WHEN `@Trace` 装饰未被 `@ObservedV2` 装饰的类的属性 THEN 不具备本规格定义的观测行为（SDK 声明 @Trace 仅在 @ObservedV2 类中生效） | 边界 |

### US-2: 渲染期依赖记录（addRef 通道）

**作为** 静态前端框架开发者
**我想要** 组件渲染期间对 @Trace 属性的读取被精确记录为依赖
**以便** 属性变化时仅依赖它的组件/装饰器更新，实现属性级精确刷新

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-2.1 | WHEN 组件 build 执行 THEN `OBSERVE.renderingComponent` 切换为 `RenderingComponentV2`（V2 组件，`isV2()` 默认 true）或 `RenderingComponentV1`（V1 组件覆写），build 完成后恢复保存值；struct 实例化期间置 `RenderingPause` | 正常 |
| AC-2.2 | WHEN 渲染相位 ≥ RenderingComponentV1 时读取 @Trace 属性 THEN `addRef` 按相位分派：组件阶段（< RenderingMonitor）读取 `__metaDependency_.value` 向增量引擎注册 IncrementalNode 依赖；Monitor/@Computed/PersistenceV2 阶段（≥ RenderingMonitor）将 `renderingComponentRef.weakThis` 加入 `bindingRefs_` 并登记反向绑定 | 正常 |
| AC-2.3 | WHEN renderingComponent ≤ RenderingComponent(0)（非渲染期）且未启用动态兼容 hook THEN `addRef` 直接返回，不记录任何依赖 | 边界 |
| AC-2.4 | WHEN V1 组件渲染期读取观测对象 THEN 仅宿主 renderId 与当前 renderingId 一致时记录依赖（`shouldAddRef` 的 V1 匹配规则）；V2 相位（≥ RenderingComponentV2）任意组件渲染期读取均记录 | 正常 |
| AC-2.5 | WHEN `MutableKeyedStateMeta.addRef(key)` 被调用 THEN 惰性创建该 key 的独立 `MutableStateMeta`（宿主对象作为 wildcard LSV target 构造期捕获）并注册 ObservedObjectRegistry，随后调用该子 meta 的 addRef | 正常 |

### US-3: 变更通知（fireChange 通道）

**作为** 静态前端框架开发者
**我想要** @Trace 属性赋值后的通知链路确定：脏路由、一次性引擎失效与帧请求
**以便** 依赖方在下一帧更新且变更开销可预期

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-3.1 | WHEN `fireChange` 执行且 `bindingRefs_` 非空 THEN 遍历存活 WeakRef 调用 `ObserveSingleton.instance.addDirtyRef(trackedObject, target 弱引用解引用)`（按 ID 段路由至 PersistenceV2/同步 Monitor/Monitor/@Computed 脏集）并 `updateDirtySyncMonitorPaths()`；死引用就地清理 | 正常 |
| AC-3.2 | WHEN `fireChange` 执行、`hasFired` 未置位且引擎存在依赖 THEN `changeMutableState()` 自增 metaValue 使依赖 IncrementalNode 失效，并经 `ArkUIAniModule._CustomNode_RequestFrame()` 请求渲染帧（`StateUpdateLoop.canRequestFrame` 帧内去重，同帧多次 fire 仅请求一帧）；本轮已 fire 过则跳过引擎失效与帧请求 | 正常 |
| AC-3.3 | WHEN @Computed 求值期间（renderingComponent === RenderingComputed）写 @Trace 属性 THEN 抛出运行时异常 'Attempt to modify state variables from @Computed function' | 异常 |
| AC-3.4 | WHEN 属性变更发生在 `applyTaskDelayMutableStateChange` 任务内 THEN 引擎变更队列化，由帧循环 `makeDelayedMutableStateChanges()` 统一冲刷；任务外变更即时生效 | 恢复 |
| AC-3.5 | WHEN `MutableKeyedStateMeta.fireChangeBatch(keys)` 被调用 THEN 每个 key 仍独立走 fireChange，但绑定多个 key 的通配同步 Monitor（如同时绑定 OB_LENGTH 与 OB_ARRAY_ANY_KEY）在 `beginSyncMonitorBatch`/`endSyncMonitorBatch` 批次内仅触发一次 | 正常 |

### US-4: 内置集合与接口对象的观测包装

**作为** 应用开发者
**我想要** V2 装饰变量赋值或 `UIUtils.makeObserved` 触达的 Array/Map/Set/Date/接口对象字面量自动获得观测能力
**以便** 集合与嵌套对象变更同样驱动 UI 刷新

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-4.1 | WHEN V2 装饰变量（@Local/@Param/@Provider/@Consumer 等）被赋值 THEN `uiUtils.autoProxyObject` 将 Array/Map/Set/Date 值包装为 `WrappedArray`/`WrappedMap`/`WrappedSet`/`WrappedDate`（allowDeep=true、isAPI=false），其余类型原样返回 | 正常 |
| AC-4.2 | WHEN WrappedArray 长度变更操作（length 赋值/push/pop/shift/unshift/splice/extendTo/shrinkTo）执行 THEN `fireChangeBatch([OB_LENGTH, OB_ARRAY_ANY_KEY])`；不改长度的 sort/copyWithin/fill/reverse 仅 fire OB_ARRAY_ANY_KEY | 正常 |
| AC-4.3 | WHEN WrappedMap.set(key, val) 新增 key THEN 批次 fire OB_LENGTH 与 OB_MAP_ANY_PROPERTY；key 已存在且值变化 THEN 批次内 fire 该 key 与 OB_MAP_ANY_PROPERTY；key 已存在且值相同 THEN 不通知（幂等 no-op） | 正常 |
| AC-4.4 | WHEN WrappedSet 的 add/delete/clear 执行且成员状态实际变化 THEN 批次内 fire 成员值 key、OB_SET_ANY_PROPERTY 与 OB_LENGTH；已存在成员重复 add 不通知；Set 元素不做嵌套观测包装 | 边界 |
| AC-4.5 | WHEN WrappedDate 任一 setter 执行 THEN 单一非键控 `IMutableStateMeta` fireChange（V2 标签为 `__metaBuiltInV2Key_`）；全部 getter 读取时经 `conditionalAddRef` 记录依赖 | 正常 |
| AC-4.6 | WHEN 接口类型对象字面量经 `UIUtils.makeObserved` 转换 THEN `StateMgmtTool.createProxy` 创建 reflect.Proxy（实现目标类全部接口 + JsonReplacer），`InterfaceProxyHandler` 以键控 meta `__metaInterfaceMakeObserved_` 安装；get 陷阱对非函数值记 `addRef(varName)` 并按 allowDeep 惰性深转换回写；set 陷阱在值变化时 `fireChange(varName)` 并执行订阅 watch | 正常 |

### US-5: 深浅观测、缓存与互操作边界

**作为** 跨范式迁移的应用开发者
**我想要** 深浅观测差异、转换缓存语义与动态前端互操作边界明确
**以便** 正确预期 V1/V2/API 三条转换路径的行为差异并避免重复包装

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-5.1 | WHEN allowDeep=false（V1 转换路径 `makeV1Observed`）THEN 嵌套值不做深转换（`makeObservedEntrance` 原样返回）；API 与 V2 路径手动置 true 才启用深观测 | 边界 |
| AC-5.2 | WHEN isAPI=true 的 `makeObserved` 包装 THEN 同一原始对象经 WeakMap（observedMap/deepObservedMap）缓存复用同一代理/包装实例；isAPI=false 的转换每次生成新包装实例 | 边界 |
| AC-5.3 | WHEN 深观测下读取嵌套对象值（接口代理 get / WrappedArray.$_get / WrappedMap.get）THEN 嵌套 Array/Map/Set/Date/对象字面量惰性转换为观测形态并回写目标存储，再次读取返回同一观测实例 | 正常 |
| AC-5.4 | WHEN 静态侧 V2 装饰变量持有动态前端 V2 对象 THEN `enableCompatibleObservedV2ForStaticMeta` 在该对象上安装 `__staticCompatibleMetaFunc__` 三闭包（创建/记录/更新静态 meta），动态侧读写时经 `applyTaskDelayMutableStateChange` 延迟驱动静态 `MutableStateMeta`；互操作完整契约归 07-02-14 | 边界 |

---

## 验收追溯

| AC编号 | 关联规则 | 关联 Task | 验证方式 | 证据 |
|--------|----------|----------|----------|------|
| AC-1.1 | R-1 | 已有实现补录 | 单元测试（UIPlugin 降级形态） | 见验证映射 VM-1 |
| AC-1.2 | R-2 | 已有实现补录 | 单元测试（addRef 计数） | 见验证映射 VM-1 |
| AC-1.3 | R-3 | 已有实现补录 | 单元测试（fireChange 计数） | 见验证映射 VM-1 |
| AC-1.4 | R-4 | 已有实现补录 | 单元测试（makeObserved 原样返回） | 见验证映射 VM-2 |
| AC-1.5 | R-5 | 已有实现补录 | SDK 声明走查 | 见验证映射 VM-2 |
| AC-2.1 | R-6 | 已有实现补录 | 代码走查 + 单元测试（相位切换） | 见验证映射 VM-3 |
| AC-2.2 | R-7 | 已有实现补录 | 代码走查 + 单元测试（V1/V2 相位 addRef） | 见验证映射 VM-4 |
| AC-2.3 | R-8 | 已有实现补录 | 代码走查 | 见验证映射 VM-3 |
| AC-2.4 | R-9 | 已有实现补录 | 单元测试（renderId 匹配） | 见验证映射 VM-4 |
| AC-2.5 | R-10 | 已有实现补录 | 单元测试（键控 meta 惰性创建） | 见验证映射 VM-5 |
| AC-3.1 | R-11 | 已有实现补录 | 代码走查 + 单元测试（fireChange 计数） | 见验证映射 VM-6 |
| AC-3.2 | R-12 | 已有实现补录 | 代码走查 + 单元测试（同帧去重） | 见验证映射 VM-6 |
| AC-3.3 | R-13 | 已有实现补录 | 单元测试（异常路径） | 见验证映射 VM-7 |
| AC-3.4 | R-14 | 已有实现补录 | 代码走查 + 单元测试（延迟冲刷） | 见验证映射 VM-8 |
| AC-3.5 | R-15 | 已有实现补录 | 单元测试（通配合并） | 见验证映射 VM-8 |
| AC-4.1 | R-16 | 已有实现补录 | 单元测试（autoProxyObject 包装） | 见验证映射 VM-9 |
| AC-4.2 | R-17 | 已有实现补录 | 单元测试（Array 操作通知） | 见验证映射 VM-10 |
| AC-4.3 | R-18 | 已有实现补录 | 单元测试（Map 三态 set） | 见验证映射 VM-10 |
| AC-4.4 | R-19 | 已有实现补录 | 单元测试（Set 批次通知） | 见验证映射 VM-10 |
| AC-4.5 | R-20 | 已有实现补录 | 单元测试（Date 通知） | 见验证映射 VM-10 |
| AC-4.6 | R-21 | 已有实现补录 | 单元测试（接口对象字面量代理） | 见验证映射 VM-9 |
| AC-5.1 | R-22 | 已有实现补录 | 代码走查 + 单元测试（深浅差异） | 见验证映射 VM-11 |
| AC-5.2 | R-23 | 已有实现补录 | 单元测试（缓存复用） | 见验证映射 VM-11 |
| AC-5.3 | R-24 | 已有实现补录 | 代码走查 + 单元测试（惰性转换回写） | 见验证映射 VM-11 |
| AC-5.4 | R-25 | 已有实现补录 | 代码走查（互操作边界） | 见验证映射 VM-12 |

---

## 规则定义

> 类型标签：**行为**（正常路径下的系统行为）、**边界**（输入/状态的临界点）、**异常**（非法输入或异常状态的处理）、**恢复**（系统异常后的恢复策略）。

| 规则ID | 类型 | 触发条件 | 预期行为 | 边界/约束 | 关联AC |
|--------|------|----------|----------|-----------|--------|
| R-1 | 行为 | @ObservedV2 类的 @Trace 属性编译降级 | 生成 `__backing_<prop>` 后备字段与 `__meta_<prop>` 元数据；元数据经 `STATE_MGMT_FACTORY.makeMutableStateMeta(this, '<prop>')` 构造（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateMgmtFactory.ts:86-97`：宿主对象作为 wildcard LSV target 构造期捕获并注册 ObservedObjectRegistry） | 每属性一个 meta；宿主对象 IObservedObject 可选（undefined 时仅建 meta 不注册） | AC-1.1 |
| R-2 | 行为 | 降级后属性 getter 在渲染期被调用 | `conditionalAddRef` 以 `ObserveSingleton.instance.shouldAddRef(<renderId>)` 门控后调用 `__meta_<prop>.addRef()`，返回 `__backing_<prop>`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginObservedObject3.ts:109-113`） | 函数类型属性值不记录依赖 | AC-1.2 |
| R-3 | 行为 | 降级后属性 setter 被调用 | 新值与后备值严格不等（!==）时：写后备值 → `__meta_<prop>.fireChange()` → `executeOnSubscribingWatches('<prop>')`；相等时不通知（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uiplugin_custom_arrays.ts:91-98`） | 比较语义为严格 !==，NaN 与 NaN 视为不等仍通知 | AC-1.3 |
| R-4 | 边界 | `UIUtils.makeObserved` 入参为 @ObservedV2 类实例 | 原样返回，不代理不包装（观测能力来自编译期降级骨架，`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginUiUtils.ts:34-49` 行为表） | 与动态前端"JSON.parse 后需 makeObserved"场景不同：静态侧 @ObservedV2 实例本身即骨架完备 | AC-1.4 |
| R-5 | 边界 | `@Trace` 装饰未被 @ObservedV2 装饰的类 | 不具备本规格定义的观测行为；SDK 声明 @Trace 必须与 @ObservedV2 配合且仅在 @ObservedV2 类中生效（`interface/sdk-js/api/@internal/component/ets/common.d.ts:752-753`） | 约束为 SDK 声明层契约；运行时缺省行为为无观测 | AC-1.5 |
| R-6 | 行为 | 组件 build 执行 | `OBSERVE.renderingComponent` 保存→切换（V2 组件 `RenderingComponentV2`、V1 组件 `RenderingComponentV1`）→build→恢复；struct 实例化窗口置 `RenderingPause`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/ArkStructBase.ets:156-161`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/ArkStructBase.ets:103-106`） | 相位切换为直写属性，无独立 begin/end API | AC-2.1 |
| R-7 | 行为 | 渲染相位 ≥ RenderingComponentV1 时 addRef | 相位分支：组件阶段读取 `__metaDependency_.value` 注册增量引擎依赖；相位 ≥ RenderingMonitor 时将 `renderingComponentRef.weakThis` 加入 `bindingRefs_` 并登记反向绑定（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts:132-153`） | 相位常量定义见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeSingleton.ts:37-43`（-1/0/1/2/3/4/5） | AC-2.2 |
| R-8 | 边界 | renderingComponent ≤ RenderingComponent(0) 且无动态兼容 hook | addRef 直接返回不记录依赖（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts:133-137`） | 启用动态兼容 hook（registerDynamicHookFunc）时仍调用 dynamicAddRefFunc | AC-2.3 |
| R-9 | 行为 | V1 组件渲染期读取观测对象 | `shouldAddRef`：renderingComponent ≥ RenderingComponentV2 时恒记录；等于 RenderingComponentV1 时要求宿主 renderId 与 renderingId 一致（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeSingleton.ts:118-123`） | 接口代理的 setV1RenderId 在 arkts 变体为空实现，V1 renderId 不向代理传播（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/arkts/observeInterfaceProxy.ts:57`） | AC-2.4 |
| R-10 | 行为 | MutableKeyedStateMeta.addRef(key) 调用 | 惰性创建该 key 的独立 MutableStateMeta（宿主为 wildcard LSV target、引擎 MutableState 构造期注入），注册 ObservedObjectRegistry 后调用其 addRef（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts:236-257`） | 增量引擎不允许建树期间创建 mutableState，故构造期注入 | AC-2.5 |
| R-11 | 行为 | fireChange 且 bindingRefs_ 非空 | 遍历存活 WeakRef 调 `ObserveSingleton.instance.addDirtyRef(trackedObject, this.target_ 解引用)` 路由至对应脏集并 `updateDirtySyncMonitorPaths()`；死引用就地清理（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts:160-172`；路由实现 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeSingleton.ts:137-149`） | target_ 以 WeakRef 持有防循环引用 | AC-3.1 |
| R-12 | 行为 | fireChange 且 hasFired 未置位且有引擎依赖 | `changeMutableState()` 自增 metaValue 使依赖 IncrementalNode 失效；`ArkUIAniModule._CustomNode_RequestFrame()` 请求一帧，`StateUpdateLoop.canRequestFrame` 同帧去重；已 fire 过则跳过（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts:173-179`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts:186-188`） | canRequestFrame 每帧在 ArkUIEntry.enter 重置 | AC-3.2 |
| R-13 | 异常 | @Computed 求值期间写 @Trace 属性 | 抛出 'Attempt to modify state variables from @Computed function'（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts:157-159`） | 异常为运行时 Error，非错误码 | AC-3.3 |
| R-14 | 恢复 | 变更发生在 applyTaskDelayMutableStateChange 任务内 | 引擎变更队列化，帧循环 `makeDelayedMutableStateChanges()` 统一冲刷（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeSingleton.ts:421-430`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeSingleton.ts:440-452`） | renderingComponent === RenderingComponent(0) 时任务直通不排队 | AC-3.4 |
| R-15 | 行为 | MutableKeyedStateMeta.fireChangeBatch(keys) 调用 | 各 key 独立 fireChange，通配同步 Monitor 批次内合并为一次触发（begin/endSyncMonitorBatch，`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts:269-283`） | 仅合流同步 Monitor 通配绑定；非同步 Monitor 仍逐 key 触发 | AC-3.5 |
| R-16 | 行为 | V2 装饰变量（@Local/@Param 等）赋值 | `uiUtils.autoProxyObject`：非对象或已观测或非内置类型原样返回；Array/Map/Set/Date 按运行时类名经派发表包装（allowDeep=true、isAPI=false）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/uiUtilsImpl.ts:167-184`；调用点 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLocal.ts:59`） | 不包装普通类实例与对象字面量（静态侧类实例观测来自编译期降级） | AC-4.1 |
| R-17 | 行为 | WrappedArray 变更操作 | 长度变更操作 fireChangeBatch([OB_LENGTH, OB_ARRAY_ANY_KEY])；非长度操作（sort/copyWithin/fill/reverse）仅 fire OB_ARRAY_ANY_KEY（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeWrappedArray.ts:95-104`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeWrappedArray.ts:302-341`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeWrappedArray.ts:228-238`） | key 常量 OB_ARRAY_ANY_KEY='__OB_ANY_INDEX'、OB_LENGTH='__OB_LENGTH' | AC-4.2 |
| R-18 | 行为 | WrappedMap.set(key, val) | 新增 key：批次 fire OB_LENGTH 与 OB_MAP_ANY_PROPERTY；key 存在且值变化：批次内 fire String(key) 与 OB_MAP_ANY_PROPERTY；key 存在且值相同：no-op 不通知（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeWrappedMap.ts:104-130`） | delete/clear 批次 fire per-key + OB_MAP_ANY_PROPERTY + OB_LENGTH | AC-4.3 |
| R-19 | 边界 | WrappedSet add/delete/clear | 成员状态实际变化时批次内 fire String(val)、OB_SET_ANY_PROPERTY 与 OB_LENGTH；已存在成员重复 add 不通知；元素不做嵌套观测包装（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeWrappedSet.ts:101-118`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeWrappedSet.ts:155-197`） | Set 元素不包装与 Array/Map 值惰性转换形成对照 | AC-4.4 |
| R-20 | 行为 | WrappedDate setter/getter | setter 执行后单一非键控 IMutableStateMeta fireChange；getter 读取时 conditionalAddRef 记录依赖（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeWrappedDate.ts:44-56`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeWrappedDate.ts:922-930`） | V2 标签为 __metaBuiltInV2Key_（与 Array/Map/Set 的 __metaBuiltInV2_ 命名不同，DFX 分类已兼容） | AC-4.5 |
| R-21 | 行为 | 接口对象字面量经 UIUtils.makeObserved 转换 | `StateMgmtTool.createProxy` 以目标类接口集 + JsonReplacer 创建 reflect.Proxy，InterfaceProxyHandler 安装键控 meta `__metaInterfaceMakeObserved_`；get 陷阱：非函数值且 shouldAddRef 时记 addRef(varName)，按 allowDeep 惰性深转换并经 %%set- 回写；set 陷阱：值变化时 fireChange(varName) + executeOnSubscribingWatches(varName)（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/arkts/stateMgmtTool.ts:98-103`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/arkts/observeInterfaceProxy.ts:36-47`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/arkts/observeInterfaceProxy.ts:107-151`） | setter 未变化不通知；反射调用异常仅 console.log 记录不中断 | AC-4.6 |
| R-22 | 边界 | allowDeep=false 的转换路径 | makeObservedEntrance 原样返回（V1 makeV1Observed 浅观测）；API 与 V2 路径手动置 true 启用深观测（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/uiUtilsImpl.ts:118-129`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/uiUtilsImpl.ts:147-165`） | 深浅标志同时决定包装类 meta 标签（V1/V2/MakeObserved 三态） | AC-5.1 |
| R-23 | 边界 | isAPI=true 的 makeObserved 包装 | 同一原始对象经 observedMap/deepObservedMap WeakMap 缓存复用同一实例；isAPI=false 每次新包装（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/uiUtilsImpl.ts:33-56`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/uiUtilsImpl.ts:63-116`） | 已观测值（ObserveWrappedBase/代理）跳过重复包装 | AC-5.2 |
| R-24 | 行为 | 深观测下读取嵌套值 | 接口代理 get / WrappedArray.$_get / WrappedMap.get 将嵌套 Array/Map/Set/Date/对象字面量惰性转换为观测形态并回写目标存储，再次读取返回同一观测实例（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/arkts/observeInterfaceProxy.ts:117-131`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeWrappedArray.ts:107-120`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeWrappedMap.ts:217-232`） | 写路径（接口代理 set）存原始值，转换发生在读取期 | AC-5.3 |
| R-25 | 边界 | 静态 V2 装饰变量持有动态前端 V2 对象 | `enableCompatibleObservedV2ForStaticMeta` 在对象上安装 __staticCompatibleMetaFunc__ 三闭包（创建/记录/更新静态 meta），动态侧读写时经 applyTaskDelayMutableStateChange 延迟驱动静态 MutableStateMeta（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:1328-1344`；安装点 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopBackingValue.ts:59-68`） | 完整互操作契约归 07-02-14，本域仅声明边界 | AC-5.4 |

---

## 验证映射

| 编号 | 对应规格项 | 验证方式 | 验证重点 |
|------|------------|----------|----------|
| VM-1 | R-1、R-2、R-3 / AC-1.1、AC-1.2、AC-1.3 | 单元测试（Panda SDK） | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uiplugin_custom_arrays.ts:65-98`（@Trace 降级形态与 fireChange 计数）、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginObservedObject3.ts:77-126`（makeMutableStateMeta 骨架、conditionalAddRef 门控、setter 通知），经 `make -f tests/Makefile` 运行 |
| VM-2 | R-4、R-5 / AC-1.4、AC-1.5 | 单元测试 + SDK 声明走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginUiUtils.ts:34-49`（@ObservedV2 类对象原样返回行为表）与 `interface/sdk-js/api/@internal/component/ets/common.d.ts:752-753`（@Trace 配合约束）对照 |
| VM-3 | R-6、R-8 / AC-2.1、AC-2.3 | 代码走查 + 单元测试 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/ArkStructBase.ets:156-181` 相位保存/切换/恢复与 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts:133-137` 非渲染期 no-op 分支；uipluginObservedObject3.ts 相位用例佐证 |
| VM-4 | R-7、R-9 / AC-2.2、AC-2.4 | 单元测试（addRef 计数） | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginObservedObject3.ts:429-480`（V1 renderId 匹配与 V2 全局记录两组计数用例） |
| VM-5 | R-10 / AC-2.5 | 单元测试 + 代码走查 | 键控 meta 惰性创建（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts:236-257`）；uipluginMonitorAsyncSyncArray 等用例覆盖 per-key 通道 |
| VM-6 | R-11、R-12 / AC-3.1、AC-3.2 | 单元测试（fireChange 计数）+ 代码走查 | StateTracker fireChangeCnt 用例（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginObservedObject3.ts:474-478`）；走查 hasFired 与 canRequestFrame 同帧去重 |
| VM-7 | R-13 / AC-3.3 | 单元测试（异常路径） | @Computed 求值期写状态抛 'Attempt to modify state variables from @Computed function'（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts:157-159`）；现无专用 ut；规划于测试补录任务新增（@Computed 写状态异常用例） |
| VM-8 | R-14、R-15 / AC-3.4、AC-3.5 | 单元测试 + 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/` 下 uipluginMonitorAsyncSyncArray.ts 等同步 Monitor 批次用例；走查 makeDelayedMutableStateChanges 冲刷路径 |
| VM-9 | R-16、R-21 / AC-4.1、AC-4.6 | 单元测试 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginUiUtils.ts:56-141`（Array/Map/Set/Date/接口对象字面量包装用例）；autoProxyObject 调用点走查 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLocal.ts:59` |
| VM-10 | R-17、R-18、R-19、R-20 / AC-4.2、AC-4.3、AC-4.4、AC-4.5 | 单元测试 + 代码走查 | 集合变更通知模式：`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeWrappedArray.ts:95-341`（长度/非长度操作两档）、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeWrappedMap.ts:104-130`（三态 set）、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeWrappedSet.ts:101-197`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeWrappedDate.ts:922-930`；uiplugin 自定义集合用例佐证 |
| VM-11 | R-22、R-23、R-24 / AC-5.1、AC-5.2、AC-5.3 | 单元测试 + 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginUiUtils.ts:110-141`（同一对象字面量两次 makeObserved 返回同一代理实例）；走查 makeObservedEntrance 深浅门控与惰性回写 |
| VM-12 | R-25 / AC-5.4 | 代码走查（互操作边界） | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:1328-1344` 三闭包安装与 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopBackingValue.ts:59-68` 安装点；完整契约归 07-02-14 |

---

## API 变更分析

### 新增 API

| API 名称 | 开放范围 | 入参概要 | 返回值 | 错误码范围 | 功能描述 | 关联 AC |
|----------|----------|----------|--------|------------|----------|---------|
| `ObservedV2` | Public（ArkTS 类装饰器契约，@kit ArkUI） | 无参数（装饰 class） | 装饰后的 class（保留原构造） | N/A | 标记 class 为 V2 可观察数据模型，配合 `Trace` 实现属性级深度观测；静态范式 `@since 23 static`、动态范式 `@since 12 dynamic` | AC-1.1、AC-1.4、AC-1.5 |
| `Trace` | Public（ArkTS 属性装饰器契约，@kit ArkUI） | 无参数（装饰属性） | 装饰后的属性（编译期降级为观测骨架） | N/A | 声明 @ObservedV2 类的可观察属性；须与 `ObservedV2` 配合使用 | AC-1.1、AC-1.2、AC-1.3、AC-1.5 |

> 本域运行时转换与观测 API（`UIUtils.makeObserved`、`STATE_MGMT_FACTORY.makeMutableStateMeta`、`IMutableStateMeta.addRef/fireChange`、`IMutableKeyedStateMeta.addRef/fireChange/fireChangeBatch`、`autoProxyObject`）为仓内运行时契约，公共 SDK 未声明，以仓内声明为准（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decorator.ts:177-192`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decorator.ts:248-250`）。

### 变更/废弃 API

| API 名称 | 变更类型 | 影响场景 | 迁移指引 | 关联 AC |
|----------|----------|----------|----------|---------|
| 无 | 无 | 本特性为已有实现补录，未变更或废弃既有 API | N/A | N/A |

---

## 接口规格

### 接口定义

**[ArkTS 装饰器] ObservedV2**

| 属性 | 值 |
|------|-----|
| 函数签名 | `declare const ObservedV2: ClassDecorator`（动态范式）；静态范式声明为 `export declare @interface ObservedV2 {}` |
| 返回值 | 被装饰的 class 本身（编译期标记，运行时保留原构造行为） |
| 开放范围 | Public（ArkTS 契约，@kit ArkUI；声明见 `interface/sdk-js/api/@internal/component/ets/common.d.ts:546` 与 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:385`） |
| 错误码 | N/A（约束由编译器执行） |
| 关联 AC | AC-1.1、AC-1.4、AC-1.5 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| 装饰目标 | class | 是 | 无 | 仅可装饰 class；@Trace 属性观测仅在 @ObservedV2 类中生效 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | @ObservedV2 装饰含 @Trace 属性的 class 并实例化 | @Trace 属性经编译期降级具备属性级观测能力 | AC-1.1 |
| 2 | @ObservedV2 实例传入 UIUtils.makeObserved | 原样返回，不重复包装 | AC-1.4 |
| 3 | @ObservedV2 单独使用（无 @Trace） | 类本身无属性观测能力（观测能力由 @Trace 降级骨架提供） | AC-1.5 |

**[ArkTS 装饰器] Trace**

| 属性 | 值 |
|------|-----|
| 函数签名 | `declare const Trace: PropertyDecorator`（动态范式）；静态范式声明为 `export declare @interface Trace {}` |
| 返回值 | 编译期降级为 `__backing_<prop>` + `__meta_<prop>` + conditionalAddRef/fireChange 访问器 |
| 开放范围 | Public（ArkTS 契约，@kit ArkUI；声明见 `interface/sdk-js/api/@internal/component/ets/common.d.ts:763` 与 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:396`） |
| 错误码 | N/A（@Computed 求值期写状态抛运行时异常，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts:157-159`） |
| 关联 AC | AC-1.1、AC-1.2、AC-1.3、AC-1.5 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| 装饰目标 | class 属性 | 是 | 无 | 须位于 @ObservedV2 装饰的类中，否则无观测行为 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | 渲染相位读取 @Trace 属性 | conditionalAddRef 门控后 addRef 记录依赖，返回后备值 | AC-1.2 |
| 2 | 赋值且新值严格不等 | 写后备值、fireChange、执行订阅 watch | AC-1.3 |
| 3 | 赋值与新值相等 | 不通知 | AC-1.3 |
| 4 | @Computed 求值期间赋值 | 抛运行时异常 | AC-3.3 |

**[仓内运行时] IStateMgmtFactory.makeMutableStateMeta**

| 属性 | 值 |
|------|-----|
| 函数签名 | `makeMutableStateMeta(observedObject: IObservedObject | undefined, propertyName: string): IMutableStateMeta` |
| 返回值 | `IMutableStateMeta` — 属性级观测元数据 |
| 开放范围 | InnerApi（仓内运行时契约，公共 SDK 未声明，以仓内声明为准；`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decorator.ts:248-250`） |
| 错误码 | N/A |
| 关联 AC | AC-1.1、AC-2.5 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| observedObject | IObservedObject | 否 | 无 | 作为 wildcard LSV target 以 WeakRef 捕获；传入时向 ObservedObjectRegistry 注册 |
| propertyName | string | 是 | 无 | meta 信息标签（DFX 分类依据） |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | 传入宿主对象与属性名 | 构造 MutableStateMeta 并注册 ObservedObjectRegistry，返回 meta | AC-1.1 |
| 2 | observedObject 为 undefined | 仅构造 meta，不做注册 | AC-1.1 |

**[仓内运行时] IMutableStateMeta.addRef / IMutableKeyedStateMeta.addRef(key)**

| 属性 | 值 |
|------|-----|
| 函数签名 | `addRef(): void`；键控变体 `addRef(key: string): void` |
| 返回值 | void |
| 开放范围 | InnerApi（仓内运行时契约；`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decorator.ts:177-192`） |
| 错误码 | N/A |
| 关联 AC | AC-2.2、AC-2.3、AC-2.4、AC-2.5 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| key | string | 键控变体必填 | 无 | 首次触达该 key 时惰性创建子 meta |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | 组件渲染相位调用 | 读取引擎 MutableState 值注册 IncrementalNode 依赖 | AC-2.2 |
| 2 | Monitor/@Computed/PersistenceV2 相位调用 | bindingRefs_ WeakRef 双向绑定 | AC-2.2 |
| 3 | 非渲染期（≤ 0）且无动态兼容 hook | 直接返回 | AC-2.3 |
| 4 | 键控 addRef(key) 首次调用 | 惰性创建子 meta 并注册后 addRef | AC-2.5 |

**[仓内运行时] IMutableStateMeta.fireChange / IMutableKeyedStateMeta.fireChange(key) / fireChangeBatch(keys)**

| 属性 | 值 |
|------|-----|
| 函数签名 | `fireChange(): void`；`fireChange(key: string): void`；`fireChangeBatch(keys: ReadonlyArray<string>): void` |
| 返回值 | void |
| 开放范围 | InnerApi（仓内运行时契约；`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decorator.ts:177-192`） |
| 错误码 | N/A（@Computed 求值期写状态抛运行时异常） |
| 关联 AC | AC-3.1、AC-3.2、AC-3.3、AC-3.5 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| key | string | fireChange 必填 | 无 | 对应属性名/集合成员 key |
| keys | ReadonlyArray | fireChangeBatch 必填 | 无 | 一组逻辑变更涉及的 key |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | bindingRefs_ 非空 | addDirtyRef 脏路由 + 同步 Monitor 路径更新 | AC-3.1 |
| 2 | hasFired 未置位且有引擎依赖 | 引擎失效 + 请求一帧（同帧去重） | AC-3.2 |
| 3 | @Computed 求值期间 | 抛 'Attempt to modify state variables from @Computed function' | AC-3.3 |
| 4 | fireChangeBatch 多 key 通配绑定 | 通配同步 Monitor 批次内仅触发一次 | AC-3.5 |

**[ArkTS 转换入口] UIUtils.makeObserved**

| 属性 | 值 |
|------|-----|
| 函数签名 | `static makeObserved<T extends object | null | undefined>(source: T): T`；`static makeObserved<T extends object | null | undefined>(source: T, allowDeep: boolean): T` |
| 返回值 | `T` — 观测形态的入参对象 |
| 开放范围 | InnerApi（仓内运行时契约，公共 SDK 未声明，以仓内声明为准；`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/utils.ts:127-133`） |
| 错误码 | N/A |
| 关联 AC | AC-1.4、AC-4.6、AC-5.2 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| source | object/null/undefined | 是 | 无 | 非对象、已观测值、@ObservedV2 类实例原样返回 |
| allowDeep | boolean | 否 | true（单参数重载） | false 时不做嵌套深转换 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | Array/Map/Set/Date 入参 | 包装为对应 Wrapped* 类并缓存复用 | AC-5.2 |
| 2 | 接口类型对象字面量入参 | 创建 InterfaceProxyHandler 代理（键控 meta） | AC-4.6 |
| 3 | @ObservedV2 类实例入参 | 原样返回 | AC-1.4 |
| 4 | 同一对象第二次入参 | 返回缓存的同一实例 | AC-5.2 |

---

## 兼容性声明

- **已有 API 行为变更:** 否。本特性为已有实现补录，无既有 API 行为变化。
- **配置文件格式变更:** 否。
- **数据存储格式变更:** 否。观测元数据为运行时内存结构，不持久化（PersistenceV2 序列化契约归 07-02-13）。
- **最低支持版本:** 静态范式 API 23（`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:382`、`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:393` 标注 `@since 23 static`）；动态范式同名装饰器 API 12 起（`interface/sdk-js/api/@internal/component/ets/common.d.ts:546`、`interface/sdk-js/api/@internal/component/ets/common.d.ts:763`，07-02-05 基线）。
- **API 版本号策略:** 装饰器声明按范式分别标注（static/dynamic）；运行时转换与观测 API 为仓内契约，不随公共 SDK 版本演进。
- **仓内声明与公共 SDK 的关系:** `UIUtils.makeObserved`、`STATE_MGMT_FACTORY.makeMutableStateMeta`、`IMutableStateMeta`/`IMutableKeyedStateMeta` 系列为公共 SDK 未声明的仓内运行时 API，以仓内声明为准（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decorator.ts:177-192`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/utils.ts:127-133`）。
- **与动态前端（07-02-05）的语义对齐:** 两端 @ObservedV2/@Trace 源码形态与可观察语义一致；实现通道独立——动态侧经 `trackInternal` 运行时安装 getter/setter，静态侧经 UIPlugin 编译期降级为 meta 骨架；跨前端对象互操作经 `enableCompatibleObservedV2ForStaticMeta` 兼容通道（完整契约归 07-02-14）。

---

## 架构约束

| 关键约束 | 约束说明 | 影响 AC |
|----------|----------|---------|
| 编译期降级而非运行时代理 | @Trace 观测能力来自 UIPlugin 编译降级骨架；运行时仅对接口对象字面量与内置集合做代理/包装 | AC-1.1、AC-1.4、AC-4.6 |
| 依赖双通道 | 组件依赖存增量引擎 MutableState；@Monitor/@Computed/PersistenceV2 依赖存 bindingRefs_ WeakRef 双向绑定 | AC-2.2 |
| 相位门控 | 所有 addRef 依赖记录以 ObserveSingleton.renderingComponent 相位为准（-1/0/1/2/3/4/5） | AC-2.1、AC-2.3、AC-2.4 |
| 一次逻辑变更一帧 | hasFired 与 StateUpdateLoop.canRequestFrame 共同保证同帧多次 fire 仅一次引擎失效与帧请求 | AC-3.2 |
| @Computed 只读 | @Computed 求值期间禁止写状态（运行时异常） | AC-3.3 |
| 集合通知两档 | 长度变更操作走 fireChangeBatch([OB_LENGTH, 通配 key])，非长度操作仅 fire 通配 key | AC-4.2、AC-4.3、AC-4.4 |
| 范式边界 | @Computed/@Monitor/@SyncMonitor 归 07-02-11；PersistenceV2/AppStorageV2 序列化归 07-02-13；动态/静态互操作契约归 07-02-14 | AC-5.4 |

---

## 非功能性需求

| 类型 | 指标/阈值 | 验证方式 | 证据 |
|------|-----------|----------|------|
| 性能 | 一次逻辑变更仅请求一帧（canRequestFrame 帧内去重）；键控子 meta 惰性创建避免未触达 key 的开销；非渲染期 addRef 零开销返回 | 代码走查 + 单元测试计数 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts:173-179`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts:236-257` |
| 内存 | target_ 与 bindingRefs_ 均为 WeakRef，避免 meta→对象→meta 循环强引用；meta 终结时经 FinalizationRegistry 释放引擎 MutableState | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts:84-91`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts:68-73` |
| 可靠性 | 死引用就地清理与跟踪注册表终结回调，防 WeakRef 泄漏累积 | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts:160-172` |
| 可观测性 | 观测对象类型分类（TRACE/BUILTIN_V2/INTERFACE_MAKEOBSERVED 等）与 V2_UI/V2_NO_UI 原因串支持 DFX dump | 走查 + dump 输出 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/stateMgmtDFX.ts:395-437` |
| 可测试性 | 测试工厂替换（mock FactoryInternal）提供 addRef/fireChange 计数；Panda SDK make 链路运行 uiplugin* 回归 | 单元测试 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/Makefile:143-163`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/test.ts:17-41` |

---

## 多设备适配声明

| 设备类型 | 行为差异 | 规格/约束 | 验证方式 | 证据 |
|----------|----------|-----------|----------|------|
| 手机 | 基准形态 | 观测链路与设备形态无关 | 公共用例 | 无 |
| 平板 | 无行为差异 | 与手机共用同一链路与契约 | 公共用例 | 无 |
| 折叠屏 | 无行为差异 | 观测相位与帧请求不随折叠态变化 | 公共用例 | 无 |

---

## 全局特性影响

| 特性 | 适用？ | 结论 | 关联场景 |
|------|--------|------|----------|
| 无障碍 | 否 | 数据对象观测不直接参与无障碍树构建 | N/A |
| 大字体 | 否 | 观测行为与字体缩放无关 | N/A |
| 深色模式 | 否 | 观测行为与深浅色模式无关 | N/A |
| 多窗口/分屏 | 否 | 观测相位由组件 build 驱动，与窗口数量无关 | N/A |
| 多用户 | 否 | 观测元数据为应用进程内内存结构 | N/A |
| 版本升级 | 是 | 静态范式自 API 23 提供声明；同名装饰器动态范式 API 12 起提供（07-02-05） | AC-1.4 |
| 生态兼容 | 是 | 与动态前端 V2 对象经 enableCompatibleObservedV2ForStaticMeta 互操作（完整契约 07-02-14）；ArkUI-X 参考实现不在本仓 | AC-5.4 |

---

## Spec 自审清单

- [x] 全文未出现任何占位符标记
- [x] 所有 AC 使用 WHEN/THEN 格式，可独立测试
- [x] 范围边界明确（做什么/不做什么清晰）
- [x] 无语义模糊表述
- [x] AC 与规则表交叉一致（每个 AC 至少关联一条规则，每条规则至少关联一个 AC）
- [x] 规则表每条通过 5 项质量检查

---

## context-references

```yaml
context-queries:
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "static frontend stateManagement MutableStateMeta addRef fireChange phase branching and incremental engine dependency"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "arkoala InterfaceProxyHandler reflect.Proxy get set traps keyed meta lazy deep conversion"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "WrappedArray WrappedMap WrappedSet WrappedDate observation fireChangeBatch wildcard keys"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "enableCompatibleObservedV2ForStaticMeta interop closures dynamic frontend V2 observed object"
```

**关键文档：**

- `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:377-396`：静态范式 @ObservedV2/@Trace 声明（@since 23 static）。
- `interface/sdk-js/api/@internal/component/ets/common.d.ts:525-546`：动态范式 ObservedV2 声明与语义说明。
- `interface/sdk-js/api/@internal/component/ets/common.d.ts:743-763`：动态范式 Trace 声明与配合约束。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts`：观测核心全量实现。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decorator.ts`：工厂与接口契约。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/uiUtilsImpl.ts`：观测转换入口与缓存。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/Makefile:143-163`：测试编译运行链路。
