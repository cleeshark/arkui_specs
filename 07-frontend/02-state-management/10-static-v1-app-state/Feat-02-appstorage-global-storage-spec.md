# 特性规格

> Func-07-02-10-Feat-02 AppStorage 全局存储：固化静态前端 V1 AppStorage 的行为契约——**const 单例形态**（`export const AppStorage: LocalStorage = new InteropAppStorage()`，全部 API 继承 LocalStorage）、应用级全局唯一生命周期、跨前端双存储语义（静态 repoAllTypes 优先、动态侧 interopStorage_ 懒映射兜底：`getStoragePropertyFromDynamic` 惰性建立静态 StorageProperty 镜像 + `_setInteropValueForStaticState`/`_notifyInteropFireChange` 双向闭包）、`bindStaticAppStorage` 启动期注册 13 个互操作回调。完整跨前端桥接契约归 07-02-14。

## 概述

| 属性 | 值 |
|------|-----|
| 特性名称 | AppStorage 全局存储 |
| 特性编号 | Func-07-02-10-Feat-02 |
| 所属 Epic | 无（已有实现补录） |
| 优先级 | P0 |
| 目标版本 | 静态范式 API 23 起（`@since 23 static`，以 SDK 契约为准） |
| SIG 归属 | ArkUI SIG |
| 状态 | Baselined |
| 复杂度 | 标准 |

AppStorage 是应用级全局单例存储：与 App 同生命周期、全应用可见。静态侧实现为**导出常量**而非类静态门面——`AppStorage = new InteropAppStorage()`（`storage/appStorage.ts:25`），`InteropAppStorage extends LocalStorage` 且其内部 store_ 为 `InteropAppStorageBase`（构造期即与动态前端绑定）。所有读写 API 在静态 Map 未命中时懒查动态侧存储并建立静态镜像（双向通知闭包互绑），实现动态/静态前端对 AppStorage 的双向可见。SDK 声明 `interface/sdk-js/api/arkui/stateManagement/storage/appStorage.static.d.ets:32`。

---

## 本次变更范围（Delta）

本规格为已有实现补录：将已合入主线的静态 AppStorage 行为固化为可追溯的验收规格。

| 类型 | 内容 | 说明 |
|------|------|------|
| ADDED | AppStorage const 单例公共声明 | `@since 23 static`，见 `interface/sdk-js/api/arkui/stateManagement/storage/appStorage.static.d.ets:30-32`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/appStorage.ts:25` |
| ADDED | InteropAppStorage/InteropAppStorageBase 跨前端绑定 | 构造期 `bindStaticAppStorage` 注册 13 个回调，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:626-705` |
| ADDED | 双存储读写语义 | 全部 API 静态优先 + 动态侧懒映射兜底（镜像建立与双向闭包），见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:221-566`、`:191-218` |

---

## 输入文档

| 序号 | 文档 | 来源 | 关键内容 |
|------|------|------|----------|
| 1 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/storage/appStorage.static.d.ets:30-32` | `export declare const AppStorage: LocalStorage`（@since 23 static） |
| 2 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/appStorage.ts` | const 单例定义与类文档 |
| 3 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:26-218` | 互操作设计注释（双存储互镜像协议）、getStoragePropertyForDynamic/FromDynamic |
| 4 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:221-566` | 全部 API 的双路径覆写 |
| 5 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:626-705` | InteropAppStorageBase/InteropAppStorage |
| 6 | 知识库 | `docs/kb/frontend/state_management/static-storage.md` | 存储体系路由与互操作锚点 |

---

## 用户故事

### US-1: 全局单例访问

**作为** 应用开发者
**我想要** AppStorage 以全局常量形态提供且 API 与 LocalStorage 完全一致
**以便** 无需获取实例即可全应用读写共享状态

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-1.1 | WHEN 应用引用 AppStorage THEN 拿到唯一 `InteropAppStorage` 实例（`export const AppStorage: LocalStorage = new InteropAppStorage()`，导出即构造、与 App 同生命周期、无二次构造路径）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/appStorage.ts:25`） | 正常 |
| AC-1.2 | WHEN 经 AppStorage 调用任一 LocalStorage API（has/keys/size/get/set/setOrCreate/ref/setAndRef/delete/clear 等） THEN 方法集与语义与 Feat-01 规格完全一致（继承 LocalStorage 门面），仅存储基座换为 InteropAppStorageBase（跨前端双路径，见 US-2）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:700-705`） | 正常 |
| AC-1.3 | WHEN AppStorage 构造 THEN `InteropAppStorageBase` 构造器立即执行 `BindDynamicStorage()`（经全局 `bindStaticAppStorage` 函数向动态侧注册互操作回调——静态侧访问器装配）；动态侧函数缺失时 console.log 警告并降级为纯静态存储（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:626-639`） | 边界 |

### US-2: 跨前端双存储语义

**作为** 混合动态/静态组件的应用开发者
**我想要** 动态前端与静态前端对 AppStorage 同一 key 的读写互相可见
**以便** 混用两种范式的组件共享应用状态

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-2.1 | WHEN 静态侧 `has(key)/size()/keys()` 查询 THEN 静态 Map 命中即真；未命中查询 interopStorage_ 懒映射（动态侧注册的 key 集合）；keys/size 为两侧并集（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:221-268`） | 正常 |
| AC-2.2 | WHEN 静态侧 `get(key)/ref(key)` 未命中静态 Map 且 interopStorage_ 有该 key THEN 经 `getStoragePropertyFromDynamic(key)` 惰性建立静态镜像 StorageProperty（从动态 ObservedPropertyPU 的 `getUnmonitored` 取原始值 + makeV1Observed 包装），并在动态对象上安装 `_setInteropValueForStaticState`/`_notifyInteropFireChange` 闭包、在静态镜像上安装 setProxyValue/addWatch(notifyProxy) —— 双向变更互传（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:280-324`、`:191-218`） | 正常 |
| AC-2.3 | WHEN 静态侧 `set(key)/setOrCreate(key)` 且 key 属于动态侧 THEN 值写入静态镜像并经 setProxyValue 闭包同步到动态 ObservedPropertyPU（动态侧 set 全链生效）；两侧均未存在时 setOrCreate 在静态侧创建（动态侧经 addKeyFunc 回调感知新 key）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:366-417`） | 正常 |
| AC-2.4 | WHEN 静态侧 `delete(key)/clear()` 调用 THEN delete 先走静态删除，未命中且动态侧有 key 时经 `removeDynamicValue_` 闭包删除动态侧值并清理懒映射；clear 要求两侧 check 通过后双清（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:532-566`） | 正常 |
| AC-2.5 | WHEN 动态侧读取静态侧创建的 key THEN 动态侧经注册的 `getValue` 回调取得 `getStoragePropertyForDynamic(key)`：为静态 StorageProperty 惰性创建动态 ObservedPropertyPU 代理（经全局 `createStateVariable`，setProxy/setProxyValue 安装）——静态值变更经代理同步给动态订阅者（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:164-188`） | 正常 |
| AC-2.6 | WHEN 动态侧尚未注册（纯静态启动早期或 bindStaticAppStorage 缺失） THEN `getDynamicValue_/removeDynamicValue_` 等闭包保持 'not implement' 抛错默认值——但静态侧 API 因 interopStorage_ 为空而不会触达动态路径，行为退化为纯静态存储（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:64-75`、`localStorage.ts` 未覆写路径） | 边界 |

---

## 验收追溯

| AC编号 | 关联规则 | 关联 Task | 验证方式 | 证据 |
|--------|----------|----------|----------|------|
| AC-1.1 | R-1 | 已有实现补录 | SDK 声明走查 | 见验证映射 VM-1 |
| AC-1.2 | R-2 | 已有实现补录 | 代码走查 + 单元测试 | 见验证映射 VM-1 |
| AC-1.3 | R-3 | 已有实现补录 | 代码走查 | 见验证映射 VM-2 |
| AC-2.1 | R-4 | 已有实现补录 | 代码走查 | 见验证映射 VM-3 |
| AC-2.2 | R-5 | 已有实现补录 | 代码走查 + 互操作桩测试 | 见验证映射 VM-3 |
| AC-2.3 | R-6 | 已有实现补录 | 代码走查 | 见验证映射 VM-3 |
| AC-2.4 | R-7 | 已有实现补录 | 代码走查 | 见验证映射 VM-3 |
| AC-2.5 | R-8 | 已有实现补录 | 代码走查 | 见验证映射 VM-4 |
| AC-2.6 | R-9 | 已有实现补录 | 代码走查 | 见验证映射 VM-2 |

---

## 规则定义

> 类型标签：**行为**（正常路径下的系统行为）、**边界**（输入/状态的临界点）、**异常**（非法输入或异常状态的处理）、**恢复**（系统异常后的恢复策略）。

| 规则ID | 类型 | 触发条件 | 预期行为 | 边界/约束 | 关联AC |
|--------|------|----------|----------|-----------|--------|
| R-1 | 行为 | 应用引用 AppStorage | 模块加载即构造唯一 InteropAppStorage 实例（const 导出，与 App 同生命周期）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/appStorage.ts:25`） | 无 getInstance/reset 等重建 API | AC-1.1 |
| R-2 | 行为 | AppStorage API 调用 | 方法集与语义继承 LocalStorage（Feat-01 规格基线）；存储基座为 InteropAppStorageBase（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:700-705`） | 订阅保护删除/键类型固定等约束同样适用 | AC-1.2 |
| R-3 | 边界 | AppStorage 构造期绑定 | BindDynamicStorage 经全局 bindStaticAppStorage 装配静态侧访问器；函数缺失 console.log 警告降级纯静态（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:626-639`） | 13 个回调：getValue/removeValue/getSize/getKeys/addKeyFunc/removeKeyFunc/clearKeyFunc/checkClearKeyFunc + 4 个 setXxxValueFunc（:683-696） | AC-1.3 |
| R-4 | 行为 | has/keys/size 查询 | 静态优先 + interopStorage_ 懒映射兜底；keys/size 为两侧并集（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:221-268`） | interopStorage_ 由动态侧 addKeyFunc/removeKeyFunc 维护 key 集合（value 惰性） | AC-2.1 |
| R-5 | 行为 | 静态读动态 key | getStoragePropertyFromDynamic 惰性建镜像：动态 getUnmonitored 取值 + makeV1Observed 包装建 StorageProperty；动态对象装 _setInteropValueForStaticState/_notifyInteropFireChange，静态镜像装 setProxyValue/addWatch(notifyProxy)（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:191-218`、`:280-324`） | 双向闭包互绑保证双向可见（设计注释 :26-39） | AC-2.2 |
| R-6 | 行为 | 静态写动态 key | 值写静态镜像（set 全链）经 setProxyValue 闭包同步动态侧；两侧均未存在时静态创建（动态经 addKeyFunc 感知）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:366-417`） | set 未存在且无动态 key 返回 false（不创建） | AC-2.3 |
| R-7 | 行为 | 静态删动态 key | delete 静态优先；动态 key 经 removeDynamicValue_ 删除并清懒映射；clear 双侧 check 后双清（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:532-566`） | 订阅保护（Feat-01 R-9）在静态侧同样生效 | AC-2.4 |
| R-8 | 行为 | 动态读静态 key | getStoragePropertyForDynamic 为静态 StorageProperty 惰性创建动态代理（createStateVariable 全局函数 + setProxy/setProxyValue 安装）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:164-188`） | 代理 unwrap 返回给动态侧；静态 set 经 setProxyValue 驱动代理 set | AC-2.5 |
| R-9 | 边界 | 动态侧未注册（interopStorage_ 空） | 静态 API 不触达动态路径（退化为纯静态存储）；若动态回调缺失却被触达则抛 'not implement'（默认闭包）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:64-75`） | 纯静态场景 bindStaticAppStorage 由动态前端运行时装载（启动时序归 07-02-14） | AC-2.6 |

---

## 验证映射

| 编号 | 对应规格项 | 验证方式 | 验证重点 |
|------|------------|----------|----------|
| VM-1 | R-1、R-2 / AC-1.1、AC-1.2 | SDK 声明走查 + 单元测试 | `appStorage.static.d.ets:30-32` const 契约；存储行为经 uiplugin 存储系列用例佐证（`tests/Makefile:143-163`） |
| VM-2 | R-3、R-9 / AC-1.3、AC-2.6 | 代码走查 | `interopStorage.ts:626-639` 绑定与降级路径、`:64-75` 默认闭包 |
| VM-3 | R-4、R-5、R-6、R-7 / AC-2.1、AC-2.2、AC-2.3、AC-2.4 | 代码走查 + 互操作桩测试 | `interopStorage.ts:221-566` 双路径全量走查；`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/mock/` 互操作桩（跨前端联动用例归 07-02-14 域承接） |
| VM-4 | R-8 / AC-2.5 | 代码走查 | `interopStorage.ts:164-188` 动态代理创建路径（消费方为动态侧 getValue 回调，:658-660） |

---

## API 变更分析

### 新增 API

| API 名称 | 开放范围 | 入参概要 | 返回值 | 错误码范围 | 功能描述 | 关联 AC |
|----------|----------|----------|--------|------------|----------|---------|
| `const AppStorage: LocalStorage` | Public（ArkTS 常量契约，@kit ArkUI） | 无（单例常量） | LocalStorage（全部方法可用） | N/A | 应用级全局存储（与 App 同生命周期）（@since 23 static，`interface/sdk-js/api/arkui/stateManagement/storage/appStorage.static.d.ets:30-32`） | AC-1.1、AC-1.2 |

> `InteropAppStorage`/`InteropAppStorageBase`/`getStoragePropertyFromDynamic`/`getStoragePropertyForDynamic` 为仓内运行时契约（公共 SDK 未声明），以仓内声明为准（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:626-705`、`:164-218`）。

### 变更/废弃 API

| API 名称 | 变更类型 | 影响场景 | 迁移指引 | 关联 AC |
|----------|----------|----------|----------|---------|
| 无 | 无 | 本特性为已有实现补录，未变更或废弃既有 API | N/A | N/A |

---

## 接口规格

### 接口定义

**[ArkTS 常量] AppStorage**

| 属性 | 值 |
|------|-----|
| 函数签名 | `export declare const AppStorage: LocalStorage;` |
| 返回值 | `LocalStorage` — 唯一全局实例（静态侧实现为 InteropAppStorage） |
| 开放范围 | Public（ArkTS 契约，@kit ArkUI；声明见 `interface/sdk-js/api/arkui/stateManagement/storage/appStorage.static.d.ets:30-32`） |
| 错误码 | N/A（失败以返回值表达） |
| 关联 AC | AC-1.1、AC-1.2、AC-1.3 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| （常量） | — | — | — | 模块加载即构造；不可重建；方法约束遵循 Feat-01 LocalStorage 规格 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | 任意模块引用 | 取得同一实例 | AC-1.1 |
| 2 | 读写静态创建的 key | 纯静态路径（LocalStorage 语义） | AC-1.2 |
| 3 | 读写动态侧创建的 key | 懒镜像 + 双向闭包同步 | AC-2.2、AC-2.3 |
| 4 | 查询 keys/size | 两侧并集 | AC-2.1 |
| 5 | 删除动态 key | 动态侧同步删除 | AC-2.4 |

---

## 兼容性声明

- **已有 API 行为变更:** 否。本特性为已有实现补录，无既有 API 行为变化。
- **配置文件格式变更:** 否。
- **数据存储格式变更:** 否。
- **最低支持版本:** 静态范式 API 23（`interface/sdk-js/api/arkui/stateManagement/storage/appStorage.static.d.ets:30` `@since 23 static`）。动态范式 AppStorage API 8 起（07-02-03 基线对照）。
- **API 版本号策略:** 按 SDK 契约标注；仓内注释 @since 20 为镜像滞后（以 SDK 为准）。
- **与动态前端（07-02-03）的语义对齐:** 全局单例与键语义一致；**同一 App 内动态/静态前端共享同一逻辑 AppStorage**（双存储互镜像协议，`interopStorage.ts:26-39` 设计注释）；完整桥接契约（bindStaticAppStorage 装配时序、动态侧 ObservedPropertyPU 行为）归 07-02-14。
- **形态差异:** 动态侧 AppStorage 为类静态方法（`static setOrCreate` 等类方法门面）；静态侧为 const 实例（实例方法调用）——源码迁移时调用形态需适配（AppStorage.setOrCreate → AppStorage.setOrCreate 实例调用，语义一致）。

---

## 架构约束

| 关键约束 | 约束说明 | 影响 AC |
|----------|----------|---------|
| const 单例 | 模块级唯一实例，与 App 同生命周期 | AC-1.1 |
| API 继承 LocalStorage | 方法集与 Feat-01 基线一致 | AC-1.2 |
| 静态优先双路径 | 全部 API 先静态 Map 后动态懒映射 | AC-2.1、AC-2.2、AC-2.3、AC-2.4 |
| 双向闭包互绑 | 镜像建立时装载 setProxyValue/_setInteropValueForStaticState 等闭包 | AC-2.2、AC-2.3 |
| 降级安全 | 动态侧缺失时退化为纯静态存储 | AC-1.3、AC-2.6 |
| 互操作边界 | 桥接完整契约归 07-02-14 | 全局 |

---

## 非功能性需求

| 类型 | 指标/阈值 | 验证方式 | 证据 |
|------|-----------|----------|------|
| 性能 | 静态 key 读写零互操作开销（纯 Map 路径）；动态 key 首次访问建立镜像后同路径 | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:280-296` |
| 内存 | 懒映射按需建立（未触达动态 key 零镜像开销）；镜像闭包弱引用语义归 07-02-14 | 代码走查 | `interopStorage.ts:44-47` |
| 可靠性 | 双向闭包互绑防单侧失效；绑定缺失降级纯静态 | 代码走查 | `interopStorage.ts:636-639` |
| 可观测性 | 绑定失败/动态查询失败 console.log 警告 | 代码走查 | `interopStorage.ts:97`、`:194` |
| 可测试性 | mock/ 互操作桩 + storage 同目录测试 | 单元测试 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/mock/` |

---

## 多设备适配声明

| 设备类型 | 行为差异 | 规格/约束 | 验证方式 | 证据 |
|----------|----------|-----------|----------|------|
| 手机 | 基准形态 | 全局存储语义与设备形态无关 | 公共用例 | 无 |
| 平板 | 无行为差异 | 与手机共用同一链路与契约 | 公共用例 | 无 |
| 折叠屏 | 无行为差异 | 存储行为不随折叠态变化 | 公共用例 | 无 |

---

## 全局特性影响

| 特性 | 适用？ | 结论 | 关联场景 |
|------|--------|------|----------|
| 无障碍 | 否 | 存储不直接参与无障碍树构建 | N/A |
| 大字体 | 间接 | fontScale 注入（Feat-04 消费） | N/A |
| 深色模式 | 间接 | colorMode 注入（Feat-04 消费） | N/A |
| 多窗口/分屏 | 否 | AppStorage 应用级唯一（窗口无关） | N/A |
| 多用户 | 否 | 应用进程内结构 | N/A |
| 版本升级 | 是 | 自 API 23 提供 | AC-1.1 |
| 生态兼容 | 是 | 动态/静态前端共享同一逻辑存储（互镜像）；调用形态差异见兼容性声明 | AC-2.2 |

---

## Spec 自审清单

- [x] 全文未出现任何占位符标记
- [x] 所有 AC 使用 WHEN/THEN 格式，可独立测试
- [x] 范围边界明确（AppStorage 单例与双路径归本特性；LocalStorage 基础语义归 Feat-01；互操作桥完整契约归 07-02-14）
- [x] 无语义模糊表述
- [x] AC 与规则表交叉一致（每个 AC 至少关联一条规则，每条规则至少关联一个 AC）
- [x] 规则表每条通过 5 项质量检查

---

## context-references

```yaml
context-queries:
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "arkoala AppStorage const InteropAppStorage InteropAppStorageBase bindStaticAppStorage"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "InteropStorageBase getStoragePropertyFromDynamic lazy mirror ObservedPropertyPU _setInteropValueForStaticState"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "getStoragePropertyForDynamic createStateVariable proxy setProxyValue dynamic frontend"
```

**关键文档：**

- `interface/sdk-js/api/arkui/stateManagement/storage/appStorage.static.d.ets:30-32`：AppStorage 常量契约。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/appStorage.ts`：单例实现。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:26-218`：互镜像协议与设计注释。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:221-705`：双路径 API 与 AppStorage 基座。
