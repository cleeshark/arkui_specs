# 特性规格

> Func-07-02-10-Feat-05 存储联动装饰器：固化静态前端 V1 组件与 AppStorage/LocalStorage 联动的装饰器契约——@StorageLink/@LocalStorageLink（双向同步，`makeStorageLink`/`makeLocalStorageLink` 工厂，失败抛 TypeError；按 key 绑定跨复用有效——resetOnReuse 空实现）、@StoragePropRef/@LocalStoragePropRef（可变引用双向，`StoragePropRefDecoratedVariable` 双通道同步：onChange 订阅存储侧 + storageWatchFunc 订阅本地对象属性变更，updateValueFromStorage 先解订阅防回环）、@StorageProp（仓内 stub 无行为，公共 SDK 未声明；只读语义经 @StoragePropRef 路径提供）。

## 概述

| 属性 | 值 |
|------|-----|
| 特性名称 | 存储联动装饰器（@StorageLink/@StorageProp/@StoragePropRef/@LocalStorageLink/@LocalStoragePropRef） |
| 特性编号 | Func-07-02-10-Feat-05 |
| 所属 Epic | 无（已有实现补录） |
| 优先级 | P0 |
| 目标版本 | 静态范式 API 23 起（`@since 23 static`）；`resetOnReuse`（仅 PropRef 族）`@since 26.0.0 static` |
| SIG 归属 | ArkUI SIG |
| 状态 | Baselined |
| 复杂度 | 标准 |

存储联动装饰器在组件状态变量与存储属性之间建立同步：@StorageLink/@LocalStorageLink 与存储 key 双向同步（实现为 `StorageLinkDecoratedVariable extends LinkDecoratedVariable`——读写穿透 StorageProperty 源；按 key 绑定，复用时无需重置）；@StoragePropRef/@LocalStoragePropRef 为可变引用同步（本地 backing_ + 存储侧 AbstractProperty 双通道）；@StorageProp 为仓内占位实现（无行为，SDK 未声明）。工厂失败（key 创建失败）抛 TypeError。实现位于 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorStorageLink.ts`、`decoratorStoragePropRef.ts`、`decoratorStorageProp.ts` 与工厂 `base/stateMgmtFactory.ts:528-615`；SDK 声明 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:109-198`（四装饰器）。

---

## 本次变更范围（Delta）

本规格为已有实现补录：将已合入主线的存储联动装饰器行为固化为可追溯的验收规格。

| 类型 | 内容 | 说明 |
|------|------|------|
| ADDED | @StorageLink/@LocalStorageLink 公共声明与双向同步 | property 参数 + 双向穿透 + 复用免重置，见 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:132-152`、`:178-198`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorStorageLink.ts:25-59` |
| ADDED | @StoragePropRef/@LocalStoragePropRef 公共声明与双通道同步 | property 参数 + 双通道 + 防回环，见 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:109-130`、`:154-176`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorStoragePropRef.ts:37-159` |
| ADDED | 工厂失败 TypeError 契约 | makeStorageLink/makeLocalStorageLink/makeStoragePropRef/makeLocalStoragePropRef 失败抛错，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateMgmtFactory.ts:528-615` |
| ADDED | @StorageProp 仓内 stub 定位 | 无行为占位（公共 SDK 未声明），见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorStorageProp.ts:18-35` |

---

## 输入文档

| 序号 | 文档 | 来源 | 关键内容 |
|------|------|------|----------|
| 1 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:109-198` | @StoragePropRef/@StorageLink/@LocalStoragePropRef/@LocalStorageLink 声明（property: string，@since 23 static） |
| 2 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:781-797`、`:883-917` | ILocalStoragePropRef/IStorageLink/IStoragePropRef/ILocalStorageLink 装饰变量接口（resetOnReuse @since 26.0.0 static） |
| 3 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1287-1332` | makeStorageLink/makeStoragePropRef/makeLocalStoragePropRef/makeLocalStorageLink 工厂契约 |
| 4 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorStorageLink.ts` | StorageLinkDecoratedVariable |
| 5 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorStoragePropRef.ts` | StoragePropRefDecoratedVariable 双通道 |
| 6 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorStorageProp.ts` | StoragePropDecoratedVariable stub |
| 7 | 工厂源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateMgmtFactory.ts:528-615` | 四工厂方法与 TypeError 路径 |
| 8 | 存储源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/localStorage.ts:281-306` | `__makeStorageLink`/`__makeStoragePropRef` 内部入口 |

---

## 用户故事

### US-1: @StorageLink/@LocalStorageLink 双向同步

**作为** 应用开发者
**我想要** 组件变量与存储 key 的双向同步与失败行为确定
**以便** 存储驱动的 UI 状态可靠联动

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-1.1 | WHEN UIPlugin 降级 @StorageLink('key')/@LocalStorageLink('key') 成员 THEN 产物经 `STATE_MGMT_FACTORY.makeStorageLink(owner, propName, varName, initValue, watchFunc?)`（LocalStorage 变体经 `owningView.__getLocalStorage__Internal()` 取实例后同构调用）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateMgmtFactory.ts:528-572`） | 正常 |
| AC-1.2 | WHEN makeStorageLink 内部 `AppStorage.__makeStorageLink` 返回 undefined（key 创建失败） THEN 抛 TypeError `@StorageLink('<propName>') <varName> failed to makeStorageLink`（LocalStorage 变体对应 `failed to makeLocalStorageLink`）——无法恢复的变量初始化错误必须抛出（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateMgmtFactory.ts:543-546`、`:565-570`） | 异常 |
| AC-1.3 | WHEN 存储联动 Link 建立 THEN `StorageLinkDecoratedVariable` 以 StorageProperty 为源（sourceGet_/sourceSet_ 闭包穿透 + registerWatchToStorageSource 订阅计入 refCount）；读写语义与 @Link 完全一致（07-02-08 Feat-03 基线）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/storageBase.ts:166-186`、`decoratorStorageLink.ts:36-49`） | 正常 |
| AC-1.4 | WHEN 复用组件重置 @StorageLink/@LocalStorageLink 变量 THEN `resetOnReuse()` 为空实现——按 key 绑定跨复用保持有效（不重绑不换值）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorStorageLink.ts:51-54`） | 边界 |
| AC-1.5 | WHEN 存储联动 Link 变量删除 THEN `aboutToBeDeletedInternal` 先经 `StorageProperty.__unregister(watchId)` 解除存储订阅（refCount 下降，解除 delete 保护）再走基类清理（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorStorageLink.ts:55-58`） | 恢复 |

### US-2: @StoragePropRef/@LocalStoragePropRef 可变引用同步

**作为** 应用开发者
**我想要** 组件变量对存储 key 的可变引用同步（对象修改双向可见）与回环防护确定
**以便** 免深拷贝的存储联动且无死循环通知

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-2.1 | WHEN 降级 @StoragePropRef('key')/@LocalStoragePropRef('key') 成员 THEN 工厂经 `AppStorage.__makeStoragePropRef(propName, '@StoragePropRef', makeV1Observed(initValue))`（LocalStorage 变体经 `__getLocalStorage__Internal().__makeStoragePropRef`）取得 AbstractProperty 后构造 `StoragePropRefDecoratedVariable`；ref 创建失败抛 TypeError（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateMgmtFactory.ts:574-615`） | 正常 |
| AC-2.2 | WHEN PropRef 变量构造 THEN 持双值域：本地 `backing_`（BackingValue/互操作值域）+ 存储侧 `backingStorageValue_`（AbstractProperty）；构造期经 `onChange(onStorageObjChanged)` 订阅存储值变更、以 `storageWatchFunc_` 订阅本地持有对象的属性级变更（ISubscribedWatches/代理 handler 通道）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorStoragePropRef.ts:45-69`、`:137-149`） | 正常 |
| AC-2.3 | WHEN 存储侧值变更（onChange 回调触发） THEN `updateValueFromStorage` 执行：先 `removePrivateWatchSubscription`（解本地对象属性订阅）→ `set(backingStorageValue_.get())`（本地写入 + execWatchFuncs）→ `addPrivateWatchSubscription`（重订阅）——防「本地 set 触发对象属性 watch → 又回写存储」的回环（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorStoragePropRef.ts:117-121`） | 正常 |
| AC-2.4 | WHEN 本地持有对象发生属性级变更 THEN `onStorageObjPropChanged(propName)` 比较 `backing_.get(false) === backingStorageValue_.get()`：相等（仅属性变更未换引用）直接返回；不等则 updateValueFromStorage 拉取存储最新值（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorStoragePropRef.ts:71-76`） | 边界 |
| AC-2.5 | WHEN 本地 set 新值 THEN 写本地 backing_（!== 判定 + 互操作分支 + watch 迁移 + execWatchFuncs）——**不回写存储**（可变引用语义：对象内部修改对存储侧经对象观测通道可见）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorStoragePropRef.ts:99-115`） | 边界 |
| AC-2.6 | WHEN 复用组件重置 @StoragePropRef 变量 THEN `resetOnReuse()` 执行 `updateValueFromStorage()`（从存储侧重新拉取同步本地副本——与 Link 的空实现形成对照）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorStoragePropRef.ts:82-85`） | 正常 |

### US-3: @StorageProp 占位定位

**作为** 迁移动态侧 @StorageProp 用法的应用开发者
**我想要** 静态侧 @StorageProp 的实现状态明确
**以便** 正确选择等价装饰器迁移

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-3.1 | WHEN 源码使用 @StorageProp 装饰（仓内契约，公共 SDK 未声明 @StorageProp 与 makeStorageProp） THEN `StoragePropDecoratedVariable` 为占位实现：仅存 `propertyNameInAppStorage_`，无 get/set 行为覆写（值域行为来自基类默认空实现）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorStorageProp.ts:18-35`） | 边界 |
| AC-3.2 | WHEN 需要只读单向联动语义 THEN 使用 @StoragePropRef（可变引用，对象修改对存储可见）或 @StorageLink（双向）承载——静态范式的公共契约收敛方向（SDK 仅声明 Link/PropRef 两族，`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:109-198`） | 边界 |

---

## 验收追溯

| AC编号 | 关联规则 | 关联 Task | 验证方式 | 证据 |
|--------|----------|----------|----------|------|
| AC-1.1 | R-1 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-1.2 | R-2 | 已有实现补录 | 单元测试（异常路径） | 见验证映射 VM-2 |
| AC-1.3 | R-3 | 已有实现补录 | 代码走查 + 单元测试 | 见验证映射 VM-1 |
| AC-1.4 | R-4 | 已有实现补录 | 代码走查 | 见验证映射 VM-3 |
| AC-1.5 | R-5 | 已有实现补录 | 代码走查 | 见验证映射 VM-3 |
| AC-2.1 | R-6 | 已有实现补录 | 代码走查 | 见验证映射 VM-4 |
| AC-2.2 | R-7 | 已有实现补录 | 代码走查 | 见验证映射 VM-4 |
| AC-2.3 | R-8 | 已有实现补录 | 代码走查 | 见验证映射 VM-4 |
| AC-2.4 | R-9 | 已有实现补录 | 代码走查 | 见验证映射 VM-4 |
| AC-2.5 | R-10 | 已有实现补录 | 代码走查 | 见验证映射 VM-4 |
| AC-2.6 | R-11 | 已有实现补录 | 代码走查 | 见验证映射 VM-3 |
| AC-3.1 | R-12 | 已有实现补录 | SDK 走查 + 代码走查 | 见验证映射 VM-5 |
| AC-3.2 | R-12 | 已有实现补录 | SDK 走查 | 见验证映射 VM-5 |

---

## 规则定义

> 类型标签：**行为**（正常路径下的系统行为）、**边界**（输入/状态的临界点）、**异常**（非法输入或异常状态的处理）、**恢复**（系统异常后的恢复策略）。

| 规则ID | 类型 | 触发条件 | 预期行为 | 边界/约束 | 关联AC |
|--------|------|----------|----------|-----------|--------|
| R-1 | 行为 | @StorageLink/@LocalStorageLink 工厂调用 | makeStorageLink（AppStorage）/makeLocalStorageLink（`__getLocalStorage__Internal()` 实例）创建联动变量（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateMgmtFactory.ts:528-572`） | 初始值 makeV1Observed 包装（:540、:562）；LocalStorage 实例获取经 extendableComponent `__getLocalStorage__Internal`（`component/extendableComponent.ets:630`） | AC-1.1 |
| R-2 | 异常 | 联动创建失败（__makeStorageLink 返回 undefined） | 抛 TypeError（消息含装饰器名/propName/varName；注释 'error of unutilized variable can not be recovered, must throw'）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateMgmtFactory.ts:543-546`、`:565-570`、`:581-584`、`:604-606`） | 四工厂路径统一抛错语义 | AC-1.2 |
| R-3 | 行为 | Link 读写 | StorageLinkDecoratedVariable extends LinkDecoratedVariable：读写穿透 StorageProperty 源（双向同步）；订阅计入 refCount（delete 保护联动）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/storageBase.ts:166-186`） | @Link 行为基线见 07-02-08 Feat-03；动态侧存储 key 同样可作 makeLink 源（四源类型在 11 种分发集合内） | AC-1.3 |
| R-4 | 边界 | 复用重置 Link | resetOnReuse 空实现（注释 'bound to AppStorage/LocalStorage by key, no reset needed — the link stays valid across reuse'）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorStorageLink.ts:51-54`） | 与 @Link 的源重绑（07-02-08 Feat-03 R-7）形成对照：key 绑定不随父组件变化 | AC-1.4 |
| R-5 | 恢复 | Link 变量删除 | StorageProperty.__unregister(myTriggerFromSourceWatchId) 先于基类清理（refCount 下降）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorStorageLink.ts:55-58`） | GC 兜底（FinalizationRegistry）先于显式删除不可达 | AC-1.5 |
| R-6 | 行为 | @StoragePropRef/@LocalStoragePropRef 工厂调用 | __makeStoragePropRef（setAndRef 语义：未存在 key 以默认值创建）取得 AbstractProperty 后构造变量；失败抛 TypeError（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateMgmtFactory.ts:574-615`、`storage/localStorage.ts:292-295`） | ref 计入 AppStorage refCount（onChange 订阅联动） | AC-2.1 |
| R-7 | 行为 | PropRef 构造 | 双值域（backing_ + backingStorageValue_）+ 双通道订阅（onChange 存储侧 + storageWatchFunc_ 本地对象属性级）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorStoragePropRef.ts:45-69`） | 本地对象属性订阅覆盖 @Observed 类/接口代理两形态（:129-148） | AC-2.2 |
| R-8 | 行为 | 存储侧值变更 | updateValueFromStorage 三步：解本地订阅 → set（本地写入 + watch）→ 重订阅（防回环）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorStoragePropRef.ts:117-121`） | resetOnReuse 复用同路径（:82-85） | AC-2.3、AC-2.6 |
| R-9 | 边界 | 本地对象属性级变更 | 引用相等（仅属性变更）不拉取存储；不等则 updateValueFromStorage（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorStoragePropRef.ts:71-76`） | 属性级变更经对象观测通道对存储侧可见（可变引用语义） | AC-2.4 |
| R-10 | 边界 | PropRef 本地 set | 写本地 backing_（!== + 互操作分支 + watch 迁移 + execWatchFuncs），不回写存储（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorStoragePropRef.ts:99-115`） | get 三重依赖记录与 @State 同构（:87-97） | AC-2.5 |
| R-11 | 行为 | PropRef 复用重置 | resetOnReuse = updateValueFromStorage（存储侧重拉）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorStoragePropRef.ts:82-85`） | SDK 声明 resetOnReuse @since 26.0.0 static（`:791-797`、`:898-908`） | AC-2.6 |
| R-12 | 边界 | @StorageProp 占位 | 公共 SDK 未声明 @StorageProp/@LocalStorageProp 与 makeStorageProp；仓内 stub 仅存 propName 无行为（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorStorageProp.ts:18-35`） | 只读语义经 @StoragePropRef 路径提供（迁移指引） | AC-3.1、AC-3.2 |

---

## 验证映射

| 编号 | 对应规格项 | 验证方式 | 验证重点 |
|------|------------|----------|----------|
| VM-1 | R-1、R-3 / AC-1.1、AC-1.3 | 代码走查 + 单元测试 | 工厂链路（`stateMgmtFactory.ts:528-572` → `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/localStorage.ts:281-290` → `storageBase.ts:166-186`）；读写穿透经 uiplugin 存储用例佐证 |
| VM-2 | R-2 / AC-1.2 | 单元测试（异常路径） | TypeError 消息精确匹配（`stateMgmtFactory.ts:543-546`）；现无专用 ut，测试补录任务承接（TASK-02） |
| VM-3 | R-4、R-5、R-11 / AC-1.4、AC-1.5、AC-2.6 | 代码走查 | `decoratorStorageLink.ts:51-58`（空 reset + 解注册）与 `decoratorStoragePropRef.ts:82-85`（存储重拉）；复用联动归 07-03-07 域用例承接 |
| VM-4 | R-6、R-7、R-8、R-9、R-10 / AC-2.1、AC-2.2、AC-2.3、AC-2.4、AC-2.5 | 代码走查 | `decoratorStoragePropRef.ts:37-159` 全量：双值域/双通道/防回环/引用相等短路/本地 set 不回写 |
| VM-5 | R-12 / AC-3.1、AC-3.2 | SDK 走查 + 代码走查 | `decorator.static.d.ets` 全文无 @StorageProp/@LocalStorageProp 声明；`decoratorStorageProp.ts` stub 形态 |

---

## API 变更分析

### 新增 API

| API 名称 | 开放范围 | 入参概要 | 返回值 | 错误码范围 | 功能描述 | 关联 AC |
|----------|----------|----------|--------|------------|----------|---------|
| `@interface StorageLink { property: string; }` | Public（ArkTS 属性装饰器契约，@kit ArkUI） | property：AppStorage key | 编译期降级为 makeStorageLink 工厂调用 | N/A（失败抛 TypeError） | 与 AppStorage 双向同步（@since 23 static，`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:132-152`） | AC-1.1、AC-1.2、AC-1.3、AC-1.4、AC-1.5 |
| `@interface LocalStorageLink { property: string; }` | Public（ArkTS 属性装饰器契约） | property：LocalStorage key | 同上 | N/A | 与 LocalStorage 双向同步（@since 23 static，`:178-198`） | AC-1.1、AC-1.2、AC-1.3、AC-1.4、AC-1.5 |
| `@interface StoragePropRef { property: string; }` | Public（ArkTS 属性装饰器契约） | property：AppStorage key | 编译期降级为 makeStoragePropRef | N/A | 可变引用存储同步（@since 23 static，`:109-130`） | AC-2.1、AC-2.2、AC-2.3、AC-2.4、AC-2.5、AC-2.6 |
| `@interface LocalStoragePropRef { property: string; }` | Public（ArkTS 属性装饰器契约） | property：LocalStorage key | 同上 | N/A | 可变引用本地存储同步（@since 23 static，`:154-176`） | AC-2.1、AC-2.2、AC-2.3、AC-2.4、AC-2.5、AC-2.6 |
| `IStateMgmtFactory.makeStorageLink/makeLocalStorageLink/makeStoragePropRef/makeLocalStoragePropRef` | Public（ArkTS 工厂契约） | owner/propName/varName/initValue/watchFunc? | 对应联动变量 | 失败抛 TypeError | 联动变量创建（@since 23 static，`:1287-1332`） | AC-1.1、AC-2.1 |
| `IStorageLinkDecoratedVariable` 等四接口（含 PropRef 族 resetOnReuse） | Public（ArkTS 接口契约） | — | — | N/A | 联动变量契约（@since 23 static；resetOnReuse @since 26.0.0 static）（`:781-797`、`:883-917`） | AC-1.4、AC-2.6 |
| `IStoragePropDecoratedVariable` + `StoragePropDecoratedVariable` | InnerApi（仓内契约，公共 SDK 未声明） | propName/varName | — | N/A | @StorageProp 占位（`decoratorStorageProp.ts:18-35`） | AC-3.1 |

### 变更/废弃 API

| API 名称 | 变更类型 | 影响场景 | 迁移指引 | 关联 AC |
|----------|----------|----------|----------|---------|
| 无 | 无 | 本特性为已有实现补录，未变更或废弃既有 API（@StorageProp 未在公共 SDK 提供） | N/A | N/A |

---

## 接口规格

### 接口定义

**[ArkTS 装饰器] StorageLink / LocalStorageLink**

| 属性 | 值 |
|------|-----|
| 函数签名 | `@Retention({policy: "SOURCE"}) export declare @interface StorageLink { property: string; }`（LocalStorageLink 同构） |
| 返回值 | 编译期降级为 `STATE_MGMT_FACTORY.makeStorageLink/makeLocalStorageLink(...)` 工厂调用 |
| 开放范围 | Public（ArkTS 契约，@kit ArkUI；声明见 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:132-152`、`:178-198`） |
| 错误码 | N/A（创建失败抛 TypeError） |
| 关联 AC | AC-1.1、AC-1.2、AC-1.3、AC-1.4、AC-1.5 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| property | string | 是 | 无 | 存储 key（须与变量类型一致——类型不匹配联动行为失败） |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | key 创建失败 | 抛 TypeError | AC-1.2 |
| 2 | 变量赋值 | 穿透写回存储（双向） | AC-1.3 |
| 3 | 存储值变更 | 变量读取可见（源通知） | AC-1.3 |
| 4 | 复用组件 | 联动保持（空 reset） | AC-1.4 |
| 5 | 变量删除 | 解除存储订阅 | AC-1.5 |

**[ArkTS 装饰器] StoragePropRef / LocalStoragePropRef**

| 属性 | 值 |
|------|-----|
| 函数签名 | `@Retention({policy: "SOURCE"}) export declare @interface StoragePropRef { property: string; }`（LocalStoragePropRef 同构） |
| 返回值 | 编译期降级为 `STATE_MGMT_FACTORY.makeStoragePropRef/makeLocalStoragePropRef(...)` 工厂调用 |
| 开放范围 | Public（ArkTS 契约，@kit ArkUI；声明见 `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:109-130`、`:154-176`） |
| 错误码 | N/A（创建失败抛 TypeError） |
| 关联 AC | AC-2.1、AC-2.2、AC-2.3、AC-2.4、AC-2.5、AC-2.6 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| property | string | 是 | 无 | 存储 key；未存在时以变量初始值创建 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | 存储值变更 | 解订阅→本地写入→重订阅 | AC-2.3 |
| 2 | 本地对象属性变更 | 引用相等不拉取；不等拉取 | AC-2.4 |
| 3 | 本地 set | 不回写存储（可变引用） | AC-2.5 |
| 4 | 复用组件 | 存储侧重拉同步 | AC-2.6 |

---

## 兼容性声明

- **已有 API 行为变更:** 否。本特性为已有实现补录，无既有 API 行为变化。
- **配置文件格式变更:** 否。
- **数据存储格式变更:** 否。
- **最低支持版本:** 四装饰器与工厂 `@since 23 static`（`interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:115`、`:127`、`:139`、`:183`、`:166`）；PropRef 族 `resetOnReuse` `@since 26.0.0 static`（`:791-797`）。动态范式 @StorageLink/@StorageProp/@LocalStorageLink/@LocalStorageProp API 7 起（07-02-03 基线对照）。
- **API 版本号策略:** 按静态范式标注。
- **SDK 与源码偏差（显式记录）:** 公共静态 SDK 未声明 @StorageProp/@LocalStorageProp 装饰器与 makeStorageProp 工厂方法；仓内 `decoratorStorageProp.ts:18-35` 为无行为占位实现。该偏差为公共契约收敛（静态范式以 @StoragePropRef 承接可变引用、@StorageLink 承接双向）；迁移指引见 AC-3.2。
- **与动态前端（07-02-03）的语义对齐:** @StorageLink/@LocalStorageLink 双向语义一致；@StoragePropRef 为静态范式对应动态 @StorageProp 语义的新形态（可变引用 + 单向本地写）；@StorageProp 深拷贝单向语义在静态公共契约中不提供。
- **复用语义差异:** 存储联动 Link 复用免重置（key 绑定）；PropRef 复用重拉存储值——与 @Link/@Consume 的源重绑语义（07-02-08）形成体系对照。

---

## 架构约束

| 关键约束 | 约束说明 | 影响 AC |
|----------|----------|---------|
| key 绑定 | Link 族按 key 绑定跨复用有效（空 resetOnReuse） | AC-1.4 |
| 双通道防回环 | PropRef 的解订阅-写-重订阅三步 | AC-2.3 |
| 失败必抛 | 四工厂路径失败统一 TypeError | AC-1.2 |
| 订阅计数联动 | 全部联动订阅计入 refCount（delete 保护） | AC-1.5 |
| @StorageProp 边界 | 仓内占位无行为；公共契约不提供 | AC-3.1 |
| 范式边界 | 存储基座行为归 Feat-01/02；互操作桥归 07-02-14 | 全局 |

---

## 非功能性需求

| 类型 | 指标/阈值 | 验证方式 | 证据 |
|------|-----------|----------|------|
| 性能 | PropRef 免深拷贝（引用直存）；属性级变更短路（引用相等不拉取） | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorStoragePropRef.ts:71-76` |
| 内存 | 双订阅随删除清理（onChange(undefined) + removePrivateWatchSubscription） | 代码走查 | `decoratorStoragePropRef.ts:150-158` |
| 可靠性 | 防回环三步保证存储同步无死循环 | 代码走查 | `decoratorStoragePropRef.ts:117-121` |
| 可观测性 | get/set 触发 StateMgmtDFX.functionTrace | 代码走查 | `decoratorStoragePropRef.ts:88`、`:101` |
| 可测试性 | TypeError/防回环路径现无专用 ut，测试补录任务承接 | 代码走查 + 单元测试规划 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/Makefile:143-163` |

---

## 多设备适配声明

| 设备类型 | 行为差异 | 规格/约束 | 验证方式 | 证据 |
|----------|----------|-----------|----------|------|
| 手机 | 基准形态 | 联动语义与设备形态无关 | 公共用例 | 无 |
| 平板 | 无行为差异 | 与手机共用同一链路与契约 | 公共用例 | 无 |
| 折叠屏 | 无行为差异 | 联动行为不随折叠态变化 | 公共用例 | 无 |

---

## 全局特性影响

| 特性 | 适用？ | 结论 | 关联场景 |
|------|--------|------|----------|
| 无障碍 | 否 | 联动不直接参与无障碍树构建 | N/A |
| 大字体 | 间接 | fontScale 键联动（消费语义归应用） | N/A |
| 深色模式 | 间接 | colorMode 键联动 | N/A |
| 多窗口/分屏 | 否 | AppStorage 应用级（LocalStorage 页面级由窗口/页面组织决定） | N/A |
| 多用户 | 否 | 应用进程内结构 | N/A |
| 版本升级 | 是 | 四装饰器自 API 23 提供；@StorageProp 公共契约不提供（迁移指引固化） | AC-3.2 |
| 生态兼容 | 是 | 与动态前端联动语义对齐（PropRef 形态差异显式记录） | AC-2.5 |

---

## Spec 自审清单

- [x] 全文未出现任何占位符标记
- [x] 所有 AC 使用 WHEN/THEN 格式，可独立测试
- [x] 范围边界明确（联动装饰器归本特性；存储基座归 Feat-01/02；@Link 通用行为归 07-02-08 Feat-03；互操作归 07-02-14）
- [x] 无语义模糊表述
- [x] AC 与规则表交叉一致（每个 AC 至少关联一条规则，每条规则至少关联一个 AC）
- [x] 规则表每条通过 5 项质量检查

---

## context-references

```yaml
context-queries:
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "arkoala StorageLinkDecoratedVariable resetOnReuse empty key binding makeStorageLink TypeError"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "StoragePropRefDecoratedVariable dual channel updateValueFromStorage removePrivateWatchSubscription loop prevention"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "decoratorStorageProp stub propertyNameInAppStorage makeStorageProp not declared SDK"
```

**关键文档：**

- `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:109-198`：四装饰器声明。
- `interface/sdk-js/api/arkui/stateManagement/decorator.static.d.ets:1287-1332`：工厂契约。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorStorageLink.ts`：Link 实现。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/decoratorImpl/decoratorStoragePropRef.ts`：PropRef 实现。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateMgmtFactory.ts:528-615`：工厂路径。
