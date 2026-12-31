# 架构设计

> 07-02-08 静态V1组件内状态管理功能域的架构设计文档。本域覆盖 ArkUI 静态前端（ArkTS 1.2 / arkoala / Panda VM，`libarkts_frontend.z.so`）对 V1 组件级状态管理能力的适配：静态侧 `@State`/`@Prop`/`@PropRef`/`@Link`/`@Watch`/`@Provide`/`@Consume`/`@ObjectLink` 装饰器声明（`@ohos.arkui.stateManagement.static.d.ets` 重导出于 `arkui/stateManagement/decorator.static.d.ets`）、`STATE_MGMT_FACTORY` 工厂分发（UIPlugin 编译产物降级调用）、装饰变量运行时类族与渲染期依赖收集/变更通知行为。本文档在域占位基线上按 5B 增量合并方式并入 Feat-01~06（V1 核心机制与工厂、@State/@Prop/@PropRef、@Link、@Provide/@Consume、@ObjectLink、@Watch）的架构内容：调用链层级、关键设计决策、数据模型与详细设计。

## 设计元数据

| 字段 | 内容 |
|------|------|
| Design ID | DESIGN-Func-07-02-08 |
| 关联需求 | 已有能力补录（无独立 requirement.md） |
| 关联 Epic | 无 |
| 目标 Feature | Feat-01（V1 核心机制与 IStateMgmtFactory 工厂）、Feat-02（@State/@Prop/@PropRef 组件内与父子单向同步）、Feat-03（@Link 父子双向同步）、Feat-04（@Provide/@Consume 跨层级同步）、Feat-05（@ObjectLink 嵌套对象共享引用）、Feat-06（@Watch 变更回调） |
| 复杂度 | 高 |
| 目标版本 | 静态范式 API 23 起（`@since 23 static`）；`resetOnReuse` 族 `@since 26.0.0 static`；动态范式同名装饰器对照基线见 07-02-01 |
| Owner | ArkUI SIG |
| 状态 | Baselined（已有实现补录） |
| FuncID | 07-02-08 |
| 源码根 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/`（装饰变量实现族）、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/`（工厂/值域/相位/延迟队列）、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets`（宿主注册/查找） |
| SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:37-283`（@State/@PropRef/@Link/@Observed/@Track/@ObjectLink/@Storage 系/@Provide/@Consume/@Watch/@Require 装饰器）、`:631-1088`（装饰变量接口族与 OBSERVE）、`:1130-1528`（STATE_MGMT_FACTORY 工厂契约）、`:1617-1684`（回调类型与订阅接口），经 `@ohos.arkui.stateManagement.static.d.ets` barrel 重导出 |
| 测试入口 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginState.ts`（@State 创建/set/watch/计数回归）、`tests/uipluginStateSimple.ts`、`tests/Makefile:143-163`（Panda SDK make 链路） |
| 前置依赖 | 07-02-01（V1 组件内 — 动态前端 V1 装饰器语义基线） |
| 下游影响 | 07-02-09（静态 V1 数据对象 — @Observed/@ObjectLink 数据对象侧）、07-02-10（静态 V1 应用存储 — 存储联动装饰器）、07-02-14（互操作 — 静态/动态前端状态互操作）、07-03-07（静态自定义组件状态相关 — resetOnReuse 复用重置联动） |
| 关键错误码 | 无专属错误码；函数值赋值抛 TypeError、makeLink 非法源/重复 @Provide/@Consume 无源抛运行时 Error/ReferenceError（消息与位置见各 Feat 规格 R 表） |

## 需求基线

| 项 | 补充说明 |
|----|----------|
| 能力边界 | 静态 V1 组件内状态管理 = 装饰变量基类与工厂（Feat-01）+ 组件内/单向同步（Feat-02）+ 双向同步（Feat-03）+ 跨层级同步（Feat-04）+ 嵌套对象共享（Feat-05）+ 变更回调（Feat-06）；不含数据对象观测范式（@Observed/@Track 装饰类，归 07-02-09）、存储联动（归 07-02-10）、互操作桥（归 07-02-14）、复用池调度（归 07-03-07） |
| 语义基线 | 与动态前端（07-02-01）V1 装饰器语义对齐：@State 本地驱动、@Prop 深拷贝单向、@Link 双向、@Provide/@Consume 跨层级、@ObjectLink 单层观测只读、@Watch 变更回调 |
| 范式独立性 | 静态侧不引用动态侧 ObservedPropertyPU/SynchedPropertyXxxPU 实现；采用「装饰变量 + BackingValue + MutableStateMeta」范式（ADR-1） |
| 公共契约 | @State/@PropRef/@Link/@Provide/@Consume/@ObjectLink/@Watch 为公共 ArkTS API（@kit ArkUI），静态范式 @since 23；@Prop 为仓内契约（公共静态 SDK 未声明，ADR-9） |

## 上下文和现状

### 涉及仓和模块

| 仓库 | 补充架构说明 |
|------|--------------|
| arkui_ace_engine | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/`（decoratorBase/State/Prop/PropRef/Link/Provide/Consume/ObjectLink/Watch 全部装饰变量实现）、`src/stateManagement/base/`（stateMgmtFactory 工厂、backingValue 值域、observeSingleton 相位、stateUpdateLoop 延迟/冻结队列、iFactoryInternal 内部工厂）、`src/stateManagement/decorator.ts`（仓内接口契约镜像）、`src/component/extendableComponent.ets`（`__registerStateVariables__Internal`/`__addProvide__Internal`/`__findProvide__Internal`/`__getCanUpdateStateVars__Internal` 宿主方法）、`src/stateManagement/tests/`（uipluginState 系列回归） |
| interface/sdk-js | `api/arkui/stateManagement/decorator.static.d.ets`（静态范式装饰器与工厂公共契约，规格对照）；动态范式对照 `api/@internal/component/ets/common.d.ts`（07-02-01 基线） |
| 增量引擎（仓内） | `koala_projects/incremental/runtime`（GlobalStateManager/MutableState/IncrementalNode，引擎依赖注册与失效的外部依赖方，本域不修改） |

### 调用链层级分析

| 层 | 模块 | 职责 | 修改类型 |
|----|------|------|----------|
| L1 应用源码层 | @State/@PropRef/@Link/@Provide/@Consume/@ObjectLink/@Watch 装饰成员 | 声明 V1 状态变量与回调 | 已有实现补录（Feat-01~06 规格化） |
| L2 SDK 声明层 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets` | 装饰器/接口族/工厂公共契约（@since 23 static） | 只读契约对照 |
| L3 编译转换层 | UIPlugin 编译降级 | 每个装饰变量降级为 `__backing_<var>` + `STATE_MGMT_FACTORY.makeXxx(...)` 工厂调用（降级形态样本 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginState.ts:148-155`） | 已有实现补录（Feat-01 规格化） |
| L4 工厂契约层 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateMgmtFactory.ts:82-686` | `__StateMgmtFactoryImpl`：makeXxx 创建各装饰变量（初始值 makeV1Observed 包装）、makeLink 11 种源类型分发（:175-270） | 已有实现补录（Feat-01 规格化） |
| L5 装饰变量基类层 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:58-325` | DecoratedVariableBase/DecoratedV1VariableBase：宿主注册、值校验、源订阅弱引用通道、冻结挂起、观测对象簿记 | 已有实现补录（Feat-01 规格化） |
| L6 装饰变量实现层 | `decoratorImpl/decoratorState.ts`、`decoratorProp.ts`、`decoratorPropRef.ts`、`decoratorLink.ts`、`decoratorProvide.ts`、`decoratorConsume.ts`、`decoratorObjectLink.ts` | 各装饰变量 get/set/update/resetOnReuse 行为（Feat-02~05 规格化） | 已有实现补录 |
| L7 值域与元数据层 | `base/backingValue.ts:26-92` + `base/iFactoryInternal.ts:28-44` + `base/mutableStateMeta.ts:67-212` | DecoratorBackingValue 值域（meta 挂接/三档写方法）、MutableStateMeta 依赖记录与通知 | 已有实现补录（Feat-01 规格化） |
| L8 相位与延迟层 | `base/observeSingleton.ts:34-468` + `base/stateUpdateLoop.ts:20-83` | 渲染相位常量与判定、StateUpdateLoop 延迟合并/冻结任务队列 | 已有实现补录（Feat-01/02/06 规格化） |
| L9 回调基础设施层 | `decoratorImpl/decoratorWatch.ts:20-110` | WatchFunc（原子 id/并发映射/GC 清理）与 SubscribedWatches 订阅集合 | 已有实现补录（Feat-06 规格化） |
| L10 宿主组件层 | `component/extendableComponent.ets:285`、`:472-505`、`:630`、`:861` | 状态变量注册表、@Provide 注册/查找、LocalStorage 获取、更新门控 | 已有实现补录（Feat-01/02/04 规格化） |
| L11 测试层 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginState.ts` | @State 创建/set/watch/计数回归（Panda SDK make 链路） | 已有实现补录 |

> 检查结论：L1 至 L11 每层职责边界清晰——公共契约只在 L2 声明、L3 编译降级为唯一产物形态、L4 工厂为唯一创建入口、L6 各装饰变量不交叉引用彼此实现（仅经基类与源订阅协议耦合）、L9 回调基础设施被全部装饰变量复用；无跨层违规调用。

### 适用架构规则

| Rule ID | 适用原因 | 设计结论 | 验证方式 |
|---------|----------|----------|----------|
| OH-ARCH-LAYERING | 涉及编译转换→工厂→基类→实现→值域→相位→宿主的多层调用 | 调用方向单向自上而下；层间仅经 IStateMgmtFactory/IBackingValue/IDecoratedV1Variable 契约耦合 | 代码评审/依赖检查 |
| OH-ARCH-SUBSYSTEM | 观测核心依赖仓内增量引擎（incremental runtime） | 经 GlobalStateManager.mutableState 公开工厂调用，无引擎内部依赖 | 代码评审 |
| OH-ARCH-IPC-SAF | 纯进程内运行时能力，无跨进程调用 | 不涉及 IPC/SA | N/A |
| OH-ARCH-API-LEVEL | 公共装饰器 API（静态范式声明） | @since 23 static；无权限要求；SysCap SystemCapability.ArkUI.ArkUI.Full；@Prop/mkDecoratorValue 等运行时契约不入公共 SDK | API 评审/XTS |
| OH-ARCH-COMPONENT-BUILD | 状态管理源随 arkoala-arkts 模块编译进 libarkts_frontend | 源文件归属既有 koala_projects/arkoala-arkts BUILD 链路，本域无新增构建目标 | 构建验证 |
| OH-ARCH-ERROR-LOG | 无专属错误码；异常路径全部运行时异常 + StateMgmtDFX 日志 | 函数值 TypeError、inValid Link source Error、重复 @Provide ReferenceError、@Consume 无源 Error、@Computed 写异常均有 functionTrace/错误消息 | 单测/代码走查 |

## 不涉及项承接

| 维度 | 设计结论 |
|------|----------|
| @Observed/@Track 数据对象观测范式（InterfaceProxyHandler/Wrapped* 容器） | 归 07-02-09 静态 V1 数据对象域；本域仅消费其观测对象（registerWatchForObservedObjectChanges 通道） |
| 存储联动装饰器（@StorageLink/@StorageProp/@StoragePropRef/@LocalStorageLink/@LocalStoragePropRef）与 LocalStorage/AppStorage | 归 07-02-10 静态 V1 应用存储域；本域仅提供 mkLink/mkProp 派生入口与 IStorageLinkDecoratedVariable 源类型支持 |
| 动态/静态前端互操作（mkInteropDecoratorValue/setProxyValue/registerDynamicHookFunc 的完整契约） | 归 07-02-14 状态管理互操作域；本域仅声明值域互操作分支边界 |
| 全局复用池调度与复用流程（GlobalReusePool/preRender/active-inactive 回调） | 归 07-03-07 静态自定义组件状态域；本域仅固化 resetOnReuse 静默语义与重绑行为 |
| 冻结机制完整契约（inactive 判定/恢复时序） | 归 07-03-04 自定义组件冻结域；本域仅固化 watch 的 FreezeTask 挂起/补执行通道 |
| V2 装饰器（@Local/@Param/@Provider/@Consumer/@Monitor/@Computed） | 归 07-02-11 静态 V2 组件内域 |
| 增量引擎内部实现 | 外部依赖方，本域不修改 `incremental/runtime` |

## 关键设计决策

| 决策 ID | 问题 | 推荐方案 | 探索过的替代方案 | 取舍理由 | 影响 |
|---------|------|----------|------------------|----------|------|
| ADR-1 | 静态 V1 依赖管理范式 | 「装饰变量 + BackingValue + MutableStateMeta」：@State/@Provide/@ObjectLink 值存 DecoratorBackingValue；@Link 无自有 meta（读写穿透源）；@Consume 无 backing（代理 @Provide） | 方案一：复用动态侧 ObservedPropertyPU 属性包装对象范式；方案二：每变量自建 elmtId 依赖表 | 静态范式编译期已知变量形态（UIPlugin 降级），元数据可构造期挂接；穿透式（@Link/@Consume）变量复用源 meta 避免双重依赖记录；与增量引擎的 MutableState 通道天然对接 | Feat-01 全部 AC；与 07-02-01 的范式差异为兼容性声明固定项 |
| ADR-2 | @Link 源类型集合与只读源 | makeLink 工厂枚举 11 种源类型（StateMgmtTool 类型守卫分发）；@ObjectLink 源 sourceSet 为 no-op（set 抛 immutable 错误） | 方案一：任意 IDecoratedV1Variable 皆可作源（运行时不校验）；方案二：编译期封闭源集合 | 工厂期显式分发使非法源在创建即失败（'inValid Link source'）；@ObjectLink 不可变契约与 @Link 只读源语义显式对齐 | Feat-03 AC-1.1/1.4 |
| ADR-3 | @Prop 的同步路径 | 双值域（__sourceValue/__localValue）+ propDeepCopy 深拷贝 + 父→子 update 经 StateUpdateLoop 延迟合并；updateForStorage 为立即执行变体（LocalStorage 联动） | 方案一：单值域直接覆盖；方案二：全部路径立即执行 | 双值域支持源静默更新与本地展示解耦；延迟合并使同帧多次父更新只生效一次；存储联动需要立即语义（无帧合并需求） | Feat-02 AC-3.1~3.4 |
| ADR-4 | @PropRef 免深拷贝的正确性补偿 | isForceRender 机制：构造/值迁移时向持有对象注册 needForceUpdateFunc（ISubscribedWatches 通道），属性级变更置位 isForceRender，使相同引用的 update 也强制刷新；update 受 `__getCanUpdateStateVars__Internal` 门控 | 方案一：@PropRef 也深拷贝（放弃免拷贝优势）；方案二：每次 update 无条件强制刷新 | 免深拷贝是 @PropRef 的存在价值（对象大时收益显著）；门控 + 强刷标志组合保证「构造窗口内更新 + 属性变更不丢」双正确性 | Feat-02 AC-2.3/2.4 |
| ADR-5 | @Consume 无源失败模式 | 三态：命中（代理源）/ 未命中 + defaultValue（fake Provide 本地兜底，set 静默双参路径）/ 未命中且无默认值（构造抛 Error） | 方案一：未命中一律抛错；方案二：未命中静默 undefined | defaultValue 兜底支持跨层级数据可选场景（组件树局部无 Provider 时仍可渲染）；显式错误避免静默数据缺失 | Feat-04 AC-2.2/2.3/2.5 |
| ADR-6 | @Watch 基础设施的安全基线 | WatchFunc：AtomicInt 原子 id + ConcurrentHashMap&lt;WeakRef&gt; 静态映射 + FinalizationRegistry 自动清理；SubscribedWatches lazy delete；冻结组件经 FreezeTask 挂起 | 方案一：普通 number 自增 + Map；方案二：回调强引用直存变量 | 并行 build 路径（多线程组件构建）下 id 分配与映射读写需无锁安全；弱引用 + 终结器双层回收防映射泄漏；冻结挂起避免不可见组件回调开销 | Feat-06 全部 AC |
| ADR-7 | 复用重置与依赖边迁移 | resetOnReuse 全族静默（不触发 execWatchFuncs）；@Link/@Consume 重绑后对旧源 fireChange 使先前 tenure 的 memo 依赖边失效（下一帧自然迁移到新源 meta） | 方案一：重置触发 watch（复用与业务变更不可区分）；方案二：不失效旧边（依赖残留旧源数据） | 静默语义使复用重放不产生业务副作用；旧源失效传播是「复用实例渲染新数据」的必要条件（KEY FIX 注释固化） | Feat-02/03/04/05 复用 AC；与 07-03-07 复用池联动 |
| ADR-8 | 渲染期依赖记录的相位与身份判定 | ObserveSingleton 相位常量（-1~5）门控 addRef；V1 相位额外要求宿主 renderId 与当前 renderingId 一致（V1 精确匹配），V2 相位恒记录 | 方案一：仅相位门控无身份匹配（V1 组件间交叉依赖误记录）；方案二：全相位记录 | V1 的 elmtId 级精确依赖（与动态侧 V1 语义对齐）需要身份匹配防跨组件误依赖；V2 范式引擎天然隔离无需匹配 | Feat-01 AC-4.1/4.2 |
| ADR-9 | @Prop 的公共契约定位 | @Prop 实现保留于仓内（decoratorProp.ts + makeProp），但公共静态 SDK 不声明 @Prop 装饰器与 makeProp 工厂方法 | 方案一：SDK 补声明 @Prop；方案二：删除仓内实现 | 公共契约收敛（静态范式推荐 @PropRef/@ObjectLink 替代深拷贝 @Prop）；仓内实现服务 LocalStorage mkProp 派生与互操作场景 | Feat-02 兼容性声明（SDK 与源码偏差显式记录） |

## 设计骨架

### 骨架范围

| 骨架项 | 目标 | 不包含 | 验证方式 |
|--------|------|--------|----------|
| 工厂与基类 | STATE_MGMT_FACTORY 创建契约、宿主注册、值校验、源订阅通道 | 编译器 UIPlugin 实现（不在本仓） | VM-1、VM-2（Feat-01） |
| 值域与元数据 | BackingValue 三档写方法、meta 挂接 | MutableKeyedStateMeta（07-02-09/12） | VM-4、VM-5（Feat-01） |
| 组件内/单向同步 | @State 通知链、@Prop 深拷贝延迟、@PropRef 强刷 | 存储联动（07-02-10） | VM-1~VM-5（Feat-02） |
| 双向同步 | @Link 穿透、11 种源分发、复用重绑 | 互操作桥（07-02-14） | VM-1~VM-3（Feat-03） |
| 跨层级同步 | @Provide 双注册/覆盖控制、@Consume 查找/回退/重绑 | V2 @Provider/@Consumer（07-02-11） | VM-1~VM-3（Feat-04） |
| 嵌套对象共享 | @ObjectLink 只读接收、单层观测、门控更新 | @Observed 数据对象范式（07-02-09） | VM-1~VM-4（Feat-05） |
| 变更回调 | WatchFunc 并发/GC 安全、冻结挂起补执行 | 冻结完整契约（07-03-04） | VM-1~VM-4（Feat-06） |

### 骨架 Spec 拆分

| Task ID | 目标 | 受影响文件 | AC |
|---------|------|------------|-----|
| TASK-SKELETON-1 | 固化静态 V1 核心机制与工厂行为规格 | `07-frontend/02-state-management/08-static-v1-component-state/Feat-01-v1-core-istatemgmtfactory-spec.md` | AC-1.1 至 AC-4.5 全集 |
| TASK-SKELETON-2 | 固化 @State/@Prop/@PropRef 行为规格 | `07-frontend/02-state-management/08-static-v1-component-state/Feat-02-state-prop-propref-decorators-spec.md` | AC-1.1 至 AC-3.5 全集 |
| TASK-SKELETON-3 | 固化 @Link 行为规格 | `07-frontend/02-state-management/08-static-v1-component-state/Feat-03-link-decorator-spec.md` | AC-1.1 至 AC-2.4 全集 |
| TASK-SKELETON-4 | 固化 @Provide/@Consume 行为规格 | `07-frontend/02-state-management/08-static-v1-component-state/Feat-04-provide-consume-decorators-spec.md` | AC-1.1 至 AC-3.3 全集 |
| TASK-SKELETON-5 | 固化 @ObjectLink 行为规格 | `07-frontend/02-state-management/08-static-v1-component-state/Feat-05-objectlink-decorator-spec.md` | AC-1.1 至 AC-2.4 全集 |
| TASK-SKELETON-6 | 固化 @Watch 行为规格 | `07-frontend/02-state-management/08-static-v1-component-state/Feat-06-watch-decorator-spec.md` | AC-1.1 至 AC-3.3 全集 |

## 后续 Task 拆分

| Task ID | 目标 | 受影响文件 | 依赖 |
|---------|------|------------|------|
| TASK-01 | 已有实现补录：登记静态 V1 组件内 Feat-01~06 spec 并建立 design 基线 | `07-frontend/02-state-management/08-static-v1-component-state/Feat-01-v1-core-istatemgmtfactory-spec.md` 至 `Feat-06-watch-decorator-spec.md`、`07-frontend/02-state-management/08-static-v1-component-state/design.md` | 无 |
| TASK-02 | 测试补录：函数值 TypeError、inValid Link source、重复 @Provide ReferenceError、@Consume 无源 Error、@PropRef isForceRender 强刷、WatchFunc GC 清理等专项用例 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/` | TASK-01 |

## API 签名、Kit 与权限

### 新增 API

| API 签名 | 类型 | Kit | d.ts 位置 | 权限要求 | SysCap |
|----------|------|-----|-----------|----------|--------|
| `@interface State {}`（装饰器） | Public | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:45-46` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `@interface PropRef {}`（装饰器） | Public | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:59-60` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `@interface Link {}`（装饰器） | Public | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:63-71` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `@interface Provide { alias: string = ""; allowOverride: boolean = false; }` | Public | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:210-230` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `@interface Consume { alias: string = ""; }` | Public | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:240-251` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `@interface ObjectLink {}`（装饰器） | Public | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:97-106` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `@interface Watch { callback: string; }` | Public | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:261-272` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `const STATE_MGMT_FACTORY: IStateMgmtFactory`（含 makeState/makePropRef/makeLink/makeProvide/makeConsume/makeObjectLink 等方法族） | Public | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1136`、`:1145-1528` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `const OBSERVE: IObserve`（renderingComponent/renderingId/shouldAddRef） | Public | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1079`、`:1040-1070` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `interface ConsumeOptions<T> { defaultValue?: T; }` | Public | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1117-1127` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `IStateDecoratedVariable`/`IPropRefDecoratedVariable`/`ILinkDecoratedVariable`/`IProvideDecoratedVariable`/`IConsumeDecoratedVariable`/`IObjectLinkDecoratedVariable` 的 `resetOnReuse`（六族） | Public（@since 26.0.0 static） | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:746-880` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `interface IPropDecoratedVariable` + `makeProp` | InnerApi（仓内契约，公共 SDK 未声明） | 无 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decorator.ts:134`、`:273-278` | 无 | N/A |
| `class DecoratorBackingValue` + `FactoryInternal.mkDecoratorValue/mkInteropDecoratorValue` | InnerApi（仓内契约） | 无 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/backingValue.ts:26`、`base/iFactoryInternal.ts:28-44` | 无 | N/A |
| `class WatchFunc` + `class SubscribedWatches` | InnerApi（仓内契约，SDK 声明其接口形态 IWatchSubscriberRegister/ISubscribedWatches） | 无 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorWatch.ts:20`、`:90` | 无 | N/A |

### 变更/废弃 API

| 原有 API | 变更类型 | 新 API | 迁移说明 |
|----------|----------|--------|----------|
| 无 | 无 | 无 | 本域为已有实现补录，未变更或废弃既有 API |

## 构建系统影响

### BUILD.gn 变更

```text
文件路径：无变更
变更说明：本域为已有实现补录。装饰变量/工厂/基类源随 koala_projects/arkoala-arkts 既有 BUILD 链路
编译（arkui-ohos 模块内，最终进 libarkts_frontend.z.so），本域无新增/修改构建目标。
```

### bundle.json 变更

无变更。本域不新增部件、不修改依赖关系。

## 可选设计扩展

### 架构图

#### 静态 V1 装饰变量体系架构图（Feat-01~06）

```mermaid
graph TB
    subgraph 应用与编译
        A1["@State/@PropRef/@Link/@Provide/@Consume<br/>@ObjectLink/@Watch 装饰成员"]
        A2["UIPlugin 编译降级<br/>__backing_<var> + STATE_MGMT_FACTORY.makeXxx"]
    end
    subgraph 工厂层
        B1["__StateMgmtFactoryImpl<br/>makeState/makePropRef/makeLink(11源分发)<br/>makeProvide/makeConsume/makeObjectLink"]
    end
    subgraph 装饰变量层
        C1["StateDecoratedVariable<br/>BackingValue 值域"]
        C2["PropDecoratedVariable<br/>sourceValue/localValue 深拷贝"]
        C3["PropRefDecoratedVariable<br/>isForceRender 强刷"]
        C4["LinkDecoratedVariable<br/>sourceGet/sourceSet 穿透"]
        C5["ProvideDecoratedVariable<br/>双键注册"]
        C6["ConsumeDecoratedVariable<br/>代理 sourceProvide_"]
        C7["ObjectLinkDecoratedVariable<br/>只读 BackingValue"]
    end
    subgraph 基础设施层
        D1["DecoratedV1VariableBase<br/>watch Map/源订阅/冻结挂起"]
        D2["DecoratorBackingValue<br/>MutableStateMeta 挂接"]
        D3["WatchFunc + SubscribedWatches<br/>原子id/并发映射/GC清理"]
        D4["ObserveSingleton 相位<br/>StateUpdateLoop 延迟/冻结队列"]
    end
    subgraph 宿主与引擎
        E1["ExtendableComponent<br/>__registerStateVariables__/__addProvide__<br/>__findProvide__/__getCanUpdateStateVars__"]
        E2["增量引擎 MutableState<br/>IncrementalNode 依赖失效"]
    end
    A1 --> A2 --> B1
    B1 --> C1
    B1 --> C2
    B1 --> C3
    B1 --> C4
    B1 --> C5
    B1 --> C6
    B1 --> C7
    C1 --> D1
    C2 --> D1
    C3 --> D1
    C4 --> D1
    C5 --> D1
    C6 --> D5["ProvideDecoratedVariable（源）"]
    C7 --> D1
    D1 --> D2
    D1 --> D3
    D1 --> D4
    C5 --> E1
    C6 --> E1
    D2 --> E2
    D4 --> E2
```

#### @Prop 深拷贝同步时序图（Feat-02）

```mermaid
sequenceDiagram
    participant Parent as 父组件源变量
    participant Prop as PropDecoratedVariable
    participant Loop as StateUpdateLoop
    participant Bk as __localValue BackingValue
    Parent->>Prop: update(newValue)
    Prop->>Prop: __sourceValue.setSilently(newValue)
    Prop->>Loop: StateUpdateLoop.add(深拷贝任务)
    Note over Loop: 同帧多次父更新合并
    Loop->>Prop: 消费点执行
    Prop->>Prop: propDeepCopy(newValue)
    Prop->>Bk: __localValue.set(深拷贝值)
    Bk-->>Prop: set 成功
    Prop->>Prop: execWatchFuncs()
```

### 数据流/控制流

| 步骤 | 调用方 | 被调用方 | 数据/接口 | 说明 |
|------|--------|----------|-----------|------|
| 1 | UIPlugin 产物 | STATE_MGMT_FACTORY | makeXxx(owner, varName, initValue/source, watchFunc?) | 装饰变量创建（初始值 makeV1Observed 包装） |
| 2 | 工厂 | 装饰变量实现类 | 构造器（值域/源闭包/注册） | @Link 闭包绑定源 get/set；@Consume 查找源 |
| 3 | 基类构造器 | ExtendableComponent | `__registerStateVariables__Internal(this)` | 宿主状态变量注册表登记 |
| 4 | 渲染期读取 | BackingValue/MutableStateMeta | `get(shouldAddRef)` → addRef | 相位门控依赖记录（V1 renderId 匹配） |
| 5 | 本地赋值 | 装饰变量 set | 写值 + fireChange + watch 迁移 + execWatchFuncs | 通知链（@Link 经 sourceSet 回写源） |
| 6 | fireChange | ObserveSingleton | changeMutableState + RequestFrame | 引擎失效 + 帧请求（同帧去重） |
| 7 | 父→子更新 | update | StateUpdateLoop.add 延迟（@Prop/@ObjectLink）或门控迁移（@PropRef） | 更新方向语义 |
| 8 | 对象属性变更 | 观测对象 ISubscribedWatches | executeOnSubscribingWatches → onObservedObjectChangeExecWatchFuncs_ | @Watch 属性级触发 |
| 9 | 复用重置 | resetOnReuse | 静默值迁移 + 旧源 fireChange（@Link/@Consume） | memo 依赖边迁移 |

### 数据模型设计

#### 装饰变量值域模型（Feat-01/02）

```typescript
// 基类（frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:58-169）
class DecoratedVariableBase {
    protected owningComponent_: IVariableOwner | undefined;   // 宿主
    public _varName: string;                                  // 变量名
    public trackingDFXMeta: IMutableStateMeta;                // DFX 追踪元数据
}
abstract class DecoratedV1VariableBase<T> extends DecoratedVariableBase {
    public readonly _watchFuncs: Map<WatchIdType, WatchFunc>; // watch 集（@Watch+传播闭包）
    protected myTriggerFromSourceWatchId_: WatchIdType;       // 源订阅 watchId（-1 未订阅）
    protected onObservedObjectChangeExecWatchFuncs_: WatchFunc; // 对象属性触发闭包
}
// 值域（frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/backingValue.ts:26-38）
class DecoratorBackingValue<T> {
    private value_: T;                                        // 值
    protected readonly metaDependency_: IMutableStateMeta;    // 依赖元数据（BackingValue 为反目标）
}
```

#### WatchFunc 基础设施模型（Feat-06）

```typescript
// frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorWatch.ts:20-31
class WatchFunc {
    private static nextWatchId_: AtomicInt;                        // 原子 id 分配（起始 1）
    static watchId2WatchFunc: ConcurrentHashMap<WatchIdType, WeakRef<WatchFunc>>;
    private static watchFinalizer: FinalizationRegistry<WatchIdType>; // GC 自动清理
    public func_?: WatchFuncType;
    private readonly id_: WatchIdType;
}
```

### 算法与状态机

#### execWatchFuncs 冻结分支状态机（Feat-06）

```mermaid
stateDiagram-v2
    [*] --> execWatchFuncs调用
    execWatchFuncs调用 --> 挂起: 宿主存在且 __isViewActive__=false
    execWatchFuncs调用 --> 立即执行: 宿主不存在 或 激活态
    挂起 --> 补执行: 组件激活（consumeFreezeTasks，空参）
    挂起 --> 清空: 复用清理（clearFreezeTaskWhenReuse）
    立即执行 --> [*]: 遍历 _watchFuncs 以变量名执行
    补执行 --> [*]
    清空 --> [*]
```

### 测试性设计

| 测试层级 | 测试目标 | Mock 策略 | 验证方式 |
|----------|----------|-----------|----------|
| 单元测试（Panda SDK） | @State 创建/set 通知/watch 触发/计数 | StateTracker 计数器（refCnt/fireChangeCnt） | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginState.ts:223-243`（Makefile 链路 `tests/Makefile:143-163`） |
| 单元测试（异常路径） | 函数值 TypeError、inValid Link source、重复 @Provide、@Consume 无源 | 无 Mock（直接触发） | 规划于测试补录任务（TASK-02） |
| 代码走查 | 相位门控、穿透链路、复用重绑、GC 清理 | 无 Mock | 各 Feat VM 表走查项 |
| 设备走查 | 复用重绑后的渲染新源、冻结补执行 | 无 Mock | GlobalReuse 联动用例（归 07-03-07 域承接） |

### 资源所有权矩阵

| 资源 | 创建方 | 持有方 | 销毁触发 | 实际释放 | 异常回收 |
|------|--------|--------|----------|----------|----------|
| 装饰变量实例 | STATE_MGMT_FACTORY | 组件实例字段（__backing_<var>） | 组件销毁 | aboutToBeDeletedInternal 清理链 | GC 兜底（弱引用通道自清理） |
| WatchFunc 静态映射条目 | WatchFunc 构造 | watchId2WatchFunc（WeakRef） | 实例 GC | FinalizationRegistry 回调删除 | 显式删除先于 GC |
| 源订阅闭包 | registerWatchToSource | 源 _watchFuncs（WeakRef 捕获下游） | 下游 GC | 闭包自移除 | resetOnReuse 显式解绑 |
| BackingValue meta | DecoratorBackingValue 构造 | MutableStateMeta.registry（WeakRef） | meta GC | 引擎 MutableState dispose | 引擎终绔回调 |

## 详细设计

### 工厂分发与基类契约（Feat-01）

`__StateMgmtFactoryImpl`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateMgmtFactory.ts:82`）为 `STATE_MGMT_FACTORY` 单例实现。V1 路径：`makeState`（:148-155）/`makeProp`（:157-164）/`makePropRef`（:166-173）初始值经 `uiUtils.makeV1Observed` 包装；`makeLink`（:175-270）以 `StateMgmtTool` 运行时类型守卫逐一判定 11 种源类型（isIStateDecoratedVariable/isIPropDecoratedVariable/isPropRefDecoratedVariable/isILinkDecoratedVariable/isIObjectLinkDecoratedVariable/isIProvideDecoratedVariable/isIConsumeDecoratedVariable/isIStorageLinkDecoratedVariable/isILocalStorageLinkDecoratedVariable/isIStoragePropRefDecoratedVariable/instanceof ILocalStoragePropRefDecoratedVariable），未命中抛 `Error('inValid Link source')`（:269）；各 `makeLinkOnXxx` 以 `() => source.get()`/`(v) => source.set(v)` 闭包构造 `LinkDecoratedVariable` 并 `registerWatchToSource` 订阅（:271-288，@ObjectLink 源 sourceSet 为 no-op :472-474）；`makeProvide`（:491-507）/`makeConsume`（:509-526 双重载）/`makeObjectLink`（:482-489）。基类 `DecoratedVariableBase`（`decoratorImpl/decoratorBase.ts:58-157`）构造期 `registerToOwningView` → `__registerStateVariables__Internal`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets:285`）登记宿主注册表并创建 trackingDFXMeta；`DecoratedV1VariableBase`（:163-325）持 `_watchFuncs` Map、`registerWatchToSource`（:287-305）以 `WeakRef(watchOwner)` 捕获下游创建传播闭包（下游 GC 后闭包自移除）、`execWatchFuncs`（:273-285）冻结分支经 `StateUpdateLoop.addFreezeTask(getUniqueId(), watchId)` 挂起、`checkValueIsNotFunction`（:307-324）对函数值抛含组件/装饰器/变量名的 TypeError。`DecoratorBackingValue`（`base/backingValue.ts:26-92`）三档写方法：`set`（!== + isValueValid → fireChange + true）、`setSilently`（静默写）、`setNoCheck`（无判定写 + fireChange）。

### @State 通知链与派生入口（Feat-02）

`StateDecoratedVariable`（`decoratorImpl/decoratorState.ts:45-208`）：get（:71-81）以 `shouldAddRef()` 门控 backing 读取并执行 `builtinContainersAddRefAnyKey`/`selfTrack`/`addV1InnerRef` 三重补充依赖记录；set（:89-118）严格 !== 判定（:92-94 相等直接返回）后依次校验 → makeV1Observed（动态对象 `isDynamicObject` 走 `getObservedObject` + setNoCheck）→ watch 注册迁移（:108-109）→ Registry 更新（:112）→ `execWatchFuncs`（:114）→ setProxyValue（:115-117）；`mkLink`（:124-134）/`mkProp`（:140-160）为 LocalStorage 派生入口（mkProp 的 watch 闭包以 WeakRef 捕获 prop，prop 消亡自动解绑）；`resetOnReuse`（:179-198）静默重置（注释 'intentionally do not execWatchFuncs() — reuse is silent'）。

### @Prop 双值域深拷贝同步（Feat-02）

`PropDecoratedVariable`（`decoratorImpl/decoratorProp.ts:60-158`）：构造（:65-75）`propDeepCopy` 深拷贝存 `__localValue`、原始引用存 `__sourceValue`；本地 set（:88-114）包装后 `__localValue.set`（set 返回 true 才触发 setProxyValue/execWatchFuncs）；父→子 `update`（:117-130）`__sourceValue.setSilently` + `StateUpdateLoop.add` 延迟「深拷贝+写入+watch」（syncMode=true 时同步执行，`base/stateUpdateLoop.ts:25-31`）；`updateForStorage`（:132-141）为立即执行变体（LocalStorage mkProp 派生 watch 消费，`decoratorState.ts:146-158`）。

### @PropRef 强刷补偿与更新门控（Feat-02）

`PropRefDecoratedVariable`（`decoratorImpl/decoratorPropRef.ts:30-209`）：构造（:35-54）sourceValue/localValue 双域分离，`needForceUpdateFunc`（:45-47 置位 isForceRender 的空 watch）注册到对象初始值的 ISubscribedWatches 通道；本地 set（:68-92）与 @State 同构（互操作分支 + watch 迁移 + Registry + execWatchFuncs + setProxyValue）；父→子 `update`（:94-125）先经 `owningComponent.__getCanUpdateStateVars__Internal()` 门控（false 整体忽略），sourceValue !== newValue **或** isForceRender（:100 复位）时迁移值并 StateUpdateLoop 延迟写入；`registerCallbackForPropertyChange`/`unregisterCallbackForPropertyChange`（:148-178）随值迁移维护属性变更订阅（对象或其 Proxy handler 实现 ISubscribedWatches）。

### @Link 穿透与复用重绑（Feat-03）

`LinkDecoratedVariable`（`decoratorImpl/decoratorLink.ts:37-164`）：无自有 meta——get（:74-78）selfTrack 后 `sourceGet_()` 穿透；set（:80-103）!== 判定后校验/包装/迁移并 `sourceSet_` 回写源（源 set 完成通知链）；@ObjectLink 源 sourceSet 为 no-op（工厂 :472-474），set 时抛 immutable 错误（:84-86）；构造期源为 @Link 时 `source_` 经 `getSource()` 收敛链尾（:56-60）；`resetOnReuse`（:106-149）解绑旧 watch（:110-113）→ 真实源收敛（:115-117）→ 闭包重建（:120-122）→ 新源订阅（:124-125）→ 值迁移（:127-130）→ 旧源 fireChange 失效 memo 依赖边（:132-146，KEY FIX 注释：先前父组件 tenure 的依赖边需失效使下一帧自然迁移到新源 meta）。

### @Provide 注册与 @Consume 查找/回退/重绑（Feat-04）

`ProvideDecoratedVariable`（`decoratorImpl/decoratorProvide.ts:30-164`）：构造（:34-61）值域建立后 `owningView.__addProvide__Internal(alias, this, allowOverride)` 注册，varName !== alias 时双键注册（:58-60）；`__addProvide__Internal`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets:472-477`）非 allowOverride 且 `__findProvide__Internal` 命中时抛 ReferenceError（Duplicate @Provide 消息）；fake 构造重载（:62-73，无 owningView）仅建本地值域供 @Consume 回退。`ConsumeDecoratedVariable`（`decoratorImpl/decoratorConsume.ts:26-151`）：构造（:30-50）经 `__findProvide__Internal`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets:499-505` 本组件 providedVars_ 优先、parent_ 链递归）查找，命中订阅源；未命中 + ConsumeOptions.defaultValue → fake Provide（checkFake=true）；未命中且无默认值 → 构造 Error（:41-43）。get/set（:52-80）代理 sourceProvide_（fake 路径 set 走双参静默 `set(newValue, false)` + 本变量 execWatchFuncs）；`resetOnReuse`（:86-140）解绑旧源 → 重查新父链 → 按构造语义回退 → 订阅新源 → 旧源 fireChange 失效 memo 边（:129-139）。

### @ObjectLink 只读接收与单层观测（Feat-05）

`ObjectLinkDecoratedVariable`（`decoratorImpl/decoratorObjectLink.ts:40-115`）：无本地 set（SDK 契约 IDecoratedImmutableVariable）；get（:60-71）与 @State 同构的三重依赖记录；父→子 `update`（:75-93）值相等或 `__getCanUpdateStateVars__Internal()` false 时直接返回，否则 StateUpdateLoop 延迟「makeV1Observed 包装 + backing_.set（成功才迁移 watch/Registry + execWatchFuncs）」；构造（:47-54）与更新均向值注册 `registerWatchForObservedObjectChanges` 属性级通道（对象 ISubscribedWatches 转发，样本 `tests/uipluginState.ts:45-55`）；`resetOnReuse`（:95-105）静默；静态侧支持简单类型（:27-38 源码注释声明承接动态 @Prop 只读场景迁移）。

### @Watch 基础设施与触发通道（Feat-06）

`WatchFunc`（`decoratorImpl/decoratorWatch.ts:20-87`）：`AtomicInt.fetchAdd(1)` 原子 id（:54）、`ConcurrentHashMap<WatchIdType, WeakRef<WatchFunc>>` 静态映射（:24-25，并行 build 路径并发安全）、`FinalizationRegistry` 监控实例 GC 自动删除映射条目（:26-31）、`setFunc` 回调替换（:71-73，mkProp 派生闭包重绑定消费）、`execWatchById` 静态执行入口（:39-48）。`SubscribedWatches`（:90-110）订阅者集合：`executeOnSubscribingWatches`（:98-109）逐订阅者执行并 lazy delete 死 id。触发通道三类：本地 set → `execWatchFuncs(varName)`（`decoratorBase.ts:273-285`，冻结分支经 `StateUpdateLoop.addFreezeTask` 挂起、激活时 `consumeFreezeTasks` 空参补执行、复用时 `clearFreezeTaskWhenReuse` 清残留，`stateUpdateLoop.ts:32-60`）；对象属性变更 → `onObservedObjectChangeExecWatchFuncs_`（`decoratorBase.ts:183` 构造创建、`:238-250` 注册到值的 IWatchSubscriberRegister）；源传播 → `registerWatchToSource` 闭包（:294-301）以空参调用下游 execWatchFuncs。

## 风险和开放问题

| 项 | 类型 | 影响 | 处理方式 | Owner |
|----|------|------|----------|-------|
| 公共静态 SDK 未声明 @Prop 装饰器与 makeProp 工厂（仓内 decorator.ts:134/:273-278 完整实现） | API | 中 | 规格显式记录偏差（Feat-02 兼容性声明 + ADR-9）；@Prop 定位为仓内契约（LocalStorage mkProp 派生/互操作）；SDK 是否补声明为独立事务 | ArkUI SIG |
| 函数值 TypeError、inValid Link source、重复 @Provide ReferenceError、@Consume 无源 Error 现无专用 ut | 测试 | 低 | 测试补录任务承接（TASK-02） | ArkUI SIG |
| WatchFunc GC 清理（FinalizationRegistry）与 SubscribedWatches lazy delete 现无专用 ut | 测试 | 低 | 测试补录任务承接（TASK-02）；走查 + GC 行为分析先行 | ArkUI SIG |
| @PropRef isForceRender 依赖对象实现 ISubscribedWatches（或 Proxy handler 实现）；不满足的对象属性变更不触发强刷 | 架构 | 低 | 观测对象范式约束归 07-02-09（@Observed 类/接口代理均满足）；规格 R-6 记录前置条件 | ArkUI SIG |
| 源传播与冻结补执行路径的 @Watch 回调收到空 propertyName（与本地 set 携带实际名不同） | 兼容 | 低 | 现状实现即规格（注释声明属性名不影响回调语义）；回调方不应依赖 propertyName 区分触发源 | ArkUI SIG |
| resetOnReuse 全族静默语义依赖 07-03-07 复用池流程正确调用（调用时序错位会产生静默数据不一致） | 架构 | 低 | 调用流程归 07-03-07 规格固化；本域仅声明语义契约 | ArkUI SIG |
| 复用重绑的旧源 fireChange 仅对 StateDecoratedVariable 类型源执行（@Link 路径 :141-146）；其余源类型（Provide/Consume 链中转）依赖 Feat-04 的独立 fireChange 路径 | 架构 | 低 | 两路径互补已覆盖主要场景；非 State 非 Consume 中转源（如 StorageLink）的边角场景记入风险观察 | ArkUI SIG |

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
