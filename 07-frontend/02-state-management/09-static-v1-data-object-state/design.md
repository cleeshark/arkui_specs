# 架构设计

> 07-02-09 静态V1数据对象内状态管理功能域的架构设计文档。本域覆盖 ArkUI 静态前端（ArkTS 1.2 / arkoala / Panda VM）对 V1 数据对象级可观察能力的适配：@Observed 三通道（编译降级骨架 / InterfaceProxyHandler 运行时代理 / 内置容器包装）、@Track 属性级精确追踪（per-property meta + V1 renderId 匹配）、用户面 ObservedArray/Map/Set/Date 容器类、IObservedAnyProp 通配绑定。本文档在域占位基线上按 5B 增量合并方式并入 Feat-01（@Observed InterfaceProxyHandler 代理与内置容器观测）与 Feat-02（@Track 属性级精确追踪）的架构内容：调用链层级、关键设计决策、数据模型与详细设计。

## 设计元数据

| 字段 | 内容 |
|------|------|
| Design ID | DESIGN-Func-07-02-09 |
| 关联需求 | 已有能力补录（无独立 requirement.md） |
| 关联 Epic | 无 |
| 目标 Feature | Feat-01（@Observed InterfaceProxyHandler 代理与内置容器观测）、Feat-02（@Track 属性级精确追踪） |
| 复杂度 | 高 |
| 目标版本 | @Observed/@Track 静态范式 API 23 起（`@since 23 static`）；ObservedArray/Map/Set/Date 与 IObservedAnyProp `@since 26.0.0 static`；动态范式对照基线见 07-02-02 |
| Owner | ArkUI SIG |
| 状态 | Baselined（已有实现补录） |
| FuncID | 07-02-09 |
| 源码根 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/arkts/observeInterfaceProxy.ts`（接口代理）、`src/stateManagement/base/uiUtilsImpl.ts`（转换入口）、`src/stateManagement/base/observeWrappedArray.ts` 等四包装（内置容器）、`src/stateManagement/utils.ts`（用户面容器类）、`src/stateManagement/tools/stateMgmtDFX.ts`（Registry/分类） |
| SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:74-95`（@Observed/@Track）、`:1081-1108`（IObservedObject）、`:1861-1871`（IObservedAnyProp）、`interface/sdk-js/api/arkui/stateManagement/utils.static.d.ets:741-905`（ObservedArray/Map/Set/Date），经 `@ohos.arkui.stateManagement.static.d.ets` barrel 重导出 |
| 测试入口 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginObservedObject3.ts`（降级骨架/addRef/fireChange 计数回归）、`tests/uipluginUiUtils.ts`（转换行为表）、`tests/Makefile:143-163`（Panda SDK make 链路） |
| 前置依赖 | 07-02-02（V1 数据对象 — 动态前端 @Observed/@Track 语义基线）、07-02-08（静态 V1 组件内 — 装饰变量消费观测对象）、07-02-12（V2 数据对象 — 共享 MutableStateMeta/Wrapped* 基座，API/V2 路径已规格化） |
| 下游影响 | 07-02-14（互操作 — @Track 双路径转发与动态对象兼容通道）、07-03-07（静态自定义组件状态 — 复用时观测对象簿记维护） |
| 关键错误码 | 无专属错误码；代理陷阱反射异常 console.log 吞掉不上抛（Feat-01 R-5）；@Computed 求值期写状态抛运行时异常（共享 fireChange 实现，07-02-12 R-13 同源） |

## 需求基线

| 项 | 补充说明 |
|----|----------|
| 能力边界 | 静态 V1 数据对象观测 = @Observed 三通道（Feat-01）+ @Track 属性级追踪（Feat-02）；不含 V2 数据对象（@ObservedV2/@Trace，归 07-02-12）、组件侧接收（@ObjectLink，归 07-02-08 Feat-05）、互操作双路径完整契约（归 07-02-14） |
| 语义基线 | 与动态前端（07-02-02）语义对齐：@Observed 类可观察、@Track 属性级精确追踪（仅依赖属性 UI 更新）、嵌套每层装饰 |
| 实现通道独立性 | 静态侧无 @Observed/@Track 运行时装饰器函数——能力来自 UIPlugin 编译降级骨架 + InterfaceProxyHandler + Wrapped* 包装（与动态侧 ES6 Proxy 类装饰器根本不同） |
| 公共契约 | @Observed/@Track/IObservedObject/IObservedAnyProp/ObservedArray/Map/Set/Date 为公共 ArkTS API（@kit ArkUI） |

## 上下文和现状

### 涉及仓和模块

| 仓库 | 补充架构说明 |
|------|--------------|
| arkui_ace_engine | `src/stateManagement/tools/arkts/observeInterfaceProxy.ts`（InterfaceProxyHandler：reflect.Proxy 拦截器，三态 meta）、`src/stateManagement/tools/arkts/stateMgmtTool.ts`（createProxy/isIObservedObject/tryGetHandler 运行时类型守卫）、`src/stateManagement/base/uiUtilsImpl.ts`（makeV1Observed/autoProxyObject/makeObserved 三路转换 + 派发表 + getTarget）、`src/stateManagement/base/observeWrappedArray.ts`/`observeWrappedMap.ts`/`observeWrappedSet.ts`/`observeWrappedDate.ts`（内部包装，V2 共享）、`src/stateManagement/base/mutableStateMeta.ts`（MutableStateMeta/MutableKeyedStateMeta 依赖基座）、`src/stateManagement/base/observeSingleton.ts`（相位与 renderId 匹配）、`src/stateManagement/utils.ts`（用户面 ObservedArray/Map/Set/Date 一层观测容器）、`src/stateManagement/tools/stateMgmtDFX.ts`（ObservedObjectRegistry/ObservedType 分类）、`src/stateManagement/tests/`（uipluginObservedObject3 等回归） |
| interface/sdk-js | `api/arkui/stateManagement/decorator.static.d.ets`（@Observed/@Track/IObservedObject/IObservedAnyProp 公共契约）、`api/arkui/stateManagement/utils.static.d.ets`（容器类公共契约）；动态范式对照 `api/@internal/component/ets/common.d.ts`（07-02-02 基线） |
| 外部模块 | `@koalaui/common`（propDeepCopy @Track 深拷贝支持，本域不修改） |

### 调用链层级分析

| 层 | 模块 | 职责 | 修改类型 |
|----|------|------|----------|
| L1 应用源码层 | @Observed class + @Track 属性 / ObservedArray 等容器构造 | 声明 V1 可观察数据模型 | 已有实现补录（Feat-01/02 规格化） |
| L2 SDK 声明层 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets`、`utils.static.d.ets` | @Observed/@Track/容器类公共契约 | 只读契约对照 |
| L3 编译转换层 | UIPlugin 编译降级 | @Observed 类降级为 IObservedObject 骨架；@Track 属性降级为 `__backing_/__meta_` + 访问器（样本 `tests/uipluginObservedObject3.ts:58-141`） | 已有实现补录（Feat-02 规格化） |
| L4 运行时类型守卫层 | `tools/arkts/stateMgmtTool.ts:39-108` | isIObservedObject/isInterfaceProxyHandler/tryGetHandler/createProxy（接口集 + JsonReplacer 代理创建） | 已有实现补录（Feat-01 规格化） |
| L5 接口代理层 | `tools/arkts/observeInterfaceProxy.ts:27-161` | get/set/invoke 陷阱、三态 meta、jsonReplacer、ISubscribedWatches 转发 | 已有实现补录（Feat-01 规格化） |
| L6 转换入口层 | `base/uiUtilsImpl.ts:121-207` | makeObservedEntrance 深浅门控；makeV1Observed（仅内置容器 + 字面量）/autoProxyObject/makeObserved 三路 | 已有实现补录（Feat-01 规格化） |
| L7 内置包装层 | `base/observeWrappedArray.ts` 等四文件 | Wrapped* 继承原生类拦截（V1/V2/API 标签三态） | 已有实现补录（V2 侧已在 07-02-12 规格化） |
| L8 用户面容器层 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/utils.ts:495`（ObservedArray）、`:1272`（ObservedSet）、`:1466`（ObservedMap）、`:1698`（ObservedDate） | 一层观测容器（键控 meta + 批次通知 + watch） | 已有实现补录（Feat-01 规格化） |
| L9 依赖基座层 | `base/mutableStateMeta.ts:67-283` + `base/observeSingleton.ts:34-123` | addRef 相位分支、fireChange 通知链、V1 renderId 匹配 | 已有实现补录（共享基座，07-02-12 规格化） |
| L10 簿记与 DFX 层 | `tools/stateMgmtDFX.ts:397-519` | ObservedObjectRegistry 登记 + ObservedType 分类（INTERFACE_V1/BUILTIN_V1/TRACK 等） | 已有实现补录（Feat-01 规格化） |
| L11 测试层 | `tests/uipluginObservedObject3.ts`、`tests/uipluginUiUtils.ts` | 降级形态/计数/转换行为回归 | 已有实现补录 |

> 检查结论：L1 至 L11 每层职责边界清晰——公共契约只在 L2 声明、L3 降级为唯一产物形态、L5/L6/L7 三通道按「字面量/内置/类实例」输入形态分流（类实例直通依赖 L3 骨架）、L9 为 V1/V2/API 共享基座；无跨层违规调用。

### 适用架构规则

| Rule ID | 适用原因 | 设计结论 | 验证方式 |
|---------|----------|----------|----------|
| OH-ARCH-LAYERING | 编译转换→类型守卫→代理→转换→包装→基座多层调用 | 调用方向单向；三通道按输入形态分流互不交叉 | 代码评审/依赖检查 |
| OH-ARCH-SUBSYSTEM | 依赖 @koalaui/common（propDeepCopy）与增量引擎 | 仅消费公开 API，无内部依赖 | 代码评审 |
| OH-ARCH-IPC-SAF | 纯进程内运行时能力 | 不涉及 IPC/SA | N/A |
| OH-ARCH-API-LEVEL | 公共装饰器与容器类声明 | @Observed/@Track @since 23 static；容器类/IObservedAnyProp @since 26.0.0 static；无权限；SysCap SystemCapability.ArkUI.ArkUI.Full | API 评审/XTS |
| OH-ARCH-COMPONENT-BUILD | 源随 arkoala-arkts 模块编译 | 无新增构建目标 | 构建验证 |
| OH-ARCH-ERROR-LOG | 无专属错误码 | 陷阱异常 console.log 吞掉（Feat-01 R-5）；@Computed 写异常（共享实现） | 单测/走查 |

## 不涉及项承接

| 维度 | 设计结论 |
|------|----------|
| @ObservedV2/@Trace V2 数据对象（UIPlugin 转换 MutableStateMeta、Wrapped* V2 路径） | 归 07-02-12（已 Baselined）；本域仅共享其基座并对照三态标签差异 |
| @ObjectLink 组件侧接收行为 | 归 07-02-08 Feat-05；本域仅提供其消费的观测对象形态 |
| makeObserved（API 路径）与 autoProxyObject（V2 路径）的深观测契约 | 归 07-02-12 R-16~R-24；本域仅固化 makeV1Observed 浅路径 |
| 互操作 @Track 双路径与动态对象兼容通道完整契约 | 归 07-02-14；本域仅声明 onTrackPropertyRead/onTrackPropertyChange 边界（Feat-02 R-11） |
| 集合通知两档模式（fireChangeBatch/通配 key） | 归 07-02-12 R-17、R-18、R-19、R-20（Wrapped* 共享实现）；本域用户面容器同构引用 |
| propDeepCopy 深拷贝实现 | 外部模块 @koalaui/common；本域仅固化 @Track 支持约束（Feat-02 R-9） |

## 关键设计决策

| 决策 ID | 问题 | 推荐方案 | 探索过的替代方案 | 取舍理由 | 影响 |
|---------|------|----------|------------------|----------|------|
| ADR-1 | @Observed 的静态侧实现通道 | 三通道：编译降级（类）/ InterfaceProxyHandler（字面量）/ Wrapped*（内置容器）；类实例在运行时转换路径直通 | 方案一：运行时类装饰器函数（动态侧范式）；方案二：全部走代理 | 静态范式编译期已知类形态，骨架零运行时安装成本；字面量与内置容器无法预编译故走运行时通道 | Feat-01 全部 AC；兼容性声明固定项 |
| ADR-2 | V1 观测粒度 | 接口代理与兼容模式类为整对象单 meta（`__metaInterfaceV1_`/`__meta`）；属性级精确须 @Track per-property meta | 方案一：全部属性级键控 meta | V1 语义与动态侧 @Observed 整对象 Proxy 通知对齐；键控粒度为 API/V2 路径优化 | Feat-01 AC-1.2/2.1、Feat-02 AC-1.1 |
| ADR-3 | V1 身份匹配 | conditionalAddRef 以 `shouldAddRef(____V1RenderId)` 精确匹配（V1 相位）；V2 相位恒记录 | 方案一：仅相位门控（跨组件误依赖）；方案二：全相位记录 | V1 elmtId 级精确依赖与动态侧语义对齐 | Feat-02 AC-2.2/2.3 |
| ADR-4 | 接口代理 renderId 不传播 | setV1RenderId 空实现——接口代理依赖 shouldAddRef 全局判定 | 方案一：向代理 handler 传播 renderId | 现状实现即规格（接口代理 get 陷阱自校验相位）；V1 相位下接口代理精确性弱于类骨架记入风险表 | Feat-01 R-16；风险表 |
| ADR-5 | 用户面容器与内部包装双轨 | ObservedArray/Map/Set/Date（用户构造，'One-layer Observation' 标签）与 Wrapped*（转换派发，BUILTIN_V1 标签）并行 | 方案一：单轨（转换自动包装唯一） | 用户面类可继承/显式构造（满足 SDK 公共契约）；转换路径服务于装饰变量赋值自动化 | Feat-01 AC-3.1/3.3 |
| ADR-6 | V1 转换不缓存 | makeV1Observed 每次新包装实例（无 WeakMap 缓存）；依赖 checkIfObservedBuintIn 前置判定防重复 | 方案一：与 API 路径共享 WeakMap 缓存 | V1 装饰变量值域由 BackingValue 持有（无需转换幂等缓存）；API 路径幂等需求来自 JSON 序列化相等性（07-02-12 R-23 对照） | Feat-01 AC-3.4 |
| ADR-7 | 通配绑定显式契约 | IObservedAnyProp.addRefAnyProp() 由实现方显式读取全部 per-property meta | 方案一：框架反射自动遍历 | 反射遍历成本高且破坏 ArkTS 静态类型约束；显式契约编译期可检查 | Feat-02 AC-3.1 |
| ADR-8 | 陷阱异常静默吞噬 | get/set 陷阱反射调用异常 console.log 后吞掉 | 方案一：上抛错误码 | 反射调用失败（方法缺失等）不应中断渲染链；现状实现即规格（记入风险表） | Feat-01 AC-1.5 |

## 设计骨架

### 骨架范围

| 骨架项 | 目标 | 不包含 | 验证方式 |
|--------|------|--------|----------|
| 接口代理 | InterfaceProxyHandler 三态 meta 与陷阱行为 | API/V2 路径（07-02-12） | VM-1、VM-2（Feat-01） |
| 转换入口 | makeV1Observed 浅路径与幂等判定 | 深观测路径（07-02-12） | VM-3、VM-4（Feat-01） |
| 容器双轨 | 用户面容器 + 内部包装 | 集合通知两档细节（07-02-12） | VM-4（Feat-01） |
| @Track 骨架 | per-property meta 降级与精确通知 | @Trace/V2（07-02-12） | VM-1、VM-2（Feat-02） |
| V1 身份匹配 | renderId 写入/匹配/不匹配行为 | 相位常量全集（07-02-08） | VM-2（Feat-02） |
| 通配绑定 | IObservedAnyProp 契约 | 通配 Monitor 执行（07-02-11） | VM-5（Feat-02） |

### 骨架 Spec 拆分

| Task ID | 目标 | 受影响文件 | AC |
|---------|------|------------|-----|
| TASK-SKELETON-1 | 固化 @Observed 三通道与容器观测规格 | `07-frontend/02-state-management/09-static-v1-data-object-state/Feat-01-observed-interfaceproxy-builtin-containers-spec.md` | AC-1.1 至 AC-3.5 全集 |
| TASK-SKELETON-2 | 固化 @Track 属性级精确追踪规格 | `07-frontend/02-state-management/09-static-v1-data-object-state/Feat-02-track-property-precise-tracking-spec.md` | AC-1.1 至 AC-3.4 全集 |

## 后续 Task 拆分

| Task ID | 目标 | 受影响文件 | 依赖 |
|---------|------|------------|------|
| TASK-01 | 已有实现补录：登记静态 V1 数据对象 Feat-01~02 spec 并建立 design 基线 | `07-frontend/02-state-management/09-static-v1-data-object-state/Feat-01-observed-interfaceproxy-builtin-containers-spec.md`、`Feat-02-track-property-precise-tracking-spec.md`、`design.md` | 无 |
| TASK-02 | 测试补录：V1 接口代理陷阱行为（含异常吞噬路径）、renderId 不匹配不记录、IObservedAnyProp 通配绑定、用户面容器四类批次通知专项用例 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/` | TASK-01 |

## API 签名、Kit 与权限

### 新增 API

| API 签名 | 类型 | Kit | d.ts 位置 | 权限要求 | SysCap |
|----------|------|-----|-----------|----------|--------|
| `@interface Observed {}`（装饰器） | Public | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:74-82` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `@interface Track {}`（装饰器） | Public | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:84-95` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `interface IObservedObject { setV1RenderId(renderId: RenderIdType): void; }` | Public | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1091-1108` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `interface IObservedAnyProp { addRefAnyProp(): void; }` | Public（@since 26.0.0 static） | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1861-1871` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `class ObservedArray<T> extends Array<T>`（三构造重载） | Public（@since 26.0.0 static） | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/arkui/stateManagement/utils.static.d.ets:743-786` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `class ObservedMap<K,V> extends Map<K,V>` | Public（@since 26.0.0 static） | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/arkui/stateManagement/utils.static.d.ets:824-871` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `class ObservedSet<K> extends Set<K>` | Public（@since 26.0.0 static） | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/arkui/stateManagement/utils.static.d.ets:873-905` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `class ObservedDate extends Date` | Public（@since 26.0.0 static） | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/arkui/stateManagement/utils.static.d.ets:795-822` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `class InterfaceProxyHandler` + `StateMgmtTool.createProxy` + `uiUtils.makeV1Observed` + `UIUtilsImpl.getTarget` | InnerApi（仓内契约，公共 SDK 未声明） | 无 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/arkts/observeInterfaceProxy.ts:27`、`tools/arkts/stateMgmtTool.ts:98`、`base/uiUtilsImpl.ts:147`、`:213` | 无 | N/A |

### 变更/废弃 API

| 原有 API | 变更类型 | 新 API | 迁移说明 |
|----------|----------|--------|----------|
| 无 | 无 | 无 | 本域为已有实现补录，未变更或废弃既有 API |

## 构建系统影响

### BUILD.gn 变更

```text
文件路径：无变更
变更说明：本域为已有实现补录。代理/转换/包装/容器源随 koala_projects/arkoala-arkts 既有 BUILD 链路
编译（arkui-ohos 模块内），本域无新增/修改构建目标。
```

### bundle.json 变更

无变更。本域不新增部件、不修改依赖关系。

## 可选设计扩展

### 架构图

#### 静态 V1 数据对象三通道架构图（Feat-01/02）

```mermaid
graph TB
    subgraph 应用源码
        A1["@Observed class<br/>+ @Track 属性"]
        A2["接口类型对象字面量"]
        A3["Array/Map/Set/Date 值"]
        A4["new ObservedArray 等用户面容器"]
    end
    subgraph 编译期
        B1["UIPlugin 降级<br/>IObservedObject 骨架<br/>__backing_/__meta_ per-property"]
    end
    subgraph 运行时通道
        C1["InterfaceProxyHandler<br/>reflect.Proxy<br/>__metaInterfaceV1_ 整对象单 meta"]
        C2["Wrapped* 内部包装<br/>__metaBuiltInV1_ 键控"]
        C3["makeV1Observed 浅转换<br/>（类实例直通）"]
    end
    subgraph 用户面容器
        D1["ObservedArray/Map/Set/Date<br/>One-layer Observation 键控 meta"]
    end
    subgraph 共享基座
        E1["MutableStateMeta/MutableKeyedStateMeta<br/>addRef/fireChange/fireChangeBatch"]
        E2["ObserveSingleton<br/>相位 + V1 renderId 匹配"]
        E3["ObservedObjectRegistry<br/>ObservedType 分类"]
    end
    A1 --> B1 --> E1
    A2 --> C3 --> C1
    A3 --> C3 --> C2
    A4 --> D1
    C1 --> E1
    C2 --> E1
    D1 --> E1
    B1 --> E2
    E1 --> E2
    C1 --> E3
    C2 --> E3
    B1 --> E3
```

#### @Track 嵌套依赖记录时序图（Feat-02）

```mermaid
sequenceDiagram
    participant Render as 渲染期（V1 组件）
    participant Outer as ClassA @Track classB
    participant Inner as ClassB @Track propB1
    participant Meta as MutableStateMeta
    Render->>Outer: get classB
    Outer->>Outer: conditionalAddRef(__meta_classB)
    Outer->>Meta: shouldAddRef(renderId) 通过 → addRef
    Render->>Inner: get propB1
    Inner->>Inner: conditionalAddRef(__meta_propB1)
    Inner->>Meta: addRef（第 2 次依赖）
    Note over Inner: 赋值 propB1 = X（!==）
    Inner->>Meta: __meta_propB1.fireChange()
    Note over Meta: 仅 propB1 依赖失效<br/>classB 依赖不失效
```

### 数据流/控制流

| 步骤 | 调用方 | 被调用方 | 数据/接口 | 说明 |
|------|--------|----------|-----------|------|
| 1 | UIPlugin 产物 | makeMutableStateMeta | `STATE_MGMT_FACTORY.makeMutableStateMeta(this, '__meta_<prop>')` | per-property meta 构造（宿主为反目标） |
| 2 | 渲染期 getter | conditionalAddRef | `shouldAddRef(____V1RenderId)` → addRef | V1 身份匹配门控 |
| 3 | setter（!==） | MutableStateMeta | fireChange → 通知链 | 仅该属性依赖失效（帧请求去重） |
| 4 | 装饰变量工厂 | uiUtils.makeV1Observed | 字面量→代理 / 内置→Wrapped* / 类实例直通 | 三通道分流 |
| 5 | 代理 get 陷阱 | InterfaceProxyHandler | 整对象 addRef（V1）/键控 addRef(varName)（API） | 三态标签差异 |
| 6 | Registry | ObservedObjectRegistry | getOrRegister + setType 分类 | DFX 簿记 |
| 7 | 通配绑定 | addRefAnyProp | 逐属性 addRef | IObservedAnyProp 契约 |

### 数据模型设计

#### per-property 降级骨架模型（Feat-02）

```typescript
// 降级形态（frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginObservedObject3.ts:62-81 样本）
class ObservedWithTrack implements IObservedObject, IWatchSubscriberRegister {
    private __backing_<prop>: T;                          // 后备字段
    private readonly __meta_<prop>: IMutableStateMeta;    // per-property 元数据
    private ____V1RenderId: RenderIdType = 0;             // V1 渲染身份
    private readonly subscribedWatches_: ISubscribedWatches; // 属性级 watch 集合
    get <prop>(): T { this.conditionalAddRef(this.__meta_<prop>); return this.__backing_<prop>; }
    set <prop>(v: T) { if (this.__backing_<prop> !== v) { this.__backing_<prop> = v;
        this.__meta_<prop>.fireChange(); this.executeOnSubscribingWatches('<prop>'); } }
}
```

#### InterfaceProxyHandler 三态模型（Feat-01）

```typescript
// frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/arkts/observeInterfaceProxy.ts:27-46
class InterfaceProxyHandler implements reflect.InvocationHandler, IObservedObject, ISubscribedWatches, JsonReplacer {
    private __meta?: IMutableStateMeta;          // 非 API：单 meta（__metaInterfaceV1_ / __metaInterfaceMakeObserved_）
    private __keyedMeta?: IMutableKeyedStateMeta; // API：键控 meta（__metaInterfaceMakeObserved_）
    private allowDeep_: boolean;                  // V1=false / API、V2 手动 true
    private isAPI_: boolean;                      // makeObserved API 路径标志
}
```

### 算法与状态机

#### conditionalAddRef 门控状态机（Feat-02）

```mermaid
stateDiagram-v2
    [*] --> getter调用
    getter调用 --> 记录依赖: V1相位 且 renderId===renderingId
    getter调用 --> 记录依赖: V2相位（≥2）
    getter调用 --> 跳过: V1相位 且 renderId不匹配 或 非渲染期
    记录依赖 --> [*]: meta.addRef()
    跳过 --> [*]
```

### 测试性设计

| 测试层级 | 测试目标 | Mock 策略 | 验证方式 |
|----------|----------|-----------|----------|
| 单元测试（Panda SDK） | V1/V2 addRef 计数、fireChange 计数、嵌套依赖 | StateTracker 计数器 + MockedElement 注入 currentScope（V1 renderingId 来源） | `tests/uipluginObservedObject3.ts:429-494`（Makefile 链路 `tests/Makefile:143-163`） |
| 单元测试（转换行为） | makeV1Observed 三通道分流与幂等 | 无 Mock | `tests/uipluginUiUtils.ts` 行为表 |
| 代码走查 | 三态标签、陷阱异常、DFX 分类 | 无 Mock | Feat-01/02 VM 表走查项 |
| 测试补录规划 | 代理陷阱异常吞噬、renderId 不匹配、用户面容器批次通知 | 无 Mock | TASK-02 承接 |

## 详细设计

### InterfaceProxyHandler 三态与陷阱（Feat-01）

`InterfaceProxyHandler`（`tools/arkts/observeInterfaceProxy.ts:27`）实现 reflect.InvocationHandler + IObservedObject + ISubscribedWatches + JsonReplacer 四接口。构造（:36-47）三态：isAPI=true → 键控 meta `__metaInterfaceMakeObserved_`（mkMutableKeyedStateMeta）；isAPI=false → 单 meta（allowDeep=false 标签 `__metaInterfaceV1_`、true 标签 `__metaInterfaceMakeObserved_`）。get 陷阱（:107-132）：非函数值且 shouldAddRef 时按路径 addRef（非 API 整对象级无 varName；API 键控 varName），读取值经 makeObservedEntrance 深浅转换，转换产生新观测形态时经 %%set- setter 回写目标（反射异常 console.log 吞掉）。set 陷阱（:133-151）：getter 当前值 !== 新值才执行 setter + 按路径 fireChange + executeOnSubscribingWatches(varName)。invoke 陷阱（:152-157）拦截 'jsonReplacer' 返回 toJSONObject()（:64-89 %%get- 前缀遍历）。setV1RenderId 空实现（:57）。代理创建经 `StateMgmtTool.createProxy`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/arkts/stateMgmtTool.ts:98-103`：目标类接口集 + JsonReplacer 接口 + linker 代理）。

### makeV1Observed 三通道分流（Feat-01）

`uiUtils.makeV1Observed`（`base/uiUtilsImpl.ts:147-165`）：非对象/非 Object 实例直通（:148-150）；已观测（ObservedBuiltIn/ObserveWrappedBase）或既非内置容器也非对象字面量（类实例）直通（:151-154）；内置容器按运行时类名经 `makeObservedWrappedBaseMap` 派发表包装（:155-160，allowDeep=false、isAPI=false 每次新实例）；对象字面量经 `makeObservedProxyNoCheck(value, false, false)` 创建代理（:161-163）。深浅门控 `makeObservedEntrance`（:121-129）：allowDeep=false 原样返回（V1）；true 且非 API 走 autoProxyObject（V2）；true 且 API 走 makeObserved（缓存路径）。`getTarget`（:213-230）解代理（handler.target）与解包装（getRaw()）。

### 用户面容器一层观测（Feat-01）

`ObservedArray<T> extends Array<T>`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/utils.ts:495-760`）实现 IObservedObject + ObservedBuiltIn + ISubscribedWatches：键控 meta `FactoryInternal.mkMutableKeyedStateMeta('One-layer Observation' + 'ObservedArray', this)`（:496-498）；三构造重载（:507-517：无参/可变参/长度+初始化器）；length getter `addRef(OB_LENGTH)`（:533-536）、length setter !== 后 `fireChangeBatch(LENGTH_AND_ANY_KEY)` + watch（:538-548）；`$_get(idx)` 双依赖（OB_LENGTH + String(idx)，:551-555）；变更操作批次通知（:543-717 多处 LENGTH_AND_ANY_KEY）。ObservedSet（:1272）/ObservedMap（:1466）/ObservedDate（:1698）同构。@JSONStringifyIgnore 排除序列化（:496-504）。

### @Track 降级骨架与身份匹配（Feat-02）

UIPlugin 降级产物（样本 `tests/uipluginObservedObject3.ts:58-141`）：@Track 属性生成 `__backing_<prop>` + 构造期 `makeMutableStateMeta(this, '__meta_<prop>')`（:74-81 逐属性）+ getter（conditionalAddRef 门控）/setter（!== → fireChange + executeOnSubscribingWatches）访问器。conditionalAddRef（:109-113）以 `ObserveSingleton.instance.shouldAddRef(this.____V1RenderId)` 门控——V1 相位（=1）要求对象 renderId 与当前 renderingId 一致（`base/observeSingleton.ts:118-123`），V2 相位（≥2）恒记录；renderId 由框架渲染期经 setV1RenderId 写入（`observeSingleton.ts:88-108`，接口代理路径空实现不传播）。IObservedAnyProp（:164-169、:353-357）addRefAnyProp() 显式读取全部 per-property meta。兼容模式（无 @Track）整对象单 `__meta`（ClassB_SingleMeta 样本 :240-320）。Registry 分类（`stateMgmtDFX.ts:397-427`）：`__metaInterfaceV1_`→INTERFACE_V1、`__metaBuiltInV1_`→BUILTIN_V1、`__meta`→OBSERVED、`__meta_prop`→TRACK（:631-653 装饰器名映射与 extractMetaInfos 明细分支）。

## 风险和开放问题

| 项 | 类型 | 影响 | 处理方式 | Owner |
|----|------|------|----------|-------|
| 接口代理 setV1RenderId 空实现——V1 相位下接口代理依赖记录无身份匹配（依赖 shouldAddRef 全局判定），跨组件误依赖风险弱于类骨架 | 架构 | 中 | 现状实现即规格（与 07-02-12 R-9 同源差异）；接口代理 V1 精确化列为后续演进可选项 | ArkUI SIG |
| 代理陷阱反射异常仅 console.log 吞掉（无错误码通道、不中断） | API | 低 | 现状实现即规格（ADR-8）；反射方法缺失时静默降级；测试补录任务补异常路径用例 | ArkUI SIG |
| makeV1Observed 类实例直通——未降级的 @Observed 类（第三方产物/手写遗漏）静默无观测 | 兼容 | 低 | 观测能力契约与编译产物绑定（SDK 声明层约束）；DFX ObservedType.NON 分类可观测排查 | ArkUI SIG |
| 用户面容器批次通知现无专项 ut（ObservedArray 长度/索引/操作矩阵） | 测试 | 低 | 测试补录任务承接（TASK-02）；V2 侧同构用例佐证（07-02-12 VM-10） | ArkUI SIG |
| V1 转换不缓存（每次新包装实例）——装饰变量多次赋同一原始容器会产生新包装（依赖边随 BackingValue 迁移） | 架构 | 低 | 值域由 BackingValue 持有保证一致性（07-02-08 Feat-01 R-6）；与 API 路径缓存差异显式记录（ADR-6） | ArkUI SIG |
| Wrapped* 集合通知两档模式与 V2 共享实现——V1 标签差异（__metaBuiltInV1_ 键解析 __metaBuiltInV1Key_）需与 07-02-12 规格交叉维护 | 维护 | 低 | 两域互引（本域 R-12 ↔ 07-02-12 R-17、R-18、R-19、R-20）；标签解析单一实现点（mutableStateMeta.ts:223-225） | ArkUI SIG |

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
