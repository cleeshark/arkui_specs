# 架构设计

> 07-03-07 静态自定义组件状态相关功能域的架构设计文档。本域覆盖 ArkUI 静态前端（ArkTS 1.2 / arkoala / Panda VM）下 @Component/@ComponentV2 自定义组件与状态管理相关的差异与适配：组件基类与状态初始化（BaseCustomComponent/CustomComponentV2 标记基类 + 生命周期/复用触发链）、静态 V2 生命周期装饰器（8 个方法装饰器 + getLifecycle 状态机查询）、静态全局复用池（__backing_reusePool 框架字段 + GlobalReusePool 桶模型 + preRender 预渲染）。自定义组件通用机制（声明/生命周期/复用/冻结/测量布局）归 07-03-01~05；本域聚焦静态侧与状态管理相关的差异。本文档在域占位基线上按 5B 增量合并方式并入 Feat-01~03 的架构内容。

## 设计元数据

| 字段 | 内容 |
|------|------|
| Design ID | DESIGN-Func-07-03-07 |
| 关联需求 | 已有能力补录（无独立 requirement.md） |
| 关联 Epic | 无 |
| 目标 Feature | Feat-01（静态自定义组件基类与状态初始化）、Feat-02（静态 V2 生命周期装饰器）、Feat-03（静态全局复用池 GlobalReusePool） |
| 复杂度 | 高 |
| 目标版本 | 基类随静态前端整体交付；生命周期装饰器 @since 24/26.0.0 static；池 API @since 26.0.0 static |
| Owner | ArkUI SIG |
| 状态 | Baselined（已有实现补录） |
| FuncID | 07-03-07 |
| 源码根 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/customComponent.ets:765-1035`（双基类）、`src/stateManagement/decoratorImpl/decoratorGlobalReusePool.ts`（池委托）、`src/stateManagement/tools/globalReusePool.ts`（池实现）、`src/component/extendableComponent.ets`（宿主注册/active 监听） |
| SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:550-628`（生命周期装饰器）与 `:1515-1527`（makeGlobalReusePool）、`interface/sdk-js/api/arkui/stateManagement/utils.static.d.ets:160-660`（getLifecycle/getCustomComponentContext/IReusePool 族）、`interface/sdk-js/api/arkui/component/customComponent.static.d.ets:660-730`（CustomComponentLifecycle） |
| 测试入口 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/`（GlobalReuse 探针日志佐证）+ 设备走查 |
| 前置依赖 | 07-03-01（@Component/@ComponentV2 声明契约）、07-03-03（复用通用机制）、07-02-08/11（装饰变量 resetOnReuse 双语义）、07-02-14（Builder 参数代理装配） |
| 下游影响 | 07-03-04（冻结完整契约消费 active 通道）、混合范式应用（复用池跨组件共享） |
| 关键错误码 | 无专属错误码 |

## 需求基线

| 项 | 补充说明 |
|----|----------|
| 能力边界 | 静态自定义组件状态 = 基类与状态初始化（Feat-01）+ V2 生命周期装饰器（Feat-02）+ 全局复用池（Feat-03）；不含声明契约（07-03-01）、V1 生命周期通用语义（07-03-02）、复用通用机制/@Reusable（07-03-03）、冻结完整契约（07-03-04） |
| 语义基线 | 与动态前端（07-03-02/03）语义对齐：生命周期阶段全集、复用/回收/preRender |
| 范式独立性 | CustomComponentV2 仅标记基类（观测独立安装——与动态侧 PUV2ViewBase 框架化根本不同） |
| 公共契约 | 生命周期装饰器/池 API/CustomComponentLifecycle/CustomComponentContext 为公共 ArkTS API（@kit ArkUI） |

## 上下文和现状

### 涉及仓和模块

| 仓库 | 补充架构说明 |
|------|--------------|
| arkui_ace_engine | `component/customComponent.ets:765-1035`（BaseCustomComponent/CustomComponentV2/_invokeImpl 工厂）、`:167-532`（生命周期单次保护/fireAboutToReuse 触发链/initializers 重放）、`component/extendableComponent.ets:285`/`:434`（状态变量注册/isViewActive）、`stateManagement/decoratorImpl/decoratorGlobalReusePool.ts:32-90`（池委托变量）、`stateManagement/tools/globalReusePool.ts:73-657`（GlobalReusePool/Registry 桶模型）、`stateManagement/base/stateUpdateLoop.ts:58-82`（复用清理/空闲调度） |
| interface/sdk-js | `api/arkui/stateManagement/decorator.static.d.ets`（装饰器与池工厂）、`api/arkui/stateManagement/utils.static.d.ets`（UIUtils 查询/IReusePool 族）、`api/arkui/component/customComponent.static.d.ets`（CustomComponentLifecycle） |

### 调用链层级分析

| 层 | 模块 | 职责 | 修改类型 |
|----|------|------|----------|
| L1 应用源码层 | @Component/@ComponentV2 组件 + 生命周期装饰方法 + reusePool 声明 | 组件与生命周期声明 | 已有实现补录（Feat-01~03 规格化） |
| L2 SDK 声明层 | 装饰器/utils/customComponent 三 d.ets | 公共契约 | 只读契约对照 |
| L3 编译转换层 | UIPlugin 编译降级 | __backing_reusePool 生成 + 生命周期方法绑定 + _invokeImpl 产物 | 已有实现补录（Feat-01/03 规格化） |
| L4 基类层 | `customComponent.ets:765-1035` | BaseCustomComponent/CustomComponentV2（标记） | 已有实现补录（Feat-01 规格化） |
| L5 生命周期层 | `customComponent.ets:167-532` + `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets:434` | 单次保护/触发链/active 判定 | 已有实现补录（Feat-01 规格化） |
| L6 池委托层 | `decoratorGlobalReusePool.ts:32-90` | __backing_reusePool 委托（Registry 产池 + owner 归属） | 已有实现补录（Feat-03 规格化） |
| L7 池实现层 | `tools/globalReusePool.ts:73-657` | 桶模型/四操作/查询/preRender | 已有实现补录（Feat-03 规格化） |
| L8 调度层 | `stateUpdateLoop.ts:32-82` | 复用冻结清理/空闲调度 | 已有实现补录（与 V1 共享） |
| L9 测试层 | 探针日志 + 设备走查 | 复用链路观测 | 已有实现补录 |

> 检查结论：L1 至 L9 每层职责边界清晰——基类标记范式（L4）与装饰变量独立观测（07-02-08/11）解耦；池委托（L6）与池实现（L7）分离使框架字段与池能力各自演进；无跨层违规调用。

### 适用架构规则

| Rule ID | 适用原因 | 设计结论 | 验证方式 |
|---------|----------|----------|----------|
| OH-ARCH-LAYERING | 编译→基类→生命周期→池委托→池实现 | 单向调用 | 代码评审/依赖检查 |
| OH-ARCH-SUBSYSTEM | 依赖 stateManagement 模块（池/调度） | 仓内公开 API 消费 | 代码评审 |
| OH-ARCH-IPC-SAF | 纯进程内 | 不涉及 IPC/SA | N/A |
| OH-ARCH-API-LEVEL | 生命周期/池公共声明 | @since 24/26.0.0/26.1.0 unpublished 分级；无权限；SysCap SystemCapability.ArkUI.ArkUI.Full | API 评审/XTS |
| OH-ARCH-COMPONENT-BUILD | 源随 arkoala-arkts 模块编译 | 无新增构建目标 | 构建验证 |
| OH-ARCH-ERROR-LOG | 无专属错误码 | 探针日志观测复用链路 | 走查 |

## 不涉及项承接

| 维度 | 设计结论 |
|------|----------|
| @Component/@ComponentV2/@Reusable/@ReusableV2 装饰器声明契约 | 归 07-03-01（声明）/07-03-03（复用）——本域仅消费其产物形态 |
| V1 生命周期通用语义（aboutToAppear 全集时序） | 归 07-03-02——本域仅固化静态侧转发与单次保护 |
| 复用通用机制（reuseId 匹配/@Reusable 回调时序） | 归 07-03-03——本域仅固化全局池形态 |
| 冻结完整契约（inactive 判定/恢复时序） | 归 07-03-04——本域仅消费 active 通道（isViewActive/Active-Inactive 装饰器） |
| 装饰变量 resetOnReuse 双语义 | 归 07-02-08（V1 静默）/07-02-11（V2 非静默）——本域仅固化调用时机 |
| Builder 参数代理装配 | 归 07-02-14 Feat-05——本域仅消费 |
| 测量布局（onMeasureSize/onPlaceChildren） | 归 07-03-05 |

## 关键设计决策

| 决策 ID | 问题 | 推荐方案 | 探索过的替代方案 | 取舍理由 | 影响 |
|---------|------|----------|------------------|----------|------|
| ADR-1 | @ComponentV2 的静态侧形态 | 仅标记基类（CustomComponentV2 extends BaseCustomComponent implements ReusableV2LifeCycle）——无类级观测追踪 | 方案一：类级观测装配（动态侧 PUV2ViewBase 范式） | 静态范式观测独立安装于装饰变量（@Local/@Param 各自 meta）——类级装配重复且与 @memo 编译产物冲突 | Feat-01 AC-1.2 |
| ADR-2 | 生命周期单次保护 | executedAboutToDisappear 布尔保护（aboutToDisappear 不可重复） | 方案一：无保护（复用流程重复触发风险） | 复用链（fireAboutToRecycle→回收→再销毁）不应重复销毁语义 | Feat-01 AC-2.1 |
| ADR-3 | 复用触发与选项重放 | fireAboutToReuse(param) 转发 aboutToReuse(param, initializers?.())——initializers 重放使复用实例获得新选项 | 方案一：仅参数传递（选项陈旧） | 复用实例的选项须随新调用点计算 | Feat-01 AC-2.2 |
| ADR-4 | V2 生命周期形态 | 方法装饰器（编译期绑定）与 V1 覆写并存 | 方案一：仅覆写形态 | V2 方法装饰形态与动态侧 V2 约定对齐；装饰器支持同类多阶段组织 | Feat-02 全部 AC |
| ADR-5 | 池的承载形态 | 框架生成 __backing_reusePool 字段 + GlobalReusePoolDecoratedVariable 委托 Registry 单例池 | 方案一：组件实例字段直持池 | 框架字段使池与组件生命周期绑定（aboutToBeDeletedInternal 触发 removeOwner）；委托层统一 IReusePool 契约 | Feat-03 AC-1.1 |
| ADR-6 | 池桶模型与上限 | classKey__reuseId 桶（默认 INTERNAL_DEFAULT）；DEFAULT_MAX_COUNT=100/USER_MAX_COUNT_LIMIT=200 | 方案一：无上限（池膨胀风险） | 上限防内存膨胀；用户上限钳制防滥用 | Feat-03 AC-2.1 |
| ADR-7 | 预渲染调度 | preRender 返回 Promise 经 queueIdleTask（scheduleCallback）异步解析 | 方案一：同步构建（阻塞当前帧） | 预渲染不应阻塞同步构建循环；Promise 语义供调用方等待 | Feat-03 AC-3.1 |
| ADR-8 | owner 归属与池失活 | activePools_ 静态追踪 + addOwner/removeOwner；全部 owner 销毁则失活 | 方案一：池永久存活（无 owner 泄漏） | 池生命周期与组件归属联动（无归属池可回收） | Feat-03 AC-1.2 |

## 设计骨架

### 骨架范围

| 骨架项 | 目标 | 不包含 | 验证方式 |
|--------|------|--------|----------|
| 组件基线 | 双基类/初始化/触发链 | 声明契约（07-03-01） | VM-1、VM-2（Feat-01） |
| 生命周期装饰器 | 八装饰器/状态机查询 | V1 通用时序（07-03-02） | VM-1、VM-2（Feat-02） |
| 全局复用池 | 桶模型/委托/预渲染 | @Reusable 契约（07-03-03） | VM-1、VM-2（Feat-03） |

### 骨架 Spec 拆分

| Task ID | 目标 | 受影响文件 | AC |
|---------|------|------------|-----|
| TASK-SKELETON-1~3 | 固化组件基线/生命周期装饰器/全局复用池行为规格 | `07-static-custom-component-state/Feat-01-*.md` 至 `Feat-03-*.md` | 各 Feat AC 全集 |

## 后续 Task 拆分

| Task ID | 目标 | 受影响文件 | 依赖 |
|---------|------|------------|------|
| TASK-01 | 已有实现补录：登记静态自定义组件状态 Feat-01~03 spec 并建立 design 基线 | `07-static-custom-component-state/Feat-01-*.md` 至 `Feat-03-*.md`、`design.md` | 无 |
| TASK-02 | 测试补录：生命周期状态机查询/池桶操作矩阵/preRender Promise 时序/复用触发链（initializers 重放）专项用例 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/` | TASK-01 |

## API 签名、Kit 与权限

### 新增 API

| API 签名 | 类型 | Kit | d.ts 位置 | 权限要求 | SysCap |
|----------|------|-----|-----------|----------|--------|
| `@interface ComponentInit/ComponentAppear/ComponentBuilt/ComponentReuse/ComponentRecycle/ComponentDisappear` | Public | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:550-608`（@since 24 static） | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `@interface ComponentActive/ComponentInactive` | Public | ArkUI（@kit.ArkUI） | `decorator.static.d.ets:610-628`（@since 26.0.0 static） | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `UIUtils.getLifecycle` / `UIUtils.getCustomComponentContext` | Public | ArkUI（@kit.ArkUI） | `utils.static.d.ets:160-184`（@since 24 static） | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `interface CustomComponentLifecycle`（getCurrentState） | Public | ArkUI（@kit.ArkUI） | `customComponent.static.d.ets:703-713` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `IStateMgmtFactory.makeGlobalReusePool` | Public | ArkUI（@kit.ArkUI） | `decorator.static.d.ets:1515-1527`（@since 26.0.0 static） | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `interface IReusePool` / `interface IReusableInfo` / `CustomComponentContext.getReusePool/registerActiveAndInactiveCallback` | Public | ArkUI（@kit.ArkUI） | `utils.static.d.ets:522-660`（@since 26.0.0 static；registerActiveAndInactiveCallback 26.1.0 unpublished） | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `class BaseCustomComponent/CustomComponentV2` + `GlobalReusePoolDecoratedVariable` + `GlobalReusePool/Registry` | InnerApi（仓内契约） | 无 | `customComponent.ets:765`/`:910`、`decoratorGlobalReusePool.ts:32`、`tools/globalReusePool.ts:73` | 无 | N/A |

### 变更/废弃 API

| 原有 API | 变更类型 | 新 API | 迁移说明 |
|----------|----------|--------|----------|
| 无 | 无 | 无 | 本域为已有实现补录，未变更或废弃既有 API |

## 构建系统影响

### BUILD.gn 变更

```text
文件路径：无变更
变更说明：本域为已有实现补录。基类/池/委托源随 koala_projects/arkoala-arkts 既有 BUILD 链路
编译（arkui-ohos 模块内），本域无新增/修改构建目标。
```

### bundle.json 变更

无变更。本域不新增部件、不修改依赖关系。

## 可选设计扩展

### 架构图

#### 静态自定义组件状态体系架构图（Feat-01~03）

```mermaid
graph TB
    subgraph 编译产物
        A1["@Component/@ComponentV2 组件<br/>（07-03-01 声明）"]
        A2["__backing_reusePool 框架字段"]
        A3["生命周期装饰方法绑定<br/>（@ComponentInit 等 8 个）"]
    end
    subgraph 组件基线
        B1["BaseCustomComponent<br/>（initializers/__updateStruct）"]
        B2["CustomComponentV2 标记基类<br/>（ReusableV2LifeCycle）"]
        B3["生命周期触发链<br/>executedAboutToDisappear/fireAboutToReuse"]
    end
    subgraph 复用池
        C1["GlobalReusePoolDecoratedVariable<br/>（委托）"]
        C2["GlobalReusePoolRegistry.create<br/>（单例池 + owner）"]
        C3["GlobalReusePool<br/>classKey__reuseId 桶 + 上限"]
        C4["preRender → queueIdleTask"]
    end
    subgraph 状态管理联动
        D1["装饰变量 resetOnReuse<br/>V1 静默/V2 非静默（07-02-08/11）"]
        D2["状态变量注册表<br/>（__registerStateVariables）"]
        D3["active 通道<br/>（isViewActive/冻结 07-03-04）"]
    end
    A1 --> B1 --> B2
    A2 --> C1 --> C2 --> C3
    A3 --> B3
    C3 --> C4
    B1 --> D2
    B3 --> D1
    B2 --> D3
</br>
```

#### 复用触发时序图（Feat-01/03）

```mermaid
sequenceDiagram
    participant Pool as GlobalReusePool
    participant BC as BaseCustomComponent
    participant DV as 装饰变量族
    Note over Pool: pop(classKey)
    Pool-->>BC: 复用实例（initializers 新调用点）
    BC->>BC: fireAboutToReuse(param)
    BC->>BC: aboutToReuse(param, initializers?.())（重放）
    BC->>DV: resetOnReuse 逐变量重置
    Note over DV: V1 静默（不触发 watch）<br/>V2 非静默（触发 fireChange）
    Note over Pool: push(classKey, instance)（回收）
    BC->>BC: fireAboutToRecycle → aboutToRecycle
</br>
```

### 数据流/控制流

| 步骤 | 调用方 | 被调用方 | 数据/接口 | 说明 |
|------|--------|----------|-----------|------|
| 1 | UIPlugin 产物 | makeGlobalReusePool | __backing_reusePool 创建（Registry 产池） | 池建立 |
| 2 | 组件构造 | BaseCustomComponent | initializers → __updateStruct | 选项初始化 |
| 3 | 装饰变量构造 | __registerStateVariables__Internal | 宿主注册表登记 | 复用/冻结消费 |
| 4 | 生命周期 | 实例回调 | aboutToAppear/Disappear（单次保护） | 生命周期链 |
| 5 | 复用 pop | fireAboutToReuse | aboutToReuse + initializers 重放 + resetOnReuse | 复用触发链 |
| 6 | 复用 push | fireAboutToRecycle | aboutToRecycle + 入桶（上限判定） | 回收链 |
| 7 | preRender | queueIdleTask | WrappedBuilder 构建 n 实例 | 预渲染 |
| 8 | owner 销毁 | removeOwner | activePools_ 移除（池失活） | 归属生命周期 |

### 数据模型设计

#### 复用池桶模型（Feat-03）

```typescript
// frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tools/globalReusePool.ts:34-40、:73-116
const SUFFIX_DEFAULT: string = 'INTERNAL_DEFAULT';   // 默认桶后缀
const DEFAULT_MAX_COUNT: int32 = 100;                // 默认桶上限
const USER_MAX_COUNT_LIMIT: int32 = 200;             // 用户上限钳制
class GlobalReusePool implements IGlobalReusePoolVariable {
    // bucketKey = `${classKey}__${reuseId}` 或 `${classKey}__${SUFFIX_DEFAULT}`
    private static activePools_: Set<GlobalReusePool>; // 存活池静态追踪
    // pop/push/peek/acceptsComponent/isActive/getReusableInfo/preRender
}
```

#### 委托变量模型（Feat-03）

```typescript
// frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorGlobalReusePool.ts:32-49
class GlobalReusePoolDecoratedVariable extends DecoratedVariableBase implements IGlobalReusePoolVariable {
    private readonly globalPool: GlobalReusePool;     // 委托单例池
    public readonly owner: IVariableOwner;
    public readonly ownership: ReusePoolOwnership;
    public readonly acceptedClasses: Array<string>;   // poolAccepts 类名
    // 构造：Registry.create + owner.___reusePool 挂接 + addOwner
}
```

### 算法与状态机

#### 池归属生命周期状态机（Feat-03）

```mermaid
stateDiagram-v2
    [*] --> 活跃: makeGlobalReusePool（addOwner）
    活跃 --> 活跃: owner 增减（多 owner 共享）
    活跃 --> 失活: 全部 owner 销毁（removeOwner + activePools_ 移除）
    失活 --> [*]: 可回收
</br>
```

### 测试性设计

| 测试层级 | 测试目标 | Mock 策略 | 验证方式 |
|----------|----------|-----------|----------|
| 代码走查 | 基线/触发链/桶模型 | 无 Mock | 各 Feat VM 表走查项 |
| 设备走查 | 复用链路（GlobalReuse 探针日志） | 无 Mock | Reset.PROBE/PUSH/ENTRY 日志佐证 |
| 测试补录规划 | 状态机查询/桶矩阵/preRender 时序 | 无 Mock | TASK-02 承接 |

## 详细设计

### 组件基线与触发链（Feat-01）

`BaseCustomComponent<T_Options>`（`component/customComponent.ets:765`）extends ExtendableComponent implements OptionsCallback/HasCommonMethod/CommonMethod：构造链 `_initializers` 回调 + `__updateStruct(initializers)`（:508-532 多处调用 + :659-664 结构转发）；`_invokeImpl` @memo 静态工厂入口（:794、:855）。`CustomComponentV2`（:910）extends BaseCustomComponent implements ReusableV2LifeCycle——仅标记基类（观测独立安装）。生命周期：aboutToAppear/aboutToDisappear（:301-308，executedAboutToDisappear :167 单次保护）；复用触发 fireAboutToReuse(param)→aboutToReuse(param, initializers?.())（:416-429、:463+；用户回调经反射 :478）；fireAboutToRecycle→aboutToRecycle。状态变量注册经 `__registerStateVariables__Internal`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets:285`）。Builder 参数代理消费 registerMakeBuilderParameterStaticProxy（`interop.ets:402-409`）。

### V2 生命周期装饰器（Feat-02）

八装饰器 SDK 声明（`decorator.static.d.ets:550-628`）：@ComponentInit/@ComponentAppear/@ComponentBuilt/@ComponentReuse/@ComponentRecycle/@ComponentDisappear（@since 24 static）+ @ComponentActive/@ComponentInactive（@since 26.0.0 static）——方法装饰器契约（编译期绑定生命周期阶段，运行时产物驱动调用）。查询契约：UIUtils.getLifecycle（`utils.static.d.ets:173`，@since 24 static）→ CustomComponentLifecycle（`customComponent.static.d.ets:703-713`，getCurrentState 状态机）；CustomComponentContext.registerActiveAndInactiveCallback（`utils.static.d.ets:633`，@since 26.1.0 unpublished）。

### 全局复用池（Feat-03）

池委托（`decoratorGlobalReusePool.ts:32-90`）：框架生成 `__backing_reusePool` 经 makeGlobalReusePool（`stateMgmtFactory.ts:101-103`）创建 GlobalReusePoolDecoratedVariable——构造期 `GlobalReusePoolRegistry.create(ownership, acceptedClasses, owner)` 产单例池 + owner 挂接（___reusePool + addOwner）；aboutToBeDeletedInternal 触发 removeOwner。池实现（`tools/globalReusePool.ts:73-657`）：桶模型 bucketKey = `${classKey}__${reuseId ?? INTERNAL_DEFAULT}`（:81 注释）；上限 DEFAULT_MAX_COUNT=100/USER_MAX_COUNT_LIMIT=200（:39-40）；activePools_ 静态追踪（:113-116、:155、:216）；pop（:228-269 弹出 + reuseId 记 active）/push（:271-293 上限判定 + 探针日志）/peek（:295-305）；acceptsComponent（:169 poolAccepts 判定）；isActive（:187 owner 归属判定）；getReusableInfo（IReusableInfo 桶信息）；preRender（`decoratorGlobalReusePool.ts:79-81` → WrappedBuilder 构建 + pushPreRendered :307+ + Promise 经 `stateUpdateLoop.ts:71-82` queueIdleTask）。复用联动：clearFreezeTaskWhenReuse（`stateUpdateLoop.ts:58-60`）清残留冻结任务。

## 风险和开放问题

| 项 | 类型 | 影响 | 处理方式 | Owner |
|----|------|------|----------|-------|
| CustomComponentV2 标记基类范式——开发者可能误以为类级自动观测（@ComponentV2 内未装饰字段不观测） | 兼容 | 中 | 规格与迁移文档显式记录（ADR-1）；KB static-custom-component 常见问题条目对齐 | ArkUI SIG |
| 复用链路（触发/resetOnReuse/preRender）现依赖代码走查 + 探针日志——缺专项 ut | 测试 | 中 | 测试补录任务承接（TASK-02） | ArkUI SIG |
| registerActiveAndInactiveCallback 为 @since 26.1.0 unpublished——版本敏感（SDK 未发布形态） | API | 低 | 规格显式标注 unpublished；发布时序以 SDK 为准 | ArkUI SIG |
| 桶上限（100/200）为固定常量——超大复用场景不可配 | 架构 | 低 | 现状实现即规格（防膨胀取舍）；可配上限为后续演进可选项 | ArkUI SIG |
| V1/V2 resetOnReuse 双语义并存（复用观感差异）——混合范式组件复用时行为不一致 | 兼容 | 低 | 双域规格互指（07-02-08 ADR-7 ↔ 07-02-11 ADR-8）；迁移指引随 V1→V2 文档 | ArkUI SIG |
| GlobalReusePool 探针日志使用 console.log（非 StateMgmtDFX 通道）——生产环境噪音 | 可观测 | 低 | 现状实现即规格；统一 DFX 通道为后续演进可选项 | ArkUI SIG |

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
