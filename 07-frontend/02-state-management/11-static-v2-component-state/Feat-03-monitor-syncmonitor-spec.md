# 特性规格

> Func-07-02-11-Feat-03 @Monitor/@SyncMonitor 路径感知监听：固化静态前端 V2 路径监听装饰器的行为契约——`MonitorFunctionDecorator`（ID 段 MIN_MONITOR_ID 0x20000000/MIN_SYNC_MONITOR_ID 0x25000000 原子分配，addDirtyRef 脏集路由）、`MonitorValueInternal` 路径依赖记录（RenderingMonitor 相位切换 + 反向绑定）、dirty 判定（非通配 !== / 通配 `sources.includes(before)` 传递依赖）、通配符仅路径末尾（enableWildcard，ObserveWrappedKeyedMeta.addRefAnyKey/IObservedAnyProp.addRefAnyProp 扇出绑定）、@SyncMonitor 同步回调（isSynchronous → updateDirtySyncMonitorPaths 即时冲刷）与 @Monitor 异步（updateDirty 帧循环冲刷）、IMonitor API（dirty[]/value<T>(path?)）、回调异常契约三分支（首跑 false/复用 undefined 基线/重读 undefined 值）、冻结延迟集与复用重置。

## 概述

| 属性 | 值 |
|------|-----|
| 特性名称 | @Monitor/@SyncMonitor 路径感知监听 |
| 特性编号 | Func-07-02-11-Feat-03 |
| 所属 Epic | 无（已有实现补录） |
| 优先级 | P0 |
| 目标版本 | @Monitor `@since 23 static`；MakeMonitorOptions `@since 24 static`；@SyncMonitor `@since 26.0.0 static` |
| SIG 归属 | ArkUI SIG |
| 状态 | Baselined |
| 复杂度 | 高 |

@Monitor 监听 V2 状态路径变更：每个路径经 `MonitorValueInternal`（valueCallback lambda）在 RenderingMonitor 相位下记录反向绑定依赖；依赖 fireChange 时经 ObserveSingleton.addDirtyRef 按 ID 段路由至（同步）Monitor 脏集，由 updateDirty（异步 @Monitor）或 drainSyncMonitorPaths（同步 @SyncMonitor）冲刷执行回调（仅 dirty 时执行，回调收 IMonitor——dirty 数组与 before/now/path 值对）。通配符路径（`a.*`）仅支持末尾且经扇出绑定覆盖子树。实现位于 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorMonitor.ts:28-314`；SDK 声明 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:409-479`（@Monitor/@SyncMonitor）、`:481-548`（IMonitor/IMonitorValue）、`:1750-1808`（IMonitorPathInfo/MakeMonitorOptions）。

---

## 本次变更范围（Delta）

本规格为已有实现补录：将已合入主线的静态 @Monitor/@SyncMonitor 行为固化为可追溯的验收规格。

| 类型 | 内容 | 说明 |
|------|------|------|
| ADDED | @Monitor/@SyncMonitor 公共声明与 IMonitor API | path 参数 + dirty/value 契约，见 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:409-479`、`:481-548`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorMonitor.ts:28-185` |
| ADDED | ID 段路由与同步/异步分发 | MIN_MONITOR_ID/MIN_SYNC_MONITOR_ID + updateDirty/drainsyncMonitorPaths，见 `decoratorMonitor.ts:29-33`、`base/observeSingleton.ts:137-149`、`:194-237` |
| ADDED | 通配符与传递依赖判定 | enableWildcard 末尾约束 + sources.includes(before)，见 `decoratorMonitor.ts:151-157`、`:258-269` |
| ADDED | 异常契约三分支与复用/冻结语义 | 首跑 false/复用 undefined 基线/重读 undefined 值 + resetOnReuse/isFreeze，见 `decoratorMonitor.ts:228-283`、`:55-57`、`:175-180` |

---

## 输入文档

| 序号 | 文档 | 来源 | 关键内容 |
|------|------|------|----------|
| 1 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:409-479` | @Monitor（path: string[]，@since 23 static）与 @SyncMonitor（@since 26.0.0 static，通配符仅末尾约束的 SDK 注记） |
| 2 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:481-548` | IMonitor（dirty/value<T>(path?)）与 IMonitorValue（before/now/path）契约 |
| 3 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1750-1808` | IMonitorPathInfo（path/valueCallback/enableWildcard @since 26.0.0）与 MakeMonitorOptions（@since 24 static） |
| 4 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorMonitor.ts` | MonitorFunctionDecorator/MonitorValueInternal/MonitorValuePublic 全量实现 |
| 5 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeSingleton.ts:137-237` | addDirtyRef ID 段路由与同步冲刷 |
| 6 | 单元测试 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginMonitorAsyncSyncBasics.ts` 等系列 | 监听行为回归 |

---

## 用户故事

### US-1: 监听建立与依赖记录

**作为** 应用开发者
**我想要** @Monitor 构造后的初始依赖记录与后续失效重记录行为确定
**以便** 监听覆盖完整且无泄漏

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-1.1 | WHEN @Monitor 构造（makeMonitor pathInfos/monitorCallback） THEN 每个 path 创建 `MonitorValueInternal`（isSync 按 ID 段分配原子 id；weakThis/reverseBindings 注册 tracked registry）；构造期 `readInitialMonitorValues()` 首跑（isFirstRun：读值 + before = now + 不置 dirty）；`registerToOwningView` 登记宿主（owner 提供时）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorMonitor.ts:40-53`、`:113-117`） | 正常 |
| AC-1.2 | WHEN 依赖重记录（notifyChangesForPath 触发或 resetOnReuse） THEN `recordDependenciesForMonitorValue`：非首跑先 `clearReverseBindings`（清旧绑定），切换 renderingComponent = RenderingMonitor + renderingComponentRef = monitorValue 执行 lambda 读取（期间 MutableStateMeta.addRef 将 monitorValue 记入 bindingRefs_ 双向绑定），恢复相位（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorMonitor.ts:133-161`） | 正常 |
| AC-1.3 | WHEN 路径携带通配符（enableWildcard=true） THEN lambda 读取后对值扇出绑定：`ObserveWrappedKeyedMeta.addRefAnyKey()` 或 `IObservedAnyProp.addRefAnyProp()`（覆盖集合全部成员/属性）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorMonitor.ts:151-157`） | 正常 |
| AC-1.4 | WHEN 监听路径的通配符出现在路径开头或中间 THEN 不合法（SDK 注记：通配符仅在路径末尾，`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:457-463`）——该形态不被 enableWildcard 语义支持 | 边界 |

### US-2: dirty 判定与回调执行

**作为** 应用开发者
**我想要** dirty 判定矩阵与回调触发/异常行为确定
**以便** 监听回调精确且不中断

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-2.1 | WHEN 非通配路径重读（readValue） THEN `dirty = before !== now`（严格比较）；首跑不 dirty（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorMonitor.ts:252-256`） | 正常 |
| AC-2.2 | WHEN 通配路径重读且 sources（本次冲刷触发源集合）包含 `before`（传递依赖：lambda 返回的 LSV 自身属性变更而引用未动） THEN 强制 dirty（即使 before === now）；否则回退 !== 判定（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorMonitor.ts:258-269`） | 边界 |
| AC-2.3 | WHEN lambda 读取抛出异常 THEN 三分支：首跑（isFirstRun）记日志返回 false（不 dirty）；复用（readValueWhenReuse）记日志 + now = undefined + before = now（重置基线防陈旧比较）；重读（非首跑非复用）now = undefined（以 undefined 参与 dirty 判定——通配路径不丢已发布 dirty 信号）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorMonitor.ts:228-246`、`:271-283`） | 异常 |
| AC-2.4 | WHEN 冲刷（runMonitorFunction）执行且任一 value dirty THEN 执行 monitorFunction(this)（回调收 IMonitor）；回调异常 catch 记日志不中断；finally 全部 value reset（before = now + dirty 复位）；全部不 dirty 时不执行回调（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorMonitor.ts:89-101`） | 正常 |
| AC-2.5 | WHEN 回调内查询 `IMonitor.dirty` THEN 返回 dirty 的路径数组；查询 `value<T>(path?)` THEN 仅返回**非通配** dirty 值（通配 value 不对应单属性变更——恒 undefined）；指定 path 时按 path 匹配（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorMonitor.ts:59-79`、`:103-111`） | 边界 |

### US-3: 同步/异步分发与冻结/复用

**作为** 应用开发者
**我想要** @Monitor（异步帧循环）与 @SyncMonitor（同步即时）的分发时机以及冻结/复用行为确定
**以便** 两档监听语义正确选用

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-3.1 | WHEN 依赖 fireChange 触发 addDirtyRef THEN 按 MonitorValueInternal.id 路由：≥ MIN_SYNC_MONITOR_ID 入同步脏集（syncMonitorsPropRefsChanged_）；≥ MIN_MONITOR_ID 入异步脏集（monitorPathRefsChanged_）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeSingleton.ts:137-149`） | 正常 |
| AC-3.2 | WHEN @SyncMonitor 依赖变更且不在 sync-monitor 批次内 THEN `updateDirtySyncMonitorPaths()` 即时冲刷（drainSyncMonitorPaths swap-before-drain 防重入）；批次内（begin/endSyncMonitorBatch）则延迟到批次结束合并（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeSingleton.ts:194-237`） | 正常 |
| AC-3.3 | WHEN @Monitor（异步）依赖变更 THEN 入异步脏集，由帧循环 `updateDirty()`（do-while 排空 computed/persistence/monitor 三集）统一冲刷执行（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeSingleton.ts:254-283`） | 正常 |
| AC-3.4 | WHEN 冲刷时监听所属组件冻结（isFreeze：owningComponent 存在且 `__isViewActive__` false） THEN 该监听转入延迟集（monitorPathRefsDelayed_），组件解冻时 unFreezeDelayedMonitorPaths 补冲刷（空源数组注入——通配判定回退 !== 分支）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorMonitor.ts:55-57`、`base/observeSingleton.ts:328-347`、`:364-377`） | 边界 |
| AC-3.5 | WHEN 复用组件重置 @Monitor（resetOnReuse） THEN 先 `clearDelayedMonitorWhenReuse` 清残留延迟集，逐路径 `readValueWhenReuse`（重置基线 before = now，恒返回 true 强制 dirty）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorMonitor.ts:175-180`、`base/observeSingleton.ts:360-362`） | 恢复 |
| AC-3.6 | WHEN 监听删除（unbindAllInternalValues） THEN 逐 value `finalizeComputedAndMonitorPath`（清反向绑定 + 移除 tracked registry）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorMonitor.ts:163-167`） | 恢复 |

---

## 验收追溯

| AC编号 | 关联规则 | 关联 Task | 验证方式 | 证据 |
|--------|----------|----------|----------|------|
| AC-1.1 | R-1 | 已有实现补录 | 单元测试（Basics 系列） | 见验证映射 VM-1 |
| AC-1.2 | R-2 | 已有实现补录 | 单元测试（重记录） | 见验证映射 VM-1 |
| AC-1.3 | R-3 | 已有实现补录 | 单元测试（通配系列） | 见验证映射 VM-2 |
| AC-1.4 | R-4 | 已有实现补录 | SDK 走查 | 见验证映射 VM-4 |
| AC-2.1 | R-5 | 已有实现补录 | 单元测试（dirty 判定） | 见验证映射 VM-1 |
| AC-2.2 | R-6 | 已有实现补录 | 单元测试（通配传递依赖） | 见验证映射 VM-2 |
| AC-2.3 | R-7 | 已有实现补录 | 单元测试（异常路径） | 见验证映射 VM-3 |
| AC-2.4 | R-8 | 已有实现补录 | 单元测试（回调触发） | 见验证映射 VM-1 |
| AC-2.5 | R-9 | 已有实现补录 | 单元测试（IMonitor API） | 见验证映射 VM-1 |
| AC-3.1 | R-10 | 已有实现补录 | 代码走查 | 见验证映射 VM-4 |
| AC-3.2 | R-11 | 已有实现补录 | 单元测试（SyncMonitor 系列） | 见验证映射 VM-3 |
| AC-3.3 | R-12 | 已有实现补录 | 单元测试（异步系列） | 见验证映射 VM-1 |
| AC-3.4 | R-13 | 已有实现补录 | 代码走查 | 见验证映射 VM-4 |
| AC-3.5 | R-14 | 已有实现补录 | 代码走查 | 见验证映射 VM-4 |
| AC-3.6 | R-15 | 已有实现补录 | 代码走查 | 见验证映射 VM-4 |

---

## 规则定义

> 类型标签：**行为**（正常路径下的系统行为）、**边界**（输入/状态的临界点）、**异常**（非法输入或异常状态的处理）、**恢复**（系统异常后的恢复策略）。

| 规则ID | 类型 | 触发条件 | 预期行为 | 边界/约束 | 关联AC |
|--------|------|----------|----------|-----------|--------|
| R-1 | 行为 | @Monitor 构造 | 逐 path 创建 MonitorValueInternal（isSync 决定 ID 段原子分配）+ 首跑读值（before=now 不 dirty）+ 宿主登记（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorMonitor.ts:40-53`、`:113-117`） | 常量 MIN_MONITOR_ID=0x20000000/MIN_SYNC_MONITOR_ID=0x25000000（:29-30） | AC-1.1 |
| R-2 | 行为 | 依赖重记录 | 非首跑 clearReverseBindings → 相位切换（RenderingMonitor + renderingComponentRef）→ lambda 读取（bindingRefs_ 双向绑定）→ 相位恢复（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorMonitor.ts:133-161`） | 死引用在 clearReverseBindings 就地清理（:213-222） | AC-1.2 |
| R-3 | 行为 | enableWildcard 路径 | lambda 读取后扇出绑定（ObserveWrappedKeyedMeta.addRefAnyKey / IObservedAnyProp.addRefAnyProp）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorMonitor.ts:151-157`） | IMonitorPathInfo.enableWildcard @since 26.0.0 static | AC-1.3 |
| R-4 | 边界 | 通配符位置 | 仅路径末尾合法（SDK 注记）；开头/中间形态不支持（`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:457-463`） | SyncMonitor 须至少一个路径项（SDK :459） | AC-1.4 |
| R-5 | 行为 | 非通配 dirty 判定 | before !== now 严格比较；首跑不 dirty（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorMonitor.ts:252-256`） | NaN 与 NaN 不等仍 dirty | AC-2.1 |
| R-6 | 边界 | 通配传递依赖判定 | sources.includes(before) 强制 dirty（LSV 自身属性变更引用未动场景）；否则 !== 判定（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorMonitor.ts:258-269`） | sources 由 recordMonitorSource 去重累积（observeSingleton.ts:162-183） | AC-2.2 |
| R-7 | 异常 | lambda 读取异常 | 首跑：日志 + false；复用：日志 + now=undefined + 基线重置；重读：now=undefined 参与判定（通配不丢 dirty 信号）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorMonitor.ts:228-246`、`:271-283`） | 注释固化三分支语义（:232-239） | AC-2.3 |
| R-8 | 行为 | 回调执行 | 任一 dirty 才执行；异常 catch 日志；finally reset（before=now/dirty 复位）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorMonitor.ts:89-101`） | runMonitorFunction 由冲刷方调用（updateDirty/drainsync） | AC-2.4 |
| R-9 | 边界 | IMonitor API | dirty 返回 dirty 路径数组；value(path?) 仅返回非通配 dirty 值（通配恒 undefined）；path 匹配优先首个（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorMonitor.ts:59-79`、`:103-111`） | MonitorValuePublic 暴露 before/now/path（:305-313） | AC-2.5 |
| R-10 | 行为 | addDirtyRef ID 段路由 | ≥0x25000000 同步集；≥0x20000000 异步集（与 Computed/Persistence 段级联判定）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeSingleton.ts:137-149`） | ID 段布局注释 :125-135 | AC-3.1 |
| R-11 | 行为 | @SyncMonitor 同步冲刷 | updateDirtySyncMonitorPaths 即时 drain（swap-before-drain 防重入）；批次内延迟合并（一次逻辑变更一次回调）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeSingleton.ts:194-237`） | 批次由 fireChangeBatch 开启（07-02-12 R-15 同源） | AC-3.2 |
| R-12 | 行为 | @Monitor 异步冲刷 | 帧循环 updateDirty do-while 排空三脏集（computed/persistence/monitor）后执行（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeSingleton.ts:254-283`） | 同帧级联变更重入排空 | AC-3.3 |
| R-13 | 边界 | 冻结监听 | isFreeze 转延迟集；解冻 unFreezeDelayedMonitorPaths 空源注入补冲刷（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorMonitor.ts:55-57`、`base/observeSingleton.ts:339-340`、`:364-377`） | 冻结完整契约归 07-03-04 | AC-3.4 |
| R-14 | 恢复 | resetOnReuse | clearDelayedMonitorWhenReuse + 逐路径 readValueWhenReuse（基线重置恒 dirty）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorMonitor.ts:175-180`） | 复用后首个变更必然触发（防基线陈旧） | AC-3.5 |
| R-15 | 恢复 | 监听删除 | unbindAllInternalValues → finalizeComputedAndMonitorPath（清绑定 + 移除注册）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorMonitor.ts:163-167`） | GC 兜底经 tracked registry FinalizationRegistry | AC-3.6 |

---

## 验证映射

| 编号 | 对应规格项 | 验证方式 | 验证重点 |
|------|------------|----------|----------|
| VM-1 | R-1、R-2、R-5、R-8、R-9、R-12 / AC-1.1、AC-1.2、AC-2.1、AC-2.4、AC-2.5、AC-3.3 | 单元测试（Panda SDK） | `tests/uipluginMonitorAsyncSyncBasics.ts`（基础监听/回调/dirty 判定）、`tests/uipluginMonitorObject.ts`，经 `tests/Makefile:143-163` 运行 |
| VM-2 | R-3、R-6 / AC-1.3、AC-2.2 | 单元测试（通配系列） | `tests/uipluginMonitorWithWildcard.ts`、`tests/uipluginAddMonitorWildcards.ts`（通配绑定与传递依赖） |
| VM-3 | R-7、R-11 / AC-2.3、AC-3.2 | 单元测试（异常/同步系列） | `tests/uipluginSyncMonitor.ts`（同步分发）、`tests/uipluginMonitorAsyncSyncEdgeLambda.ts`（lambda 异常路径） |
| VM-4 | R-4、R-10、R-13、R-14、R-15 / AC-1.4、AC-3.1、AC-3.4、AC-3.5、AC-3.6 | 代码走查 + SDK 走查 | ID 段路由（`observeSingleton.ts:137-149`）、冻结/复用路径（`:328-377`）、SDK 通配位置注记（`:457-463`） |

---

## API 变更分析

### 新增 API

| API 名称 | 开放范围 | 入参概要 | 返回值 | 错误码范围 | 功能描述 | 关联 AC |
|----------|----------|----------|--------|------------|----------|---------|
| `@interface Monitor { path: string[]; }` | Public（ArkTS 方法装饰器契约，@kit ArkUI） | path：监听路径 | 编译期降级为 makeMonitor（@since 23 static，`decorator.static.d.ets:409-428`） | AC-1.1、AC-1.2、AC-1.3、AC-1.4、AC-2.1、AC-2.2、AC-2.3、AC-2.4、AC-2.5、AC-3.1、AC-3.2、AC-3.3 |
| `@interface SyncMonitor { path: string[]; }` | Public（ArkTS 方法装饰器契约） | path | 编译期降级为 makeSyncMonitor（@since 26.0.0 static，`:457-479`） | AC-3.1、AC-3.2 |
| `interface IMonitor`（dirty/value） | Public（ArkTS 接口契约） | value<T>(path?) | `IMonitorValue<T> \| undefined` | N/A | 回调参数（@since 23 static，`:481-511`） | AC-2.5 |
| `interface IMonitorValue<T>`（before/now/path） | Public（ArkTS 接口契约） | — | — | N/A | 变更值对（@since 23 static，`:513-548`） | AC-2.5 |
| `IStateMgmtFactory.makeMonitor`（双 overload）/`makeSyncMonitor` | Public（ArkTS 工厂契约） | pathInfos/callback/owner?/options? | `IMonitorDecoratedVariable` | N/A | 监听创建（@since 23/24/26.0.0 static，`:1444-1468`、`:1502-1513`） | AC-1.1 |
| `interface IMonitorPathInfo`（path/valueCallback/enableWildcard） | Public（ArkTS 接口契约） | — | — | N/A | 路径信息（@since 23；enableWildcard @since 26.0.0 static，`:1750-1780`） | AC-1.3 |
| `interface MakeMonitorOptions`（owner/functionName） | Public（ArkTS 接口契约） | — | — | N/A | 创建选项（@since 24 static，`:1782-1808`） | AC-1.1 |

### 变更/废弃 API

| API 名称 | 变更类型 | 影响场景 | 迁移指引 | 关联 AC |
|----------|----------|----------|----------|---------|
| 无 | 无 | 本特性为已有实现补录，未变更或废弃既有 API | N/A | N/A |

---

## 接口规格

### 接口定义

**[ArkTS 装饰器] Monitor / SyncMonitor**

| 属性 | 值 |
|------|-----|
| 函数签名 | `@Retention({policy: "SOURCE"}) export declare @interface Monitor { path: string[]; }`（SyncMonitor 同构） |
| 返回值 | 编译期降级为 makeMonitor/makeSyncMonitor 工厂调用 |
| 开放范围 | Public（ArkTS 契约，@kit ArkUI；声明见 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:409-479`） |
| 错误码 | N/A（回调异常内部吞掉） |
| 关联 AC | AC-1.1、AC-1.4、AC-3.1、AC-3.2 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| path | string[] | 是（≥1 项） | 无 | 路径项为观测属性名或数组索引；通配符仅末尾 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | 构造 | 首跑基线记录 | AC-1.1 |
| 2 | 依赖变更（异步） | 帧循环冲刷回调 | AC-3.3 |
| 3 | 依赖变更（同步） | 即时冲刷回调 | AC-3.2 |
| 4 | 组件冻结 | 延迟集，解冻补 | AC-3.4 |
| 5 | 复用 | 基线重置恒 dirty | AC-3.5 |

---

## 兼容性声明

- **已有 API 行为变更:** 否。本特性为已有实现补录，无既有 API 行为变化。
- **配置文件格式变更:** 否。
- **数据存储格式变更:** 否。
- **最低支持版本:** @Monitor/IMonitor/IMonitorValue/makeMonitor `@since 23 static`；MakeMonitorOptions `@since 24 static`；@SyncMonitor/makeSyncMonitor/enableWildcard `@since 26.0.0 static`（`decorator.static.d.ets:413`、`:487`、`:1455`、`:1600`、`:466`、`:1510`、`:1777`）。动态范式 @Monitor API 12 起（07-02-04 基线对照）。
- **API 版本号策略:** 按静态范式标注。
- **与动态前端（07-02-04）的语义对齐:** 路径监听/dirty/before-now 语义一致；实现差异——静态侧为 MonitorValueInternal tracked-ref（ID 段路由 + bindingRefs 反向绑定），动态侧为 MonitorV2 依赖图（ObserveV2 子图）；通配符语义两端一致（仅末尾）。
- **@SyncMonitor 时序承诺:** 等价 UIUtils.addMonitor isSynchronous enabled（SDK :458 注记）；fireChangeBatch 批次内合并为一次回调（07-02-12 R-15 同源）。
- **通配 IMonitor.value 恒 undefined:** 通配绑定扇出多 meta，before/now/path 不对应单属性读取——回调方对通配路径仅能依赖 dirty 数组判定（注释 :59-63 固化）。

---

## 架构约束

| 关键约束 | 约束说明 | 影响 AC |
|----------|----------|---------|
| ID 段封闭路由 | Computed/Monitor/SyncMonitor/Persistence 四段级联（addDirtyRef 单点分发） | AC-3.1 |
| 相位切换依赖记录 | RenderingMonitor 相位 + renderingComponentRef 通道 | AC-1.2 |
| 通配末尾约束 | enableWildcard 仅末尾合法 | AC-1.4 |
| 一次逻辑变更一次回调 | 批次合并（Sync）与帧循环排空（Async） | AC-3.2、AC-3.3 |
| 冻结/复用语义 | 延迟集 + 基线重置 | AC-3.4、AC-3.5 |
| 弱引用生命周期 | tracked registry + FinalizationRegistry + 死引用清理 | AC-1.2、AC-3.6 |

---

## 非功能性需求

| 类型 | 指标/阈值 | 验证方式 | 证据 |
|------|-----------|----------|------|
| 性能 | 原子 ID 分配；sources Array 免 Set 头开销（单源常见场景）；通配扇出惰性 | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorMonitor.ts:31-33`、`base/observeSingleton.ts:151-183` |
| 内存 | weakThis/reverseBindings 弱引用双向绑定；死引用就地清理 | 代码走查 | `decoratorMonitor.ts:190-222` |
| 可靠性 | 回调异常不中断（catch + finally reset）；重入冲刷 swap-before-drain | 代码走查 | `decoratorMonitor.ts:89-101`、`observeSingleton.ts:221-237` |
| 可观测性 | getDFXInfo（@Monitor function/path 元素信息）支持 dump | 代码走查 | `decoratorMonitor.ts:294-302` |
| 可测试性 | uipluginMonitor* 12 个用例文件（Basics/Wildcard/SyncMonitor/Edge 系列） | 单元测试 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginMonitorAsyncSyncBasics.ts` 等 |

---

## 多设备适配声明

| 设备类型 | 行为差异 | 规格/约束 | 验证方式 | 证据 |
|----------|----------|-----------|----------|------|
| 手机 | 基准形态 | 监听语义与设备形态无关 | 公共用例 | 无 |
| 平板 | 无行为差异 | 与手机共用同一链路与契约 | 公共用例 | 无 |
| 折叠屏 | 无行为差异 | 监听行为不随折叠态变化 | 公共用例 | 无 |

---

## 全局特性影响

| 特性 | 适用？ | 结论 | 关联场景 |
|------|--------|------|----------|
| 无障碍 | 否 | 监听不直接参与无障碍树构建 | N/A |
| 大字体 | 否 | 监听语义与字体缩放无关 | N/A |
| 深色模式 | 否 | 监听语义与深浅色模式无关 | N/A |
| 多窗口/分屏 | 否 | 监听由组件树驱动 | N/A |
| 多用户 | 否 | 进程内结构 | N/A |
| 版本升级 | 是 | @Monitor 自 API 23；MakeMonitorOptions API 24；@SyncMonitor/enableWildcard API 26.0.0 | AC-3.2、AC-1.3 |
| 生态兼容 | 是 | 与动态前端 @Monitor/@SyncMonitor 语义对齐 | 全局 |

---

## Spec 自审清单

- [x] 全文未出现任何占位符标记
- [x] 所有 AC 使用 WHEN/THEN 格式，可独立测试
- [x] 范围边界明确（@Monitor/@SyncMonitor 归本特性；@Computed 归 Feat-04；V1 @Watch 归 07-02-08 Feat-06；冻结完整契约归 07-03-04）
- [x] 无语义模糊表述
- [x] AC 与规则表交叉一致（每个 AC 至少关联一条规则，每条规则至少关联一个 AC）
- [x] 规则表每条通过 5 项质量检查

---

## context-references

```yaml
context-queries:
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "arkoala MonitorFunctionDecorator MonitorValueInternal MIN_SYNC_MONITOR_ID addDirtyRef routing"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "Monitor wildcard enableWildcard addRefAnyKey addRefAnyProp sources includes before transit dependency"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "updateDirtySyncMonitorPaths beginSyncMonitorBatch swap before drain runMonitorFunction reset"
```

**关键文档：**

- `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:409-548`：装饰器与 IMonitor 契约。
- `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1750-1808`：IMonitorPathInfo/MakeMonitorOptions。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorMonitor.ts`：全量实现。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeSingleton.ts:137-377`：路由与冲刷。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginMonitorAsyncSyncBasics.ts` 等：回归用例。
