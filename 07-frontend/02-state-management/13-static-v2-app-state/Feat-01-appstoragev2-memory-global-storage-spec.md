# 特性规格

> Func-07-02-13-Feat-01 AppStorageV2 内存全局存储：固化静态前端 V2 内存全局存储的行为契约——AppStorageV2 静态门面（connect 双重载/remove/keys）委托 `InteropAppStorageV2.instance()`（构造期 `bindStaticAppStorageV2` 注册 6 个跨前端回调；connect 静态 miss 时回退动态侧查找）、AppStorageV2Impl 内存 Map（memorizedValues_）、primitive 类型拒绝（13 类装箱类型抛 INVALID_DEFAULT_VALUE_PRIMITIVE）、defaultCreator 必需（首次 connect 缺失抛 INVALID_DEFAULT_VALUE_CREATOR）、类型校验（instanceof 首建/typeName 复连）、key 合法性校验（isKeyValid）。跨前端桥完整契约归 07-02-14。

## 概述

| 属性 | 值 |
|------|-----|
| 特性名称 | AppStorageV2 内存全局存储 |
| 特性编号 | Func-07-02-13-Feat-01 |
| 所属 Epic | 无（已有实现补录） |
| 优先级 | P0 |
| 目标版本 | 静态范式 API 26.0.0 起（`@since 26.0.0 static`） |
| SIG 归属 | ArkUI SIG |
| 状态 | Baselined |
| 复杂度 | 标准 |

AppStorageV2 是 V2 内存全局存储：仅接受 class（对象）类型（primitive 13 类拒绝）、以 key（缺省用类型短名）组织实例、跨前端经 InteropAppStorageV2 与动态侧互通（静态 miss 回退动态查找、remove 双删、keys 并集）。实现位于 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/appStorageV2.ts:23-165` 与 `interop/interopStorageV2.ts:21-153`；SDK 声明 `interface/sdk-js/api/arkui/stateManagement/storage/appStorageV2.static.d.ets:30-85`（@since 26.0.0 static）。

---

## 本次变更范围（Delta）

本规格为已有实现补录：将已合入主线的静态 AppStorageV2 行为固化为可追溯的验收规格。

| 类型 | 内容 | 说明 |
|------|------|------|
| ADDED | AppStorageV2 公共声明（connect 双重载/remove/keys） | `@since 26.0.0 static`，见 `interface/sdk-js/api/arkui/stateManagement/storage/appStorageV2.static.d.ets:30-85`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/appStorageV2.ts:23-43` |
| ADDED | InteropAppStorageV2 跨前端互通 | bindStaticAppStorageV2 6 回调 + connect 动态回退 + remove 双删 + keys 并集，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorageV2.ts:21-153` |
| ADDED | AppStorageV2Impl 内存 Map 与校验矩阵 | primitive 拒绝/defaultCreator 必需/类型校验/key 校验，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/appStorageV2.ts:59-165` |

---

## 输入文档

| 序号 | 文档 | 来源 | 关键内容 |
|------|------|------|----------|
| 1 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/storage/appStorageV2.static.d.ets:30-85` | AppStorageV2 类契约（connect(ttype, key?, defaultCreator?)/remove(keyOrType)/keys，@since 26.0.0 static） |
| 2 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/appStorageV2.ts` | 门面 + AppStorageV2Impl |
| 3 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorageV2.ts` | InteropAppStorageV2 跨前端 |
| 4 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistenceV2.ts:250-318` | StorageHelper 常量与校验（共享） |
| 5 | 单元测试 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginAppStorageV2.ts`、`uipluginAppStorageV2simple.ts` | connect/类型矩阵回归 |

---

## 用户故事

### US-1: connect 语义与校验

**作为** 应用开发者
**我想要** AppStorageV2.connect 的类型约束、创建与复连行为确定
**以便** 全局对象状态可靠获取

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-1.1 | WHEN `connect(ttype, key, defaultCreator?)`（或无 key 重载——key 缺省用 `transferTypeName(ttype.getName())` 类型短名）调用且 ttype 为 primitive/13 类装箱类型（void/null/undefined/Boolean/Byte/Short/Int/Long/Char/Float/Double/Number/String） THEN 抛 Error `INVALID_DEFAULT_VALUE_PRIMITIVE`（'Can not store primitive data types'）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/appStorageV2.ts:81-96`、`:117-119`） | 异常 |
| AC-1.2 | WHEN key 未通过 `StorageHelper.isKeyValid`（空串或长度 ≥1024） THEN 返回 undefined 不连接（长度 2~255 或非字母数字下划线为警告不拒绝）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/appStorageV2.ts:97-99`、`persistenceV2.ts:295-318`） | 边界 |
| AC-1.3 | WHEN 首次 connect（memorizedValues_ 无该 key）且未提供 defaultCreator THEN 抛 Error `INVALID_DEFAULT_VALUE_CREATOR`（'The default creator should be function when first connect'）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/appStorageV2.ts:101-104`） | 异常 |
| AC-1.4 | WHEN 首次 connect 且提供 defaultCreator THEN creator 执行产默认值 → `checkTypeByInstanceOf`（instanceof 校验不过抛 Error）→ 存入 memorizedValues_ 并返回该实例（同 key 后续 connect 返回**同一实例**）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/appStorageV2.ts:105-110`） | 正常 |
| AC-1.5 | WHEN 复连（key 已存在） THEN `checkTypeByType`（存量 Class 与请求 ttype 的子类型校验不过抛 Error）后返回存量实例（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/appStorageV2.ts:112-114`） | 正常 |

### US-2: remove/keys 与跨前端互通

**作为** 混合范式应用开发者
**我想要** remove/keys 管理与动态/静态前端共享同一逻辑存储的行为确定
**以便** V2 全局对象跨范式共享

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-2.1 | WHEN `remove(keyOrType)` 调用（string key 或 Class——Class 用类型短名） THEN 先删静态侧（removeByInterop：不存在警告 `DELETE_NOT_EXIST_KEY` 返回 false）；静态删除失败再删动态侧（removeDynamicValue_ 闭包）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorageV2.ts:131-140`、`storage/appStorageV2.ts:121-127`、`:152-164`） | 正常 |
| AC-2.2 | WHEN `keys()` 查询 THEN 返回静态（AppStorageV2Impl.keys）与动态（getDynamicKeys_ 闭包）两侧键并集（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorageV2.ts:142-152`） | 正常 |
| AC-2.3 | WHEN InteropAppStorageV2 首次实例化 THEN 构造期 `BindDynamicStorageV2` 经全局 `bindStaticAppStorageV2` 注册 6 回调（动态侧访问静态的 getValue/removeKey/getKeys + 静态侧访问动态的 setGetValueFunc/setRemoveValueFunc/setGetKeysFunc 闭包装配）；动态函数缺失 console.log 警告降级纯静态（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorageV2.ts:47-94`） | 边界 |
| AC-2.4 | WHEN 静态侧 connect 且静态 miss（hasKey false） THEN 经 `getDynamicValue_(key)` 查动态侧（命中直接返回动态实例——跨前端同一实例共享）；未命中走静态建默认值路径（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorageV2.ts:96-125`） | 正常 |
| AC-2.5 | WHEN 动态侧未注册（getDynamicValue_ 为 'not implement' 默认闭包）且被静态 miss 路径触达 THEN 抛 Error 'not implement'——纯静态场景因 hasKey 命中不触达该路径（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorageV2.ts:36-45`） | 边界 |

---

## 验收追溯

| AC编号 | 关联规则 | 关联 Task | 验证方式 | 证据 |
|--------|----------|----------|----------|------|
| AC-1.1 | R-1 | 已有实现补录 | 单元测试（类型矩阵） | 见验证映射 VM-1 |
| AC-1.2 | R-2 | 已有实现补录 | 单元测试（key 校验） | 见验证映射 VM-1 |
| AC-1.3 | R-3 | 已有实现补录 | 单元测试（异常路径） | 见验证映射 VM-1 |
| AC-1.4 | R-4 | 已有实现补录 | 单元测试（首建/同实例） | 见验证映射 VM-1 |
| AC-1.5 | R-5 | 已有实现补录 | 单元测试（复连校验） | 见验证映射 VM-1 |
| AC-2.1 | R-6 | 已有实现补录 | 单元测试 | 见验证映射 VM-2 |
| AC-2.2 | R-7 | 已有实现补录 | 代码走查 | 见验证映射 VM-3 |
| AC-2.3 | R-8 | 已有实现补录 | 代码走查 | 见验证映射 VM-3 |
| AC-2.4 | R-9 | 已有实现补录 | 代码走查 + 互操作桩 | 见验证映射 VM-3 |
| AC-2.5 | R-10 | 已有实现补录 | 代码走查 | 见验证映射 VM-3 |

---

## 规则定义

> 类型标签：**行为**（正常路径下的系统行为）、**边界**（输入/状态的临界点）、**异常**（非法输入或异常状态的处理）、**恢复**（系统异常后的恢复策略）。

| 规则ID | 类型 | 触发条件 | 预期行为 | 边界/约束 | 关联AC |
|--------|------|----------|----------|-----------|--------|
| R-1 | 异常 | ttype 为 primitive/13 类装箱类型 | 抛 Error INVALID_DEFAULT_VALUE_PRIMITIVE（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/appStorageV2.ts:81-96`） | AppStorageV2 仅接受 class 对象（V2 全局存储契约） | AC-1.1 |
| R-2 | 边界 | key 非法（空串或 ≥1024） | isKeyValid false → 返回 undefined；长度 <2 或 >255、非字母数字下划线仅警告（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/appStorageV2.ts:97-99`、`persistenceV2.ts:295-318`） | key 缺省重载用 transferTypeName 类型短名（:117-119） | AC-1.2 |
| R-3 | 异常 | 首次 connect 无 defaultCreator | 抛 Error INVALID_DEFAULT_VALUE_CREATOR（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/appStorageV2.ts:101-104`） | creator 须为函数 | AC-1.3 |
| R-4 | 行为 | 首次 connect（合法 ttype/key/creator） | creator 产默认值 → checkTypeByInstanceOf（不过抛 Error）→ memorizedValues_ 存入并返回；同 key 后续返回同一实例（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/appStorageV2.ts:105-110`） | 单例语义（V2 全局对象共享） | AC-1.4 |
| R-5 | 行为 | 复连（key 存在） | checkTypeByType（存量 Class 与请求 ttype 的 isSubtypeOf 校验，不过抛 Error）→ 返回存量实例（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/appStorageV2.ts:112-114`、`persistenceV2.ts:270-274`） | 类型漂移在复连期显式失败 | AC-1.5 |
| R-6 | 行为 | remove(keyOrType) | 静态优先（removeByInterop：不存在 warn DELETE_NOT_EXIST_KEY false）；静态失败经 removeDynamicValue_ 删动态侧（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorageV2.ts:131-140`） | Class 入参经类型短名转换（getKeyOrTypeNameWithChecks） | AC-2.1 |
| R-7 | 行为 | keys() | 静态 memorizedValues_ 键 + 动态 getDynamicKeys_ 键的并集（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorageV2.ts:142-152`） | remove 后 keys 即时反映 | AC-2.2 |
| R-8 | 边界 | InteropAppStorageV2 实例化 | 构造期 BindDynamicStorageV2（bindStaticAppStorageV2 6 回调装配）；全局函数缺失 console.log 降级纯静态（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorageV2.ts:24-26`、`:47-57`） | 装配时序归 07-02-14 | AC-2.3 |
| R-9 | 行为 | 静态 miss 的 connect | getDynamicValue_(key) 动态查找（命中返回动态实例——跨前端同实例共享）；未命中走静态建默认（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorageV2.ts:116-124`） | 静态优先 + 动态回退次序 | AC-2.4 |
| R-10 | 边界 | 动态侧未注册且被触达 | 默认闭包抛 'not implement'（纯静态场景不触达）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorageV2.ts:36-45`） | 桥接装配时序归 07-02-14 | AC-2.5 |

---

## 验证映射

| 编号 | 对应规格项 | 验证方式 | 验证重点 |
|------|------------|----------|----------|
| VM-1 | R-1、R-2、R-3、R-4、R-5 / AC-1.1、AC-1.2、AC-1.3、AC-1.4、AC-1.5 | 单元测试（Panda SDK） | `tests/uipluginAppStorageV2.ts`（connect/类型矩阵/同实例语义）、`tests/uipluginAppStorageV2simple.ts`，经 `tests/Makefile:143-163` 运行 |
| VM-2 | R-6 / AC-2.1 | 单元测试 | remove 双删路径（uipluginAppStorageV2 用例佐证） |
| VM-3 | R-7、R-8、R-9、R-10 / AC-2.2、AC-2.3、AC-2.4、AC-2.5 | 代码走查 + 互操作桩 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorageV2.ts:21-153` 全量走查；跨前端联动用例归 07-02-14 域（`mock/` 桩） |

---

## API 变更分析

### 新增 API

| API 名称 | 开放范围 | 入参概要 | 返回值 | 错误码范围 | 功能描述 | 关联 AC |
|----------|----------|----------|--------|------------|----------|---------|
| `class AppStorageV2`（connect 双 overload/remove/keys 静态方法） | Public（ArkTS 类契约，@kit ArkUI） | connect(ttype, key?, defaultCreator?) | `T \| undefined`（T extends object） | N/A（异常为运行时 Error） | V2 内存全局存储（@since 26.0.0 static，`interface/sdk-js/api/arkui/stateManagement/storage/appStorageV2.static.d.ets:30-85`） | AC-1.1、AC-1.2、AC-1.3、AC-1.4、AC-1.5、AC-2.1、AC-2.2 |
| `type StorageDefaultCreator<T>` | Public（ArkTS 类型契约） | `() => T` | T | N/A | 默认值创建器（@since 26.0.0 static，`persistenceV2.static.d.ets:34`） | AC-1.3、AC-1.4 |

> `AppStorageV2Impl`/`InteropAppStorageV2` 为仓内运行时契约（公共 SDK 未声明）。

### 变更/废弃 API

| API 名称 | 变更类型 | 影响场景 | 迁移指引 | 关联 AC |
|----------|----------|----------|----------|---------|
| 无 | 无 | 本特性为已有实现补录，未变更或废弃既有 API | N/A | N/A |

---

## 接口规格

### 接口定义

**[ArkTS 类] AppStorageV2（静态门面）**

| 属性 | 值 |
|------|-----|
| 函数签名 | `export declare class AppStorageV2 { static connect<T extends object>(ttype: Class, key: string, defaultCreator?: StorageDefaultCreator<T>): T \| undefined; static connect<T extends object>(ttype: Class, defaultCreator?: StorageDefaultCreator<T>): T \| undefined; static remove(keyOrType: string \| Class): void; static keys(): Array<string>; }` |
| 返回值 | T \| undefined / void / Array&lt;string&gt; |
| 开放范围 | Public（ArkTS 契约，@kit ArkUI；声明见 `interface/sdk-js/api/arkui/stateManagement/storage/appStorageV2.static.d.ets:30-85`） |
| 错误码 | N/A（primitive/creator/类型不匹配抛运行时 Error） |
| 关联 AC | AC-1.1、AC-1.2、AC-1.3、AC-1.4、AC-1.5、AC-2.1、AC-2.2 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| ttype | Class | 是 | 无 | 须为 class 类型（primitive/装箱拒绝） |
| key | string | 否 | transferTypeName(ttype) | isKeyValid 校验（空串/≥1024 拒绝） |
| defaultCreator | StorageDefaultCreator&lt;T&gt; | 首次 connect 必填 | 无 | 返回值 instanceof ttype |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | 首次 connect（合法） | 创建默认实例存入并返回 | AC-1.4 |
| 2 | 复连 | 类型校验后返回同一实例 | AC-1.5 |
| 3 | primitive ttype | 抛 Error | AC-1.1 |
| 4 | remove | 静态优先双删 | AC-2.1 |
| 5 | keys | 两侧并集 | AC-2.2 |

---

## 兼容性声明

- **已有 API 行为变更:** 否。本特性为已有实现补录，无既有 API 行为变化。
- **配置文件格式变更:** 否。
- **数据存储格式变更:** 否（内存存储；持久化格式归 Feat-02）。
- **最低支持版本:** 静态范式 API 26.0.0（`interface/sdk-js/api/arkui/stateManagement/storage/appStorageV2.static.d.ets:30` `@since 26.0.0 static`）。动态范式 AppStorageV2 API 12 起（07-02-06 基线对照）。
- **API 版本号策略:** 按静态范式标注。
- **与动态前端（07-02-06）的语义对齐:** connect 单例语义/primitive 拒绝/类型校验语义一致；实现差异——静态侧 AppStorageV2Impl（memorizedValues_ Map + InteropAppStorageV2 桥），动态侧 AppStorageV2Impl（Map + 类型校验）；跨前端经 bindStaticAppStorageV2 共享同一逻辑存储（07-02-14 完整契约）。
- **与 V1 AppStorage（07-02-10 Feat-02）的差异:** V2 按类型+key 组织对象实例（非任意值键值对）；仅 class 类型；单例语义（同 key 同实例）；无 set/get/delete/clear 键值 API（connect/remove/keys 三操作）。

---

## 架构约束

| 关键约束 | 约束说明 | 影响 AC |
|----------|----------|---------|
| 仅 class 类型 | primitive/13 装箱类型构造期拒绝 | AC-1.1 |
| 单例语义 | 同 key 后续 connect 返回同一实例 | AC-1.4、AC-1.5 |
| 静态优先 + 动态回退 | connect/remove/keys 双路径次序固定 | AC-2.1、AC-2.2、AC-2.3、AC-2.4 |
| 键合法性 | isKeyValid 拒绝边界 + 警告分级 | AC-1.2 |
| 互操作边界 | bindStaticAppStorageV2 装配归 07-02-14 | AC-2.3、AC-2.5 |
| 错误通道 | 全部运行时 Error（无错误码） | AC-1.1、AC-1.3、AC-1.5 |

---

## 非功能性需求

| 类型 | 指标/阈值 | 验证方式 | 证据 |
|------|-----------|----------|------|
| 性能 | 静态命中路径纯 Map 查询；单例语义避免重复创建 | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/appStorageV2.ts:101-114` |
| 内存 | 实例强引用存 memorizedValues_（全局生命周期；remove 显式删除唯一途径） | 代码走查 | `appStorageV2.ts:61`、`:133-138` |
| 可靠性 | 类型漂移复连期显式失败（checkTypeByType） | 代码走查 | `appStorageV2.ts:113` |
| 可观测性 | remove 不存在键 StateMgmtConsole.warn | 代码走查 | `appStorageV2.ts:136` |
| 可测试性 | uipluginAppStorageV2 双用例（Panda SDK 链路） | 单元测试 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginAppStorageV2.ts` |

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
| 大字体 | 否 | 存储语义与字体缩放无关 | N/A |
| 深色模式 | 否 | 存储语义与深浅色模式无关 | N/A |
| 多窗口/分屏 | 否 | 应用级全局存储 | N/A |
| 多用户 | 否 | 应用进程内结构 | N/A |
| 版本升级 | 是 | 自 API 26.0.0 提供 | AC-1.1 |
| 生态兼容 | 是 | 与动态前端 AppStorageV2 语义对齐；跨前端共享同一逻辑存储 | AC-2.4 |

---

## Spec 自审清单

- [x] 全文未出现任何占位符标记
- [x] 所有 AC 使用 WHEN/THEN 格式，可独立测试
- [x] 范围边界明确（AppStorageV2 归本特性；PersistenceV2 归 Feat-02；V1 AppStorage 归 07-02-10；互操作桥完整契约归 07-02-14）
- [x] 无语义模糊表述
- [x] AC 与规则表交叉一致（每个 AC 至少关联一条规则，每条规则至少关联一个 AC）
- [x] 规则表每条通过 5 项质量检查

---

## context-references

```yaml
context-queries:
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "arkoala AppStorageV2 AppStorageV2Impl memorizedValues connect defaultCreator primitive reject"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "InteropAppStorageV2 bindStaticAppStorageV2 connect dynamic fallback remove dual keys union"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "StorageHelper isKeyValid checkTypeByInstanceOf checkTypeByType transferTypeName"
```

**关键文档：**

- `interface/sdk-js/api/arkui/stateManagement/storage/appStorageV2.static.d.ets:30-85`：公共契约。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/appStorageV2.ts`：实现。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorageV2.ts`：跨前端桥。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginAppStorageV2.ts`：回归用例。
