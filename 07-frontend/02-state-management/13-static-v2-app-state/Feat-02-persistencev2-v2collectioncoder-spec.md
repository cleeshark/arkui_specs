# 特性规格

> Func-07-02-13-Feat-02 PersistenceV2 磁盘持久化与 V2CollectionCoder：固化静态前端 V2 对象持久化的行为契约——PersistenceV2 静态门面（connect 双重载/globalConnect/keys/notifyOnError/remove/save）、双 Map 体系（module entriesMap_ / global globalEntriesMap_ + AreaMode EL1-EL5 默认 EL2 + '___keys_arr' 保留键）、类型约束两档（connect 拒绝集合与装箱；globalConnect 允许 Array/Set/Map/Date）、StoragePropertyV2 tracked-ref（MIN_PERSISTENCE_ID 0x30000000 + RenderingPersistentStorage 相位依赖收集）、autoSave 自动写盘（onChangeObserved → writeAllChangedToDisk）/save 手动写盘、序列化三通道（toJson 自定义 / JsonElementSerializable / V2CollectionCoder 带类型名前缀数组）与新旧格式双恢复（V2CollectionCoder.parse/restoreTo + classNameToCreator 嵌套恢复 / parseUpdate）、notifyOnError 错误回调三 reason（quota/serialization/unknown）与 errorHelper 双态（注册回调不抛/未注册抛 Error）。

## 概述

| 属性 | 值 |
|------|-----|
| 特性名称 | PersistenceV2 磁盘持久化与 V2CollectionCoder |
| 特性编号 | Func-07-02-13-Feat-02 |
| 所属 Epic | 无（已有实现补录） |
| 优先级 | P0 |
| 目标版本 | 静态范式 API 26.0.0 起（`@since 26.0.0 static`） |
| SIG 归属 | ArkUI SIG |
| 状态 | Baselined |
| 复杂度 | 高 |

PersistenceV2 持久化 class 对象（module 路径与 global 路径两档）：值以 `StoragePropertyV2`（tracked-ref，ID 段 0x30000000）承载，观测值经 MutableStateMeta 依赖图自动追踪（RenderingPersistentStorage 相位），变更经 ObserveSingleton.addDirtyRef 调度至 `onChangeObserved` 写盘（autoSave 默认开）。序列化默认走 `V2CollectionCoder`（保持原型链与集合类型的 JSON 编解码，记录形态 `[className, payload]`）；可选 toJson/fromJson 自定义或 JsonElementSerializable 对象协议。磁盘 IO 复用 AniStorage 桥（EL1-EL5 加密级别）。实现位于 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistenceV2.ts:102-1137` 与 `v2CollectionCoder.ts:1085-1120`；SDK 声明 `interface/sdk-js/api/arkui/stateManagement/storage/persistenceV2.static.d.ets:32-220`（@since 26.0.0 static）。

---

## 本次变更范围（Delta）

本规格为已有实现补录：将已合入主线的静态 PersistenceV2 行为固化为可追溯的验收规格。

| 类型 | 内容 | 说明 |
|------|------|------|
| ADDED | PersistenceV2 公共声明与门面 | connect 双重载/globalConnect/keys/notifyOnError/remove/save/configureBackend，见 `interface/sdk-js/api/arkui/stateManagement/storage/persistenceV2.static.d.ets:32-220`、`storage/persistenceV2.ts:102-147` |
| ADDED | 双 Map 与 AreaMode 体系 | module/global 双路径 + EL1-EL5（默认 EL2）+ '___keys_arr' 键管理，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistenceV2.ts:321-475`、`:477-557`、`:991-1104` |
| ADDED | StoragePropertyV2 tracked-ref 与自动写盘 | 0x30000000 ID 段 + 相位收集 + autoSave/onChangeObserved/save，见 `storage/persistenceV2.ts:149-248`、`:628-699`、`:941-960` |
| ADDED | 序列化三通道与新旧格式双恢复 | toJsonWithType/restoreParsedValue + V2CollectionCoder，见 `storage/persistenceV2.ts:778-939`、`v2CollectionCoder.ts:1085-1120` |
| ADDED | 错误回调契约 | notifyOnError 三 reason + errorHelper 双态，见 `storage/persistenceV2.ts:86`、`:134-136`、`:1127-1136` |

---

## 输入文档

| 序号 | 文档 | 来源 | 关键内容 |
|------|------|------|----------|
| 1 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/storage/persistenceV2.static.d.ets:32-220` | PersistenceV2 类/ConnectOptions/BaseConnectOptions/PersistenceErrorCallback/StorageDefaultSubCreators 契约（@since 26.0.0 static） |
| 2 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistenceV2.ts` | 全量实现 |
| 3 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/v2CollectionCoder.ts:1085-1120` | V2CollectionCoder 公共 API（stringify/parse/restoreTo/isNewFormat） |
| 4 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeSingleton.ts:137-149`、`:261-265` | addDirtyRef Persistence 段路由与 onChangeObserved 冲刷 |
| 5 | 单元测试 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginPersistentStorageV2.ts`、`uipluginPersistentStorageV2simple.ts` | 持久化行为回归 |

---

## 用户故事

### US-1: connect/globalConnect 语义与类型矩阵

**作为** 应用开发者
**我想要** 两档 connect 的路径、类型约束与键管理行为确定
**以便** 模块级与全局级持久化正确选用

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-1.1 | WHEN `connect(ttype, key?, defaultCreator?, connectOptions?)`（module 路径）调用且 ttype 属于 NOT_SUPPORTED_TYPES_（Array/Set/Map/WeakSet/WeakMap/Date/Boolean/Number/String/BigInt/RegExp/Function/Promise/ArrayBuffer） THEN 抛 Error NOT_SUPPORT_TYPE_MESSAGE（module 路径不支持集合与装箱类型——集合须走 globalConnect）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistenceV2.ts:322-338`、`:717-723`） | 异常 |
| AC-1.2 | WHEN `globalConnect(ConnectOptions)` 调用且 type 属于 NOT_SUPPORTED_TYPES_GLOBAL_（仅 WeakSet/WeakMap/Boolean/Number/String/BigInt/RegExp/Function/Promise/ArrayBuffer——**允许 Array/Set/Map/Date**） THEN 抛 Error NOT_SUPPORT_TYPE_MESSAGE（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistenceV2.ts:340-352`、`:725-731`） | 异常 |
| AC-1.3 | WHEN key 为 '___keys_arr'（内部保留键）或未过 isKeyValid THEN errorHelper(Quota/警告) 后返回 undefined；key 缺省（globalConnect）用类型短名（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistenceV2.ts:1106-1125`） | 边界 |
| AC-1.4 | WHEN connect 时 key 已存在于**另一档** Map（module↔global 交叉） THEN 抛 Error KEYS_DUPLICATE_（'ERROR, Duplicate key used when connect'）；同档已存在则类型校验后返回存量实例（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistenceV2.ts:448-456`、`:501-510`） | 异常 |
| AC-1.5 | WHEN globalConnect 携带 areaMode THEN 经 getAreaMode 映射（undefined → EL2 默认；EL1~EL5 透传；非法值抛 Error NOT_SUPPORT_AREAMODE）；areaMode 记入 globalMapAreaMode_ 且写盘/删除按该分区执行（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistenceV2.ts:733-751`、`:537-542`） | 边界 |
| AC-1.6 | WHEN globalConnect 携带 defaultSubCreators THEN 构建 classNameToCreator 映射（含接口类型的运行时类名补注册——creator 实例 tryGetTarget 解代理后以运行时名补键）；磁盘恢复时嵌套子对象按类名匹配重建（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistenceV2.ts:514-534`） | 正常 |

### US-2: 观测追踪与写盘

**作为** 应用开发者
**我想要** 连接后的自动追踪、autoSave 与手动 save 行为确定
**以便** 持久化与内存状态一致

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-2.1 | WHEN connect 建立新值 THEN `StoragePropertyV2`（tracked-ref：原子 ID ≥ 0x30000000、weakThis/reverseBindings 注册）承载值——观测对象（isIObservedObject/接口代理）走 BackingValue 值域（observable=true），普通对象直存（observable=false）；`connectNewValue` 经 `ObserveSingleton.addDirtyRef` 调度写盘并将 key 记入键数组（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistenceV2.ts:149-175`、`:675-699`） | 正常 |
| AC-2.2 | WHEN 写盘执行（propertyWriter） THEN 切换 RenderingPersistentStorage 相位（依赖收集）→ 序列化 → 恢复相位 → 按路径写 AniStorage（module 无 areaMode/global 带 areaMode）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistenceV2.ts:650-673`） | 正常 |
| AC-2.3 | WHEN 依赖 fireChange 触发（观察值变更） THEN addDirtyRef 按 0x30000000 段路由至 persistence 脏集 → 帧循环 `onChangeObserved` → `writeAllChangedToDisk`（仅 autoSave=true 的属性执行其 writer；异常逐项 errorHelper 不中断）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeSingleton.ts:138-139`、`:261-265`、`persistenceV2.ts:628-630`、`:941-960`） | 正常 |
| AC-2.4 | WHEN `save(keyOrType)` 手动调用 THEN 执行该 key 的 propertyWriter（未连接/已断开 warn 返回 false；序列化异常 errorHelper 后返回 false）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistenceV2.ts:597-622`） | 正常 |
| AC-2.5 | WHEN enableAutoSave 显式 false（connectOptions） THEN 该属性变更不自动写盘（仅 save 手动触发）；缺省默认 true（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistenceV2.ts:458`、`:512`、`:949`） | 边界 |

### US-3: 序列化与错误契约

**作为** 应用开发者
**我想要** 序列化三通道、新旧格式恢复与错误回调行为确定
**以便** 复杂对象可靠持久化且错误可观测

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-3.1 | WHEN 序列化（toJsonWithType）执行 THEN 记录形态为 `[className, payload]` 数组：className 取 getTargetClassName（接口代理解 target；集合按 Array/Map/Set/Date 基名；其余类型短名）；payload 按三通道——toJson 自定义 → JsonElementSerializable.toJSON → `V2CollectionCoder.stringify`（默认通道）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistenceV2.ts:836-850`、`:778-806`） | 正常 |
| AC-3.2 | WHEN 磁盘恢复（readValueFromDisk）执行 THEN 按通道分流：fromJson 自定义 → fromJsonWithType（双 checkType + autoProxyObject 包装）；JsonElementDeserializable 对象 → fromJSON 协议（checkTypeByName + valueToUpdate.fromJSON）；其余 → restoreParsedValue（新格式 V2CollectionCoder.isNewFormat → parse + restoreTo（classNameToCreator 嵌套重建，错误回调）；旧格式 → parseUpdateWithType 合并）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistenceV2.ts:874-939`） | 正常 |
| AC-3.3 | WHEN 磁盘类型与请求 ttype 不匹配（checkTypeByName/checkTypeByInstanceOf） THEN 抛 Error（type mismatches）——connect 失败返回 undefined（readValueFromDisk catch）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistenceV2.ts:899-903`、`:857-858`） | 异常 |
| AC-3.4 | WHEN 任何错误路径（Quota/Serialization/Unknown reason）触发 THEN errorHelper 双态：注册 errorCB_（notifyOnError）时回调 `(key, reason, message, oldValue?)` 不抛；未注册抛 Error（`For '<key>' key: <message>`）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistenceV2.ts:1127-1136`） | 边界 |
| AC-3.5 | WHEN `remove(keyOrType)` 调用 THEN disconnectValue（双 Map 移除 + typeMap/propertyWriters 移除 + 磁盘键数组与条目删除；module 路径未命中时全 EL 分区扫描删除；全部未命中 warn）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistenceV2.ts:588-595`、`:701-715`、`:1047-1071`） | 正常 |
| AC-3.6 | WHEN `keys()` 查询 THEN 返回 module（keysSet_）+ 全部 EL 分区（globalKeysArr_）并集（首次惰性从磁盘键数组加载；异常时 errorCB_ 回调返回空数组或上抛）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistenceV2.ts:559-586`、`:1073-1097`） | 正常 |

---

## 验收追溯

| AC编号 | 关联规则 | 关联 Task | 验证方式 | 证据 |
|--------|----------|----------|----------|------|
| AC-1.1 | R-1 | 已有实现补录 | 单元测试（类型矩阵） | 见验证映射 VM-1 |
| AC-1.2 | R-1 | 已有实现补录 | 单元测试（global 档） | 见验证映射 VM-1 |
| AC-1.3 | R-2 | 已有实现补录 | 单元测试（key 校验） | 见验证映射 VM-1 |
| AC-1.4 | R-3 | 已有实现补录 | 单元测试（交叉重复） | 见验证映射 VM-1 |
| AC-1.5 | R-4 | 已有实现补录 | 单元测试（AreaMode） | 见验证映射 VM-2 |
| AC-1.6 | R-5 | 已有实现补录 | 单元测试（嵌套恢复） | 见验证映射 VM-2 |
| AC-2.1 | R-6 | 已有实现补录 | 单元测试（自动写盘计数） | 见验证映射 VM-2 |
| AC-2.2 | R-7 | 已有实现补录 | 代码走查 | 见验证映射 VM-3 |
| AC-2.3 | R-8 | 已有实现补录 | 单元测试（backendUpdateCountForTesting） | 见验证映射 VM-2 |
| AC-2.4 | R-9 | 已有实现补录 | 单元测试 | 见验证映射 VM-2 |
| AC-2.5 | R-10 | 已有实现补录 | 单元测试 | 见验证映射 VM-2 |
| AC-3.1 | R-11 | 已有实现补录 | 单元测试（序列化） | 见验证映射 VM-4 |
| AC-3.2 | R-12 | 已有实现补录 | 单元测试（恢复） | 见验证映射 VM-4 |
| AC-3.3 | R-13 | 已有实现补录 | 单元测试（类型不匹配） | 见验证映射 VM-4 |
| AC-3.4 | R-14 | 已有实现补录 | 单元测试（错误回调） | 见验证映射 VM-4 |
| AC-3.5 | R-15 | 已有实现补录 | 单元测试 | 见验证映射 VM-2 |
| AC-3.6 | R-16 | 已有实现补录 | 单元测试 | 见验证映射 VM-2 |

---

## 规则定义

> 类型标签：**行为**（正常路径下的系统行为）、**边界**（输入/状态的临界点）、**异常**（非法输入或异常状态的处理）、**恢复**（系统异常后的恢复策略）。

| 规则ID | 类型 | 触发条件 | 预期行为 | 边界/约束 | 关联AC |
|--------|------|----------|----------|-----------|--------|
| R-1 | 异常 | ttype 落入档位不支持类型集 | 抛 Error NOT_SUPPORT_TYPE_MESSAGE（module 档 14 类含集合；global 档 10 类允许 Array/Set/Map/Date）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistenceV2.ts:322-352`、`:717-731`） | 集合持久化仅 globalConnect（defaultSubCreators 支撑类型还原） | AC-1.1、AC-1.2 |
| R-2 | 边界 | key 保留/非法 | '___keys_arr' 保留键 errorHelper(Quota) 拒绝；isKeyValid 边界（空串/≥1024 拒绝；2~255/字符集警告）；缺省用类型短名（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistenceV2.ts:1106-1125`） | KEYS_ARR_ 常量 :364 | AC-1.3 |
| R-3 | 异常 | 跨档重复 connect | 抛 Error KEYS_DUPLICATE_（module↔global 交叉）；同档存在则 checkTypeByType 后返回存量（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistenceV2.ts:448-456`、`:501-510`） | 单例语义与 V1 persistProp 幂等 false 差异（V2 抛错） | AC-1.4 |
| R-4 | 边界 | areaMode 处理 | undefined → EL2 默认；EL1~EL5 透传 globalMapAreaMode_；非法抛 Error（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistenceV2.ts:733-751`） | contextConstant.AreaMode → 内部 AreaMode 映射 | AC-1.5 |
| R-5 | 行为 | defaultSubCreators 构建映射 | classNameToCreator（Class 全名键）+ 接口类型运行时名补注册（creator 实例解代理取运行时名）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistenceV2.ts:514-534`） | 嵌套子对象磁盘恢复按类名匹配重建 | AC-1.6 |
| R-6 | 行为 | connect 新建 | StoragePropertyV2（原子 ID 0x30000000 起 + tracked registry 注册 + observable 判定：观测对象走 BackingValue/普通对象直存）+ createDefaultValue（defaultCreator + checkTypeByInstanceOf + isNotAValidClassObject 校验 + autoProxyObject 包装）+ connectNewValue（writer 注册 + Map 登记类型 + addDirtyRef 调度 + 键数组落盘）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistenceV2.ts:149-175`、`:763-776`、`:675-699`） | defaultCreator 缺失 errorHelper(Unknown) 返回 undefined | AC-2.1 |
| R-7 | 行为 | propertyWriter 写盘 | startObservation（RenderingPersistentStorage 相位）→ toJsonWithType 序列化 → stopObservation → AniStorage.set（module/global 分区）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistenceV2.ts:650-673`） | backendUpdateCountForTesting 计数（:372）供测试断言 | AC-2.2 |
| R-8 | 行为 | 自动写盘链 | fireChange → addDirtyRef（0x30000000 段）→ 帧循环 persistencePropRefsChanged_ → onChangeObserved → writeAllChangedToDisk（autoSave 门控 + 逐项异常处理）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeSingleton.ts:138-139`、`:261-265`、`persistenceV2.ts:941-960`） | 与 Computed/Monitor 共享帧循环排空（07-02-11 ADR-5） | AC-2.3 |
| R-9 | 行为 | save(keyOrType) | 执行 propertyWriter；未连接 warn + false；异常 errorHelper + false（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistenceV2.ts:597-622`） | 手动通道（autoSave=false 时的唯一写盘途径） | AC-2.4 |
| R-10 | 边界 | enableAutoSave | 缺省 true；显式 false 时变更不自动写盘（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistenceV2.ts:458`、`:949`） | ConnectOptions/BaseConnectOptions 均支持 | AC-2.5 |
| R-11 | 行为 | 序列化三通道 | `[className, payload]` 记录形态；className（解代理 + 集合基名/类型短名）；payload：toJson → JsonElementSerializable → V2CollectionCoder.stringify（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistenceV2.ts:836-850`） | V2CollectionCoder 保持原型链（v2CollectionCoder.ts:1085-1120） | AC-3.1 |
| R-12 | 行为 | 磁盘恢复分流 | fromJson → fromJsonWithType（双校验 + autoProxyObject）；JsonElementDeserializable → fromJSON 协议；其余 → restoreParsedValue（新格式 parse/restoreTo + classNameToCreator；旧格式 parseUpdateWithType）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistenceV2.ts:874-939`、`:808-872`） | 恢复路径 connectNewValue(writeFlag=false)（不重复落盘） | AC-3.2 |
| R-13 | 异常 | 磁盘类型不匹配 | checkTypeByName/checkTypeByInstanceOf 抛 Error → readValueFromDisk catch → errorHelper → undefined（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistenceV2.ts:899-903`、`:934-938`） | 类型漂移磁盘数据不可恢复（须 remove 后重建） | AC-3.3 |
| R-14 | 边界 | errorHelper 双态 | 注册 errorCB_ → 回调 (key, reason, message, oldValue?) 不抛；未注册 → 抛 Error（`storage/persistenceV2.ts:1127-1136`） | reason 三值：Quota/Serialization/Unknown（:82-84）；oldValue 仅恢复路径携带 | AC-3.4 |
| R-15 | 行为 | remove(keyOrType) | disconnectValue：双 Map/typeMap/propertyWriters 移除 + removeFromPersistenceV2（module 命中删除/未命中全 EL 扫描/全部未命中 warn）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistenceV2.ts:701-715`、`:1047-1071`） | 与 save 的断开语义对照 | AC-3.5 |
| R-16 | 行为 | keys() | module keysSet_ + 5 分区 globalKeysArr_ 并集（惰性从 '___keys_arr' 加载）；异常 errorCB_ 回调返回 []（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistenceV2.ts:559-586`、`:1073-1104`） | keys 数组为磁盘元数据（非全量扫描） | AC-3.6 |

---

## 验证映射

| 编号 | 对应规格项 | 验证方式 | 验证重点 |
|------|------------|----------|----------|
| VM-1 | R-1、R-2、R-3 / AC-1.1、AC-1.2、AC-1.3、AC-1.4 | 单元测试（Panda SDK） | 类型矩阵/交叉重复/键校验（`tests/uipluginPersistentStorageV2.ts`、`uipluginPersistentStorageV2simple.ts`），经 `tests/Makefile:143-163` 运行 |
| VM-2 | R-4、R-5、R-6、R-8、R-9、R-10、R-15、R-16 / AC-1.5、AC-1.6、AC-2.1、AC-2.3、AC-2.4、AC-2.5、AC-3.5、AC-3.6 | 单元测试 + 代码走查 | backendUpdateCountForTesting 计数断言（`persistenceV2.ts:375`）；AreaMode/嵌套恢复/remove/keys 走查 |
| VM-3 | R-7 / AC-2.2 | 代码走查 | propertyWriter 相位切换链（`:650-673`） |
| VM-4 | R-11、R-12、R-13、R-14 / AC-3.1、AC-3.2、AC-3.3、AC-3.4 | 单元测试（序列化/恢复/错误） | 序列化三通道与双格式恢复；错误回调契约（uipluginPersistentStorageV2 用例佐证） |

---

## API 变更分析

### 新增 API

| API 名称 | 开放范围 | 入参概要 | 返回值 | 错误码范围 | 功能描述 | 关联 AC |
|----------|----------|----------|--------|------------|----------|---------|
| `class PersistenceV2`（connect 双 overload/globalConnect/keys/notifyOnError/remove/save/configureBackend 静态方法） | Public（ArkTS 类契约，@kit ArkUI） | 见方法签名 | `T \| undefined`/Array&lt;string&gt;/void | N/A（错误经 notifyOnError 回调或运行时 Error） | V2 对象持久化（@since 26.0.0 static，`persistenceV2.static.d.ets:157-220`） | AC-1.1、AC-1.2、AC-1.3、AC-1.4、AC-1.5、AC-1.6、AC-2.1、AC-2.2、AC-2.3、AC-2.4、AC-2.5、AC-3.1、AC-3.2、AC-3.3、AC-3.4、AC-3.5、AC-3.6 |
| `interface ConnectOptions<T>`（type/key?/defaultCreator?/defaultSubCreators?/areaMode?/toJson?/fromJson?/enableAutoSave?） | Public（ArkTS 接口契约） | — | — | N/A | globalConnect 选项（@since 26.0.0 static，`:52-70`） | AC-1.5、AC-1.6、AC-2.5 |
| `interface BaseConnectOptions<T>`（toJson?/fromJson?/enableAutoSave?） | Public（ArkTS 接口契约） | — | — | N/A | connect 选项（@since 26.0.0 static，`:72-80`） | AC-2.5 |
| `type PersistenceErrorCallback` | Public（ArkTS 类型契约） | `(key, reason, message, oldValue?) => void` | void | N/A | 错误回调（@since 26.0.0 static，`:146-155`） | AC-3.4 |
| `type StorageDefaultCreator<T>` / `type StorageDefaultSubCreators` | Public（ArkTS 类型契约） | — | — | N/A | 创建器类型（@since 26.0.0 static，`:34`、`:45`） | AC-1.3、AC-1.6 |

> `PersistenceV2Impl`/`StoragePropertyV2`/`StorageHelper`/`V2CollectionCoder` 为仓内运行时契约（公共 SDK 未声明）。

### 变更/废弃 API

| API 名称 | 变更类型 | 影响场景 | 迁移指引 | 关联 AC |
|----------|----------|----------|----------|---------|
| 无 | 无 | 本特性为已有实现补录，未变更或废弃既有 API | N/A | N/A |

---

## 接口规格

### 接口定义

**[ArkTS 类] PersistenceV2（静态门面）**

| 属性 | 值 |
|------|-----|
| 函数签名 | `connect<T extends object>(ttype, defaultCreator?, connectOptions?): T \| undefined; connect<T extends object>(ttype, key, defaultCreator?, connectOptions?): T \| undefined; globalConnect<T extends object>(connectOptions: ConnectOptions<T>): T \| undefined; keys(): Array<string>; notifyOnError(callback?): void; remove(keyOrType): void; save(keyOrType): void; configureBackend(storage): void` |
| 返回值 | T \| undefined / Array&lt;string&gt; / void |
| 开放范围 | Public（ArkTS 契约，@kit ArkUI；声明见 `interface/sdk-js/api/arkui/stateManagement/storage/persistenceV2.static.d.ets:157-220`） |
| 错误码 | N/A（notifyOnError 回调三 reason：Quota/Serialization/Unknown；未注册抛运行时 Error） |
| 关联 AC | AC-1.1、AC-1.2、AC-1.3、AC-1.4、AC-1.5、AC-1.6、AC-2.1、AC-2.2、AC-2.3、AC-2.4、AC-2.5、AC-3.1、AC-3.2、AC-3.3、AC-3.4、AC-3.5、AC-3.6 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| ttype | Class | 是 | 无 | module 档不支持集合；两档均拒绝 primitive/装箱 |
| key | string | 否 | 类型短名 | '___keys_arr' 保留；isKeyValid 校验 |
| defaultCreator | StorageDefaultCreator&lt;T&gt; | 新建必填 | 无 | instanceof 校验 |
| areaMode | contextConstant.AreaMode | 否 | EL2 | EL1-EL5 |
| enableAutoSave | boolean | 否 | true | false 时仅 save 手动写盘 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | connect 新建 | 创建 + 观测 + 首写盘 | AC-2.1 |
| 2 | 观测值变更 | autoSave 自动写盘 | AC-2.3 |
| 3 | save 手动 | 执行 writer | AC-2.4 |
| 4 | remove | 双删（内存 + 磁盘） | AC-3.5 |
| 5 | 错误发生 | errorCB_ 回调或抛 Error | AC-3.4 |

---

## 兼容性声明

- **已有 API 行为变更:** 否。本特性为已有实现补录，无既有 API 行为变化。
- **配置文件格式变更:** 否。
- **数据存储格式变更:** 否（本特性即持久化格式定义：[className, payload] + V2CollectionCoder 新格式/parseUpdate 旧格式双兼容）。
- **最低支持版本:** 静态范式 API 26.0.0（`interface/sdk-js/api/arkui/stateManagement/storage/persistenceV2.static.d.ets:32` `@since 26.0.0 static`）。动态范式 PersistenceV2 API 12 起（07-02-06 基线对照）。
- **API 版本号策略:** 按静态范式标注。
- **与动态前端（07-02-06）的语义对齐:** connect/globalConnect/autoSave/V2CollectionCoder 语义一致；实现差异——静态侧 StoragePropertyV2 为 tracked-ref（ID 段 + 相位收集），动态侧 PersistenceV2Impl 经 ObserveV2 依赖图；EL1-EL5 两端对齐（动态侧 area 参数）。
- **与 V1 PersistentStorage（07-02-10 Feat-03）的差异:** V2 持久化 class 对象（非键值对）；依赖图自动追踪（非 ref.onChange 订阅）；类型约束两档；重复 connect 抛错（V1 幂等 false）；V2CollectionCoder 保持原型链（V1 JSON 直通/自定义）。
- **configureBackend 后端替换:** 允许注入自定义 IAniStorage（测试/定制通道；默认 AniStorage）。

---

## 架构约束

| 关键约束 | 约束说明 | 影响 AC |
|----------|----------|---------|
| 双档类型矩阵 | module 拒集合；global 允许集合（defaultSubCreators 支撑） | AC-1.1、AC-1.2 |
| tracked-ref 自动追踪 | ID 段 0x30000000 + RenderingPersistentStorage 相位 | AC-2.1、AC-2.2、AC-2.3 |
| 序列化记录形态 | [className, payload]（类型名前缀数组） | AC-3.1 |
| 双格式恢复兼容 | V2CollectionCoder 新格式 + parseUpdate 旧格式 | AC-3.2 |
| 错误双态契约 | notifyOnError 回调优先/未注册抛 Error | AC-3.4 |
| 键数组元数据 | '___keys_arr' 保留键管理（keys/remove 依赖） | AC-1.3、AC-3.5、AC-3.6 |

---

## 非功能性需求

| 类型 | 指标/阈值 | 验证方式 | 证据 |
|------|-----------|----------|------|
| 性能 | 自动写盘帧循环合并（变更→脏集→排空）；keys 惰性加载 | 代码走查 + 单元测试 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/base/observeSingleton.ts:261-265` |
| 内存 | tracked-ref 弱引用注册；observable 值经 BackingValue（与 V2 装饰变量共享值域） | 代码走查 | `persistenceV2.ts:149-175` |
| 可靠性 | 错误逐项处理不中断批量写盘；恢复失败返回 undefined（应用可重建） | 代码走查 | `persistenceV2.ts:941-960` |
| 安全 | AreaMode EL1-EL5 分区透传（加密级别由原生侧保证） | 代码走查 | `persistenceV2.ts:733-751` |
| 可测试性 | backendUpdateCountForTesting 计数 + instanceReset/instanceExists 测试助手 + uiplugin 双用例 | 单元测试 | `persistenceV2.ts:375`、`:397-405` |

---

## 多设备适配声明

| 设备类型 | 行为差异 | 规格/约束 | 验证方式 | 证据 |
|----------|----------|-----------|----------|------|
| 手机 | 基准形态 | 持久化语义与设备形态无关 | 公共用例 | 无 |
| 平板 | 无行为差异 | 与手机共用同一链路与契约 | 公共用例 | 无 |
| 折叠屏 | 无行为差异 | 持久化行为不随折叠态变化 | 公共用例 | 无 |

---

## 全局特性影响

| 特性 | 适用？ | 结论 | 关联场景 |
|------|--------|------|----------|
| 无障碍 | 否 | 持久化不直接参与无障碍树构建 | N/A |
| 大字体 | 否 | 持久化语义与字体缩放无关 | N/A |
| 深色模式 | 否 | 持久化语义与深浅色模式无关 | N/A |
| 多窗口/分屏 | 否 | 应用级持久化 | N/A |
| 多用户 | 否 | EL 分区由原生侧管理 | N/A |
| 版本升级 | 是 | 自 API 26.0.0 提供；新旧序列化格式双兼容 | AC-3.2 |
| 生态兼容 | 是 | 与动态前端 PersistenceV2 语义对齐；V1→V2 迁移指引（键值→对象模型） | 全局 |

---

## Spec 自审清单

- [x] 全文未出现任何占位符标记
- [x] 所有 AC 使用 WHEN/THEN 格式，可独立测试
- [x] 范围边界明确（PersistenceV2/V2CollectionCoder 归本特性；AppStorageV2 归 Feat-01；V1 持久化归 07-02-10 Feat-03；AniStorage 原生桥细节归 Feat-03 同源引用）
- [x] 无语义模糊表述
- [x] AC 与规则表交叉一致（每个 AC 至少关联一条规则，每条规则至少关联一个 AC）
- [x] 规则表每条通过 5 项质量检查

---

## context-references

```yaml
context-queries:
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "arkoala PersistenceV2 PersistenceV2Impl globalConnect module global entriesMap AreaMode keys_arr"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "StoragePropertyV2 tracked ref MIN_PERSISTENCE_ID RenderingPersistentStorage onChangeObserved writeAllChangedToDisk autoSave"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "V2CollectionCoder stringify parse restoreTo isNewFormat classNameToCreator prototype chain"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "PersistenceV2 notifyOnError errorHelper Quota Serialization Unknown reason error callback"
```

**关键文档：**

- `interface/sdk-js/api/arkui/stateManagement/storage/persistenceV2.static.d.ets:32-220`：公共契约。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistenceV2.ts`：全量实现。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/v2CollectionCoder.ts:1085-1120`：V2CollectionCoder API。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginPersistentStorageV2.ts`：回归用例。
