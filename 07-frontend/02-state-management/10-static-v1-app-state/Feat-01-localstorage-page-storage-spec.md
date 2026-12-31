# 特性规格

> Func-07-02-10-Feat-01 LocalStorage 页面级存储：固化静态前端 V1 LocalStorage 的行为契约——键类型固定的可变属性库语义（构造初始化 Record/entries 双形态、null 值跳过）、全套读写 API（has/keys/size/get/set/setOrCreate）、订阅派生 API（ref/setAndRef、deprecated 的 link/setAndLink）、订阅者保护删除（delete/clear 在 refCount > 0 时拒绝）、StorageBase/StorageProperty 内部架构（存储属性即 StateDecoratedVariable 子类，FinalizationRegistry 自动解订阅）、AbstractProperty/SubscribedAbstractProperty 派生类型与装饰变量工厂入口。

## 概述

| 属性 | 值 |
|------|-----|
| 特性名称 | LocalStorage 页面级存储 |
| 特性编号 | Func-07-02-10-Feat-01 |
| 所属 Epic | 无（已有实现补录） |
| 优先级 | P0 |
| 目标版本 | 静态范式 API 23 起（`@since 23 static`，以 SDK 契约为准） |
| SIG 归属 | ArkUI SIG |
| 状态 | Baselined |
| 复杂度 | 标准 |

LocalStorage 是按唯一属性名（key）组织的可变存储：每个属性类型在加入后固定（仅可赋可赋值类型的值）；支持多实例（页面级）。实现为 `LocalStorage` 门面（`storage/localStorage.ts:35-307`）委托 `StorageBase`（`storage/storageBase.ts:112-237`）：存储属性以 `StorageProperty<T>`（StateDecoratedVariable 子类）承载于 `repoAllTypes` Map。AppStorage（Feat-02）与跨前端互操作（07-02-14）复用同一基座。SDK 声明 `interface/sdk-js/api/arkui/stateManagement/storage/localStorage.static.d.ets:38-212`（@since 23 static，方法全集）与 `storage/storageProperty.static.d.ets`（AbstractProperty/SubscribedAbstractProperty）。

---

## 本次变更范围（Delta）

本规格为已有实现补录：将已合入主线的静态 LocalStorage 行为固化为可追溯的验收规格。

| 类型 | 内容 | 说明 |
|------|------|------|
| ADDED | LocalStorage 公共声明与方法全集 | 构造/has/keys/size/get/set/setOrCreate/ref/setAndRef/link/setAndLink/delete/clear，见 `interface/sdk-js/api/arkui/stateManagement/storage/localStorage.static.d.ets:38-212`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/localStorage.ts:35-307` |
| ADDED | StorageBase/StorageProperty 内部架构 | 存储属性即 StateDecoratedVariable 子类（订阅计数 + FinalizationRegistry），见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/storageBase.ts:28-237` |
| ADDED | 订阅者保护删除契约 | delete/clear 在 refCount > 0 时返回 false，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/storageBase.ts:196-229` |
| ADDED | AbstractProperty/SubscribedAbstractProperty 派生类型 | onChange 回调注册/清除，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/storageProperty.ts:36-123` |

---

## 输入文档

| 序号 | 文档 | 来源 | 关键内容 |
|------|------|------|----------|
| 1 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/storage/localStorage.static.d.ets:36-212` | LocalStorage 类与方法契约（@since 23 static；link/setAndLink 标注 deprecated） |
| 2 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/storage/storageProperty.static.d.ets:28-123` | AbstractProperty/SubscribedAbstractProperty 契约 |
| 3 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/localStorage.ts` | LocalStorage 门面全量实现 |
| 4 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/storageBase.ts` | StorageBase/StorageProperty/IPropRefCounter |
| 5 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/storageProperty.ts` | AbstractProperty/SubscribedAbstractProperty/ColorMode/LayoutDirection |
| 6 | 工厂源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/stateMgmtFactory.ts:528-615` | makeStorageLink/makeLocalStorageLink 联动入口（Feat-05 消费） |

---

## 用户故事

### US-1: 存储创建与读写

**作为** 应用开发者
**我想要** LocalStorage 的初始化与读写语义确定（键类型固定、null 跳过、未存在键行为）
**以便** 页面级状态共享行为可预期

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-1.1 | WHEN 以 Record 初始化构造 LocalStorage THEN 逐 key 调 `setOrCreate(propName, value)`；仅 null/undefined 值跳过不创建；以对象 entries 形态构造同样语义；非合法参数整体 catch 后 console.error 不抛出（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/localStorage.ts:55-78`） | 正常 |
| AC-1.2 | WHEN `get(propName)` 查询 THEN 返回存储属性 `rawGet()`（无依赖记录读取）；键不存在返回 undefined（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/storageBase.ts:136-143`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/localStorage.ts:126-128`） | 正常 |
| AC-1.3 | WHEN `set(propName, newValue)` 调用 THEN 仅更新已存在键（经 StorageProperty.set 全通知链，含 makeV1Observed 包装与 watch）；键不存在返回 false 不创建（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/storageBase.ts:125-134`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/localStorage.ts:141-143`） | 正常 |
| AC-1.4 | WHEN `setOrCreate(propName, newValue)` 调用 THEN 键不存在时 createAndSet 创建（初始值 makeV1Observed 包装）返回 true；已存在时走 set 语义（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/storageBase.ts:119-123`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/localStorage.ts:162-164`） | 正常 |
| AC-1.5 | WHEN `has/keys/size` 查询 THEN 分别返回 Map 语义的包含性/键迭代器/条目数（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/storageBase.ts:188-194`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/localStorage.ts:89-114`） | 正常 |

### US-2: 订阅派生与保护删除

**作为** 应用开发者
**我想要** ref/setAndRef 派生订阅属性、delete/clear 在有订阅者时拒绝删除的行为确定
**以便** 订阅生命周期安全（无悬空订阅）

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-2.1 | WHEN `ref(propName)` 调用 THEN 键存在时返回 `AbstractProperty`（get/set 闭包穿透 StorageProperty，mkRef 派生）；键不存在返回 undefined（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/storageBase.ts:145-153`、`storageProperty.ts` mkRef `:40-48`） | 正常 |
| AC-2.2 | WHEN `setAndRef(propName, defaultValue)` 调用 THEN 键不存在时先 createAndSet 创建再 ref 返回；已存在时直接 ref（defaultValue 不使用）；创建失败返回 undefined（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/localStorage.ts:201-203`、`storageBase.ts` createAndSet `:119-123`） | 正常 |
| AC-2.3 | WHEN `link/setAndLink` 调用（deprecated 保留） THEN 返回 `SubscribedAbstractProperty` 并向源注册订阅（registerWatchToStorageSource 计入 refCount）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/storageBase.ts:155-164`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/localStorage.ts:217-236` @deprecated） | 边界 |
| AC-2.4 | WHEN `delete(propName)` 调用 THEN 键不存在返回 false；`refCount() > 0`（@StorageLink/@LocalStorageLink 装饰变量、AbstractProperty、持久化订阅在册）返回 false 不删除；否则从 Map 删除返回 true（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/storageBase.ts:196-206`） | 边界 |
| AC-2.5 | WHEN `clear()` 调用 THEN 任一属性 refCount > 0 时整体拒绝（false 不删任何属性）；全部无订阅时清空返回 true（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/storageBase.ts:208-229`） | 边界 |
| AC-2.6 | WHEN 订阅者（StorageLink/AbstractProperty）被 GC THEN StorageProperty 的 FinalizationRegistry 回调自动 `__unregister(watchId)`（移除 refRegistrations_ 与 _watchFuncs 条目，refCount 下降）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/storageBase.ts:29-96`） | 恢复 |

### US-3: AbstractProperty 回调契约

**作为** 应用开发者
**我想要** AbstractProperty.onChange 的注册与清除行为确定
**以便** 存储值变更回调可靠且可解绑

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-3.1 | WHEN `AbstractProperty.onChange(callback)` 注册 THEN 回调包装为 WatchFunc 存入 `_watchFuncs`（再次注册先清空旧回调——单回调语义）；首次注册同时向 storageProperty 注册源订阅（tempWatchId 登记）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/storageProperty.ts:67-92`） | 正常 |
| AC-3.2 | WHEN `onChange(undefined)` 清除 THEN 清空全部回调、WatchFunc 置空并从 storageProperty 解注册（tempWatchId 路径）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/storageProperty.ts:68-78`） | 恢复 |
| AC-3.3 | WHEN 存储属性变更触发 onChange 回调 THEN 回调收到 `(propName, 当前值)` 双参（get() 实时读取）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/storageProperty.ts:83-85`） | 正常 |

---

## 验收追溯

| AC编号 | 关联规则 | 关联 Task | 验证方式 | 证据 |
|--------|----------|----------|----------|------|
| AC-1.1 | R-1 | 已有实现补录 | 单元测试（构造路径） | 见验证映射 VM-1 |
| AC-1.2 | R-2 | 已有实现补录 | 单元测试 | 见验证映射 VM-1 |
| AC-1.3 | R-3 | 已有实现补录 | 单元测试 | 见验证映射 VM-1 |
| AC-1.4 | R-4 | 已有实现补录 | 单元测试 | 见验证映射 VM-1 |
| AC-1.5 | R-5 | 已有实现补录 | 单元测试 | 见验证映射 VM-1 |
| AC-2.1 | R-6 | 已有实现补录 | 单元测试 | 见验证映射 VM-2 |
| AC-2.2 | R-7 | 已有实现补录 | 单元测试 | 见验证映射 VM-2 |
| AC-2.3 | R-8 | 已有实现补录 | 单元测试 + SDK 走查 | 见验证映射 VM-2 |
| AC-2.4 | R-9 | 已有实现补录 | 单元测试（保护删除） | 见验证映射 VM-3 |
| AC-2.5 | R-9 | 已有实现补录 | 单元测试（保护清空） | 见验证映射 VM-3 |
| AC-2.6 | R-10 | 已有实现补录 | 代码走查（GC 路径） | 见验证映射 VM-4 |
| AC-3.1 | R-11 | 已有实现补录 | 单元测试（PersistentStorage 消费路径佐证） | 见验证映射 VM-5 |
| AC-3.2 | R-11 | 已有实现补录 | 单元测试 | 见验证映射 VM-5 |
| AC-3.3 | R-11 | 已有实现补录 | 单元测试 | 见验证映射 VM-5 |

---

## 规则定义

> 类型标签：**行为**（正常路径下的系统行为）、**边界**（输入/状态的临界点）、**异常**（非法输入或异常状态的处理）、**恢复**（系统异常后的恢复策略）。

| 规则ID | 类型 | 触发条件 | 预期行为 | 边界/约束 | 关联AC |
|--------|------|----------|----------|-----------|--------|
| R-1 | 行为 | 构造携带初始属性 | Record/entries 双形态逐 key setOrCreate；null/undefined 值跳过；异常 console.error 吞掉（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/localStorage.ts:55-78`） | 无参构造为空存储；键类型随首个值固定（类型不匹配时 set 返回 false） | AC-1.1 |
| R-2 | 行为 | get(propName) | rawGet 无依赖读取；未存在返回 undefined（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/storageBase.ts:136-143`） | rawGet 绕过渲染期依赖记录（StateDecoratedVariable.rawGet，07-02-08 Feat-02） | AC-1.2 |
| R-3 | 行为 | set(propName, newValue) | 仅更新已存在键（StorageProperty.set 全链：!== 判定/包装/watch/fireChange）；未存在返回 false（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/storageBase.ts:125-134`） | set 通知链语义与 @State set 同源（storageBase.ts:28 StorageProperty extends StateDecoratedVariable） | AC-1.3 |
| R-4 | 行为 | setOrCreate(propName, newValue) | 未存在：createAndSet（makeV1Observed 包装初始值）；已存在：set 语义（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/storageBase.ts:119-123`） | createAndSet 恒返回 true | AC-1.4 |
| R-5 | 行为 | has/keys/size | Map 语义查询（包含性/键迭代器/条目数）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/storageBase.ts:188-194`） | keys 为无序集合 | AC-1.5 |
| R-6 | 行为 | ref(propName) | 键存在返回 AbstractProperty（mkRef：get/set 闭包穿透 StorageProperty）；未存在 undefined（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/storageBase.ts:145-153`） | AbstractProperty 构造不注册源订阅（onChange 时才注册） | AC-2.1 |
| R-7 | 行为 | setAndRef(propName, defaultValue) | 未存在：先创建（defaultValue 包装）再 ref；已存在：直接 ref（defaultValue 忽略）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/localStorage.ts:201-203`） | 返回值可 undefined（创建失败） | AC-2.2 |
| R-8 | 边界 | link/setAndLink（deprecated） | 返回 SubscribedAbstractProperty 并 registerWatchToStorageSource 计入 refCount（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/storageBase.ts:155-164`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/localStorage.ts:217-236`） | SDK 标注 deprecated（`localStorage.static.d.ets:88-102`）；ref/setAndRef 为推荐替代 | AC-2.3 |
| R-9 | 边界 | delete/clear 的订阅保护 | delete：未存在 false / refCount>0 false / 否则删除 true；clear：任一 refCount>0 整体拒绝（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/storageBase.ts:196-229`） | refCount = refRegistrations_.size（@StorageLink/AbstractProperty/持久化订阅） | AC-2.4、AC-2.5 |
| R-10 | 恢复 | 订阅者 GC | FinalizationRegistry 回调 __unregister(watchId)：refRegistrations_ 与 _watchFuncs 移除（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/storageBase.ts:29-34`、`:93-96`） | 显式解绑（aboutToBeDeletedInternal/onChange(undefined)）先于 GC 兜底 | AC-2.6 |
| R-11 | 行为 | AbstractProperty.onChange | 注册：单回调语义（清旧装新）+ 首次注册源订阅；undefined：清除回调 + 解注册；触发：回调收 (propName, 当前值)（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/storageProperty.ts:67-92`） | SubscribedAbstractProperty 的清除路径不解除源注册（backward compat 差异，:104-122） | AC-3.1、AC-3.2、AC-3.3 |

---

## 验证映射

| 编号 | 对应规格项 | 验证方式 | 验证重点 |
|------|------------|----------|----------|
| VM-1 | R-1、R-2、R-3、R-4、R-5 / AC-1.1、AC-1.2、AC-1.3、AC-1.4、AC-1.5 | 单元测试（Panda SDK） | 存储读写行为经 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/` 存储系列用例与 uipluginAppStorageV2simple/PersistentStorageV2simple 前置依赖用例佐证（`tests/Makefile:143-163` 链路）；storage 同目录测试为回归入口（KB static-storage 测试入口） |
| VM-2 | R-6、R-7、R-8 / AC-2.1、AC-2.2、AC-2.3 | 单元测试 + SDK 走查 | ref/setAndRef/link/setAndLink 返回矩阵与 deprecated 标注（`localStorage.static.d.ets:62-102`） |
| VM-3 | R-9 / AC-2.4、AC-2.5 | 单元测试（保护删除） | `storageBase.ts:196-229` refCount 门控行为；测试补录任务补专项用例（TASK-02） |
| VM-4 | R-10 / AC-2.6 | 代码走查（GC 路径） | `storageBase.ts:29-34` FinalizationRegistry 注册与 `:93-96` __unregister |
| VM-5 | R-11 / AC-3.1、AC-3.2、AC-3.3 | 单元测试（回调路径） | PersistentStorage 写盘回调经 AppStorage.ref().onChange 消费（`persistentStorage.ts:394-429`）佐证 onChange 触发契约 |

---

## API 变更分析

### 新增 API

| API 名称 | 开放范围 | 入参概要 | 返回值 | 错误码范围 | 功能描述 | 关联 AC |
|----------|----------|----------|--------|------------|----------|---------|
| `class LocalStorage`（constructor/has/keys/size/get/set/setOrCreate/ref/setAndRef/link/setAndLink/delete/clear） | Public（ArkTS 类契约，@kit ArkUI） | 见各方法签名 | boolean/undefined/迭代器/属性对象 | N/A | 页面级键值存储（@since 23 static，`interface/sdk-js/api/arkui/stateManagement/storage/localStorage.static.d.ets:38-212`） | AC-1.1、AC-1.2、AC-1.3、AC-1.4、AC-1.5、AC-2.1、AC-2.2、AC-2.3、AC-2.4、AC-2.5 |
| `interface AbstractProperty<T>`（get/set/onChange） | Public（ArkTS 接口契约） | onChange(callback/undefined) | T/void | N/A | 存储属性订阅引用（@since 23 static，`interface/sdk-js/api/arkui/stateManagement/storage/storageProperty.static.d.ets:44-123`） | AC-3.1、AC-3.2、AC-3.3 |
| `interface SubscribedAbstractProperty<T>` | Public（ArkTS 接口契约，deprecated） | 同 AbstractProperty | 同 | N/A | 兼容保留类型（`storageProperty.static.d.ets`） | AC-2.3 |
| `type OnChangeType<T>` / `type RecordData` | Public（ArkTS 类型契约） | — | — | N/A | 回调类型/初始数据类型（@since 23 static） | AC-3.3、AC-1.1 |

> `StorageBase`/`StorageProperty`/`IPropRefCounter`/`__makeStorageLink`/`__makeStoragePropRef`/`__getStoragePropUnsafe` 为仓内运行时契约（SDK 注释 'Not part of the SDK'，`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/localStorage.ts:273-306`、`storageBase.ts:28-237`）。

### 变更/废弃 API

| API 名称 | 变更类型 | 影响场景 | 迁移指引 | 关联 AC |
|----------|----------|----------|----------|---------|
| `link`/`setAndLink` | 废弃（deprecated 标注） | 旧代码链接派生 | 使用 `ref`/`setAndRef` 替代（语义等价） | AC-2.3 |

---

## 接口规格

### 接口定义

**[ArkTS 类] LocalStorage**

| 属性 | 值 |
|------|-----|
| 函数签名 | `export declare class LocalStorage { constructor(initializingProperties?: RecordData); has(propName: string): boolean; keys(): IterableIterator<string>; size(): int; get<T>(propName: string): T \| undefined; set<T>(propName: string, newValue: T): boolean; setOrCreate<T>(propName: string, newValue: T): boolean; ref<T>(propName: string): AbstractProperty<T> \| undefined; setAndRef<T>(propName: string, defaultValue: T): AbstractProperty<T>; link<T>(propName: string): SubscribedAbstractProperty<T> \| undefined; setAndLink<T>(propName: string, defaultValue: T): SubscribedAbstractProperty<T>; delete(propName: string): boolean; clear(): boolean; }` |
| 返回值 | 见方法签名（boolean 表示操作是否成功） |
| 开放范围 | Public（ArkTS 契约，@kit ArkUI；声明见 `interface/sdk-js/api/arkui/stateManagement/storage/localStorage.static.d.ets:38-212`） |
| 错误码 | N/A（全部以返回值表达失败） |
| 关联 AC | AC-1.1、AC-1.2、AC-1.3、AC-1.4、AC-1.5、AC-2.1、AC-2.2、AC-2.3、AC-2.4、AC-2.5 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| initializingProperties | RecordData | 否 | 无 | Record 或 entries 形态；null/undefined 值跳过 |
| propName | string | 是 | 无 | 键名（类型随首个值固定） |
| newValue/defaultValue | T | 是 | 无 | 须可赋值给键固定类型（不匹配 set 返回 false） |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | 构造携带 Record | 逐 key setOrCreate（null 跳过） | AC-1.1 |
| 2 | set 未存在键 | 返回 false 不创建 | AC-1.3 |
| 3 | setOrCreate 未存在键 | 创建返回 true | AC-1.4 |
| 4 | delete 且有订阅者 | 返回 false 不删除 | AC-2.4 |
| 5 | clear 且任一属性有订阅者 | 整体拒绝 | AC-2.5 |

**[ArkTS 接口] AbstractProperty<T>**

| 属性 | 值 |
|------|-----|
| 函数签名 | `get(): T; set(newValue: T): void; onChange(onChangeCbFunc: OnChangeType<T> \| undefined): void;` |
| 返回值 | T / void |
| 开放范围 | Public（ArkTS 契约；声明见 `interface/sdk-js/api/arkui/stateManagement/storage/storageProperty.static.d.ets:44-123`） |
| 错误码 | N/A |
| 关联 AC | AC-3.1、AC-3.2、AC-3.3 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| onChangeCbFunc | OnChangeType&lt;T&gt; \| undefined | 是 | 无 | undefined 表示清除全部回调；非函数值忽略 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | 首次注册回调 | 装载回调 + 注册源订阅 | AC-3.1 |
| 2 | 再次注册回调 | 清旧装新（单回调） | AC-3.1 |
| 3 | onChange(undefined) | 清除回调 + 解注册 | AC-3.2 |
| 4 | 源属性变更 | 回调收 (propName, 当前值) | AC-3.3 |

---

## 兼容性声明

- **已有 API 行为变更:** 否。本特性为已有实现补录，无既有 API 行为变化。
- **配置文件格式变更:** 否。
- **数据存储格式变更:** 否（持久化格式归 Feat-03）。
- **最低支持版本:** 静态范式 API 23（LocalStorage/AbstractProperty/SubscribedAbstractProperty `@since 23 static`，`interface/sdk-js/api/arkui/stateManagement/storage/localStorage.static.d.ets:36`、`storageProperty.static.d.ets:28-42`）。动态范式 LocalStorage API 9 起（07-02-03 基线对照）。
- **API 版本号策略:** 按 SDK 契约 `@since 23 static`；仓内实现注释 `@since 20` 为镜像滞后（以 SDK 为准，见风险表）。
- **与动态前端（07-02-03）的语义对齐:** 键类型固定、订阅保护删除、ref/link 派生语义一致；实现差异——静态侧 StorageProperty 为 StateDecoratedVariable 子类（装饰变量范式），动态侧为 ObservedPropertyAbstract 存储包装；跨前端实例经 InteropStorageBase 双存储桥互通（07-02-14 契约）。
- **link/setAndLink 废弃状态:** SDK 与仓内均标注 deprecated；ref/setAndRef 为等价替代（订阅计数学义一致）。

---

## 架构约束

| 关键约束 | 约束说明 | 影响 AC |
|----------|----------|---------|
| 键类型固定 | 首个值固定类型；不匹配赋值 set 返回 false | AC-1.3 |
| 订阅保护 | delete/clear 以 refCount 门控 | AC-2.4、AC-2.5 |
| 存储属性即 @State | StorageProperty extends StateDecoratedVariable（通知链同源） | AC-1.3 |
| GC 安全订阅 | FinalizationRegistry 自动解订阅 | AC-2.6 |
| 单回调 onChange | AbstractProperty.onChange 单回调语义（清旧装新） | AC-3.1 |
| 范式边界 | AppStorage 单例归 Feat-02；持久化归 Feat-03；联动装饰器归 Feat-05；跨前端桥完整契约归 07-02-14 | 全局 |

---

## 非功能性需求

| 类型 | 指标/阈值 | 验证方式 | 证据 |
|------|-----------|----------|------|
| 性能 | get 走 rawGet（无依赖记录开销）；Map 直查 | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/storageBase.ts:136-143` |
| 内存 | 订阅 FinalizationRegistry 自动回收；delete 后 StorageProperty 随 Map 移除 | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/storageBase.ts:29-34` |
| 可靠性 | 保护删除防悬空订阅；构造异常吞掉防崩溃 | 代码走查 | `storageBase.ts:196-229`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/localStorage.ts:75-77` |
| 可观测性 | StateMgmtConsole 日志（createAndSet 失败等路径） | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/storageBase.ts:177` |
| 可测试性 | storage 同目录测试 + uiplugin 系列（Panda SDK 链路） | 单元测试 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/Makefile:143-163` |

---

## 多设备适配声明

| 设备类型 | 行为差异 | 规格/约束 | 验证方式 | 证据 |
|----------|----------|-----------|----------|------|
| 手机 | 基准形态 | 存储语义与设备形态无关 | 公共用例 | 无 |
| 平板 | 无行为差异 | 与手机共用同一链路与契约 | 公共用例 | 无 |
| 折叠屏 | 无行为差异 | 存储行为不随折叠态变化 | 公共用例 | 无 |

---

## 全局特性影响

| 特性 | 适用？ | 结论 | 关联场景 |
|------|--------|------|----------|
| 无障碍 | 否 | 存储不直接参与无障碍树构建 | N/A |
| 大字体 | 间接 | fontScale 经 Environment 注入 AppStorage（Feat-04），本域不感知语义 | N/A |
| 深色模式 | 间接 | colorMode 经 Environment 注入 AppStorage（Feat-04） | N/A |
| 多窗口/分屏 | 是 | LocalStorage 页面级多实例语义（每实例独立键空间） | AC-1.1 |
| 多用户 | 否 | 存储为应用进程内结构 | N/A |
| 版本升级 | 是 | 自 API 23 提供；link/setAndLink deprecated | AC-2.3 |
| 生态兼容 | 是 | 与动态前端 LocalStorage 语义对齐；跨前端互通经 07-02-14 | 全局 |

---

## Spec 自审清单

- [x] 全文未出现任何占位符标记
- [x] 所有 AC 使用 WHEN/THEN 格式，可独立测试
- [x] 范围边界明确（LocalStorage 归本特性；AppStorage 归 Feat-02；持久化/环境/联动装饰器归 Feat-03/04/05；互操作桥归 07-02-14）
- [x] 无语义模糊表述
- [x] AC 与规则表交叉一致（每个 AC 至少关联一条规则，每条规则至少关联一个 AC）
- [x] 规则表每条通过 5 项质量检查

---

## context-references

```yaml
context-queries:
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "arkoala LocalStorage StorageBase StorageProperty refCount delete clear subscriber protection"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "AbstractProperty onChange registerWatchToStorageSource FinalizationRegistry unregister"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "LocalStorage constructor initializingProperties RecordData setOrCreate null skip"
```

**关键文档：**

- `interface/sdk-js/api/arkui/stateManagement/storage/localStorage.static.d.ets:36-212`：LocalStorage 公共契约。
- `interface/sdk-js/api/arkui/stateManagement/storage/storageProperty.static.d.ets`：AbstractProperty 契约。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/localStorage.ts`：门面实现。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/storageBase.ts`：内部基座。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/storageProperty.ts`：派生类型实现。
