# 特性规格

> Func-07-02-10-Feat-04 Environment 设备环境变量：固化静态前端 V1 Environment 的行为契约——6 个固定 key（accessibilityEnabled/layoutDirection/languageCode/colorMode/fontScale/fontWeightScale）经 `AniEnvironment` ANI 原生桥查询后扇出注入 AppStorage（setAndRef）、非固定 key 直接使用调用方默认值、后端异常值（-1/空串）回退默认值、colorMode/layoutDirection 的枚举 Map 映射、fontWeightScale 的两位小数圆整、envProps 批量与 keys/aboutToBeDeleted 管理。

## 概述

| 属性 | 值 |
|------|-----|
| 特性名称 | Environment 设备环境变量 |
| 特性编号 | Func-07-02-10-Feat-04 |
| 所属 Epic | 无（已有实现补录） |
| 优先级 | P1 |
| 目标版本 | 静态范式 API 23 起（`@since 23 static`，以 SDK 契约为准） |
| SIG 归属 | ArkUI SIG |
| 状态 | Baselined |
| 复杂度 | 简单 |

Environment 将设备环境属性注入 AppStorage：类静态门面（懒单例），固定 key 集合触达 `AniEnvironment` 后端（`ArkUIAniModule._Env_*` 六方法）读取实际设备值，其余 key 使用调用方默认值直接注入。注入经 `AppStorage.setAndRef`（建立订阅引用），AppStorage 已有同 key 时返回 false 拒绝（幂等保护）。实现位于 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/environment.ts:60-162`；SDK 声明 `interface/sdk-js/api/arkui/stateManagement/storage/environment.static.d.ets:27-90`。

---

## 本次变更范围（Delta）

本规格为已有实现补录：将已合入主线的静态 Environment 行为固化为可追溯的验收规格。

| 类型 | 内容 | 说明 |
|------|------|------|
| ADDED | Environment 公共声明（envProp/envProps/keys） | `@since 23 static`，见 `interface/sdk-js/api/arkui/stateManagement/storage/environment.static.d.ets:27-90`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/environment.ts:60-162` |
| ADDED | 6 个固定 key 的后端查询扇出 | AniEnvironment → AppStorage.setAndRef 注入，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/environment.ts:64-71`、`:103-145` |
| ADDED | 枚举映射与异常值回退 | ColorModeMap/LayoutDirectionMap + (-1/'') 回退默认值 + fontWeightScale 圆整，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/environment.ts:72-80`、`:117-136` |

---

## 输入文档

| 序号 | 文档 | 来源 | 关键内容 |
|------|------|------|----------|
| 1 | SDK 声明 | `interface/sdk-js/api/arkui/stateManagement/storage/environment.static.d.ets:27-90` | Environment 类与方法契约、EnvPropsOptions（@since 23 static） |
| 2 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/environment.ts` | 全量实现 |
| 3 | 原生桥 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/ani/native/stateMgmt/stateMgmt_module.cpp` | Env_{ColorMode,FontScale,FontWeightScale,AccessibilityEnabled,LayoutDirection,LanguageCode} 原生方法 |
| 4 | 类型定义 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/storageProperty.ts:25-34` | ColorMode/LayoutDirection 枚举 |

---

## 用户故事

### US-1: 环境属性注入

**作为** 应用开发者
**我想要** envProp 对固定 key 与非固定 key 的取值与注入行为确定
**以便** 设备环境状态可靠进入 AppStorage 供 UI 响应

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-1.1 | WHEN `envProp(key, value)` 调用且 AppStorage 已有该 key THEN 直接返回 false（不覆盖既有值，幂等保护）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/environment.ts:104-106`） | 边界 |
| AC-1.2 | WHEN key 属于固定 key 集合 THEN switch 分支经 AniEnvironment 对应原生方法查询实际设备值：accessibilityEnabled→布尔、colorMode→int 经 ColorModeMap 映射（0/1→LIGHT/DARK）、fontScale→数值、fontWeightScale→`Math.round(x*100)/100` 两位小数圆整、layoutDirection→字符串经 LayoutDirectionMap 映射（'0'/'1'/'2'→RTL/LTR/Auto）、languageCode→字符串（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/environment.ts:108-132`） | 正常 |
| AC-1.3 | WHEN key 不属于固定 key 集合 THEN 使用调用方提供的默认值（不触达后端）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/environment.ts:130-132`） | 边界 |
| AC-1.4 | WHEN 查询结果为 undefined、-1 或空串（后端异常/未就绪） THEN 回退使用调用方默认值（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/environment.ts:134-136`） | 边界 |
| AC-1.5 | WHEN 取值确定后 THEN 经 `AppStorage.setAndRef(key, tmp)` 注入（建立 AbstractProperty 订阅引用，注入计入 AppStorage 订阅计数）；注入失败返回 false；成功后 props_ 登记 key 并返回 true（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/environment.ts:138-144`） | 正常 |
| AC-1.6 | WHEN `envProps(properties)` 批量调用 THEN 逐项转发 envProp（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/environment.ts:147-153`） | 正常 |

### US-2: 管理接口

**作为** 应用开发者
**我想要** keys 查询与环境属性清理行为确定
**以便** 环境注入的生命周期可控

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-2.1 | WHEN `keys()` 查询 THEN 返回 props_ 登记的已注入环境键集合（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/environment.ts:155-161`） | 正常 |
| AC-2.2 | WHEN `aboutToBeDeleted()` 调用 THEN 逐 key 从 AppStorage 删除（受订阅保护约束——有订阅者的 key delete 返回 false）并清空 props_（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/environment.ts:82-87`） | 恢复 |

---

## 验收追溯

| AC编号 | 关联规则 | 关联 Task | 验证方式 | 证据 |
|--------|----------|----------|----------|------|
| AC-1.1 | R-1 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-1.2 | R-2 | 已有实现补录 | 代码走查 + 单元测试 | 见验证映射 VM-1 |
| AC-1.3 | R-3 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-1.4 | R-4 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-1.5 | R-5 | 已有实现补录 | 单元测试（AppStorage 注入路径） | 见验证映射 VM-2 |
| AC-1.6 | R-6 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-2.1 | R-7 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-2.2 | R-8 | 已有实现补录 | 代码走查 | 见验证映射 VM-3 |

---

## 规则定义

> 类型标签：**行为**（正常路径下的系统行为）、**边界**（输入/状态的临界点）、**异常**（非法输入或异常状态的处理）、**恢复**（系统异常后的恢复策略）。

| 规则ID | 类型 | 触发条件 | 预期行为 | 边界/约束 | 关联AC |
|--------|------|----------|----------|-----------|--------|
| R-1 | 边界 | AppStorage 已有同 key | 返回 false 不覆盖（幂等保护）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/environment.ts:104-106`） | 先于后端查询判定 | AC-1.1 |
| R-2 | 行为 | 固定 key 查询 | switch 六分支经 AniEnvironment 原生方法取值；colorMode/layoutDirection 枚举 Map 映射；fontWeightScale 两位小数圆整（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/environment.ts:108-132`） | ColorModeMap :77-80、LayoutDirectionMap :72-76；枚举定义 `storageProperty.ts:25-34` | AC-1.2 |
| R-3 | 边界 | 非固定 key | 使用调用方默认值（default 分支）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/environment.ts:130-132`） | 固定 key 集合闭合（:64-71） | AC-1.3 |
| R-4 | 边界 | 后端值 undefined/-1/'' | 回退调用方默认值（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/environment.ts:134-136`） | 枚举 Map 未命中（Map.get 返回 undefined）同样回退 | AC-1.4 |
| R-5 | 行为 | 注入 | AppStorage.setAndRef(key, value)（订阅引用建立）；失败 false；成功 props_ 登记 + true（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/environment.ts:138-144`） | setAndRef 语义见 Feat-01 R-7 | AC-1.5 |
| R-6 | 行为 | envProps 批量 | 逐项转发 envProp（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/environment.ts:147-153`） | EnvPropsOptions.defaultValue 类型约束（int/long/double/string/boolean） | AC-1.6 |
| R-7 | 行为 | keys() | 返回 props_ 已注入键集合（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/environment.ts:155-161`） | 与 AppStorage.keys()（全量）区分 | AC-2.1 |
| R-8 | 恢复 | aboutToBeDeleted | 逐 key AppStorage.delete（订阅保护生效）+ 清空 props_（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/environment.ts:82-87`） | 有订阅者 key 删除失败但流程继续（forEach 不中断） | AC-2.2 |

---

## 验证映射

| 编号 | 对应规格项 | 验证方式 | 验证重点 |
|------|------------|----------|----------|
| VM-1 | R-1、R-2、R-3、R-4、R-6、R-7 / AC-1.1、AC-1.2、AC-1.3、AC-1.4、AC-1.6、AC-2.1 | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/environment.ts:60-162` 全量走查：key 集合/switch 分支/回退/批量/keys |
| VM-2 | R-5 / AC-1.5 | 单元测试（AppStorage 注入路径） | setAndRef 注入经 uiplugin 存储系列用例佐证（`tests/Makefile:143-163`） |
| VM-3 | R-8 / AC-2.2 | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/environment.ts:82-87` 清理路径与订阅保护联动 |

---

## API 变更分析

### 新增 API

| API 名称 | 开放范围 | 入参概要 | 返回值 | 错误码范围 | 功能描述 | 关联 AC |
|----------|----------|----------|--------|------------|----------|---------|
| `class Environment`（envProp/envProps/keys 静态方法） | Public（ArkTS 类契约，@kit ArkUI） | `envProp<T>(key: string, value: T): boolean` 等 | boolean/void/Array&lt;string&gt; | N/A | 设备环境属性注入 AppStorage（@since 23 static，`interface/sdk-js/api/arkui/stateManagement/storage/environment.static.d.ets:27-90`） | AC-1.1、AC-1.2、AC-1.3、AC-1.4、AC-1.5、AC-1.6、AC-2.1 |
| `interface EnvPropsOptions` | Public（ArkTS 接口契约） | key/defaultValue | — | N/A | 批量注入选项（@since 23 static，`environment.static.d.ets:29-34`） | AC-1.6 |

> `AniEnvironment`/`IAniEnvironment`/`envPropInternal`/`aboutToBeDeleted` 为仓内运行时契约（公共 SDK 未声明，`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/environment.ts:19-47`、`:82-87`）。

### 变更/废弃 API

| API 名称 | 变更类型 | 影响场景 | 迁移指引 | 关联 AC |
|----------|----------|----------|----------|---------|
| 无 | 无 | 本特性为已有实现补录，未变更或废弃既有 API | N/A | N/A |

---

## 接口规格

### 接口定义

**[ArkTS 类] Environment（静态门面）**

| 属性 | 值 |
|------|-----|
| 函数签名 | `export declare class Environment { static envProp<T>(key: string, value: T): boolean; static envProps(properties: EnvPropsOptions[]): void; static keys(): Array<string>; }` |
| 返回值 | boolean（envProp 是否注入成功）/ void / Array&lt;string&gt; |
| 开放范围 | Public（ArkTS 契约，@kit ArkUI；声明见 `interface/sdk-js/api/arkui/stateManagement/storage/environment.static.d.ets:27-90`） |
| 错误码 | N/A（失败以 false 表达） |
| 关联 AC | AC-1.1、AC-1.2、AC-1.3、AC-1.4、AC-1.5、AC-1.6、AC-2.1 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| key | string | 是 | 无 | 固定 6 key 触达后端；其余 key 用默认值 |
| value | T | 是 | 无 | 后端异常/非固定 key 时的取值 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | 固定 key（后端正常） | 后端值（含映射/圆整）注入 | AC-1.2 |
| 2 | 非固定 key | 默认值注入 | AC-1.3 |
| 3 | 后端异常值 | 回退默认值 | AC-1.4 |
| 4 | AppStorage 已有 key | false 拒绝 | AC-1.1 |
| 5 | 批量 envProps | 逐项转发 | AC-1.6 |

---

## 兼容性声明

- **已有 API 行为变更:** 否。本特性为已有实现补录，无既有 API 行为变化。
- **配置文件格式变更:** 否。
- **数据存储格式变更:** 否。
- **最低支持版本:** 静态范式 API 23（`interface/sdk-js/api/arkui/stateManagement/storage/environment.static.d.ets:27` `@since 23 static`）。动态范式 Environment API 9 起（07-02-03 基线对照）。
- **API 版本号策略:** 按 SDK 契约标注；仓内注释滞后以 SDK 为准。
- **与动态前端（07-02-03）的语义对齐:** 固定 key 集合与注入语义一致；实现差异——静态侧经 ANI 原生桥（ArkUIAniModule._Env_*）查询，动态侧经 JSEnvironment 注入（EnvironmentSetting 由 C++ 注入）；注入目标均为各自范式 AppStorage（跨前端可见性经 Feat-02 双存储桥）。
- **键集合语义:** V1 Environment 仅 6 个固定 key；V2 系统环境变量体系（@Env/@CustomEnv/ReadonlyEnvKey/WritableEnvKey，含 WINDOW_* 系列）归 07-02-11 Feat 系与后续域。

---

## 架构约束

| 关键约束 | 约束说明 | 影响 AC |
|----------|----------|---------|
| 固定 key 闭合集合 | 仅 6 key 触达后端 | AC-1.3 |
| 幂等保护 | AppStorage 已有 key 拒绝注入 | AC-1.1 |
| 异常值回退 | undefined/-1/'' 回退默认值 | AC-1.4 |
| 注入即订阅 | setAndRef 建立订阅引用（删除保护联动） | AC-1.5、AC-2.2 |
| ANI 桥边界 | 设备值查询全部经原生桥 | AC-1.2 |

---

## 非功能性需求

| 类型 | 指标/阈值 | 验证方式 | 证据 |
|------|-----------|----------|------|
| 性能 | 查询仅注入时一次（无轮询）；非固定 key 零后端开销 | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/environment.ts:103-132` |
| 可靠性 | 后端异常回退默认值保证注入不失败 | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/environment.ts:134-136` |
| 可观测性 | 注入路径经 AppStorage 存储链路（StateMgmtConsole 可追溯） | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/environment.ts:138` |
| 可测试性 | AniEnvironment 可 mock（IAniEnvironment 接口）；测试补录任务承接专项用例 | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/environment.ts:19-26` |

---

## 多设备适配声明

| 设备类型 | 行为差异 | 规格/约束 | 验证方式 | 证据 |
|----------|----------|-----------|----------|------|
| 手机 | 基准形态 | 环境注入语义与设备形态无关 | 公共用例 | 无 |
| 平板 | 无行为差异 | 与手机共用同一链路与契约 | 公共用例 | 无 |
| 折叠屏 | 无行为差异 | layoutDirection/fontScale 取值随设备状态由后端提供 | 公共用例 | 无 |

---

## 全局特性影响

| 特性 | 适用？ | 结论 | 关联场景 |
|------|--------|------|----------|
| 无障碍 | 是 | accessibilityEnabled 环境键注入（UI 响应无障碍开关） | AC-1.2 |
| 大字体 | 是 | fontScale/fontWeightScale 环境键注入（大字体适配） | AC-1.2 |
| 深色模式 | 是 | colorMode 环境键注入（深浅色响应） | AC-1.2 |
| 多窗口/分屏 | 否 | 设备级环境（窗口无关） | N/A |
| 多用户 | 否 | 设备级环境变量 | N/A |
| 版本升级 | 是 | 自 API 23 提供；键集合闭合（新键为 V2 体系） | AC-1.3 |
| 生态兼容 | 是 | 与动态前端 Environment 语义对齐 | 全局 |

---

## Spec 自审清单

- [x] 全文未出现任何占位符标记
- [x] 所有 AC 使用 WHEN/THEN 格式，可独立测试
- [x] 范围边界明确（V1 Environment 归本特性；V2 @Env/@CustomEnv 与 ReadonlyEnvKey/WritableEnvKey 体系归 07-02-11 及后续）
- [x] 无语义模糊表述
- [x] AC 与规则表交叉一致（每个 AC 至少关联一条规则，每条规则至少关联一个 AC）
- [x] 规则表每条通过 5 项质量检查

---

## context-references

```yaml
context-queries:
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "arkoala Environment envPropInternal AniEnvironment AppStorage setAndRef fixed keys fan-out"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "ArkUIAniModule _Env_GetColorMode FontScale FontWeightScale AccessibilityEnabled LayoutDirection LanguageCode"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "Environment fallback default value -1 empty string ColorModeMap LayoutDirectionMap"
```

**关键文档：**

- `interface/sdk-js/api/arkui/stateManagement/storage/environment.static.d.ets:27-90`：公共契约。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/storage/environment.ts`：全量实现。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/ani/native/stateMgmt/stateMgmt_module.cpp`：原生桥。
