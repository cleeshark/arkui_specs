# 架构设计

> 07-02-12 静态V2数据对象内状态管理功能域的架构设计文档。本域覆盖 ArkUI 静态前端（ArkTS 1.2 / arkoala / Panda VM）对 V2 数据对象级可观察能力的适配：静态侧 `@ObservedV2`/`@Trace`（通过 **UIPlugin 转换** 为对应的 `IMutableStateMeta`/`MutableStateMeta` 完成观测代理安装，不直接复用动态前端的 `trackInternal`/`ObserveV2`）、`@Computed`（惰性求值 + 缓存只读计算属性）、`@Monitor`/`@SyncMonitor`（路径感知变化监听，由 07-02-11 提供）。本文档在域占位基线上按 5B 增量合并方式并入 Feat-01（@ObservedV2/@Trace V2 可观察数据模型）的架构内容：调用链层级、关键设计决策、数据模型与详细设计。

## 设计元数据

| 字段 | 内容 |
|------|------|
| Design ID | DESIGN-Func-07-02-12 |
| 关联需求 | 已有能力补录（无独立 requirement.md） |
| 关联 Epic | 无 |
| 目标 Feature | Feat-01（@ObservedV2/@Trace V2 可观察数据模型 — UIPlugin 转换 MutableStateMeta） |
| 复杂度 | 高 |
| 目标版本 | 静态范式 API 23 起（`@since 23 static`）；动态范式同名装饰器 API 12 起（07-02-05 基线） |
| Owner | ArkUI SIG |
| 状态 | Baselined（已有实现补录） |
| FuncID | 07-02-12 |
| 源码根 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/`（静态前端 arkoala V2 数据对象观测适配） |
| SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:377-396`（@ObservedV2/:385、@Trace/:396，@since 23 static）；动态范式对照 `interface/sdk-js/api/@internal/component/ets/common.d.ts:546`、`interface/sdk-js/api/@internal/component/ets/common.d.ts:763` |
| 测试入口 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/`（Panda SDK，`make -f tests/Makefile`，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/Makefile:143-163`） |
| 前置依赖 | 07-02-05（V2 数据对象 — 动态前端 @ObservedV2/@Trace 语义基线）、07-02-11（静态 V2 组件内 — ObserveV2 单例与 trackInternal 提供方） |
| 下游影响 | 07-02-14（互操作 — 静态可观察对象跨前端共享） |
| 关键错误码 | 无专属错误码；@Computed 求值期写状态抛运行时异常（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts:157-159`） |

## 规划范围

本域计划覆盖以下内容：

- 静态前端 `@ObservedV2` 类装饰器与 `@Trace` 属性观测：经 **UIPlugin 转换** 为 `MutableStateMeta`/`MutableKeyedStateMeta`（addRef/fireChange 通道）
- 静态前端 V2 数据对象的 getter/setter 响应式安装与惰性集合代理
- 与动态前端 V2 数据对象观测的语义对齐（与 07-02-05 协同）

> 注：`@Computed`/`@Monitor`/`@SyncMonitor` 归 07-02-11 静态 V2 组件内（装饰变量运行时类）；动态/静态前端互操作的具体机制归 07-02-14 状态管理互操作；本域聚焦静态前端 V2 数据对象级的观测行为。
> Feat-01 已落地上述全部范围：@ObservedV2/@Trace 编译期降级契约、addRef/fireChange 双通道、内置集合与接口对象观测包装、深浅转换语义，详见 Feat-01 规格与本文档各章（Feat-01）增量内容。

## 需求基线

| 项 | 补充说明 |
|----|----------|
| 能力边界 | 静态前端 V2 数据对象级观测 = @ObservedV2/@Trace 编译期降级骨架 + MutableStateMeta/MutableKeyedStateMeta 运行时通道；不含组件级装饰变量（07-02-11）、应用级存储（07-02-13）、跨前端互操作契约（07-02-14） |
| 语义对齐 | 与动态前端（07-02-05）@ObservedV2/@Trace 可观察语义保持一致：属性级精确追踪、嵌套每层装饰、严格 !== 变更判定 |
| 实现通道独立性 | 静态侧不引用动态侧 `trackInternal`/`ObserveV2` 实现；依赖注册与失效经由增量引擎（`koala_projects/incremental/runtime/src/states/State.ts`）与 ObserveSingleton 相位机制 |
| 公共契约 | @ObservedV2/@Trace 装饰器为公共 ArkTS API（@kit ArkUI），静态范式 @since 23、动态范式 @since 12 |

## 上下文和现状

### 涉及仓和模块

| 仓库 | 补充架构说明 |
|------|--------------|
| arkui_ace_engine | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/`（观测核心、转换层、集合包装、DFX 与测试全套实现）；`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/ArkStructBase.ets`（渲染相位切换）；`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets`（动态兼容通道边界） |
| interface/sdk-js | `api/arkui/stateManagement/decorator.static.d.ets`（静态范式装饰器公共声明，规格对照）；`api/@internal/component/ets/common.d.ts`（动态范式同名声明对照） |
| 增量引擎（仓内） | `frameworks/bridge/arkts_frontend/koala_projects/incremental/runtime/src/states/State.ts`（GlobalStateManager/MutableState/IncrementalNode，依赖注册与失效的外部依赖方） |

### 调用链层级分析

| 层 | 模块 | 职责 | 修改类型 |
|----|------|------|----------|
| L1 应用源码层 | @ObservedV2 class + @Trace 属性 | 声明 V2 可观察数据模型 | 已有实现补录（Feat-01 规格化） |
| L2 SDK 声明层 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets` | @ObservedV2/@Trace 公共契约（@since 23 static） | 只读契约对照 |
| L3 编译转换层 | UIPlugin 编译降级 | @Trace 属性降级为 `__backing_<prop>` + `__meta_<prop>` + conditionalAddRef/fireChange 访问器（降级形态见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uiplugin_custom_arrays.ts:65-98`） | 已有实现补录（Feat-01 规格化） |
| L4 工厂契约层 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decorator.ts` + `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateMgmtFactory.ts` | IMutableStateMeta/IMutableKeyedStateMeta 接口与 makeMutableStateMeta 构造（宿主注册 ObservedObjectRegistry） | 已有实现补录（Feat-01 规格化） |
| L5 观测转换层 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/uiUtilsImpl.ts` + `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/utils.ts` + `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/arkts/stateMgmtTool.ts` | makeObserved/autoProxyObject/makeObservedEntrance 三条转换路径、WeakMap 缓存、reflect.Proxy 创建 | 已有实现补录（Feat-01 规格化） |
| L6 代理/包装层 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/arkts/observeInterfaceProxy.ts` + `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeWrappedArray.ts` 等四个集合包装 | 接口对象字面量代理（键控 meta）与 Array/Map/Set/Date 包装类（通配 key 批次通知） | 已有实现补录（Feat-01 规格化） |
| L7 观测核心层 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts` | MutableStateMeta/MutableKeyedStateMeta：addRef 相位分支、fireChange 脏路由与引擎失效、fireChangeBatch 通配合并 | 已有实现补录（Feat-01 规格化） |
| L8 渲染相位层 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeSingleton.ts` + `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/ArkStructBase.ets` | renderingComponent 相位（-1~5）、addDirtyRef 脏路由、延迟变更队列与帧循环 | 已有实现补录（Feat-01 规格化） |
| L9 增量引擎层 | `frameworks/bridge/arkts_frontend/koala_projects/incremental/runtime/src/states/State.ts` | MutableState 值读取注册 IncrementalNode 依赖、值变更失效依赖节点 | 外部依赖（本域不修改） |
| L10 互操作边界层 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets` + `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopBackingValue.ts` | 动态前端 V2 对象兼容通道（__staticCompatibleMetaFunc__ 三闭包） | 边界声明（完整契约归 07-02-14） |
| L11 测试层 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/` | uiplugin* 系列模拟编译降级形态的回归测试（Panda SDK make 链路） | 已有实现补录 |

> 检查结论：L1 至 L11 每层职责边界清晰——公共契约只在 L2 声明、转换与包装只面向"非编译期降级"的值形态（接口字面量/内置集合）、观测核心（L7）与相位（L8）解耦于具体包装形态；跨层仅经 IMutableStateMeta/IMutableKeyedStateMeta 契约耦合，无跨层违规调用。

### 适用架构规则

| Rule ID | 适用原因 | 设计结论 | 验证方式 |
|---------|----------|----------|----------|
| OH-ARCH-LAYERING | 涉及编译转换→工厂→转换→包装→核心→相位→引擎的多层调用 | 调用方向单向自上而下；层间仅经 IMutableStateMeta/IMutableKeyedStateMeta 与 IStateMgmtFactory 契约耦合 | 代码评审/依赖检查 |
| OH-ARCH-SUBSYSTEM | 观测核心依赖仓内增量引擎（incremental runtime） | 经 GlobalStateManager 公开 mutableState 工厂调用，无引擎内部依赖 | 代码评审 |
| OH-ARCH-IPC-SAF | 纯进程内运行时能力，无跨进程调用 | 不涉及 IPC/SA | N/A |
| OH-ARCH-API-LEVEL | 公共装饰器 API（@ObservedV2/@Trace）静态范式声明 | @since 23 static；无权限要求；SysCap SystemCapability.ArkUI.ArkUI.Full；运行时转换 API 为仓内契约不入公共 SDK | API 评审/XTS |
| OH-ARCH-COMPONENT-BUILD | 状态管理源随 arkoala-arkts 模块编译进 libarkts_frontend | 模块已在 ace_engine 部件 BUILD.gn 链路登记，本域无新增构建目标 | 构建验证 |
| OH-ARCH-ERROR-LOG | 无专属错误码；@Computed 写状态为运行时异常；观测类型/计数支持 DFX dump | StateMgmtDFX 观测分类（TRACE/BUILTIN_V2/INTERFACE_MAKEOBSERVED）与 functionTrace 日志 | 单测/DFX dump |

## 不涉及项承接

| 维度 | 设计结论 |
|------|----------|
| @Computed/@Monitor/@SyncMonitor 装饰变量运行时 | 归 07-02-11 静态 V2 组件内；本域仅通过 bindingRefs_/addDirtyRef 为其提供依赖记录与脏路由通道 |
| PersistenceV2/AppStorageV2 序列化 | 归 07-02-13 静态 V2 应用内状态管理；本域 Wrapped* 类的 @JSONStringifyIgnore 字段仅为序列化排除约定 |
| 动态/静态前端互操作完整契约 | 归 07-02-14 状态管理互操作；本域仅声明 enableCompatibleObservedV2ForStaticMeta 边界（AC-5.4） |
| 动态前端 trackInternal 通道 | 归 07-02-05；静态侧不引用其实现，仅保持语义对齐 |
| V1 装饰器（@Observed/@Track/@ObjectLink）运行时行为 | 归 07-02-09 静态 V1 数据对象内；本域仅在转换层差异（allowDeep=false、__metaInterfaceV1_ 标签）处对照 |
| 增量引擎内部实现 | 外部依赖方，本域不修改 `incremental/runtime/src/states/State.ts` |

## 关键设计决策

| 决策 ID | 问题 | 推荐方案 | 探索过的替代方案 | 取舍理由 | 影响 |
|---------|------|----------|------------------|----------|------|
| ADR-F1-1 | @Trace 观测能力在静态侧如何安装 | 编译期降级（UIPlugin 生成 `__backing_<prop>` + `__meta_<prop>` + conditionalAddRef/fireChange 访问器），运行时仅构造 meta | 方案一：复用动态前端 trackInternal 运行时安装 getter/setter；方案二：reflect.Proxy 包装类实例 | 静态范式无运行时语法树访问能力；reflect.Proxy 仅适用于接口对象（实现目标类接口集）；编译期降级零运行时安装成本且与源码形态一致 | 观测能力随编译产物固化；@ObservedV2 实例传入 makeObserved 原样返回（AC-1.4） |
| ADR-F1-2 | 依赖记录采用何种存储 | 双通道：组件依赖读取增量引擎 MutableState 值注册 IncrementalNode；@Monitor/@Computed/PersistenceV2 依赖存 bindingRefs_ WeakRef 双向绑定 | 方案一：全部依赖统一存引擎；方案二：全部依赖自建回调表 | 引擎天然负责节点级失效与重建调度；装饰器需要 ID 段脏路由与 GC 语义，引擎不感知；WeakRef 双向绑定配合 FinalizationRegistry 自动清理 | addRef 按相位分支（AC-2.2）；死引用就地清理（AC-3.1） |
| ADR-F1-3 | 变更通知的帧调度 | hasFired 一次性门控 + StateUpdateLoop.canRequestFrame 帧内去重：同帧多次 fire 仅一次引擎失效与一次 _CustomNode_RequestFrame | 方案一：每次 fire 均请求帧；方案二：固定帧末统一冲刷不请求 | 每次失效只请求一帧避免风暴；canRequestFrame 每帧在 ArkUIEntry.enter 重置保证下帧可再请求 | 一次逻辑变更一帧（AC-3.2） |
| ADR-F1-4 | 集合观测的 key 粒度 | MutableKeyedStateMeta 以 Map 惰性派生 per-key 子 meta；长度变更操作 fireChangeBatch([OB_LENGTH, 通配 key])，非长度操作仅 fire 通配 key | 方案一：单一 meta 全集合通知；方案二：逐成员 key 全量维护（含 shift/splice 重排逐 key 重编号） | 惰性 per-key 兼顾精确订阅与未触达 key 零开销；通配 key 覆盖重排类操作免逐 key 重编号；批次合流通配同步 Monitor | AC-2.5、AC-3.5、AC-4.2 |
| ADR-F1-5 | 内置集合的包装形态 | 继承原生类（WrappedArray extends Array 等）实现观测方法覆写 | 方案一：reflect.Proxy 代理集合；方案二：自建观察者容器 API | 静态范式类继承保类型与原生 API 兼容；Proxy 面向接口对象；自建容器破坏 Array/Map/Set 互操作 | AC-4.2 至 AC-4.5 |
| ADR-F1-6 | 转换结果的缓存语义 | isAPI=true（UIUtils.makeObserved）经 WeakMap 缓存复用同一实例；isAPI=false（autoProxy/makeV1Observed）每次新包装 | 方案一：全部路径缓存；方案二：全部路径不缓存 | API 侧需幂等（同一对象同一代理，JSON 序列化与相等比较稳定）；装饰变量赋值路径由 DecoratorBackingValue 持有值无需缓存 | AC-5.2 |
| ADR-F1-7 | meta 到宿主对象的引用方向 | target_ 与 bindingRefs_ 均以 WeakRef 持有，访问路径保证宿主存活（IObservedObject 方法内触发） | 方案一：强引用宿主；方案二：完全不留宿主引用、通知时显式传参 | 强引用形成 meta→对象→meta 循环阻碍 GC；显式传参破坏接口契约（fireChange 无参签名） | 内存安全（NFR 内存项）；wildcard LSV target 构造期捕获 |
| ADR-F1-8 | WrappedDate 的 meta 形态 | 单一非键控 IMutableStateMeta（全部 setter 共用 fireChange）；V2 标签用 __metaBuiltInV2Key_ | 方案一：与 Array/Map/Set 一致用键控 meta + __metaBuiltInV2_ 标签 | Date 全字段 setter 语义等价（一次变更即整体变化），单一 meta 足够；标签差异为现状实现，DFX 分类已兼容 | AC-4.5；标签差异记入风险表 |

## 设计骨架

### 骨架范围

| 骨架项 | 目标 | 不包含 | 验证方式 |
|--------|------|--------|----------|
| 编译期降级契约 | @Trace 属性的 backing/meta 骨架与访问器语义 | 编译器自身实现（不在本仓） | VM-1、VM-2 |
| 依赖记录通道 | addRef 相位分支与键控惰性派生 | 装饰变量自身的依赖管理（07-02-11） | VM-3、VM-4、VM-5 |
| 变更通知通道 | fireChange 脏路由、引擎失效、帧请求去重、延迟冲刷 | Monitor/Computed 的回调执行（07-02-11） | VM-6、VM-7、VM-8 |
| 观测包装 | 集合四类包装 + 接口对象代理 + 三条转换路径 | V1 装饰变量行为（07-02-09） | VM-9、VM-10 |
| 深浅与缓存语义 | allowDeep 门控、WeakMap 缓存、惰性回写 | 动态前端深观测实现（07-02-05） | VM-11 |

### 骨架 Spec 拆分

| Task ID | 目标 | 受影响文件 | AC |
|---------|------|------------|-----|
| TASK-SKELETON-1 | 固化静态前端 V2 数据对象观测全链路行为规格 | `07-frontend/02-state-management/12-static-v2-data-object-state/Feat-01-observedv2-trace-mutable-state-meta-spec.md` | AC-1.1 至 AC-5.4 全集 |

## 后续 Task 拆分

| Task ID | 目标 | 受影响文件 | 依赖 |
|---------|------|------------|------|
| TASK-01 | 已有实现补录：登记静态 V2 数据对象 Feat-01 spec 并完成 design 增量合并 | `07-frontend/02-state-management/12-static-v2-data-object-state/Feat-01-observedv2-trace-mutable-state-meta-spec.md`、`07-frontend/02-state-management/12-static-v2-data-object-state/design.md` | 无 |
| TASK-02 | 测试补录：@Computed 求值期写状态异常、fireChange 同帧去重、V1 renderId 匹配矩阵等专项用例 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/` | TASK-01 |

## API 签名、Kit 与权限

### 新增 API

| API 签名 | 类型 | Kit | d.ts 位置 | 权限要求 | SysCap |
|----------|------|-----|-----------|----------|--------|
| `ObservedV2` | Public | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/@internal/component/ets/common.d.ts:546`；静态范式 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:385` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `Trace` | Public | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/@internal/component/ets/common.d.ts:763`；静态范式 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:396` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `UIUtils.makeObserved` | InnerApi（仓内运行时契约，公共 SDK 未声明） | 无 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/utils.ts:127-133` | 无 | N/A |
| `IStateMgmtFactory.makeMutableStateMeta` | InnerApi（仓内运行时契约，公共 SDK 未声明） | 无 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decorator.ts:248-250` | 无 | N/A |
| `IMutableStateMeta.addRef/fireChange` | InnerApi（仓内运行时契约，公共 SDK 未声明） | 无 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decorator.ts:177-181` | 无 | N/A |
| `IMutableKeyedStateMeta.addRef/fireChange/fireChangeBatch` | InnerApi（仓内运行时契约，公共 SDK 未声明） | 无 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decorator.ts:183-192` | 无 | N/A |

### 变更/废弃 API

| 原有 API | 变更类型 | 新 API | 迁移说明 |
|----------|----------|--------|----------|
| 无 | 无 | 无 | 本域为已有实现补录，未变更或废弃既有 API |

## 构建系统影响

### BUILD.gn 变更

```text
文件路径：无变更
变更说明：本域为已有实现补录。stateManagement 源随 koala_projects/arkoala-arkts 既有 BUILD.gn 链路编译（arkui-ohos 模块内），无新增/修改构建目标。
```

### bundle.json 变更

无变更。本域不新增部件、不修改依赖关系。

## 可选设计扩展

### 架构图

#### 数据对象观测架构图（Feat-01）

```mermaid
graph TB
    subgraph 应用层
        A1["@ObservedV2 class + @Trace 属性（源码形态）"]
    end
    subgraph 编译与声明
        B1["UIPlugin 编译降级<br/>__backing_ + __meta_ 骨架"]
        B2["SDK 声明<br/>decorator.static.d.ets @since 23 static"]
    end
    subgraph 转换层
        C1["UIUtils.makeObserved（isAPI）<br/>WeakMap 缓存"]
        C2["autoProxyObject（V2 装饰变量赋值）"]
        C3["makeV1Observed（V1 浅观测）"]
    end
    subgraph 包装与代理层
        D1["InterfaceProxyHandler<br/>键控 __metaInterfaceMakeObserved_"]
        D2["WrappedArray / WrappedMap<br/>WrappedSet / WrappedDate"]
    end
    subgraph 观测核心
        E1["MutableStateMeta<br/>addRef / fireChange / hasFired"]
        E2["MutableKeyedStateMeta<br/>per-key 惰性派生 + fireChangeBatch"]
    end
    subgraph 相位与引擎
        F1["ObserveSingleton<br/>renderingComponent 相位 / addDirtyRef / 延迟队列"]
        F2["增量引擎 MutableState<br/>IncrementalNode 依赖失效"]
    end
    A1 --> B1
    B1 --> E1
    A1 --> C1
    C1 --> D1
    C1 --> D2
    C2 --> D2
    C3 --> D2
    D1 --> E2
    D2 --> E2
    E1 --> F1
    E2 --> E1
    F1 --> F2
    F2 --> G1["依赖组件下一帧重建"]
```

#### 变更通知时序图（Feat-01）

```mermaid
sequenceDiagram
    participant App as 应用赋值 @Trace 属性
    participant Meta as MutableStateMeta
    participant Obs as ObserveSingleton
    participant Eng as 增量引擎
    participant Frame as 渲染帧调度
    App->>Meta: setter（!== 判定通过）
    Meta->>Meta: fireChange()
    alt bindingRefs_ 非空
        Meta->>Obs: addDirtyRef(trackedObject, target)
        Obs->>Obs: 按 ID 段路由至 PersistenceV2/同步 Monitor/Monitor/Computed 脏集
    end
    alt hasFired 未置位且 hasDependencies
        Meta->>Meta: changeMutableState()（metaValue 自增）
        Meta->>Eng: MutableState 值变更
        Eng->>Eng: 依赖 IncrementalNode 失效
        Meta->>Frame: _CustomNode_RequestFrame()（canRequestFrame 去重）
        Meta->>Meta: hasFired = true
    end
    Frame->>Eng: 下一帧重建依赖节点
```

### 数据流/控制流

| 步骤 | 调用方 | 被调用方 | 数据/接口 | 说明 |
|------|--------|----------|-----------|------|
| 1 | UIPlugin 编译降级 | stateMgmtFactory | `STATE_MGMT_FACTORY.makeMutableStateMeta(this, '<prop>')` | 每个 @Trace 属性一个 meta，宿主注册 ObservedObjectRegistry |
| 2 | 组件 build（ArkStructBase） | observeSingleton | `OBSERVE.renderingComponent = V2/V1 相位` | 相位保存/切换/恢复 |
| 3 | 降级 getter（渲染期） | MutableStateMeta | `addRef()` | 相位分支：引擎值读取或 bindingRefs_ 双向绑定 |
| 4 | 降级 setter（值变化） | MutableStateMeta | `fireChange()` | 脏路由 + 一次性引擎失效 + 帧请求 |
| 5 | Wrapped* 变更操作 | MutableKeyedStateMeta | `fireChangeBatch([OB_LENGTH, 通配 key])` | 通配同步 Monitor 批次合并 |
| 6 | 转换入口（makeObserved/autoProxy） | uiUtilsImpl | WeakMap 查询/包装 | isAPI 缓存复用 |
| 7 | 帧循环 | observeSingleton | `makeDelayedMutableStateChanges()` | 延迟变更队列统一冲刷 |

### 数据模型设计

#### 观测元数据模型（Feat-01）

```typescript
// 契约层（frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decorator.ts:177-192）
interface IMutableStateMeta {
    addRef(): void
    fireChange(): void
    getDependentNodeInfo(): Set<IncrementalNode> | undefined
}
interface IMutableKeyedStateMeta {
    addRef(key: string): void
    fireChange(key: string): void
    fireChangeBatch(keys: ReadonlyArray<string>): void
}

// 实现层（frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts:67-284）
class MutableStateMeta {
    protected __metaDependency_?: MutableState<int32>      // 组件依赖（引擎侧，:76）
    private bindingRefs__?: Set<WeakRef<ITrackedDecoratorRef>> // 装饰器依赖（:77）
    private readonly target_?: WeakRef<Object>             // wildcard LSV 目标（:91）
    private metaValue: int32                                // 自增失效计数（:79）
    private hasFired: boolean                               // 一次性门控（:83）
}
class MutableKeyedStateMeta {
    protected readonly __metaDependencies = new Map<string, MutableStateMeta>() // per-key 惰性派生（:215）
    private observed: WeakRef<IObservedObject> | undefined  // 宿主（:216）
}
```

### 算法与状态机

#### addRef 相位分支状态机（Feat-01）

```mermaid
stateDiagram-v2
    [*] --> addRef调用
    addRef调用 --> 非渲染期: renderingComponent ≤ 0 且无动态 hook
    非渲染期 --> [*]: 直接返回
    addRef调用 --> 装饰器相位: renderingComponent ≥ 3
    装饰器相位 --> [*]: bindingRefs_ WeakRef 双向绑定
    addRef调用 --> 组件相位: 1 ≤ renderingComponent < 3
    组件相位 --> [*]: 读取 __metaDependency_.value 注册 IncrementalNode
```

### 测试性设计

| 测试层级 | 测试目标 | Mock 策略 | 验证方式 |
|----------|----------|-----------|----------|
| 单元测试（Panda SDK） | 降级形态 addRef/fireChange 计数、包装与缓存语义 | `@factoryInternal` 路径映射替换为 mock（TrackedMutableStateMeta 计数）；增量引擎与 Ark 运行时用 mock 简化实现 | `make -f tests/Makefile` 运行 uiplugin* 回归（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/Makefile:143-163`） |
| 设备集成 | 相位切换与帧级刷新 | 无 Mock | 设备 demo 走查（相位/帧行为） |
| 静态走查 | 脏路由 ID 段、延迟队列冲刷 | 无 Mock | 代码走查 + DFX dump |

## 详细设计

### @Trace 编译期降级与 meta 构造

@ObservedV2 类的每个 @Trace 属性由编译器降级为 `__backing_<prop>` 后备字段 + `__meta_<prop>` 元数据 + 观测访问器（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uiplugin_custom_arrays.ts:79-98` 样本）：getter 先以 `conditionalAddRef`（`ObserveSingleton.instance.shouldAddRef(<renderId>)` 门控，`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginObservedObject3.ts:109-113`）调用 `__meta_<prop>.addRef()` 再返回后备值；setter 在严格 !== 判定通过后写后备值、`__meta_<prop>.fireChange()` 并执行 `executeOnSubscribingWatches('<prop>')`。meta 构造经 `STATE_MGMT_FACTORY.makeMutableStateMeta(observedObject, propertyName)`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateMgmtFactory.ts:86-97`）：宿主对象作为 wildcard LSV target 以 WeakRef 构造期捕获（fireChange 免每次传目标参数），并向 ObservedObjectRegistry 注册 meta（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/stateMgmtDFX.ts:497-507`）。

### addRef 依赖记录相位分支

`MutableStateMeta.addRef`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts:132-153`）按渲染相位分支：相位 ≤ RenderingComponent(0) 且未启用动态兼容 hook 时直接返回；相位 ≥ RenderingMonitor(3) 时将 `renderingComponentRef.weakThis` 加入 `bindingRefs_` 并登记反向绑定（@Monitor/@Computed/PersistenceV2 依赖通道）；组件相位读取 `__metaDependency_.value`（惰性创建于 `GlobalStateManager.instance.mutableState<int32>(0, true)`，`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts:107-113`）向增量引擎注册 IncrementalNode 依赖。`shouldAddRef`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeSingleton.ts:118-123`）对 V1 增加 renderId 与 renderingId 一致性要求，V2 相位恒记录。`MutableKeyedStateMeta.addRef(key)`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts:236-257`）惰性派生 per-key 子 meta（引擎 MutableState 构造期注入，因建树期间引擎不允许创建 mutableState）。

### fireChange 通知链路与帧请求

`MutableStateMeta.fireChange`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts:155-184`）：@Computed 求值期写状态直接抛运行时异常（:157-159）；`bindingRefs_` 非空时遍历存活 WeakRef 调 `ObserveSingleton.instance.addDirtyRef`（ID 段路由见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeSingleton.ts:125-149`）并更新同步 Monitor 路径，死引用就地清理；`hasFired` 未置位且有引擎依赖时执行 `changeMutableState()`（metaValue 自增使 IncrementalNode 失效，:186-188）并经 `ArkUIAniModule._CustomNode_RequestFrame()` 请求一帧——`StateUpdateLoop.canRequestFrame` 同帧去重（每帧于 ArkUIEntry.enter 重置）。延迟变更模式：`applyTaskDelayMutableStateChange`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeSingleton.ts:421-430`）将引擎变更队列化，帧循环 `makeDelayedMutableStateChanges()`（:440-452）统一冲刷。`fireChangeBatch`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/mutableStateMeta.ts:276-283`）在 begin/endSyncMonitorBatch 批次内逐 key 触发，绑定多个 key 的通配同步 Monitor 仅回调一次。

### 集合与接口对象观测包装

内置集合经继承原生类包装：`WrappedArray extends Array`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeWrappedArray.ts:28`）、`WrappedMap extends Map`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeWrappedMap.ts:28`）、`WrappedSet extends Set`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeWrappedSet.ts:27`）、`WrappedDate extends Date`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeWrappedDate.ts:23`）。通知模式两档：长度变更操作（length 赋值/push/pop/shift/unshift/splice 等）`fireChangeBatch([OB_LENGTH, 通配 key])`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeWrappedArray.ts:95-104`）；非长度操作（sort/copyWithin/fill/reverse）仅 fire 通配 key（:228-238、:459-502）。`WrappedMap.set` 三态：新 key 批次 fire OB_LENGTH 与 OB_MAP_ANY_PROPERTY、已存在 key 值变化批次内 fire per-key 与通配、幂等 set 不通知（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeWrappedMap.ts:104-130`）。`WrappedSet` 批次 fire 成员值 key + OB_SET_ANY_PROPERTY + OB_LENGTH 且元素不做嵌套包装（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeWrappedSet.ts:101-118`）。`WrappedDate` 用单一非键控 meta（V2 标签 `__metaBuiltInV2Key_`，`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeWrappedDate.ts:44-56`）。接口对象字面量经 `StateMgmtTool.createProxy` 创建 reflect.Proxy（目标类接口集 + JsonReplacer，`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/arkts/stateMgmtTool.ts:98-103`），`InterfaceProxyHandler` get 陷阱记 `addRef(varName)` 并按 allowDeep 惰性深转换回写、set 陷阱值变化时 `fireChange(varName)` + 订阅 watch（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/arkts/observeInterfaceProxy.ts:107-151`）。

### 深浅转换与缓存语义

`makeObservedEntrance`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/uiUtilsImpl.ts:118-129`）为深浅门控：allowDeep=false 原样返回（V1 浅观测路径 `makeV1Observed`，:147-165）；true 时非 API 走 `autoProxyObject`（仅包装内置集合，:167-184）、API 走 `makeObserved`（内置集合 + 对象字面量代理，:186-207）。isAPI=true 的包装经 `observedMap`/`deepObservedMap` WeakMap 缓存复用（:33-56）；已观测值（ObserveWrappedBase/代理）跳过重复包装。嵌套值在读取期惰性转换并回写：接口代理 get（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/arkts/observeInterfaceProxy.ts:117-131`）、`WrappedArray.$_get`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeWrappedArray.ts:107-120`）、`WrappedMap.get`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeWrappedMap.ts:217-232`）。

## 风险和开放问题

| 项 | 类型 | 影响 | 处理方式 | Owner |
|----|------|------|----------|-------|
| WrappedDate V2 标签为 __metaBuiltInV2Key_，与 Array/Map/Set 的 __metaBuiltInV2_ 命名不一致 | 架构 | 低 | 现状实现即规格；DFX 分类（GetObservedTypeInfo）已兼容两种前缀，规格显式记录差异 | ArkUI SIG |
| 接口代理 get/set 陷阱反射调用异常仅 console.log 记录，不中断也不上抛错误码 | API | 低 | 现状实现即规格，风险记录；反射方法缺失时静默降级 | ArkUI SIG |
| arkts 变体 InterfaceProxyHandler.setV1RenderId 为空实现，V1 renderId 不向接口代理传播 | 架构 | 中 | V1 相位下接口代理经 shouldAddRef 全局判定仍可记录；规格记录差异（R-9 边界），后续 Feat 评估是否补传播 | ArkUI SIG |
| @Computed 求值期写状态以运行时 Error 抛出，无专属错误码 | API | 低 | 与动态前端行为对齐；测试补录任务补异常用例（TASK-02） | ArkUI SIG |
| fireChangeBatch 仅合流通配同步 Monitor 的多 key 绑定；非同步 Monitor 仍逐 key 触发 | 架构 | 低 | 设计取舍（惰性 per-key 粒度换精确订阅），规格 R-15 显式记录 | ArkUI SIG |
| 动态互操作兼容通道仅声明边界，完整契约归 07-02-14 | 架构 | 低 | 本域 AC-5.4/R-25 锁定安装点与三闭包行为；跨域契约由 07-02-14 承接 | ArkUI SIG |

## 设计审批

- [x] 需求基线已确认，设计覆盖 P0/P1 AC
- [x] 不涉及项已承接，N/A 和展开项都有结论
- [x] 涉及仓和模块职责清楚
- [x] 调用链层级分析完整，每层覆盖到位
- [x] 适用架构规则已识别并形成设计结论
- [x] 分层和子系统边界合规
- [x] API 变更有签名、权限、错误码和兼容性说明
- [x] BUILD.gn/bundle.json 影响明确
- [x] 设计输出和后续 Task 拆分明确
- [x] 关键设计决策有理由和影响说明
- [x] 风险和开放问题有 Owner

**结论:** 通过（已有实现补录）
