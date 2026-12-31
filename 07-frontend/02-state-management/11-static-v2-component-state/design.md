# 架构设计

> 07-02-11 静态V2组件内状态管理功能域的架构设计文档。本域覆盖 ArkUI 静态前端（ArkTS 1.2 / arkoala / Panda VM）对 V2 组件级状态管理的适配：「DecoratedV2VariableBase + StateUpdateLoop + autoProxyObject」核心范式（Feat-01）、@Local/@Param/@ParamOnce/@Provider/@Consumer 输入输出五装饰器（Feat-02）、@Monitor/@SyncMonitor 路径感知监听（Feat-03）、@Computed 惰性计算属性（Feat-04）。V2 数据对象（@ObservedV2/@Trace UIPlugin 转换）归 07-02-12（已 Baselined）；跨前端互操作归 07-02-14。本文档在域占位基线上按 5B 增量合并方式并入 Feat-01~04 的架构内容。

## 设计元数据

| 字段 | 内容 |
|------|------|
| Design ID | DESIGN-Func-07-02-11 |
| 关联需求 | 已有能力补录（无独立 requirement.md） |
| 关联 Epic | 无 |
| 目标 Feature | Feat-01（V2 核心机制：DecoratedV2VariableBase + StateUpdateLoop + autoProxyObject）、Feat-02（@Local/@Param/@ParamOnce/@Provider/@Consumer）、Feat-03（@Monitor/@SyncMonitor 路径感知监听）、Feat-04（@Computed 惰性计算属性） |
| 复杂度 | 高 |
| 目标版本 | V2 装饰器 `@since 23 static`；MakeMonitorOptions `@since 24 static`；@SyncMonitor/enableWildcard `@since 26.0.0 static`；动态范式对照基线见 07-02-04 |
| Owner | ArkUI SIG |
| 状态 | Baselined（已有实现补录） |
| FuncID | 07-02-11 |
| 源码根 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/`（decoratorBase V2 段、Local/Param/ParamOnce/Provider/Consumer/Computed/Monitor 七实现）、`src/stateManagement/base/stateMgmtFactory.ts:105-146`、`:617-669`（V2 工厂）、`src/stateManagement/base/stateUpdateLoop.ts`、`src/stateManagement/base/uiUtilsImpl.ts:121-184`、`src/component/extendableComponent.ets:468-497`（V2 注册表） |
| SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:285-548`（九装饰器 + IMonitor 族）、`:919-953`（V2 接口族）、`:1350-1614`（V2 工厂与 Computed 契约）、`:1750-1808`（IMonitorPathInfo/MakeMonitorOptions） |
| 测试入口 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/`（uipluginComputed/uipluginMonitor* 14 个用例文件、uipluginUiUtils），`tests/Makefile:143-163` |
| 前置依赖 | 07-02-04（V2 组件内 — 动态前端语义基线）、07-02-08（静态 V1 — BackingValue/工厂/基类共享基座）、07-02-12（V2 数据对象 — MutableStateMeta/冲刷链共享，已 Baselined） |
| 下游影响 | 07-02-14（互操作 — viewV2 钩子/互操作值域消费方）、07-03-07（静态自定义组件状态 — V2 resetOnReuse 复用联动） |
| 关键错误码 | 无专属错误码；@Computed 求值期写状态抛运行时异常（共享实现 mutableStateMeta.ts:157-159）；Monitor 回调异常 catch 日志 |

## 需求基线

| 项 | 补充说明 |
|----|----------|
| 能力边界 | 静态 V2 组件内 = 核心基座（Feat-01）+ 五输入输出装饰器（Feat-02）+ 路径监听（Feat-03）+ 计算属性（Feat-04）；不含 V2 数据对象（归 07-02-12）、互操作（归 07-02-14）、V2 生命周期装饰器（@ComponentInit 等归 07-03-07）、冻结完整契约（归 07-03-04） |
| 语义基线 | 与动态前端（07-02-04）V2 语义对齐：@Local/@Param/@Once/@Event/@Provider/@Consumer/@Monitor/@SyncMonitor/@Computed 输入输出与监听语义 |
| 范式独立性 | 静态侧不实现 trackInternal/ObserveV2 类级观测运行时；采用装饰变量 + ID 段路由 tracked-ref（Computed/Monitor）+ MutableStateMeta 反向绑定 |
| 公共契约 | 九装饰器与工厂/接口族为公共 ArkTS API（@kit ArkUI）@since 23 static（SyncMonitor/enableWildcard 26.0.0） |

## 上下文和现状

### 涉及仓和模块

| 仓库 | 补充架构说明 |
|------|--------------|
| arkui_ace_engine | `decoratorImpl/decoratorBase.ts:327-343`（DecoratedV2VariableBase）、`decoratorImpl/decoratorLocal.ts`/`decoratorParam.ts`/`decoratorParamOnce.ts`/`decoratorProvider.ts`/`decoratorConsumer.ts`/`decoratorComputed.ts`/`decoratorMonitor.ts`（七实现）、`base/stateMgmtFactory.ts:105-146`/`:617-669`（V2 工厂）、`base/stateUpdateLoop.ts`（延迟队列）、`base/uiUtilsImpl.ts:121-184`（autoProxyObject）、`base/observeSingleton.ts:125-377`（ID 段路由/冲刷/冻结）、`base/mutableStateMeta.ts:132-184`（相位分支/帧请求/Computed 写检查）、`component/extendableComponent.ets:468-497`（V2 Provider 注册/查找）、`tests/`（Computed/Monitor 系列） |
| interface/sdk-js | `api/arkui/stateManagement/decorator.static.d.ets`（九装饰器 + 接口 + 工厂公共契约） |
| 外部模块 | `std/concurrency`（AtomicInt）、`@koalaui/runtime`（scheduleCallback） |

### 调用链层级分析

| 层 | 模块 | 职责 | 修改类型 |
|----|------|------|----------|
| L1 应用源码层 | @Local/@Param/@Param @Once/@Provider/@Consumer/@Monitor/@SyncMonitor/@Computed 装饰成员 | V2 组件状态声明 | 已有实现补录（Feat-02~04 规格化） |
| L2 SDK 声明层 | `decorator.static.d.ets:285-548`、`:919-953`、`:1350-1614` | 九装饰器/接口/工厂公共契约 | 只读契约对照 |
| L3 编译转换层 | UIPlugin 编译降级 | 装饰成员降级为 makeXxx 工厂调用（含 @Monitor pathInfos 构造） | 已有实现补录（Feat-02/03 规格化） |
| L4 工厂契约层 | `base/stateMgmtFactory.ts:105-146`、`:617-669` | V2 九工厂（autoProxyObject 统一包装/MakeMonitorOptions 分发） | 已有实现补录（Feat-01 规格化） |
| L5 基类层 | `decoratorImpl/decoratorBase.ts:327-343` | DecoratedV2VariableBase（abstract resetOnReuse/空 get/set） | 已有实现补录（Feat-01 规格化） |
| L6 装饰变量层 | decoratorLocal/Param/ParamOnce/Provider/Consumer | 五输入输出装饰变量（值域复用 V1 BackingValue） | 已有实现补录（Feat-02 规格化） |
| L7 tracked-ref 层 | decoratorComputed（0x10000000）/decoratorMonitor（0x20000000/0x25000000） | Computed/Monitor 独立 tracked-ref（ID 段 + 反向绑定） | 已有实现补录（Feat-03/04 规格化） |
| L8 延迟与调度层 | `base/stateUpdateLoop.ts` | 延迟队列/syncMode/帧去重/空闲调度/冻结任务 | 已有实现补录（Feat-01 规格化） |
| L9 相位与路由层 | `base/observeSingleton.ts:125-377` | addDirtyRef ID 段路由、updateDirty/drainSync 冲刷、冻结延迟集 | 已有实现补录（Feat-03/04 规格化；与 07-02-12 共享） |
| L10 宿主层 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets:468-497`、`:434` | V2 Provider 注册/查找、isViewActive（冻结感知） | 已有实现补录（Feat-02/03 规格化） |
| L11 测试层 | `tests/uipluginComputed.ts` 等 14 文件 | Computed/Monitor/V2 转换回归 | 已有实现补录 |

> 检查结论：L1 至 L11 每层职责边界清晰——公共契约只在 L2、L4 工厂为唯一创建入口、L6 值域复用 V1 基座（07-02-08）、L7 tracked-ref 独立于值域体系（ID 段路由）、L9 冲刷链与 07-02-12 共享单一实现点；无跨层违规调用。

### 适用架构规则

| Rule ID | 适用原因 | 设计结论 | 验证方式 |
|---------|----------|----------|----------|
| OH-ARCH-LAYERING | 编译→工厂→基类→变量→调度→路由多层 | 单向调用；tracked-ref 与值域两体系经 ObserveSingleton 收敛 | 代码评审/依赖检查 |
| OH-ARCH-SUBSYSTEM | 依赖 std/concurrency 与 koalaui runtime | 仅公开 API（AtomicInt/scheduleCallback） | 代码评审 |
| OH-ARCH-IPC-SAF | 纯进程内运行时 | 不涉及 IPC/SA | N/A |
| OH-ARCH-API-LEVEL | 九装饰器公共声明 | @since 23/24/26.0.0 static 分级；无权限；SysCap SystemCapability.ArkUI.ArkUI.Full | API 评审/XTS |
| OH-ARCH-COMPONENT-BUILD | 源随 arkoala-arkts 模块编译 | 无新增构建目标 | 构建验证 |
| OH-ARCH-ERROR-LOG | 无专属错误码 | Computed 求值写状态运行时异常（共享）；Monitor/Computed lambda 异常日志（Computed 上抛/Monitor 吞掉） | 单测/走查 |

## 不涉及项承接

| 维度 | 设计结论 |
|------|----------|
| @ObservedV2/@Trace V2 数据对象（UIPlugin 转换 MutableStateMeta） | 归 07-02-12（已 Baselined）；本域 Computed/Monitor 依赖其 MutableStateMeta 通道 |
| V2 生命周期装饰器（@ComponentInit 等 8 个） | 归 07-03-07 Feat-02（SDK 声明与实现行为） |
| 冻结机制完整契约（inactive 判定/恢复时序） | 归 07-03-04；本域仅固化 isFreeze 延迟集行为 |
| 互操作 viewV2 钩子/互操作值域（mkInteropV2DecoratorValue）完整契约 | 归 07-02-14；本域仅声明安装点（Feat-02 R-11/R-1 边界） |
| @Env/@CustomEnv 环境变量装饰器 | 归后续域（V2 环境体系；本域仅经 Feat-01 工厂路径提及其存在） |
| 动态侧 PUV2ViewBase 参数化框架 | 动态前端实现（07-02-04 基线对照），本域不涉及 |
| PersistenceV2 依赖（tracked-ref ID 段 Persistence 0x30000000） | 归 07-02-13；本域 ID 段级联路由仅声明段位 |

## 关键设计决策

| 决策 ID | 问题 | 推荐方案 | 探索过的替代方案 | 取舍理由 | 影响 |
|---------|------|----------|------------------|----------|------|
| ADR-1 | V2 核心范式 | 「DecoratedV2VariableBase + StateUpdateLoop + autoProxyObject」：值域复用 V1 BackingValue；Computed/Monitor 为独立 tracked-ref | 方案一：复用动态侧 ObserveV2/trackInternal；方案二：全部走 V1 装饰变量扩展 | 值域复用使 fireChange/帧去重链单点共享；tracked-ref 独立体系支撑监听/计算的 ID 段路由；autoProxyObject 使 set 自动观测 | Feat-01 全部 AC |
| ADR-2 | V2 依赖记录范式 | get 二重记录（shouldAddRef + builtinContainersAddRefLength LENGTH 键）；无 V1 renderId 匹配；@Computed 相位下限 RenderingComponentV2 | 方案一：沿用 V1 三重记录 | V2 相位由引擎天然隔离（无跨组件误依赖）；LENGTH 键对集合长度依赖语义更精确（V2 集合观测主键） | Feat-01/02 依赖语义 |
| ADR-3 | @Param 输入语义 | 不可变读 + update 双门控（canUpdateStateVars + 值相等）延迟合并；@Param @Once 一次性后本地可变 | 方案一：@Param 本地可变（放弃输入纯度） | 输入纯度保证父组件数据流单向；Once 变体承接局部可写需求（对齐动态侧） | Feat-02 AC-2.1~2.4 |
| ADR-4 | @Consumer 无源回退 | 构造即建本地 backing（不抛错、无 defaultValue 选项） | 方案一：V1 三态（Error/默认值 fake） | V2 跨层级数据可选场景默认本地兜底（初始值即本地值）；错误路径由编译期类型系统约束 | Feat-02 AC-3.3 |
| ADR-5 | ID 段路由 | Computed 0x10000000 / Monitor 0x20000000 / SyncMonitor 0x25000000 / Persistence 0x30000000 原子 ID 段级联判定 | 方案一：类型 instanceof 分发；方案二：统一回调注册表 | 单点 addDirtyRef 大于等于级联 O(1) 路由；ID 段布局天然支持冻结/延迟集分桶 | Feat-03/04 全部 AC |
| ADR-6 | 同步/异步监听两档 | @SyncMonitor 即时冲刷（批次内合并）；@Monitor 帧循环 updateDirty 排空 | 方案一：全部同步（回调风暴风险）；方案二：全部异步（强一致场景缺失） | 同步档服务 UI 一致性关键路径；异步档默认防风暴；批次合并保证一次逻辑变更一次回调 | Feat-03 AC-3.2/3.3 |
| ADR-7 | @Computed 值差通知 | fireChange 重算后仅 cachedValue !== 新值才 meta_.fireChange | 方案一：每次重算即通知 | 值未变的重算（依赖变更但计算结果不变）不应触发下游刷新（避免级联冗余） | Feat-04 AC-1.4 |
| ADR-8 | V2 resetOnReuse 非静默 | Local/ParamOnce/Provider 转发 set；Param 立即写；Computed/Monitor 清延迟 + 重算/基线重置 | 方案一：V1 静默语义 | V2 复用要求重渲染可见（复用即状态呈现变更）；与 V1 体系差异显式记录 | 全部 Feat 复用 AC |
| ADR-9 | @Provider 动态侧钩子 | viewV2 字段 + set 经 ESValue.setProperty/runPendingJobs 同步动态 V2 视图 | 方案一：无钩子（跨范式 Provider 失联） | 跨前端 V2 Provider 数据流需要值直通通道（完整桥接归 07-02-14） | Feat-02 AC-3.2 |

## 设计骨架

### 骨架范围

| 骨架项 | 目标 | 不包含 | 验证方式 |
|--------|------|--------|----------|
| 核心基座 | 基类/工厂/延迟队列/autoProxyObject | V1 基座行为（07-02-08） | VM-1~VM-4（Feat-01） |
| 五输入输出装饰器 | 语义矩阵/回退/重绑/互操作点 | @ObservedV2 数据对象（07-02-12） | VM-1~VM-5（Feat-02） |
| 路径监听 | ID 段路由/通配/同步异步/异常三分支 | UIUtils.addMonitor 公共 API（utils 域） | VM-1~VM-4（Feat-03） |
| 计算属性 | 惰性/缓存/值差通知/冻结复用 | PersistenceV2 依赖（07-02-13） | VM-1~VM-3（Feat-04） |

### 骨架 Spec 拆分

| Task ID | 目标 | 受影响文件 | AC |
|---------|------|------------|-----|
| TASK-SKELETON-1~4 | 固化核心基座/五装饰器/监听/计算属性行为规格 | `07-frontend/02-state-management/11-static-v2-component-state/Feat-01-v2-core-stateupdateloop-autoproxy-spec.md` 至 `Feat-04-computed-lazy-property-spec.md` | 各 Feat AC 全集 |

## 后续 Task 拆分

| Task ID | 目标 | 受影响文件 | 依赖 |
|---------|------|------------|------|
| TASK-01 | 已有实现补录：登记静态 V2 组件内 Feat-01~04 spec 并建立 design 基线 | `07-frontend/02-state-management/11-static-v2-component-state/Feat-01-v2-core-stateupdateloop-autoproxy-spec.md` 至 `Feat-04-computed-lazy-property-spec.md`、`design.md` | 无 |
| TASK-02 | 测试补录：@Computed 求值期写状态异常、Monitor lambda 异常三分支、Consumer rebind 父链撕裂、V2 resetOnReuse 非静默可见性专项用例 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/` | TASK-01 |

## API 签名、Kit 与权限

### 新增 API

| API 签名 | 类型 | Kit | d.ts 位置 | 权限要求 | SysCap |
|----------|------|-----|-----------|----------|--------|
| `@interface Local {}` / `@interface Param {}` / `@interface Once {}` / `@interface Event {}` | Public | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:285-330` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `@interface Provider { alias: string = ""; }` / `@interface Consumer { alias: string = ""; }` | Public | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:332-374` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `@interface Monitor { path: string[]; }`（@since 23）/ `@interface SyncMonitor { path: string[]; }`（@since 26.0.0） | Public | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:409-479` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `@interface Computed {}` | Public | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:398-407` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `interface IMonitor` / `interface IMonitorValue<T>` | Public | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:481-548` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `IStateMgmtFactory.makeLocal/makeStaticLocal/makeParam/makeParamOnce/makeProvider/makeConsumer/makeComputed/makeMonitor(双)/makeSyncMonitor` | Public | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1350-1513` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `ILocalDecoratedVariable`/`IParamDecoratedVariable`/`IParamOnceDecoratedVariable`/`IProviderDecoratedVariable`/`IConsumerDecoratedVariable`/`IComputedDecoratedVariable`/`IMonitorDecoratedVariable` 接口族（含 IDecoratedV2Variable.resetOnReuse） | Public | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:919-953`、`:1537-1614`、`:1722-1741` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `interface IMonitorPathInfo` / `interface MakeMonitorOptions` | Public | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1750-1808` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `class DecoratedV2VariableBase` / `class StateUpdateLoop` / `uiUtils.autoProxyObject` / `FactoryInternal.mkInteropV2DecoratorValue` | InnerApi（仓内契约） | 无 | `decoratorImpl/decoratorBase.ts:327`、`base/stateUpdateLoop.ts:20`、`base/uiUtilsImpl.ts:167` | 无 | N/A |

### 变更/废弃 API

| 原有 API | 变更类型 | 新 API | 迁移说明 |
|----------|----------|--------|----------|
| 无 | 无 | 无 | 本域为已有实现补录，未变更或废弃既有 API |

## 构建系统影响

### BUILD.gn 变更

```text
文件路径：无变更
变更说明：本域为已有实现补录。V2 装饰变量/工厂/调度源随 koala_projects/arkoala-arkts 既有 BUILD 链路
编译（arkui-ohos 模块内），本域无新增/修改构建目标。
```

### bundle.json 变更

无变更。本域不新增部件、不修改依赖关系。

## 可选设计扩展

### 架构图

#### 静态 V2 组件内体系架构图（Feat-01~04）

```mermaid
graph TB
    subgraph 应用与编译
        A1["@Local/@Param/@Param @Once<br/>@Provider/@Consumer"]
        A2["@Monitor/@SyncMonitor"]
        A3["@Computed"]
    end
    subgraph 工厂层
        B1["makeLocal/makeParam/makeParamOnce<br/>makeProvider/makeConsumer（autoProxyObject 包装）"]
        B2["makeMonitor/makeSyncMonitor"]
        B3["makeComputed"]
    end
    subgraph 值域体系
        C1["DecoratedV2VariableBase<br/>+ DecoratorBackingValue（V1 复用）"]
        C2["StateUpdateLoop 延迟队列<br/>（@Param.update 合并）"]
    end
    subgraph tracked-ref 体系
        D1["ComputedDecoratedVariable<br/>ID 0x10000000"]
        D2["MonitorValueInternal<br/>ID 0x20000000/0x25000000"]
    end
    subgraph 相位与路由
        E1["ObserveSingleton<br/>addDirtyRef ID 段路由"]
        E2["RenderingMonitor/RenderingComputed<br/>相位切换依赖收集"]
        E3["updateDirty/drainSyncMonitorPaths<br/>冲刷 + 冻结延迟集"]
    end
    subgraph 共享基座
        F1["MutableStateMeta<br/>bindingRefs_ 反向绑定"]
        F2["引擎 MutableState<br/>帧请求去重"]
    end
    A1 --> B1 --> C1 --> C2
    A2 --> B2 --> D2
    A3 --> B3 --> D1
    C1 --> F1
    D1 --> E1
    D2 --> E1
    D2 --> E2
    D1 --> E2
    E1 --> E3
    E2 --> F1
    F1 --> F2
```

#### @Computed 惰性求值时序图（Feat-04）

```mermaid
sequenceDiagram
    participant Reader as 读取方（渲染/Computed 链）
    participant Comp as ComputedDecoratedVariable
    participant Obs as ObserveSingleton
    participant Meta as 依赖 MutableStateMeta
    Reader->>Comp: get()
    Note over Comp: 缓存未初始化
    Comp->>Obs: 保存相位→RenderingComputed + ref=this
    Comp->>Comp: lambda 执行
    Comp->>Meta: 依赖读取（addRef）
    Meta->>Meta: bindingRefs_ 记入 Comp（反向绑定）
    Comp->>Obs: finally 恢复相位
    Comp->>Comp: 缓存 + meta_.addRef + 返回
    Note over Meta: 依赖变更 fireChange
    Meta->>Obs: addDirtyRef(Comp) → computed 脏集
    Obs->>Comp: updateDirty 冲刷
    Comp->>Comp: clearReverseBindings → 重算
    Note over Comp: cachedValue !== 新值才 meta_.fireChange
```

### 数据流/控制流

| 步骤 | 调用方 | 被调用方 | 数据/接口 | 说明 |
|------|--------|----------|-----------|------|
| 1 | UIPlugin 产物 | V2 工厂 | makeXxx（autoProxyObject 包装） | 装饰变量创建 |
| 2 | 渲染期读取 | 装饰变量 get | shouldAddRef + LENGTH 键 + selfTrack | V2 二重依赖记录 |
| 3 | @Local set | autoProxyObject + setNoCheck | 值域 fireChange | 观测自动安装 |
| 4 | @Param.update | StateUpdateLoop.add | 延迟「迁移+写入」 | 双门控 + 合并 |
| 5 | 依赖变更 | MutableStateMeta.fireChange | addDirtyRef（ID 段路由） | Computed/Monitor 脏集 |
| 6 | 冲刷 | updateDirty / drainSyncMonitorPaths | runMonitorFunction / Computed.fireChange | 异步/同步两档 |
| 7 | Computed 重算 | runFunctionAndObserve | 相位切换 + 重收集 + 值差通知 | 缓存失效 |
| 8 | 复用 | resetOnReuse（各形态） | set 转发/立即写/清延迟重算/基线重置 | 非静默语义 |

### 数据模型设计

#### tracked-ref ID 段布局（Feat-03/04）

```text
// ID 段级联路由（frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeSingleton.ts:125-135 注释）
ComputedDecoratedVariable.MIN_COMPUTED_ID      = 0x10000000
MonitorFunctionDecorator.MIN_MONITOR_ID        = 0x20000000
MonitorFunctionDecorator.MIN_SYNC_MONITOR_ID   = 0x25000000
PersistenceV2Impl.MIN_PERSISTENCE_ID           = 0x30000000   （归 07-02-13）
```

#### V2 装饰变量值域模型（Feat-01/02）

```typescript
// frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:327-343
abstract class DecoratedV2VariableBase<T> extends DecoratedVariableBase implements IDecoratedV2Variable<T> {
    abstract resetOnReuse(newValue: T): void;   // 非静默（派生类触发通知）
}
// decoratorLocal.ts:23-24
class LocalDecoratedVariable<T> extends DecoratedV2VariableBase<T> {
    public readonly backing_: IBackingValue<T>;  // V1 DecoratorBackingValue 复用
}
```

### 算法与状态机

#### @Monitor 同步/异步分发状态机（Feat-03）

```mermaid
stateDiagram-v2
    [*] --> 依赖fireChange
    依赖fireChange --> addDirtyRef路由: ID 段判定
    addDirtyRef路由 --> 同步脏集: ≥ 0x25000000
    addDirtyRef路由 --> 异步脏集: ≥ 0x20000000
    同步脏集 --> 即时冲刷: 非批次内
    同步脏集 --> 批次合并: begin/endSyncMonitorBatch
    批次合并 --> 即时冲刷: 批次结束
    异步脏集 --> 帧循环排空: updateDirty
    即时冲刷 --> 回调执行: isFreeze=false
    帧循环排空 --> 回调执行: isFreeze=false
    回调执行 --> [*]: reset（before=now）
    即时冲刷 --> 延迟集: isFreeze=true
    帧循环排空 --> 延迟集: isFreeze=true
    延迟集 --> 解冻补冲刷: unFreeze
```

### 测试性设计

| 测试层级 | 测试目标 | Mock 策略 | 验证方式 |
|----------|----------|-----------|----------|
| 单元测试（Panda SDK） | Computed/Monitor/V2 转换/监听矩阵 | StateTracker 计数 + MockedElement 相位注入 | `tests/uipluginComputed.ts`、`uipluginMonitor*` 12 文件、`uipluginUiUtils.ts`（Makefile 链路） |
| 代码走查 | ID 段路由/冻结/复用/回退 | 无 Mock | 各 Feat VM 表走查项 |
| 测试补录规划 | Computed 写状态异常/Monitor lambda 异常/Consumer rebind | 无 Mock | TASK-02 承接 |

## 详细设计

### V2 核心基座（Feat-01）

`DecoratedV2VariableBase`（`decoratorImpl/decoratorBase.ts:327-343`）继承 V1 基类簿记、abstract resetOnReuse、空 get/set。V2 工厂（`base/stateMgmtFactory.ts:105-146`）：五输入输出工厂初始值统一 `uiUtils.autoProxyObject` 包装（makeStaticLocal 无 owner）；`makeComputed`（:617-619）/`makeMonitor` 双重载（:621-641：第三参 IVariableOwner 或 MakeMonitorOptions{owner, functionName} 分发）/`makeSyncMonitor`（:657-669：isSynchronous=true）。`StateUpdateLoop`（`base/stateUpdateLoop.ts:20-83`）：add/consume 一次性队列 + syncMode + execTaskInSyncMode + canRequestFrame 帧去重（ArkUIEntry.enter 每帧复位）+ queueIdleTask（scheduleCallback）+ FreezeTask 族（V1 共享）。`autoProxyObject`（`base/uiUtilsImpl.ts:167-184`）：动态对象 getRawObject 解包、已观测/非内置原值、内置四类派发包装（allowDeep=true、isAPI=false）。

### 五输入输出装饰器（Feat-02）

@Local（`decoratorImpl/decoratorLocal.ts:23-77`）：构造互操作/普通值域 + Registry 登记；set（:49-63）!== 判定 + autoProxyObject/互操作 + Registry 迁移 + setNoCheck（无 watch 迁移）；get（:38-47）二重依赖记录；resetOnReuse 转发 set（非静默）。@Param（`decoratorParam.ts:24-86`）：update（:49-63）双门控 + StateUpdateLoop 延迟；resetOnReuse（:65-76）立即写；无本地 set。@Param @Once（`decoratorParamOnce.ts:23-77`）：本地 set 与 @Local 同构。@Provider（`decoratorProvider.ts:23-86`）：构造 `__addProvider__Internal`（V2 map 覆盖式注册）+ viewV2 字段（:26）；set（:53-72）值写入后 viewV2 存在时 ESValue.setProperty + runPendingJobs 驱动动态侧。@Consumer（`decoratorConsumer.ts:22-143`）：构造 `__findProvider__Internal`（V2 递归）命中代理、无源本地 backing 回退（不抛错）；get/set 双路径（:39-75）；`rebindProviderOnReparent`（:77-111）重查（异常降级本地）+ 换绑 + 无源补建 + trackingDFXMeta.fireChange；resetOnReuse（:113-130）先 rebind 有源返回无源本地 set。

### @Monitor/@SyncMonitor（Feat-03）

`MonitorFunctionDecorator`（`decoratorImpl/decoratorMonitor.ts:28-185`）：构造逐 path 创建 `MonitorValueInternal`（isSync 决定 ID 段原子分配）+ 首跑基线 + 宿主登记；`recordDependenciesForMonitorValue`（:133-161）非首跑 clear → RenderingMonitor 相位切换 → lambda 读取（bindingRefs_ 反向绑定）→ 通配扇出（ObserveWrappedKeyedMeta.addRefAnyKey/IObservedAnyProp.addRefAnyProp）→ 相位恢复；`runMonitorFunction`（:89-101）任一 dirty 才执行（异常 catch + finally reset）；`dirty`/`value<T>(path?)`（:59-111，通配 value 恒 undefined）。`MonitorValueInternal`（:187-303）：`readValue`（:228-269）异常三分支 + 非通配 !== / 通配 sources.includes(before) 强制 dirty；`readValueWhenReuse`（:271-283）基线重置恒 true；isFreeze 延迟集（ObserveSingleton:328-347）；resetOnReuse（:175-180）清延迟 + 重置。冲刷链（`base/observeSingleton.ts:137-237`）：addDirtyRef ID 段级联（:137-149）；drainSyncMonitorPaths swap-before-drain 防重入（:221-237）；updateDirty do-while 排空三集（:254-283）。

### @Computed（Feat-04）

`ComputedDecoratedVariable`（`decoratorImpl/decoratorComputed.ts:26-123`）：构造原子 ID（0x10000000 起）+ tracked registry 注册 + meta 'Computed'（不预执行）；`get`（:70-78）缓存未初始化触发 `runFunctionAndObserve` + shouldAddRef（≥ RenderingComponentV2）依赖记录；`runFunctionAndObserve`（:94-111）相位保存/切换/lambda/finally 恢复（异常上抛）；`fireChange`（:53-59）重算 + 值差通知；`clearReverseBindings`（:60-69）存活清绑定死引用删除；`isFreeze`（:49-51）+ 延迟集（observeSingleton:319-321/:349-354）；`resetOnReuse`（:85-88）清延迟 + fireChange；`setOwner`（:80-83）宿主登记（冻结感知）。求值期写状态异常由共享 `MutableStateMeta.fireChange` 的 RenderingComputed 相位检查抛出（`base/mutableStateMeta.ts:157-159`）。

## 风险和开放问题

| 项 | 类型 | 影响 | 处理方式 | Owner |
|----|------|------|----------|-------|
| @Computed 求值期写状态异常现无专用 ut（共享实现 07-02-12 R-13 同源） | 测试 | 低 | 测试补录任务承接（TASK-02） | ArkUI SIG |
| Monitor lambda 异常三分支中「重读 now=undefined」对非通配路径产生 dirty（undefined !== before）——长异常场景可能重复触发 | 边界 | 低 | 现状实现即规格（注释 :232-239 固化语义——通配不丢信号优先）；lambda 稳定性为应用侧责任 | ArkUI SIG |
| @Consumer rebind 父链撕裂时降级本地路径（源丢失静默）——跨父复用时序边角 | 架构 | 低 | 注释 :86-93 固化容错语义；调用时序正确性归 07-03-07 复用流程规格 | ArkUI SIG |
| @Provider viewV2 钩子依赖 ESValue 全局函数（runPendingJobs）——动态前端未装载时静默无效 | 兼容 | 低 | 完整桥接装配时序归 07-02-14；本域仅声明安装点 | ArkUI SIG |
| V2 resetOnReuse 非静默与 V1 静默并存——跨版本组件混用时复用观感不一致 | 兼容 | 低 | 体系差异已在两域规格互指（07-02-08 ADR-7 ↔ 本域 ADR-8）；迁移指引随 V1→V2 文档 | ArkUI SIG |
| IMonitor.value 对通配路径恒 undefined（仅 dirty 数组可用）——API 表达力受限 | API | 低 | 现状实现即规格（注释 :59-63 通配语义约束）；通配值对 API 为后续演进可选项 | ArkUI SIG |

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
