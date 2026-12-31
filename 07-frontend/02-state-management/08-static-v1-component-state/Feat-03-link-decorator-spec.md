# 特性规格

> Func-07-02-08-Feat-03 @Link 父子双向同步：固化静态前端 V1 @Link 装饰变量的行为契约——读写穿透源变量（`sourceGet_`/`sourceSet_` 闭包）、`makeLink` 工厂 11 种源类型分发、链式 @Link 源解引用（真实源收敛）、@ObjectLink 源的只读限制（set 抛 immutable 错误）、resetOnReuse 复用重绑（旧 watch 解绑 + 新源订阅 + 旧源 fireChange 失效 memo 依赖边）。

## 概述

| 属性 | 值 |
|------|-----|
| 特性名称 | @Link 父子双向同步 |
| 特性编号 | Func-07-02-08-Feat-03 |
| 所属 Epic | 无（已有实现补录） |
| 优先级 | P0 |
| 目标版本 | 静态范式 API 23 起（`@since 23 static`）；`resetOnReuse` `@since 26.0.0 static` |
| SIG 归属 | ArkUI SIG |
| 状态 | Baselined |
| 复杂度 | 标准 |

@Link 在子组件与父组件源变量之间建立双向同步：`LinkDecoratedVariable` 不持有自有值域与依赖元数据——读取经 `sourceGet_()` 穿透源变量（源 meta 的 addRef/fireChange 足以管理依赖），写入经 `sourceSet_()` 回写源。工厂 `makeLink` 按 11 种源类型（State/Prop/PropRef/Link/ObjectLink/Provide/Consume/StorageLink/LocalStorageLink/StoragePropRef/LocalStoragePropRef）分发创建；@ObjectLink 作为源时 `sourceSet_` 为 no-op，运行时 set 抛不可变错误。实现位于 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLink.ts`；SDK 公共声明 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:63-71`（@Link）、`:800-817`（ILinkDecoratedVariable）。

---

## 本次变更范围（Delta）

本规格为已有实现补录：将已合入主线的静态 @Link 行为固化为可追溯的验收规格。

| 类型 | 内容 | 说明 |
|------|------|------|
| ADDED | `@Link` 公共声明与读写穿透行为 | sourceGet_/sourceSet_ 闭包、无自有 meta，见 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:63-71`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLink.ts:37-103` |
| ADDED | `makeLink` 11 种源类型分发 | `StateMgmtTool` 类型守卫逐一判定 + makeLinkOnXxx 构造闭包并注册源 watch，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateMgmtFactory.ts:175-480` |
| ADDED | @ObjectLink 源只读限制 | makeLinkOnObjectLink 的 sourceSet 为 no-op，set 抛 immutable 错误，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateMgmtFactory.ts:461-480`、`decoratorLink.ts:84-86` |
| ADDED | resetOnReuse 复用重绑 | 旧 watch 解绑、真实源收敛、新源订阅、旧源 fireChange 失效 memo 依赖边，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLink.ts:106-149` |

---

## 输入文档

| 序号 | 文档 | 来源 | 关键内容 |
|------|------|------|----------|
| 1 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:63-71` | @Link 装饰器声明（与父组件变量双向同步，@since 23 static） |
| 2 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:800-817` | `ILinkDecoratedVariable` 接口（get/set/resetOnReuse(LinkSourceType)） |
| 3 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:947-953` | `LinkSourceType<T>` 类型别名（IDecoratedV1Variable<T>） |
| 4 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLink.ts` | LinkDecoratedVariable 全量实现 |
| 5 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateMgmtFactory.ts:175-480` | makeLink 分发与 11 个 makeLinkOnXxx |
| 6 | 编译产物样本 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginState.ts` | 工厂调用形态样本（makeState 对照） |

---

## 用户故事

### US-1: 双向同步语义

**作为** 应用开发者
**我想要** @Link 变量的读写确定地穿透父组件源变量
**以便** 子组件修改与父组件修改互相可见且依赖追踪不重复

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-1.1 | WHEN 工厂创建 @Link（源为 11 种受支持类型之一） THEN 创建 `LinkDecoratedVariable`，其 `sourceGet_`/`sourceSet_` 分别绑定 `source.get()`/`source.set(newValue)` 闭包，并经 `source.registerWatchToSource(link)` 注册源订阅（watchId 记录于 link 的 myTriggerFromSourceWatchId_）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateMgmtFactory.ts:271-288`） | 正常 |
| AC-1.2 | WHEN 读取 @Link THEN `get()` 执行 `selfTrack()` 后直接返回 `sourceGet_()` 结果——@Link 不使用自有 meta，依赖记录发生在源变量 meta（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLink.ts:74-78`） | 正常 |
| AC-1.3 | WHEN 对 @Link 赋新值（!== 源当前值） THEN 执行函数值校验、makeV1Observed 包装、watch 注册迁移与 Registry 更新后经 `sourceSet_()` 回写源（源变量 set 触发完整通知链）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLink.ts:80-103`） | 正常 |
| AC-1.4 | WHEN 源为 @ObjectLink（`makeLinkOnObjectLink` 路径） THEN `sourceSet_` 为 no-op 闭包，对 @Link 赋不等值时抛出 Error `'<info>: Can not set @Link value. @Link source is immutable error.'`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateMgmtFactory.ts:472-474`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLink.ts:84-86`） | 异常 |
| AC-1.5 | WHEN 构造 @Link 且源本身是 LinkDecoratedVariable THEN `source_` 收敛为源的真实源（`getSource()` 解引用），读写最终落到链尾源变量（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLink.ts:56-60`） | 正常 |
| AC-1.6 | WHEN 对 @Link 赋与源当前值严格相等的值 THEN set 无动作（!== 判定前置）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLink.ts:81-83`） | 边界 |

### US-2: 复用重绑

**作为** 使用组件复用的应用开发者
**我想要** 复用时 @Link 换绑到新父组件源且旧依赖边失效
**以便** 复用实例渲染的是新源数据且无残留订阅

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-2.1 | WHEN `resetOnReuse(newSource)` 调用 THEN 先解绑旧源：以 myTriggerFromSourceWatchId_ 从旧源 `_watchFuncs` 移除 watch；新源为 @Link 时收敛其真实源后重建 `sourceGet_`/`sourceSet_` 闭包并注册新 watch（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLink.ts:106-125`） | 正常 |
| AC-2.2 | WHEN 重绑完成后且旧源为 `StateDecoratedVariable` THEN 对旧源执行 `fireChange()` 使先前父组件 tenure 内记录的 memo 依赖边失效，下一帧重新执行并自然迁移到新源 meta（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLink.ts:132-146`） | 恢复 |
| AC-2.3 | WHEN 重绑值迁移 THEN watch 注册迁移与 ObservedObjectRegistry 更新同 set 语义（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLink.ts:127-130`） | 正常 |
| AC-2.4 | WHEN @Link 变量删除（aboutToBeDeletedInternal） THEN 解除当前值 Registry 注册后走基类清理（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLink.ts:156-163`） | 恢复 |

---

## 验收追溯

| AC编号 | 关联规则 | 关联 Task | 验证方式 | 证据 |
|--------|----------|----------|----------|------|
| AC-1.1 | R-1 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-1.2 | R-2 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-1.3 | R-3 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-1.4 | R-4 | 已有实现补录 | 单元测试（异常路径） | 见验证映射 VM-2 |
| AC-1.5 | R-5 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-1.6 | R-6 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-2.1 | R-7 | 已有实现补录 | 代码走查 | 见验证映射 VM-3 |
| AC-2.2 | R-8 | 已有实现补录 | 代码走查 + 设备走查 | 见验证映射 VM-3 |
| AC-2.3 | R-9 | 已有实现补录 | 代码走查 | 见验证映射 VM-3 |
| AC-2.4 | R-10 | 已有实现补录 | 代码走查 | 见验证映射 VM-3 |

---

## 规则定义

> 类型标签：**行为**（正常路径下的系统行为）、**边界**（输入/状态的临界点）、**异常**（非法输入或异常状态的处理）、**恢复**（系统异常后的恢复策略）。

| 规则ID | 类型 | 触发条件 | 预期行为 | 边界/约束 | 关联AC |
|--------|------|----------|----------|-----------|--------|
| R-1 | 行为 | makeLink 创建 @Link | 11 种源类型逐一类型守卫分发；makeLinkOnXxx 构造 sourceGet_/sourceSet_ 闭包 + registerWatchToSource 源订阅（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateMgmtFactory.ts:175-270`、`:271-288`） | 非受支持源抛 'inValid Link source'（:269，见 Feat-01 R-4）；LocalStoragePropRef 走 instanceof 判定（:261） | AC-1.1 |
| R-2 | 行为 | 渲染期读取 @Link | selfTrack 后 sourceGet_ 穿透返回；@Link 无自有 meta（源 meta 负责依赖）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLink.ts:74-78`） | selfTrack 为 DFX 追踪 meta 记录（decoratorBase.ts:104-108） | AC-1.2 |
| R-3 | 行为 | @Link set 不等值 | 校验→makeV1Observed→watch 迁移→Registry 更新→sourceSet_ 回写源（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLink.ts:80-103`） | 通知链（fireChange/帧请求）由源变量 set 内部完成 | AC-1.3 |
| R-4 | 异常 | @ObjectLink 源的 @Link set | sourceSet_ 为 no-op（工厂构造期即空），set 时抛 `Can not set @Link value. @Link source is immutable error.`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateMgmtFactory.ts:472-474`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLink.ts:84-86`） | 源注释声明「source is allowed to be immutable (@ObjectLink)」（:31-33） | AC-1.4 |
| R-5 | 行为 | @Link 源为 @Link | source_ 经 getSource() 收敛为链尾真实源（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLink.ts:56-60`） | resetOnReuse 重复同样收敛（:115-117） | AC-1.5 |
| R-6 | 边界 | @Link set 相等值 | !== 判定前置，无动作（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLink.ts:81-83`） | === 语义；NaN 视为不等仍回写 | AC-1.6 |
| R-7 | 行为 | resetOnReuse 重绑 | 旧 watch 解绑（myTriggerFromSourceWatchId_）→真实源收敛→闭包重建→新源订阅（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLink.ts:106-125`） | 旧 watchId 为 -1（未注册）时跳过解绑（:111） | AC-2.1 |
| R-8 | 恢复 | 重绑后旧源失效 | 旧源为 StateDecoratedVariable 时执行 oldSource.fireChange() 使 memo 依赖边失效并下一帧迁移（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLink.ts:132-146`） | 非 State 源（Provide/Consume 等）由其自身 resetOnReuse 路径处理（Feat-04） | AC-2.2 |
| R-9 | 行为 | 重绑值迁移 | unregisterWatchFromObservedObjectChanges(旧值)/register(新值) + updateObservedObjectRegistration（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLink.ts:127-130`） | resetOnReuse 静默（不执行 execWatchFuncs） | AC-2.3 |
| R-10 | 恢复 | @Link 删除 | aboutToBeDeletedInternal 解除当前值 Registry 注册后走基类清理（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLink.ts:156-163`） | 源订阅闭包由 WeakRef 自动回收兜底 | AC-2.4 |

---

## 验证映射

| 编号 | 对应规格项 | 验证方式 | 验证重点 |
|------|------------|----------|----------|
| VM-1 | R-1、R-2、R-3、R-5、R-6 / AC-1.1、AC-1.2、AC-1.3、AC-1.5、AC-1.6 | 代码走查 + 单元测试 | `decoratorLink.ts:37-103` 读写穿透与链式收敛走查；`uipluginState.ts:187-243`（源侧 fireChange/watch 计数）间接佐证穿透链路；`tests/Makefile:143-163` 运行链路 |
| VM-2 | R-4 / AC-1.4 | 单元测试（异常路径）+ 代码走查 | `decoratorLink.ts:84-86` immutable 错误与 `stateMgmtFactory.ts:472-474` no-op sourceSet；现无专用 ut，规划于测试补录任务新增 |
| VM-3 | R-7、R-8、R-9、R-10 / AC-2.1、AC-2.2、AC-2.3、AC-2.4 | 代码走查 + 设备走查 | `decoratorLink.ts:106-163` 重绑/旧源失效/删除全链路；GlobalReuse 联动行为归 07-03-07 复用池域用例承接 |

---

## API 变更分析

### 新增 API

| API 名称 | 开放范围 | 入参概要 | 返回值 | 错误码范围 | 功能描述 | 关联 AC |
|----------|----------|----------|--------|------------|----------|---------|
| `Link`（@Link 装饰器） | Public（ArkTS 属性装饰器契约，@kit ArkUI） | 无参数 | 装饰属性（编译期降级为 makeLink 工厂调用） | N/A | 与父组件变量双向同步（`@since 23 static`，`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:63-71`） | AC-1.1、AC-1.2、AC-1.3、AC-1.4、AC-1.5、AC-1.6 |
| `IStateMgmtFactory.makeLink` | Public（ArkTS 工厂契约） | owner/varName/source: LinkSourceType<T>/watchFunc? | `ILinkDecoratedVariable<T>` | 非法源抛运行时 Error | 创建 @Link 变量（11 种源类型分发，`@since 23 static`，`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1210-1222`） | AC-1.1、AC-1.4 |
| `ILinkDecoratedVariable.resetOnReuse` | Public（ArkTS 接口契约） | `newValue: LinkSourceType<T>` | void | N/A | 复用时重绑源（`@since 26.0.0 static`，`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:806-817`） | AC-2.1、AC-2.2、AC-2.3 |

### 变更/废弃 API

| API 名称 | 变更类型 | 影响场景 | 迁移指引 | 关联 AC |
|----------|----------|----------|----------|---------|
| 无 | 无 | 本特性为已有实现补录，未变更或废弃既有 API | N/A | N/A |

---

## 接口规格

### 接口定义

**[ArkTS 装饰器] Link**

| 属性 | 值 |
|------|-----|
| 函数签名 | `@Retention({policy: "SOURCE"}) export declare @interface Link {}` |
| 返回值 | 编译期降级为 `STATE_MGMT_FACTORY.makeLink(owner, varName, source, watchFunc?)` 工厂调用 |
| 开放范围 | Public（ArkTS 契约，@kit ArkUI；声明见 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:63-71`） |
| 错误码 | N/A（ObjectLink 源 set 抛运行时 Error；非法源抛 'inValid Link source'） |
| 关联 AC | AC-1.1、AC-1.2、AC-1.3、AC-1.4、AC-1.5、AC-1.6 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| 装饰目标 | 组件属性 | 是 | 无 | 必须绑定源变量（LinkSourceType = IDecoratedV1Variable）；源为 @ObjectLink 时只读 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | 读取 | 穿透源返回（selfTrack + sourceGet_） | AC-1.2 |
| 2 | 赋不等值 | 校验/包装/迁移后回写源 | AC-1.3 |
| 3 | 赋相等值 | 无动作 | AC-1.6 |
| 4 | 源为 @ObjectLink 且赋值 | 抛 immutable 错误 | AC-1.4 |
| 5 | resetOnReuse(newSource) | 解绑旧源 + 收敛真实源 + 订阅新源 + 失效旧 memo 边 | AC-2.1、AC-2.2 |

**[ArkTS 工厂] IStateMgmtFactory.makeLink**

| 属性 | 值 |
|------|-----|
| 函数签名 | `makeLink<T>(owner: IVariableOwner, varName: string, source: LinkSourceType<T>, watchFunc?: WatchFuncType): ILinkDecoratedVariable<T>` |
| 返回值 | `ILinkDecoratedVariable<T>` — @Link 变量实例 |
| 开放范围 | Public（ArkTS 契约；声明见 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1210-1222`） |
| 错误码 | N/A（非法源抛运行时 Error 'inValid Link source'） |
| 关联 AC | AC-1.1、AC-1.4 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| owner | IVariableOwner | 是 | 无 | 宿主自定义组件 |
| varName | string | 是 | 无 | 变量名（DFX 与注册簿记键） |
| source | LinkSourceType&lt;T&gt; | 是 | 无 | 限 11 种受支持源装饰变量 |
| watchFunc | WatchFuncType | 否 | 无 | @Watch 回调（Feat-06） |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | source 为 IStateDecoratedVariable | makeLinkOnState 构造并注册源 watch | AC-1.1 |
| 2 | source 为 IObjectLinkDecoratedVariable | makeLinkOnObjectLink（sourceSet 为 no-op） | AC-1.4 |
| 3 | source 为其余受支持类型 | 对应 makeLinkOnXxx 路径 | AC-1.1 |
| 4 | source 类型不受支持 | 抛 'inValid Link source' | AC-1.4 |

---

## 兼容性声明

- **已有 API 行为变更:** 否。本特性为已有实现补录，无既有 API 行为变化。
- **配置文件格式变更:** 否。
- **数据存储格式变更:** 否。
- **最低支持版本:** 静态范式 API 23（@Link `@since 23 static`，`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:68`）；`resetOnReuse` `@since 26.0.0 static`（`:810-816`）。动态范式 @Link API 7 起（07-02-01 基线对照）。
- **API 版本号策略:** @Link 按静态范式标注；resetOnReuse 按版本演进标注。
- **与动态前端（07-02-01）的语义对齐:** @Link 双向同步语义一致；实现差异——动态侧为 ObservedPropertyObjectLinkSynchedPU 等属性包装双向订阅，静态侧为闭包穿透（无自有 meta）；@ObjectLink 源只读限制两端语义一致。
- **@Link 支持源与动态侧的差异:** 静态侧 makeLink 显式枚举 11 种源（含 StoragePropRef/LocalStoragePropRef 静态特有源）；不支持的源在工厂分发期抛错（动态侧在编译期校验）。

---

## 架构约束

| 关键约束 | 约束说明 | 影响 AC |
|----------|----------|---------|
| 无自有 meta | @Link 依赖记录复用源变量 meta（读穿透收集），写穿透触发源通知 | AC-1.2、AC-1.3 |
| 源类型封闭集合 | makeLink 仅接受 11 种源类型，工厂期类型守卫 | AC-1.1、AC-1.4 |
| 链式收敛 | @Link 源为 @Link 时收敛到链尾真实源，防止中间层累积 | AC-1.5 |
| 复用失效传播 | 重绑后旧源 fireChange 使 memo 依赖边失效，防止渲染残留旧源 | AC-2.2 |
| 弱引用订阅 | 源订阅闭包 WeakRef 捕获 link，link 消亡自动解绑 | AC-2.4 |

---

## 非功能性需求

| 类型 | 指标/阈值 | 验证方式 | 证据 |
|------|-----------|----------|------|
| 性能 | @Link 读写零中转开销（闭包直调）；无额外 meta 分配 | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLink.ts:74-103` |
| 内存 | 源订阅闭包弱引用；删除清理解除 Registry 注册 | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorBase.ts:292`、`decoratorLink.ts:156-163` |
| 可靠性 | 复用重绑的旧源失效传播保证下一帧渲染新源（KEY FIX 注释固化） | 代码走查 + 设备走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLink.ts:132-146` |
| 可观测性 | get/set/resetOnReuse 触发 StateMgmtDFX.functionTrace；GlobalReuse 探针日志（console.log 'GlobalReuse: Link.resetOnReuse …'） | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLink.ts:148` |
| 可测试性 | 复用重绑现无专用 ut；走查 + 设备走查为主，测试补录任务承接 | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/Makefile:143-163` |

---

## 多设备适配声明

| 设备类型 | 行为差异 | 规格/约束 | 验证方式 | 证据 |
|----------|----------|-----------|----------|------|
| 手机 | 基准形态 | 双向同步语义与设备形态无关 | 公共用例 | 无 |
| 平板 | 无行为差异 | 与手机共用同一链路与契约 | 公共用例 | 无 |
| 折叠屏 | 无行为差异 | 同步行为不随折叠态变化 | 公共用例 | 无 |

---

## 全局特性影响

| 特性 | 适用？ | 结论 | 关联场景 |
|------|--------|------|----------|
| 无障碍 | 否 | 状态变量不直接参与无障碍树构建 | N/A |
| 大字体 | 否 | 同步语义与字体缩放无关 | N/A |
| 深色模式 | 否 | 同步语义与深浅色模式无关 | N/A |
| 多窗口/分屏 | 否 | 同步由组件树驱动 | N/A |
| 多用户 | 否 | 状态变量为应用进程内结构 | N/A |
| 版本升级 | 是 | @Link 自 API 23 提供；resetOnReuse API 26.0.0 起 | AC-2.1 |
| 生态兼容 | 是 | 与动态前端 @Link 语义对齐；源类型集合差异显式记录 | AC-1.4 |

---

## Spec 自审清单

- [x] 全文未出现任何占位符标记
- [x] 所有 AC 使用 WHEN/THEN 格式，可独立测试
- [x] 范围边界明确（@Link 归本特性；@Provide/@Consume 归 Feat-04；存储联动源类型的行为细节归 07-02-10）
- [x] 无语义模糊表述
- [x] AC 与规则表交叉一致（每个 AC 至少关联一条规则，每条规则至少关联一个 AC）
- [x] 规则表每条通过 5 项质量检查

---

## context-references

```yaml
context-queries:
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "arkoala LinkDecoratedVariable sourceGet sourceSet read-through write-through immutable source"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "makeLinkOnState makeLinkOnObjectLink source type dispatch registerWatchToSource"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "Link resetOnReuse rebind fireChange oldSource invalidate memo scopes GlobalReuse"
```

**关键文档：**

- `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:63-71`：@Link 声明。
- `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:800-817`：ILinkDecoratedVariable 与 resetOnReuse。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorLink.ts`：@Link 实现。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateMgmtFactory.ts:175-480`：makeLink 分发。
