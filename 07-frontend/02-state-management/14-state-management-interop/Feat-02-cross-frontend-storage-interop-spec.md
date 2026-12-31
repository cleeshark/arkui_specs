# 特性规格

> Func-07-02-14-Feat-02 跨前端存储互操作：固化静态/动态前端存储互通的桥接装配契约——三座桥（`bindStaticLocalStorage`/`bindStaticAppStorage`（V1，各 13 回调）与 `bindStaticAppStorageV2`（V2，6 回调））、双存储互镜像协议（静态优先 + 动态懒镜像 + 双向闭包互绑：setProxyValue/_setInteropValueForStaticState/_notifyInteropFireChange/notifyProxy）、`registerLocalStorageSetProxy`（UI 侧 LocalStorage 实例代理注入）、互操作桩测试入口。双路径行为语义已在 07-02-10 Feat-02 与 07-02-13 Feat-01 规格化——本规格固化桥接装配与镜像建立契约。

## 概述

| 属性 | 值 |
|------|-----|
| 特性名称 | 跨前端存储互操作 |
| 特性编号 | Func-07-02-14-Feat-02 |
| 所属 Epic | 无（已有实现补录） |
| 优先级 | P0 |
| 目标版本 | 引擎内部机制（不暴露公共 API） |
| SIG 归属 | ArkUI SIG |
| 状态 | Baselined |
| 复杂度 | 标准 |

跨前端存储互操作使动态/静态前端共享同一逻辑存储：V1 双桥（LocalStorage/AppStorage）经 `BindDynamicStorage` 装配 13 个回调（动态侧访问静态的 getValue/removeValue/getSize/getKeys + key 通知 addKeyFunc/removeKeyFunc/clearKeyFunc/checkClearKeyFunc + 静态侧访问动态的 setGetValueFunc/setRemoveValueFunc/setClearValueFunc/setCheckClearValueFunc 四闭包）；V2 桥经 `bindStaticAppStorageV2` 装配 6 回调。镜像建立时双向闭包互绑（值变更互传）。实现位于 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:93-162`、`:632-698`、`interop/interopStorageV2.ts:47-94`、`component/interop.ets:1409-1420`。

---

## 本次变更范围（Delta）

本规格为已有实现补录：将已合入主线的跨前端存储桥行为固化为可追溯的验收规格。

| 类型 | 内容 | 说明 |
|------|------|------|
| ADDED | V1 双桥装配契约 | bindStaticLocalStorage/bindStaticAppStorage 13 回调，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:93-162`、`:632-698` |
| ADDED | V2 桥装配契约 | bindStaticAppStorageV2 6 回调，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorageV2.ts:47-94` |
| ADDED | 互镜像双向闭包协议 | setProxyValue/_setInteropValueForStaticState/_notifyInteropFireChange/notifyProxy，见 `interopStorage.ts:164-218` |
| ADDED | LocalStorage 代理注入 | registerLocalStorageSetProxy + localStorageSetProxy，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:1409-1420` |

---

## 输入文档

| 序号 | 文档 | 来源 | 关键内容 |
|------|------|------|----------|
| 1 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:26-218` | 互镜像协议设计注释与双向闭包 |
| 2 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:93-162` | InteropStorageBase.BindDynamicStorage 13 回调 |
| 3 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorageV2.ts:47-94` | V2 桥 6 回调 |
| 4 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:1409-1420` | LocalStorage 代理注入注册 |
| 5 | 关联规格 | 07-02-10 Feat-02（AppStorage 双路径）、07-02-13 Feat-01（V2 双路径） | 桥消费侧已规格化的行为语义 |

---

## 用户故事

### US-1: 桥接装配

**作为** 引擎开发者
**我想要** 三座存储桥的装配契约与降级策略确定
**以便** 混合范式存储互通可靠初始化

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-1.1 | WHEN LocalStorage 实例安装代理（setProxy）THEN `BindDynamicStorage(proxy)` 经全局 `bindStaticLocalStorage` 以 13 参数（getValue/removeValue/getSize/getKeys/addKeyFunc/removeKeyFunc/clearKeyFunc/checkClearKeyFunc/setGetValueFunc/setRemoveValueFunc/setClearValueFunc/setCheckClearValueFunc）invoke 装配双向回调；动态侧函数缺失 console.log 警告返回（降级纯静态）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:93-162`） | 正常 |
| AC-1.2 | WHEN InteropAppStorageBase 构造 THEN 无参 `BindDynamicStorage()` 经全局 `bindStaticAppStorage` 装配同构 13 回调（AppStorage 构造期即绑定）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:626-698`） | 正常 |
| AC-1.3 | WHEN InteropAppStorageV2 首次实例化 THEN `BindDynamicStorageV2` 经全局 `bindStaticAppStorageV2` 装配 6 回调（getValue/removeKey/getKeys/setGetValueFunc/setRemoveValueFunc/setGetKeysFunc）；函数缺失 console.log 降级（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorageV2.ts:47-94`） | 正常 |
| AC-1.4 | WHEN 动态侧创建 UI LocalStorage 实例并需要静态侧互通 THEN 经 `registerLocalStorageSetProxy` 注册的 `localStorageSetProxy(storage, proxy)` 回调将动态侧代理注入静态 LocalStorage（setProxy 触发 BindDynamicStorage 装配）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:1409-1420`、`interopStorage.ts:55-61`） | 正常 |

### US-2: 互镜像协议

**作为** 引擎开发者
**我想要** 镜像建立时双向闭包的互绑契约确定
**以便** 跨前端值变更可靠互传

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-2.1 | WHEN 静态侧懒建立动态 key 的镜像（getStoragePropertyFromDynamic） THEN 在动态 ObservedPropertyPU 对象上安装 `_setInteropValueForStaticState`（动态值 → 静态镜像 set）与 `_notifyInteropFireChange`（动态变更 → 静态镜像 fireChange）属性闭包；在静态镜像 StorageProperty 上安装 setProxyValue（静态值 → 动态 set）与 addWatch(notifyProxy → syncPeerHasChanged)（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:191-218`） | 正常 |
| AC-2.2 | WHEN 动态侧访问静态 key（getStoragePropertyForDynamic 回调） THEN 经全局 `createStateVariable` 为静态 StorageProperty 惰性创建动态 ObservedPropertyPU 代理（setProxy/setProxyValue 安装——静态 set 经代理同步动态订阅者）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:164-188`） | 正常 |
| AC-2.3 | WHEN 动态侧未注册互操作闭包（getDynamicValue_ 等默认 'not implement'）且被静态 miss 路径触达 THEN 抛 Error 'not implement'（默认闭包兜底语义）；纯静态场景因懒映射为空不触达（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:64-75`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorageV2.ts:36-45`） | 边界 |
| AC-2.4 | WHEN 双存储协议执行（设计注释 :26-39 契约） THEN 静态 StorageProperty 与动态 ObservedPropertyPU 存储同一原始值并互相绑定通知（1-6 条协议逐项成立：各自 Map 存储、动态侧提供 getValue/removeValue/clear + key 加速、静态侧提供 getValue/removeValue/clear/getSize、代理互转、同值双存、变更互绑）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:26-39`） | 正常 |

---

## 验收追溯

| AC编号 | 关联规则 | 关联 Task | 验证方式 | 证据 |
|--------|----------|----------|----------|------|
| AC-1.1 | R-1 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-1.2 | R-2 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-1.3 | R-3 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-1.4 | R-4 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-2.1 | R-5 | 已有实现补录 | 代码走查 + 互操作桩 | 见验证映射 VM-2 |
| AC-2.2 | R-6 | 已有实现补录 | 代码走查 | 见验证映射 VM-2 |
| AC-2.3 | R-7 | 已有实现补录 | 代码走查 | 见验证映射 VM-2 |
| AC-2.4 | R-8 | 已有实现补录 | 代码走查 | 见验证映射 VM-2 |

---

## 规则定义

> 类型标签：**行为**（正常路径下的系统行为）、**边界**（输入/状态的临界点）、**异常**（非法输入或异常状态的处理）、**恢复**（系统异常后的恢复策略）。

| 规则ID | 类型 | 触发条件 | 预期行为 | 边界/约束 | 关联AC |
|--------|------|----------|----------|-----------|--------|
| R-1 | 行为 | LocalStorage setProxy | BindDynamicStorage(proxy) → bindStaticLocalStorage 13 回装配；缺失 console.log 降级（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:93-162`） | addKeyFunc/removeKeyFunc 维护懒映射 key 集合 | AC-1.1 |
| R-2 | 行为 | AppStorage 构造 | InteropAppStorageBase 构造期 BindDynamicStorage() → bindStaticAppStorage 13 回调（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:626-698`） | AppStorage 为 const 单例（07-02-10 Feat-02） | AC-1.2 |
| R-3 | 行为 | InteropAppStorageV2 实例化 | BindDynamicStorageV2 → bindStaticAppStorageV2 6 回调（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorageV2.ts:47-94`） | V2 桥回调集为 V1 子集（无 key 通知/clear 族） | AC-1.3 |
| R-4 | 行为 | 动态侧 UI LocalStorage 创建 | registerLocalStorageSetProxy 注册的 localStorageSetProxy(storage, proxy) 注入代理（触发 BindDynamicStorage）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:1409-1420`） | setProxy(undefined) 时经 createLocalStorage 自建（interopStorage.ts:56-58） | AC-1.4 |
| R-5 | 行为 | 懒镜像建立（动态→静态） | 动态对象安装 _setInteropValueForStaticState/_notifyInteropFireChange；静态镜像安装 setProxyValue/addWatch(notifyProxy)（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:191-218`） | 闭包互绑保证双向可见 | AC-2.1 |
| R-6 | 行为 | 懒镜像建立（静态→动态） | createStateVariable 全局函数为静态 StorageProperty 建动态代理（setProxy/setProxyValue）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:164-188`） | 代理 unwrap 返回动态侧 | AC-2.2 |
| R-7 | 边界 | 动态闭包未注册被触达 | 默认闭包抛 'not implement'（纯静态不触达）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:64-75`） | 与装配期降级（console.log）两档策略 | AC-2.3 |
| R-8 | 行为 | 双存储协议 | 六条协议（设计注释 :26-39）：双 Map 各存、动态供 getValue/removeValue/clear + key 加速、静态供 getValue/removeValue/clear/getSize、代理互转、同值双存、互绑通知（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:26-39`） | 协议为两侧共同契约 | AC-2.4 |

---

## 验证映射

| 编号 | 对应规格项 | 验证方式 | 验证重点 |
|------|------------|----------|----------|
| VM-1 | R-1、R-2、R-3、R-4 / AC-1.1、AC-1.2、AC-1.3、AC-1.4 | 代码走查 | 三桥装配参数与降级路径（`interopStorage.ts:93-162`、`:626-698`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorageV2.ts:47-94`、`interop.ets:1409-1420`） |
| VM-2 | R-5、R-6、R-7、R-8 / AC-2.1、AC-2.2、AC-2.3、AC-2.4 | 代码走查 + 互操作桩 | 双向闭包互绑（`interopStorage.ts:164-218`）与协议注释（:26-39）；`stateManagement/mock/interopStorageV2.ts` 桩佐证 |

---

## API 变更分析

### 新增 API

| API 名称 | 开放范围 | 入参概要 | 返回值 | 错误码范围 | 功能描述 | 关联 AC |
|----------|----------|----------|--------|------------|----------|---------|
| 无公共 API | — | — | — | — | 桥接为引擎内部机制；BindDynamicStorage/bindStaticLocalStorage/bindStaticAppStorage/bindStaticAppStorageV2/localStorageSetProxy 均为仓内契约 | 全部 |

### 变更/废弃 API

| API 名称 | 变更类型 | 影响场景 | 迁移指引 | 关联 AC |
|----------|----------|----------|----------|---------|
| 无 | 无 | 本特性为已有实现补录，未变更或废弃既有 API | N/A | N/A |

---

## 接口规格

### 接口定义

**[仓内运行时] BindDynamicStorage（V1 双桥代表）**

| 属性 | 值 |
|------|-----|
| 函数签名 | `BindDynamicStorage(dynamicLocalStorage: ESValue): void;`（AppStorage 变体无参） |
| 返回值 | void |
| 开放范围 | InnerApi（`interopStorage.ts:93`、`:632`） |
| 错误码 | N/A（缺失 console.log 降级） |
| 关联 AC | AC-1.1、AC-1.2 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| dynamicLocalStorage | ESValue | LocalStorage 变体必填 | 无 | 动态侧 LocalStorage 实例 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | bindStaticLocalStorage 存在 | 13 回调装配 | AC-1.1 |
| 2 | bindStaticLocalStorage 缺失 | console.log 降级 | AC-1.1 |
| 3 | AppStorage 构造 | bindStaticAppStorage 装配 | AC-1.2 |

---

## 兼容性声明

- **已有 API 行为变更:** 否。本特性为已有实现补录，无既有 API 行为变化。
- **配置文件格式变更:** 否。
- **数据存储格式变更:** 否。
- **最低支持版本:** 引擎内部机制（无公共 API）。
- **API 版本号策略:** 仓内契约。
- **与消费侧规格的关系:** 双路径行为语义（静态优先/懒镜像/并集/双删）已在 07-02-10 Feat-02（V1）与 07-02-13 Feat-01（V2）规格化；本规格固化装配与镜像建立契约（两侧共同边界）。
- **装配降级两档策略:** 桥接装配缺失 console.log 降级（运行期不中断）；互操作基座装配（openInterop register 族）缺失抛 Error——策略差异显式记录。

---

## 架构约束

| 关键约束 | 约束说明 | 影响 AC |
|----------|----------|---------|
| 三桥独立装配 | LocalStorage（setProxy 触发）/AppStorage（构造期）/V2（实例化） | AC-1.1、AC-1.2、AC-1.3 |
| 双向闭包互绑 | 镜像建立时四闭包对称安装 | AC-2.1、AC-2.2 |
| 懒镜像 | key 未触达零镜像开销 | AC-2.1 |
| 协议共同契约 | 六条双存储协议为两侧约定 | AC-2.4 |
| 降级两档 | 装配缺失降级/触达未注册抛错 | AC-2.3 |
| 消费侧规格互指 | 行为语义归 07-02-10/13 | 全局 |

---

## 非功能性需求

| 类型 | 指标/阈值 | 验证方式 | 证据 |
|------|-----------|----------|------|
| 性能 | 静态 key 零互操作开销；懒镜像按需 | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:280-296` |
| 可靠性 | 装配降级不中断启动；闭包互绑防单侧失效 | 代码走查 | `interopStorage.ts:99-103` |
| 可观测性 | 装配失败/动态查询 console.log 警告 | 代码走查 | `interopStorage.ts:97`、`:194` |
| 可测试性 | mock/interopStorageV2.ts 桩支撑跨前端联动用例 | 单元测试 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/mock/interopStorageV2.ts` |

---

## 多设备适配声明

| 设备类型 | 行为差异 | 规格/约束 | 验证方式 | 证据 |
|----------|----------|-----------|----------|------|
| 手机 | 基准形态 | 桥接语义与设备形态无关 | 公共用例 | 无 |
| 平板 | 无行为差异 | 与手机共用同一链路与契约 | 公共用例 | 无 |
| 折叠屏 | 无行为差异 | 桥接行为不随折叠态变化 | 公共用例 | 无 |

---

## 全局特性影响

| 特性 | 适用？ | 结论 | 关联场景 |
|------|--------|------|----------|
| 无障碍 | 否 | 存储桥不直接参与无障碍树构建 | N/A |
| 大字体 | 否 | 桥接机制与字体缩放无关 | N/A |
| 深色模式 | 否 | 桥接机制与深浅色模式无关 | N/A |
| 多窗口/分屏 | 否 | 进程内桥接 | N/A |
| 多用户 | 否 | 进程内结构 | N/A |
| 版本升级 | 是 | 引擎内部机制随版本演进 | 全局 |
| 生态兼容 | 是 | 动态/静态前端存储共享同一逻辑存储 | 全局 |

---

## Spec 自审清单

- [x] 全文未出现任何占位符标记
- [x] 所有 AC 使用 WHEN/THEN 格式，可独立测试
- [x] 范围边界明确（桥接装配与镜像契约归本特性；双路径行为语义归 07-02-10/13；基座归 Feat-01）
- [x] 无语义模糊表述
- [x] AC 与规则表交叉一致（每个 AC 至少关联一条规则，每条规则至少关联一个 AC）
- [x] 规则表每条通过 5 项质量检查

---

## context-references

```yaml
context-queries:
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "arkoala BindDynamicStorage bindStaticLocalStorage bindStaticAppStorage 13 callbacks interop storage bridge"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "bindStaticAppStorageV2 six callbacks InteropAppStorageV2 BindDynamicStorageV2"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "getStoragePropertyFromDynamic getStoragePropertyForDynamic lazy mirror setProxyValue _setInteropValueForStaticState _notifyInteropFireChange"
```

**关键文档：**

- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:26-218`：互镜像协议与双向闭包。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorage.ts:626-698`：AppStorage 桥。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/interop/interopStorageV2.ts:47-94`：V2 桥。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:1409-1420`：LocalStorage 代理注入。
