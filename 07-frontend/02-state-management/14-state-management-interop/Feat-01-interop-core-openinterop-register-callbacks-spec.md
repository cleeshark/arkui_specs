# 特性规格

> Func-07-02-14-Feat-01 互操作核心机制（InteropState + openInterop + register 回调）：固化静态前端与动态前端互操作基座的行为契约——`openInterop()` 启动序列（动态侧全局函数调用 + InteropState 进程级开关置位 + 13 个 register 回调装配）、`closeInterop()` 对称关闭、`InteropState` 单例开关语义、各 register 回调的全局函数定位与缺失抛错、动态对象判定族（isDynamicObject/getRawObject/getObservedObject/getV2ObservedObject）作为 V1/V2 装饰变量互操作分支的统一入口、克隆函数注册（isCloneable/cloneCloneable）。

## 概述

| 属性 | 值 |
|------|-----|
| 特性名称 | 互操作核心机制（InteropState + openInterop + register 回调） |
| 特性编号 | Func-07-02-14-Feat-01 |
| 所属 Epic | 无（已有实现补录） |
| 优先级 | P0 |
| 目标版本 | 引擎内部机制（不暴露公共 API，无独立 SDK 声明） |
| SIG 归属 | ArkUI SIG |
| 状态 | Baselined |
| 复杂度 | 高 |

互操作基座建立静态/动态前端的进程内桥：启动序列 `openInterop` 依次调用动态侧全局 `openInterop()` 函数、置位 `InteropState` 进程级开关、装配 13 个 register 回调（向动态侧注册静态侧访问器）。全部跨前端调用经 `ESValue.getGlobal().getProperty(...)` 全局函数定位（缺失抛错——装配失败快速暴露）。实现位于 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:209-241`（开关）、`:370-770`（register 族）、`:1431-1453`（InteropState）、`:333-370`（判定族）。

---

## 本次变更范围（Delta）

本规格为已有实现补录：将已合入主线的互操作基座行为固化为可追溯的验收规格。

| 类型 | 内容 | 说明 |
|------|------|------|
| ADDED | openInterop/closeInterop 启动关闭序列 | 全局函数调用 + 13 回调装配 + InteropState 开关，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:209-241` |
| ADDED | InteropState 进程级单例开关 | enable/disable/isEnabled，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:1422-1444` |
| ADDED | register 回调族装配契约 | 13 个回调的全局函数定位与缺失抛错，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:367-761`、`:1052-1071`、`:1280-1287`、`:1418-1425`、`:1455-1473` |
| ADDED | 动态对象判定族 | isDynamicObject/getRawObject/getObservedObject/getV2ObservedObject 统一入口，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:330-367` |

---

## 输入文档

| 序号 | 文档 | 来源 | 关键内容 |
|------|------|------|----------|
| 1 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:209-241` | openInterop/closeInterop 序列 |
| 2 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:1422-1444` | InteropState 单例 |
| 3 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:367-761` | registerCreateWatchFuncCallback 等 10 回调 |
| 4 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:1271-1307` | registerCreateCompatibleStaticState |
| 5 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:330-367` | 判定族四函数 |
| 6 | 知识库 | `docs/kb/frontend/state_management/static-interop-bridge.md` | 互操作路由（14 回调清单含 NavPathStack） |

---

## 用户故事

### US-1: 启动与关闭序列

**作为** 引擎开发者
**我想要** 互操作启动/关闭的装配顺序与失败模式确定
**以便** 混合范式应用的桥接初始化可靠

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-1.1 | WHEN `openInterop()` 调用 THEN 依次执行：全局 `openInterop` 函数调用（动态侧开启）→ `InteropState.getInstance().enable()`（进程级开关置位）→ 13 个 register 回调装配（registerCreateWatchFuncCallback/registerCreateStaticObservedCallback/registerCompatibleStaticComponentCallback/registerMakeBuilderParameterStaticProxy/registerUpdateInteropExtendableComponent/registerResetInteropExtendableComponent/registerTransferCompatibleBuilderCallback/registertransferCompatibleDynamicBuilderCallback/registerCreateCompatibleStaticState/registerTransferCompatibleUpdatableBuilderCallback/registerNavPathStackCallback/registerLocalStorageSetProxy/registerIsCloneableObjectFunc/registerCloneCloneableObjectFunc）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:209-231`） | 正常 |
| AC-1.2 | WHEN 全局对象（ESValue.getGlobal）不可得 THEN openInterop/closeInterop 及各 register 抛 Error（'cannot find ArkTS1.1 global.' 等——快速失败）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:210-213`、`:237-240`） | 异常 |
| AC-1.3 | WHEN `closeInterop()` 调用 THEN 调用动态侧全局 `closeInterop` 函数 + `InteropState.getInstance().disable()`（对称关闭）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:233-241`） | 正常 |
| AC-1.4 | WHEN InteropState 单例查询（getInstance） THEN 懒创建进程唯一实例；enable/disable 置位布尔开关；isEnabled 查询（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:1422-1444`） | 正常 |

### US-2: register 回调装配与判定族

**作为** 引擎开发者
**我想要** register 回调的定位契约与动态对象判定族语义确定
**以便** 装配失败可定位且装饰变量互操作分支行为统一

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-2.1 | WHEN 各 register 回调执行 THEN 经 `global.getProperty('<registerName>')` 定位动态侧注册函数并 invoke 传入静态侧访问器；全局函数缺失抛 Error（'register<Name> error: global objects is undefined' 模式；registertransferCompatibleDynamicBuilderCallback 额外注册 10 个变体回调 0~10）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:367-430`、`:740-770`） | 正常 |
| AC-2.2 | WHEN `isDynamicObject(value)` 调用 THEN 判定 value 是否为动态前端观测对象（Proxy 识别——装饰变量互操作分支的统一判定入口）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:330-338`） | 正常 |
| AC-2.3 | WHEN `getRawObject(value)` 调用 THEN 解 Proxy 取原始对象（autoProxyObject 等转换路径消费）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:340-347`） | 正常 |
| AC-2.4 | WHEN `getObservedObject(value)`（V1）或 `getV2ObservedObject(value)`（V2）调用 THEN 取动态侧观测对象本体（装饰变量构造/set 的互操作值域分支消费——07-02-08/11 已互指）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:349-365`） | 正常 |
| AC-2.5 | WHEN registerIsCloneableObjectFunc/registerCloneCloneableObjectFunc 执行 THEN 向动态侧注册克隆判定/克隆函数（Cloneable instanceof 判定 + deepcopy 实现）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:1446-1464`） | 正常 |

---

## 验收追溯

| AC编号 | 关联规则 | 关联 Task | 验证方式 | 证据 |
|--------|----------|----------|----------|------|
| AC-1.1 | R-1 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-1.2 | R-2 | 已有实现补录 | 代码走查（异常路径） | 见验证映射 VM-1 |
| AC-1.3 | R-3 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-1.4 | R-4 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-2.1 | R-5 | 已有实现补录 | 代码走查 | 见验证映射 VM-2 |
| AC-2.2 | R-6 | 已有实现补录 | 代码走查 | 见验证映射 VM-2 |
| AC-2.3 | R-6 | 已有实现补录 | 代码走查 | 见验证映射 VM-2 |
| AC-2.4 | R-6 | 已有实现补录 | 代码走查 | 见验证映射 VM-2 |
| AC-2.5 | R-7 | 已有实现补录 | 代码走查 | 见验证映射 VM-2 |

---

## 规则定义

> 类型标签：**行为**（正常路径下的系统行为）、**边界**（输入/状态的临界点）、**异常**（非法输入或异常状态的处理）、**恢复**（系统异常后的恢复策略）。

| 规则ID | 类型 | 触发条件 | 预期行为 | 边界/约束 | 关联AC |
|--------|------|----------|----------|-----------|--------|
| R-1 | 行为 | openInterop 调用 | 全局 openInterop 函数 → InteropState.enable() → 13 回调装配（顺序固定）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:209-231`） | 调用时序由引擎启动流程驱动（ArkUIEntry） | AC-1.1 |
| R-2 | 异常 | 全局对象/全局函数缺失 | 抛 Error（各函数专属消息——快速失败不静默降级）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:210-213`、`:379`、`:397-399` 等） | 与存储桥降级路径（console.log）不同——装配期失败必须抛 | AC-1.2 |
| R-3 | 行为 | closeInterop 调用 | 全局 closeInterop 函数 + InteropState.disable()（对称）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:233-241`） | 关闭后已建立的代理/绑定关系由 GC 兜底 | AC-1.3 |
| R-4 | 行为 | InteropState 单例 | 懒创建进程唯一实例；布尔开关三方法（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:1422-1444`） | 进程级（非实例级——多 UI 实例共享） | AC-1.4 |
| R-5 | 行为 | register 回调族 | global.getProperty 定位 + invoke 传静态访问器；动态侧 Builder 通道注册 10 个变体（registerTransferCompatibleDynamicBuilderCallback0~10）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:367-430`、`:740-770`） | 各回调职责见对应 Feat（02/03/04/05） | AC-2.1 |
| R-6 | 行为 | 判定族四函数 | isDynamicObject（Proxy 识别）/getRawObject（解代理）/getObservedObject（V1 本体）/getV2ObservedObject（V2 本体）——装饰变量互操作分支统一入口（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:330-365`） | 消费方：V1 装饰变量（07-02-08 R-5）/V2 装饰变量（07-02-11 R-1）/转换路径（autoProxyObject） | AC-2.2、AC-2.3、AC-2.4 |
| R-7 | 行为 | 克隆函数注册 | isCloneable（Cloneable instanceof）/cloneCloneable（deepcopy）注册到动态侧（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:1446-1464`） | 服务于跨前端 deepCopyStaticProxy 场景（KB 动态侧实现） | AC-2.5 |

---

## 验证映射

| 编号 | 对应规格项 | 验证方式 | 验证重点 |
|------|------------|----------|----------|
| VM-1 | R-1、R-2、R-3、R-4 / AC-1.1、AC-1.2、AC-1.3、AC-1.4 | 代码走查 | `interop.ets:209-241`（序列）+ `:1431-1453`（单例）全量走查；启动时序由引擎集成路径（ArkUIEntry）承载 |
| VM-2 | R-5、R-6、R-7 / AC-2.1、AC-2.2、AC-2.3、AC-2.4、AC-2.5 | 代码走查 + 互操作桩 | register 族（`:370-770`）与判定族（`:333-368`）走查；`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/mock/interop.ts` 桩佐证 |

---

## API 变更分析

### 新增 API

| API 名称 | 开放范围 | 入参概要 | 返回值 | 错误码范围 | 功能描述 | 关联 AC |
|----------|----------|----------|--------|------------|----------|---------|
| 无公共 API | — | — | — | — | 互操作为引擎内部机制（无独立 SDK 声明）；openInterop/closeInterop/InteropState/register 族/判定族均为仓内运行时契约（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets`） | 全部 |

### 变更/废弃 API

| API 名称 | 变更类型 | 影响场景 | 迁移指引 | 关联 AC |
|----------|----------|----------|----------|---------|
| 无 | 无 | 本特性为已有实现补录，未变更或废弃既有 API | N/A | N/A |

---

## 接口规格

### 接口定义

**[仓内运行时] openInterop / closeInterop**

| 属性 | 值 |
|------|-----|
| 函数签名 | `function openInterop(): void; function closeInterop(): void;` |
| 返回值 | void |
| 开放范围 | InnerApi（引擎内部契约；`interop.ets:209`、`:236`） |
| 错误码 | N/A（全局缺失抛运行时 Error） |
| 关联 AC | AC-1.1、AC-1.2、AC-1.3 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| （无参） | — | — | — | 调用时序由引擎启动流程驱动 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | openInterop | 动态侧开启 + 开关置位 + 13 回调装配 | AC-1.1 |
| 2 | closeInterop | 对称关闭 | AC-1.3 |
| 3 | 全局缺失 | 抛 Error | AC-1.2 |

**[仓内运行时] 判定族**

| 属性 | 值 |
|------|-----|
| 函数签名 | `isDynamicObject<T>(value: T): boolean; getRawObject<T>(value: T): T; getObservedObject<T>(value: T): T; getV2ObservedObject<T>(value: T): T;` |
| 返回值 | boolean / T |
| 开放范围 | InnerApi（`interop.ets:330-365`） |
| 错误码 | N/A |
| 关联 AC | AC-2.2、AC-2.3、AC-2.4 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| value | T | 是 | 无 | 非动态对象时 get 系返回原值 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | isDynamicObject（动态对象） | true | AC-2.2 |
| 2 | getRawObject（动态对象） | 原始对象 | AC-2.3 |
| 3 | getObservedObject（V1 动态对象） | 观测本体 | AC-2.4 |

---

## 兼容性声明

- **已有 API 行为变更:** 否。本特性为已有实现补录，无既有 API 行为变化。
- **配置文件格式变更:** 否。
- **数据存储格式变更:** 否。
- **最低支持版本:** 引擎内部机制（无公共 API 版本演进；随静态前端整体交付）。
- **API 版本号策略:** 不入公共 SDK（仓内契约）。
- **与动态前端的契约边界:** 全部经动态侧全局函数（ESValue.getGlobal().getProperty）耦合——函数名契约为两侧共同约定（openInterop/bindStaticLocalStorage/createStateVariable 等）；动态侧实现归动态前端域。
- **装配失败快速失败 vs 运行期降级:** 装配期（register 族）缺失抛 Error；运行期（存储桥 BindDynamicStorage 等）缺失 console.log 降级——两档策略显式区分。

---

## 架构约束

| 关键约束 | 约束说明 | 影响 AC |
|----------|----------|---------|
| 进程级开关 | InteropState 单例（多 UI 实例共享） | AC-1.4 |
| 装配顺序固定 | openInterop 13 回调顺序 | AC-1.1 |
| 快速失败 | 装配期全局函数缺失抛错 | AC-1.2 |
| 判定族单点 | isDynamicObject 族为装饰变量互操作分支唯一入口 | AC-2.2、AC-2.3、AC-2.4 |
| 全局函数耦合 | 跨前端调用全部经 ESValue 全局函数定位 | AC-2.1 |
| 对称关闭 | closeInterop 与 openInterop 对称 | AC-1.3 |

---

## 非功能性需求

| 类型 | 指标/阈值 | 验证方式 | 证据 |
|------|-----------|----------|------|
| 性能 | 判定族为轻量 Proxy 识别（无反射开销） | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:330-365` |
| 可靠性 | 装配失败快速暴露（Error）；关闭对称 | 代码走查 | `interop.ets:210-213`、`:236-244` |
| 可观测性 | StateMgmtDFX.functionTrace（compatibleComponent 等入口） | 代码走查 | `interop.ets:126` |
| 可测试性 | mock/interop.ts 桩支撑判定族与代理路径 | 单元测试 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/mock/interop.ts` |

---

## 多设备适配声明

| 设备类型 | 行为差异 | 规格/约束 | 验证方式 | 证据 |
|----------|----------|-----------|----------|------|
| 手机 | 基准形态 | 互操作机制与设备形态无关 | 公共用例 | 无 |
| 平板 | 无行为差异 | 与手机共用同一链路与契约 | 公共用例 | 无 |
| 折叠屏 | 无行为差异 | 互操作行为不随折叠态变化 | 公共用例 | 无 |

---

## 全局特性影响

| 特性 | 适用？ | 结论 | 关联场景 |
|------|--------|------|----------|
| 无障碍 | 否 | 互操作基座不直接参与无障碍树构建 | N/A |
| 大字体 | 否 | 基座机制与字体缩放无关 | N/A |
| 深色模式 | 间接 | compatibleComponent 路径经 ArkThemeScopeManager 主题适配（组件 Feat-03 承接） | N/A |
| 多窗口/分屏 | 否 | 进程级开关（窗口无关） | N/A |
| 多用户 | 否 | 进程内结构 | N/A |
| 版本升级 | 是 | 引擎内部机制随版本演进（无公共 API 约束） | 全局 |
| 生态兼容 | 是 | 动态/静态前端混合范式的进程内基座 | 全局 |

---

## Spec 自审清单

- [x] 全文未出现任何占位符标记
- [x] 所有 AC 使用 WHEN/THEN 格式，可独立测试
- [x] 范围边界明确（基座机制归本特性；存储桥归 Feat-02；组件互操作归 Feat-03；状态代理归 Feat-04；Builder/Binding 归 Feat-05）
- [x] 无语义模糊表述
- [x] AC 与规则表交叉一致（每个 AC 至少关联一条规则，每条规则至少关联一个 AC）
- [x] 规则表每条通过 5 项质量检查

---

## context-references

```yaml
context-queries:
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "arkoala openInterop closeInterop InteropState register callbacks sequence global function"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "isDynamicObject getRawObject getObservedObject getV2ObservedObject interop branch unified entry"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "registerIsCloneableObjectFunc registerCloneCloneableObjectFunc Cloneable deepcopy interop"
```

**关键文档：**

- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:209-241`：启动关闭序列。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:330-761`：判定族与 register 族。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:1422-1464`：InteropState 与克隆注册。
- `docs/kb/frontend/state_management/static-interop-bridge.md`：互操作路由。
