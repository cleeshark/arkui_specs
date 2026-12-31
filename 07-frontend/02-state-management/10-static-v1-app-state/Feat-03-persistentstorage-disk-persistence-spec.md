# 特性规格

> Func-07-02-10-Feat-03 PersistentStorage 磁盘持久化：固化静态前端 V1 PersistentStorage 的行为契约——persistProp 四路分支（已持久化 false / 存量属性持久化 / 磁盘读取回填 / 默认值创建）、简单类型/枚举 JSON 直通与对象类型 toJson/fromJson 自定义序列化（缺失 toJson 警告 + stringify 兜底）、`TypedMap` 类型化键表（类型不匹配拒绝）、`AniStorage` ANI 原生桥（`ArkUIAniModule._PersistentStorage_*` 五方法 + AreaMode EL1-EL5 加密级别）、写盘回调经 `AppStorage.ref().onChange` 订阅、deleteProp/keys 管理。

## 概述

| 属性 | 值 |
|------|-----|
| 特性名称 | PersistentStorage 磁盘持久化 |
| 特性编号 | Func-07-02-10-Feat-03 |
| 所属 Epic | 无（已有实现补录） |
| 优先级 | P1 |
| 目标版本 | 静态范式 API 23 起（`@since 23 static`，以 SDK 契约为准） |
| SIG 归属 | ArkUI SIG |
| 状态 | Baselined |
| 复杂度 | 标准 |

PersistentStorage 将 AppStorage 指定属性的值持久化到磁盘：静态侧为**类静态方法门面**（懒加载单例 `getOrCreate`），磁盘读写经 `AniStorage` 桥调用 ANI 原生模块（`ArkUIAniModule._PersistentStorage_Get/Set/Has/Delete/Clear`，支持 EL1-EL5 加密级别）。类型化键表 `TypedMap`（key → Class + IStorageProperty）保证同 key 类型一致；简单类型（int/long/float/double/number/string/boolean）与枚举走 JSON 直通，对象类型须提供 toJson/fromJson。实现位于 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts:153-433`；SDK 声明 `interface/sdk-js/api/arkui/stateManagement/storage/persistentStorage.static.d.ets:27-110`。

---

## 本次变更范围（Delta）

本规格为已有实现补录：将已合入主线的静态 PersistentStorage 行为固化为可追溯的验收规格。

| 类型 | 内容 | 说明 |
|------|------|------|
| ADDED | PersistentStorage 公共声明（persistProp/persistProps/deleteProp/keys） | `@since 23 static`，见 `interface/sdk-js/api/arkui/stateManagement/storage/persistentStorage.static.d.ets:27-110`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts:153-320` |
| ADDED | persistProp 四路分支 | 已持久化 false / 存量持久化 / 磁盘回填 / 默认创建，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts:222-280` |
| ADDED | 简单类型/对象类型序列化矩阵 | simpleTypeSet + BaseEnum JSON 直通；toJson/fromJson 自定义；缺失警告兜底，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts:157-165`、`:218-232`、`:400-428` |
| ADDED | AniStorage 原生桥与 AreaMode | `ArkUIAniModule._PersistentStorage_*` 五方法 + EL1-EL5，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts:22-145` |
| ADDED | TypedMap 类型化与写盘回调 | key→Class 类型校验 + onChange 订阅写盘，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts:68-106`、`:393-432` |

---

## 输入文档

| 序号 | 文档 | 来源 | 关键内容 |
|------|------|------|----------|
| 1 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/storage/persistentStorage.static.d.ets:27-110` | 类与方法契约、ToJSONType/FromJSONType/PersistPropsOptions（@since 23 static） |
| 2 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts` | 全量实现 |
| 3 | 原生桥 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/ani/native/stateMgmt/stateMgmt_module.cpp` | PersistentStorage_{Get,Set,Has,Clear,Delete} 原生方法 |
| 4 | 单元测试 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginPersistentStorageV2.ts` | 持久化行为回归（V2 侧同构佐证） |
| 5 | 知识库 | `docs/kb/frontend/state_management/static-storage.md` | 持久化路由与三分支锚点 |

---

## 用户故事

### US-1: persistProp 四路分支

**作为** 应用开发者
**我想要** persistProp 对「已持久化/存量/磁盘/默认」四种初始状态的判定确定
**以便** 应用重启后状态正确恢复且重复声明幂等

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-1.1 | WHEN persistProp(key, …) 且 TypedMap 已有该 key（同类型） THEN 记录日志并返回 false（已持久化幂等拒绝）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts:234-239`） | 边界 |
| AC-1.2 | WHEN persistProp(key, …) 且 AppStorage 已有该 key（未持久化） THEN 直接 `__startToPersistStorageProperty`（注册写盘回调），返回其结果；存量值即首个落盘值（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts:241-248`） | 正常 |
| AC-1.3 | WHEN persistProp(key, defaultValue, …) 且 AppStorage 无 key 且磁盘有值 THEN `__readFromDiskSetAndPersist` 按序列化矩阵回填 AppStorage 并开始持久化，返回 true；磁盘无值转默认创建分支（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts:250-262`、`:335-389`） | 正常 |
| AC-1.4 | WHEN persistProp(key, defaultValue, …) 且两侧均无值 THEN `__createNewAndPersist`：setOrCreate(defaultValue) 后开始持久化（默认值即刻写盘），返回 true；创建失败 false（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts:264-275`、`:324-330`） | 正常 |
| AC-1.5 | WHEN persistProp 任意分支抛出异常（磁盘/序列化错误） THEN catch 后 console.log 记录并返回 false（不向上抛出）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts:276-279`） | 异常 |
| AC-1.6 | WHEN persistProps(properties) 批量调用 THEN 逐项转发 persistProp（单项失败不影响其余项）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts:212-216`） | 正常 |

### US-2: 序列化矩阵

**作为** 应用开发者
**我想要** 简单类型、枚举与对象类型的读写盘序列化行为确定
**以便** 持久化数据类型安全且复杂类型可控

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-2.1 | WHEN 值类型为简单类型集（int/long/float/double/number/string/boolean）或 BaseEnum 且未提供 toJson/fromJson THEN 判定 isSimpleType=true：写盘 `JSON.stringify(newValue)` 直通、读盘 `JSON.parse<T>(jsonString, ttype)` 类型化解析（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts:157-165`、`:218-232`、`:350-358`、`:406-408`） | 正常 |
| AC-2.2 | WHEN 提供了 fromJson THEN 读盘走 `JSON.parseJsonElement` → fromJson 转换回填（自定义反序列化）；提供了 toJson THEN 写盘走 toJson → stringifyJsonElement（自定义序列化）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts:359-373`、`:410-418`） | 正常 |
| AC-2.3 | WHEN 对象类型既非简单类型/枚举又未提供 toJson/fromJson THEN 读盘走 `JSON.parseUpdate`（与 defaultValue 合并容错）；写盘记录警告 'requires toJson functions to be defined' 后以 JSON.stringify 兜底（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts:374-380`、`:410-414`） | 边界 |
| AC-2.4 | WHEN TypedMap.add 收到与既有 key 类型不一致的 Class THEN 返回 false 拒绝（同 key 类型不可变）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts:72-82`） | 边界 |
| AC-2.5 | WHEN 磁盘读取/写盘序列化抛 JsonError 或其他异常 THEN console.log 记录后该次操作返回 false（不中断进程）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts:381-388`、`:421-427`） | 异常 |

### US-3: 写盘回调与删除管理

**作为** 应用开发者
**我想要** 属性变更自动写盘与 deleteProp/keys 管理行为确定
**以便** 持久化状态与内存状态一致且可停止持久化

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-3.1 | WHEN `__startToPersistStorageProperty` 执行 THEN 经 `AppStorage.ref(key)` 取 AbstractProperty 并 `onChange(writeToDiskOnChange)` 注册写盘回调（回调内校验 key 一致性——不匹配仅记日志）；TypedMap 登记 key→(Class, ref)（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts:393-432`） | 正常 |
| AC-3.2 | WHEN 持久化属性在 AppStorage 中的值变更 THEN 写盘回调按序列化矩阵写盘（isSimpleType && 无 toJson 走直通；否则 toJson/兜底路径）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts:400-428`） | 正常 |
| AC-3.3 | WHEN deleteProp(key) 调用 THEN 删除 AniStorage 磁盘条目 + TypedMap 条目（并解除 AppStorage 订阅注册——`__unregister` 经 `AppStorage.__getStoragePropUnsafe`）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts:290-299`、`:92-101`） | 正常 |
| AC-3.4 | WHEN keys() 查询 THEN 返回 TypedMap 登记的持久化键集合（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts:314-320`） | 正常 |
| AC-3.5 | WHEN AniStorage 读写携带 areaMode（EL1-EL5） THEN 经 `areaModeToInt` 映射（undefined → -1 由原生侧按默认；EL1~EL5 → 0~4）透传原生桥（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts:108-145`） | 边界 |

---

## 验收追溯

| AC编号 | 关联规则 | 关联 Task | 验证方式 | 证据 |
|--------|----------|----------|----------|------|
| AC-1.1 | R-1 | 已有实现补录 | 单元测试（幂等拒绝） | 见验证映射 VM-1 |
| AC-1.2 | R-2 | 已有实现补录 | 单元测试 | 见验证映射 VM-1 |
| AC-1.3 | R-3 | 已有实现补录 | 单元测试（磁盘回填） | 见验证映射 VM-1 |
| AC-1.4 | R-4 | 已有实现补录 | 单元测试（默认创建） | 见验证映射 VM-1 |
| AC-1.5 | R-5 | 已有实现补录 | 单元测试（异常吞掉） | 见验证映射 VM-1 |
| AC-1.6 | R-6 | 已有实现补录 | 单元测试 | 见验证映射 VM-1 |
| AC-2.1 | R-7 | 已有实现补录 | 单元测试（简单类型） | 见验证映射 VM-2 |
| AC-2.2 | R-8 | 已有实现补录 | 单元测试（自定义序列化） | 见验证映射 VM-2 |
| AC-2.3 | R-9 | 已有实现补录 | 代码走查（兜底路径） | 见验证映射 VM-2 |
| AC-2.4 | R-10 | 已有实现补录 | 单元测试（类型拒绝） | 见验证映射 VM-2 |
| AC-2.5 | R-11 | 已有实现补录 | 单元测试（异常路径） | 见验证映射 VM-2 |
| AC-3.1 | R-12 | 已有实现补录 | 代码走查 + 单元测试 | 见验证映射 VM-3 |
| AC-3.2 | R-12 | 已有实现补录 | 单元测试（写盘触发） | 见验证映射 VM-3 |
| AC-3.3 | R-13 | 已有实现补录 | 单元测试 | 见验证映射 VM-3 |
| AC-3.4 | R-14 | 已有实现补录 | 单元测试 | 见验证映射 VM-3 |
| AC-3.5 | R-15 | 已有实现补录 | 代码走查 | 见验证映射 VM-4 |

---

## 规则定义

> 类型标签：**行为**（正常路径下的系统行为）、**边界**（输入/状态的临界点）、**异常**（非法输入或异常状态的处理）、**恢复**（系统异常后的恢复策略）。

| 规则ID | 类型 | 触发条件 | 预期行为 | 边界/约束 | 关联AC |
|--------|------|----------|----------|-----------|--------|
| R-1 | 边界 | TypedMap 已有同 key（persistProp） | 日志 'persistedAlready' + 返回 false（幂等拒绝）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts:234-239`） | 类型不匹配同样查不到（TypedMap.get 要求 expectedTtype 一致） | AC-1.1 |
| R-2 | 行为 | AppStorage 已有 key | __startToPersistStorageProperty 注册写盘回调（存量值为首个落盘值）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts:241-248`） | AppStorage.ref 失败返回 false（:394-397） | AC-1.2 |
| R-3 | 行为 | 磁盘有值（AppStorage 无 key） | __readFromDiskSetAndPersist 按序列化矩阵回填 + 开始持久化；磁盘无值 false 转默认分支（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts:335-389`） | 解析失败返回 false（转默认创建） | AC-1.3 |
| R-4 | 行为 | 两侧均无值 | __createNewAndPersist：setOrCreate(defaultValue) + 开始持久化（默认值即刻写盘）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts:324-330`） | setOrCreate 失败返回 false | AC-1.4 |
| R-5 | 异常 | persistProp 任意分支异常 | catch + console.log + 返回 false（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts:276-279`） | 无错误码通道 | AC-1.5 |
| R-6 | 行为 | persistProps 批量 | 逐项转发 persistProp（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts:212-216`） | 单项失败不中断 | AC-1.6 |
| R-7 | 行为 | 简单类型/枚举且无自定义函数 | isSimpleType=true：写盘 JSON.stringify 直通、读盘 JSON.parse&lt;T&gt;(json, ttype) 类型化（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts:157-165`、`:218-232`） | simpleTypeSet 七类型 + BaseEnum 判定（:230） | AC-2.1 |
| R-8 | 行为 | 提供 toJson/fromJson | 读盘 parseJsonElement → fromJson；写盘 toJson → stringifyJsonElement（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts:359-373`、`:415-418`） | 简单类型路径显式跳过自定义函数（:257-258） | AC-2.2 |
| R-9 | 边界 | 对象类型无任何自定义函数 | 读盘 JSON.parseUpdate（与 defaultValue 合并容错）；写盘警告 + stringify 兜底（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts:374-380`、`:410-414`） | 警告消息 'requires toJson functions to be defined' | AC-2.3 |
| R-10 | 边界 | TypedMap.add 类型冲突 | 返回 false 拒绝登记（key→Class 类型不可变）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts:72-82`） | get(key, expectedTtype) 类型不匹配返回 undefined | AC-2.4 |
| R-11 | 异常 | 磁盘读取/写盘序列化异常 | console.log 记录（JsonError 细分消息）+ 本次操作 false（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts:381-388`、`:421-427`） | 不中断进程与后续写盘 | AC-2.5 |
| R-12 | 行为 | 持久化建立与写盘触发 | AppStorage.ref(key).onChange(writeToDiskOnChange)；回调内 key 一致性校验（不匹配仅记日志）；按序列化矩阵写盘（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts:393-432`） | ref 计入 AppStorage refCount（delete 保护联动，Feat-02） | AC-3.1、AC-3.2 |
| R-13 | 行为 | deleteProp(key) | AniStorage 删除磁盘条目 + TypedMap.delete（解除 AppStorage 订阅注册）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts:290-299`、`:92-101`） | 停止持久化但 AppStorage 属性保留（值为最后内存值） | AC-3.3 |
| R-14 | 行为 | keys() | 返回 TypedMap 持久化键集合（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts:314-320`） | 与 AppStorage.keys()（全量）区分 | AC-3.4 |
| R-15 | 边界 | AniStorage 携带 areaMode | areaModeToInt 映射（undefined→-1；EL1~EL5→0~4）透传原生桥（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts:126-145`） | AreaMode 枚举定义 :22-28；原生侧语义归 NDK 域 | AC-3.5 |

---

## 验证映射

| 编号 | 对应规格项 | 验证方式 | 验证重点 |
|------|------------|----------|----------|
| VM-1 | R-1、R-2、R-3、R-4、R-5、R-6 / AC-1.1、AC-1.2、AC-1.3、AC-1.4、AC-1.5、AC-1.6 | 单元测试（Panda SDK） | 四路分支与幂等/异常矩阵（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginPersistentStorageV2simple.ts` 前置依赖路径佐证；V1 专项用例规划于 TASK-02），经 `tests/Makefile:143-163` 运行 |
| VM-2 | R-7、R-8、R-9、R-10、R-11 / AC-2.1、AC-2.2、AC-2.3、AC-2.4、AC-2.5 | 单元测试 + 代码走查 | 序列化矩阵三分支（`persistentStorage.ts:335-428`）；类型拒绝（TypedMap :72-82） |
| VM-3 | R-12、R-13、R-14 / AC-3.1、AC-3.2、AC-3.3、AC-3.4 | 单元测试 + 代码走查 | 写盘回调注册与触发（:393-432）；deleteProp 双删（:290-299） |
| VM-4 | R-15 / AC-3.5 | 代码走查 | `persistentStorage.ts:108-145` AniStorage 桥与 areaModeToInt；原生方法 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/ani/native/stateMgmt/stateMgmt_module.cpp` |

---

## API 变更分析

### 新增 API

| API 名称 | 开放范围 | 入参概要 | 返回值 | 错误码范围 | 功能描述 | 关联 AC |
|----------|----------|----------|--------|------------|----------|---------|
| `class PersistentStorage`（persistProp/persistProps/deleteProp/keys 静态方法） | Public（ArkTS 类契约，@kit ArkUI） | 见方法签名 | boolean/void/Array&lt;string&gt; | N/A | AppStorage 属性磁盘持久化（@since 23 static，`interface/sdk-js/api/arkui/stateManagement/storage/persistentStorage.static.d.ets:27-110`） | AC-1.1、AC-1.2、AC-1.3、AC-1.4、AC-1.5、AC-1.6、AC-2.1、AC-2.2、AC-2.3、AC-2.4、AC-2.5、AC-3.1、AC-3.2、AC-3.3、AC-3.4 |
| `type ToJSONType<T>` / `type FromJSONType<T>` | Public（ArkTS 类型契约） | 序列化/反序列化函数 | JsonElement/T | N/A | 自定义序列化函数类型（@since 23 static，`persistentStorage.static.d.ets:88-90`） | AC-2.2 |
| `interface PersistPropsOptions<T>` | Public（ArkTS 接口契约） | key/defaultValue/toJson?/fromJson? | — | N/A | 批量持久化选项（@since 23 static） | AC-1.6 |
| `enum AreaMode`（EL1~EL5） | Public（ArkTS 枚举契约） | — | — | N/A | 加密级别（`persistentStorage.ts:22-28`；SDK 契约以 d.ets 为准） | AC-3.5 |

> `AniStorage`/`TypedMap`/`IAniStorage`/`__readFromDiskSetAndPersist` 等内部方法为仓内运行时契约（公共 SDK 未声明）。

### 变更/废弃 API

| API 名称 | 变更类型 | 影响场景 | 迁移指引 | 关联 AC |
|----------|----------|----------|----------|---------|
| 无 | 无 | 本特性为已有实现补录，未变更或废弃既有 API | N/A | N/A |

---

## 接口规格

### 接口定义

**[ArkTS 类] PersistentStorage（静态门面）**

| 属性 | 值 |
|------|-----|
| 函数签名 | `export declare class PersistentStorage { static persistProp<T>(key: string, defaultValue: T, toJson?: ToJSONType<T>, fromJson?: FromJSONType<T>): boolean; static persistProps(properties: PersistPropsOptions<Any>[]): void; static deleteProp(key: string): void; static keys(): Array<string>; }` |
| 返回值 | boolean（persistProp 是否成功）/ void / Array&lt;string&gt; |
| 开放范围 | Public（ArkTS 契约，@kit ArkUI；声明见 `interface/sdk-js/api/arkui/stateManagement/storage/persistentStorage.static.d.ets:27-110`） |
| 错误码 | N/A（失败以 false 表达；异常内部吞掉） |
| 关联 AC | AC-1.1、AC-1.2、AC-1.3、AC-1.4、AC-1.5、AC-1.6、AC-3.3、AC-3.4 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| key | string | 是 | 无 | 同 key 类型不可变（TypedMap 校验） |
| defaultValue | T | 是 | 无 | 四路分支的默认值（磁盘/存量存在时忽略） |
| toJson/fromJson | ToJSONType/FromJSONType | 否 | 无 | 对象类型建议必填（缺失走兜底） |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | 已持久化重复声明 | false 幂等拒绝 | AC-1.1 |
| 2 | AppStorage 存量 | 存量值开始持久化 | AC-1.2 |
| 3 | 磁盘有值 | 回填 AppStorage + 持久化 | AC-1.3 |
| 4 | 两侧均无 | 默认值创建 + 即刻写盘 | AC-1.4 |
| 5 | 属性值变更 | 自动写盘（序列化矩阵） | AC-3.2 |
| 6 | deleteProp | 磁盘 + TypedMap 删除 | AC-3.3 |

---

## 兼容性声明

- **已有 API 行为变更:** 否。本特性为已有实现补录，无既有 API 行为变化。
- **配置文件格式变更:** 否。
- **数据存储格式变更:** 否（本特性即持久化格式定义：简单类型 JSON 直通/对象类型 toJson）。
- **最低支持版本:** 静态范式 API 23（`interface/sdk-js/api/arkui/stateManagement/storage/persistentStorage.static.d.ets:27` `@since 23 static`）。动态范式 PersistentStorage API 9 起（07-02-03 基线对照）。
- **API 版本号策略:** 按 SDK 契约标注；仓内注释 @since 20 为镜像滞后（以 SDK 为准）。
- **与动态前端（07-02-03）的语义对齐:** persistProp 分支语义与订阅写盘机制一致；实现差异——静态侧磁盘 IO 经 ANI 原生桥（ArkUIAniModule._PersistentStorage_*）与 TypedMap 类型化，动态侧经 napi 持久化后端；AreaMode 加密级别为静态侧显式参数（动态侧经 API 12 的 area 参数对齐）。
- **V2 对照:** PersistenceV2（connect/globalConnect/V2CollectionCoder/自动追踪）归 07-02-13；本域为 V1 键值持久化（key→单值）。

---

## 架构约束

| 关键约束 | 约束说明 | 影响 AC |
|----------|----------|---------|
| 门面 + 懒单例 | 类静态方法 + getOrCreate 懒加载（首次 persistProp 触发） | AC-1.1 |
| AppStorage 寄生 | 持久化属性寄生于 AppStorage（ref 订阅 + setOrCreate 回填） | AC-1.2、AC-1.3、AC-1.4、AC-3.1 |
| 类型不可变 | TypedMap key→Class 锁定 | AC-2.4 |
| 序列化三分支 | 简单直通 / 自定义函数 / 兜底 | AC-2.1、AC-2.2、AC-2.3 |
| ANI 桥边界 | 磁盘 IO 全部经原生桥（原生侧行为归 NDK/引擎域） | AC-3.5 |
| 异常不外抛 | 全部 catch + 日志 + false | AC-1.5、AC-2.5 |

---

## 非功能性需求

| 类型 | 指标/阈值 | 验证方式 | 证据 |
|------|-----------|----------|------|
| 性能 | 写盘仅值变更触发（onChange）；读取仅首次回填 | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts:393-432` |
| 可靠性 | 序列化异常不中断（false 返回）；解析失败转默认创建分支 | 代码走查 | `persistentStorage.ts:381-389` |
| 安全 | AreaMode EL1-EL5 加密级别透传原生侧 | 代码走查 | `persistentStorage.ts:22-28`、`:126-145` |
| 可观测性 | 全部异常路径 console.log（'JSON parsing error'/'Unexpected error' 等） | 代码走查 | `persistentStorage.ts:382-387`、`:421-426` |
| 可测试性 | uiplugin 持久化系列用例（Panda SDK 链路） | 单元测试 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/tests/uipluginPersistentStorageV2.ts` |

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
| 大字体 | 间接 | fontScale 可被应用持久化（键值无语义约束） | N/A |
| 深色模式 | 间接 | colorMode 可被应用持久化 | N/A |
| 多窗口/分屏 | 否 | 应用级持久化（窗口无关） | N/A |
| 多用户 | 否 | 应用进程内持久化（用户隔离由原生侧 EL 分区保证） | N/A |
| 版本升级 | 是 | 自 API 23 提供；序列化格式变更需 toJson/fromJson 自管理 | AC-2.2 |
| 生态兼容 | 是 | 与动态前端持久化语义对齐（磁盘后端可能不同实例——混用时以一侧为准的约束记入风险表） | 全局 |

---

## Spec 自审清单

- [x] 全文未出现任何占位符标记
- [x] 所有 AC 使用 WHEN/THEN 格式，可独立测试
- [x] 范围边界明确（V1 键值持久化归本特性；PersistenceV2/V2CollectionCoder 归 07-02-13；AppStorage 基座归 Feat-02）
- [x] 无语义模糊表述
- [x] AC 与规则表交叉一致（每个 AC 至少关联一条规则，每条规则至少关联一个 AC）
- [x] 规则表每条通过 5 项质量检查

---

## context-references

```yaml
context-queries:
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "arkoala PersistentStorage persistPropInternal three cases readFromDisk createNew AniStorage"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "TypedMap key2Type key2Value AppStorage ref onChange writeToDisk simple type enum toJson"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "ArkUIAniModule _PersistentStorage_Get Set Has Delete Clear AreaMode EL1 EL5 areaModeToInt"
```

**关键文档：**

- `interface/sdk-js/api/arkui/stateManagement/storage/persistentStorage.static.d.ets:27-110`：公共契约。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/persistentStorage.ts`：全量实现。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/ani/native/stateMgmt/stateMgmt_module.cpp`：ANI 原生桥。
