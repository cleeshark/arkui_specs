# 特性规格

## 概述

| 字段 | 内容 |
|------|------|
| 特性名称 | BUILD.gn 结构 |
| 特性编号 | Func-01-01-01-Feat-01 |
| 所属 Epic | 无 |
| 优先级 | P0 |
| 目标版本 | N/A（内部构建结构） |
| SIG 归属 | ArkUI SIG |
| 状态 | Baselined |
| 复杂度 | 复杂 |

本特性补录 ace_engine 现有 BUILD.gn/gni 构建结构，包括 OpenHarmony 根构建入口、平台发现、全局 config、主库聚合、framework source_set、前端生成物、接口包、扩展组件、测试入口，以及 ArkUI-X Android/iOS adapter 参考构建。本文档只描述当前实现，不提出构建行为修改。

## 本次变更范围（Delta）

| 类型 | 内容 | 说明 |
|------|------|------|
| ADDED | `specs/01-architecture/01-architecture-design/01-build-system/design.md` | 新增编译构建功能域基线设计。 |
| ADDED | `specs/01-architecture/01-architecture-design/01-build-system/Feat-01-build-gn-structure-spec.md` | 新增 BUILD.gn 结构规格。 |
| MODIFIED | `specs/index.md` | 注册 `01-01-01 编译构建` 与 Feat-01。 |
| REMOVED | 无 | 不删除任何现有规格或源码。 |

## 输入文档

- 规格索引：`specs/index.md`
- 设计文档：`specs/01-architecture/01-architecture-design/01-build-system/design.md`
- 新增知识库：`docs/architecture/Ace_Engine_Build_Architecture_Knowledge_Base_CN.md`
- 主要源码定位：
  - `<OH_ROOT>/build.sh`
  - `ace_config.gni`
  - `BUILD.gn`
  - `build/BUILD.gn`
  - `build/ace_lib.gni`
  - `adapter/ohos/build/platform.gni`
  - `adapter/ohos/build/config.gni`
  - `adapter/ohos/build/BUILD.gn`
  - `frameworks/base/BUILD.gn`
  - `frameworks/core/BUILD.gn`
  - `frameworks/bridge/BUILD.gn`
  - `frameworks/bridge/declarative_frontend/BUILD.gn`
  - `frameworks/bridge/arkts_frontend/arkoala_generator/BUILD.gn`
  - `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/BUILD.gn`
  - `interfaces/native/BUILD.gn`
  - `interfaces/napi/kits/BUILD.gn`
  - `interfaces/ets/BUILD.gn`
  - `advanced_ui_component/BUILD.gn`
  - `component_ext/BUILD.gn`
  - `test/unittest/BUILD.gn`
  - `test/benchmark/BUILD.gn`
  - `bundle.json`
- ArkUI-X 参考源码定位：
  - `<ARKUI_X_ROOT>/foundation/arkui/ace_engine/ace_config.gni`
  - `<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/android/build/platform.gni`
  - `<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/android/build/config.gni`
  - `<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/android/build/BUILD.gn`
  - `<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/ios/build/platform.gni`
  - `<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/ios/build/config.gni`
  - `<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/ios/build/BUILD.gn`

## 用户故事

### US-1: 识别平台发现和全局配置

**作为** ArkUI 构建维护者
**我想要** 明确 ace_engine 平台列表和全局编译配置的来源
**以便** 新增平台或调整编译开关时能定位正确入口

| AC编号 | 验收标准 | 类型 |
|--------|---------|------|
| AC-1.1 | WHEN 读取 ace_engine 平台列表 THEN 应能追溯到 `ace_config.gni` 中 `ace_platforms` 初始化、adapter 扫描、`platform.gni` 导入和 ArkUI-X 过滤流程，证据为 `ace_config.gni:351-376` | 正常 |
| AC-1.2 | WHEN 读取全局编译配置 THEN 应能追溯到顶层 `BUILD.gn` 的 `ace_config`、`ace_test_config`、`ace_coverage_config`，证据为 `BUILD.gn:18-158`、`BUILD.gn:160-214`、`BUILD.gn:216-223` | 正常 |
| AC-1.3 | WHEN 判断 part/subsystem THEN 应使用 `ace_config.gni` 中的 `ace_engine_subsystem` 和 `ace_engine_part` 定义，证据为 `ace_config.gni:196-209` | 正常 |
| AC-1.4 | WHEN 从产品构建命令追溯到 ace_engine 构建图 THEN 应能识别 OpenHarmony 根 `build.sh` 的源码根定位、prebuilts 环境配置和 hb build 调用，证据为 `<OH_ROOT>/build.sh:47-55`、`<OH_ROOT>/build.sh:100-123`、`<OH_ROOT>/build.sh:208-214` | 正常 |

### US-2: 识别主库和框架聚合关系

**作为** ArkUI 构建维护者
**我想要** 明确 `libace_compatible`、`libace`、`libace_static_*` 与 base/core/bridge 的依赖关系
**以便** 定位主库构建失败或平台差异

| AC编号 | 验收标准 | 类型 |
|--------|---------|------|
| AC-2.1 | WHEN 读取主库构建入口 THEN `build/BUILD.gn` 应按 `ace_platforms` 为每个平台实例化 `libace_static_<platform>`，证据为 `build/BUILD.gn:20-37` | 正常 |
| AC-2.2 | WHEN 读取 OHOS 分离引擎库 THEN 仅 `current_os == "ohos"` 分支生成 `libace_engine_*`、debug engine、declarative engine 和 PA engine，证据为 `build/BUILD.gn:40-85` | 正常 |
| AC-2.3 | WHEN 读取 `libace_static` THEN 应看到固定 base 依赖，并按 `ohos_ng/is_arkui_x` 选择 NG bridge/core 或旧 bridge/core，证据为 `build/ace_lib.gni:33-51` | 正常 |
| AC-2.4 | WHEN 读取共享库输出 THEN `libace_compatible` 依赖 `libace_static_ohos`，可选 `libace` 依赖 `libace_static_ohos_ng`，证据为 `build/BUILD.gn:149-208`、`build/BUILD.gn:211-239` | 正常 |

### US-3: 识别前端桥接和生成物依赖

**作为** ArkUI 前端构建维护者
**我想要** 明确 declarative、ArkTS static、JS 资源和 ABC 生成物如何进入 GN 图
**以便** 修改生成链时不破坏增量构建

| AC编号 | 验收标准 | 类型 |
|--------|---------|------|
| AC-3.1 | WHEN 读取 bridge 构建入口 THEN 应能区分旧 bridge 和 NG bridge 模板及其依赖，证据为 `frameworks/bridge/BUILD.gn:18-58`、`frameworks/bridge/BUILD.gn:61-94` | 正常 |
| AC-3.2 | WHEN 读取 declarative 前端构建 THEN 应能看到 NG/旧 frontend source 的选择和 JS 资源 `action`/`gen_obj` 链，证据为 `frameworks/bridge/declarative_frontend/BUILD.gn:25-87`、`frameworks/bridge/declarative_frontend/BUILD.gn:115-227` | 正常 |
| AC-3.3 | WHEN 读取 static ArkTS 生成链 THEN 应能看到 SDK patch、generation.py、`idlize_gen`、`components_compile_abc` 和 `components_abc` 的依赖，证据为 `frameworks/bridge/arkts_frontend/arkoala_generator/BUILD.gn:71-140`、`frameworks/bridge/arkts_frontend/arkoala_generator/BUILD.gn:181-186`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/BUILD.gn:186-205` | 正常 |

### US-4: 识别接口、扩展组件和验证入口

**作为** ArkUI 发布和测试维护者
**我想要** 明确 NDK/NAPI/ANI、扩展组件、单测和 benchmark 如何挂到构建图
**以便** 检查产物缺失或测试目标缺失

| AC编号 | 验收标准 | 类型 |
|--------|---------|------|
| AC-4.1 | WHEN 读取接口包构建 THEN 应能区分 NDK `ace_ndk`、NAPI `napi_group`、ANI `ace_ani_package`，证据为 `interfaces/native/BUILD.gn:18-32`、`interfaces/native/BUILD.gn:38-166`、`interfaces/napi/kits/BUILD.gn:53-98`、`interfaces/ets/BUILD.gn:18-59` | 正常 |
| AC-4.2 | WHEN 读取扩展组件构建 THEN 应能定位高级组件 group 和 component_ext group，证据为 `advanced_ui_component/BUILD.gn:42-124`、`component_ext/BUILD.gn:14-22` | 正常 |
| AC-4.3 | WHEN 读取验证 target THEN 应能定位 `unittest`、`linux_unittest_capi`、`run_linux_unittest_capi`、`benchmark`、`benchmark_linux`，证据为 `test/unittest/BUILD.gn:24-88`、`test/benchmark/BUILD.gn:17-40` | 正常 |
| AC-4.4 | WHEN 读取部件入口 THEN 应能在 `bundle.json` 中定位 `fwk_group`、`service_group` 和 `inner_kits`，证据为 `bundle.json:140-301` | 正常 |

### US-5: 识别 ArkUI-X adapter 参考构建

**作为** ArkUI-X 构建维护者
**我想要** 明确 Android/iOS adapter 如何接入 ace_engine 构建图并输出平台产物
**以便** 分析跨平台构建差异时不会只依据 OpenHarmony 仓内 adapter 下结论

| AC编号 | 验收标准 | 类型 |
|--------|---------|------|
| AC-5.1 | WHEN 读取 ArkUI-X 平台发现 THEN 应能看到 Android/iOS adapter 仅在对应 `target_os` 下声明平台，并通过 `cross_platform_support = true` 接入 ArkUI-X `ace_platforms`，证据为 `<ARKUI_X_ROOT>/foundation/arkui/ace_engine/ace_config.gni:332-354`、`<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/android/build/platform.gni:16-28`、`<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/ios/build/platform.gni:16-28` | 正常 |
| AC-5.2 | WHEN 读取 ArkUI-X 平台 config THEN Android config 应声明 `ANDROID_PLATFORM`、`NG_BUILD`、`SK_BUILD_FOR_ANDROID`、`CROSS_PLATFORM` 并把 `libace_target` 指向 Android 主产物 target `libarkui_android`；iOS config 应声明 `IOS_PLATFORM`、`NG_BUILD`、`PANDA_TARGET_IOS`、`SK_BUILD_FOR_IOS`、`CROSS_PLATFORM` 并把 `libace_target` 指向 iOS 主产物 target `arkui_ios`，证据为 `<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/android/build/config.gni:14-64`、`<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/ios/build/config.gni:14-80` | 正常 |
| AC-5.3 | WHEN 读取 ArkUI-X 主产物 THEN Android 应能定位 `libarkui_android` 对 `libace_static_android`、`ace_kit`、`ace_static_ndk` 等依赖，iOS 应能定位 `arkui_ios` 和组合后的 `libarkui_ios.framework`，证据为 `<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/android/build/BUILD.gn:25-55`、`<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/ios/build/BUILD.gn:26-97` | 正常 |
| AC-5.4 | WHEN 读取跨平台组件库 THEN 应能区分 OHOS `libarkui_*`、ArkUI-X Android `arkui_*` shared library 和 ArkUI-X iOS `libarkui_*.framework` 的产物形态，证据为 `adapter/ohos/build/BUILD.gn:18-107`、`adapter/ohos/build/BUILD.gn:108-158`、`adapter/ohos/build/BUILD.gn:137-165`、`<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/android/build/BUILD.gn:140-202`、`<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/ios/build/BUILD.gn:256-320` | 正常 |

### US-6: 识别异常分支与恢复检查路径

**作为** ArkUI 构建维护者
**我想要** 明确平台发现、框架分支、生成物和部件入口的异常分支与恢复检查路径
**以便** 构建异常时能按规格定位根因并恢复构建图

| AC编号 | 验收标准 | 类型 |
|--------|---------|------|
| AC-6.1 | WHEN 检查平台发现异常分支 THEN 未导出 `platforms`、缺少 `platform.name`、未声明 `cross_platform_support` 或 `target_os` 不匹配的 adapter 平台不会进入 `ace_platforms`，`current_platform` 仅覆盖 windows/mac/linux host 场景，证据为 `ace_config.gni:365-375`、`ace_config.gni:367-373`、`ace_config.gni:378-385` | 异常 |
| AC-6.2 | WHEN 检查框架与接口异常分支 THEN `build_ohos_sdk || is_arkui_x` 时 bridge 移除 `arkts_frontend` 依赖，`ace_bridge_engine` 断言 `platform` 只能是 `ohos` 或 `ohos_ng`，非 ArkUI-X 场景才定义 NDK headers 和 `libace_ndk_rom`，证据为 `frameworks/bridge/BUILD.gn:47-48`、`frameworks/bridge/BUILD.gn:84-85`、`build/ace_lib.gni:113-114`、`interfaces/native/BUILD.gn:18-32` | 异常 |
| AC-6.3 | WHEN 平台或 `libace` 共享库缺失 THEN 按扫描与导入条件检查 `platform.gni` 导出，并检查 `is_asan` 与 `ace_engine_feature_enable_libace` 决定的 fake group，证据为 `ace_config.gni:351-376`、`build/BUILD.gn:211-244` | 恢复 |
| AC-6.4 | WHEN 前端生成物或部件入口缺失 THEN 检查对应 `action` 的 outputs/deps、`bundle.json` 的 `group_type` 和组件库展开，证据为 `frameworks/bridge/declarative_frontend/BUILD.gn:115-142`、`bundle.json:141-155`、`adapter/ohos/build/BUILD.gn:108-158` | 恢复 |

## 验收追溯

| AC编号 | 关联规则 | 关联 Task | 验证方式 | 证据 |
|-------|----------|-----------|----------|------|
| AC-1.1 | R-1, R-7 | TASK-BUILD-STRUCTURE-1 | 源码审查 | `ace_config.gni:351-376` |
| AC-1.2 | R-1, R-8 | TASK-BUILD-STRUCTURE-1 | 源码审查 | `BUILD.gn:18-158`, `BUILD.gn:160-214`, `BUILD.gn:216-223` |
| AC-1.3 | R-1, R-9 | TASK-BUILD-STRUCTURE-1 | 源码审查 | `ace_config.gni:196-209` |
| AC-1.4 | R-1, R-21 | TASK-BUILD-STRUCTURE-2 | 源码审查 | `<OH_ROOT>/build.sh:47-55`, `<OH_ROOT>/build.sh:100-123`, `<OH_ROOT>/build.sh:208-214` |
| AC-2.1 | R-2, R-10 | TASK-BUILD-STRUCTURE-1 | 源码审查 | `build/BUILD.gn:20-37` |
| AC-2.2 | R-2, R-11 | TASK-BUILD-STRUCTURE-1 | 源码审查 | `build/BUILD.gn:40-85` |
| AC-2.3 | R-2, R-12 | TASK-BUILD-STRUCTURE-1 | 源码审查 | `build/ace_lib.gni:33-51` |
| AC-2.4 | R-2, R-13 | TASK-BUILD-STRUCTURE-1 | 源码审查 | `build/BUILD.gn:149-208`, `build/BUILD.gn:211-239` |
| AC-3.1 | R-3, R-14 | TASK-BUILD-STRUCTURE-1 | 源码审查 | `frameworks/bridge/BUILD.gn:18-94` |
| AC-3.2 | R-3, R-15 | TASK-BUILD-STRUCTURE-1 | 源码审查 | `frameworks/bridge/declarative_frontend/BUILD.gn:25-227` |
| AC-3.3 | R-3, R-16 | TASK-BUILD-STRUCTURE-1 | 源码审查 | `frameworks/bridge/arkts_frontend/arkoala_generator/BUILD.gn:71-186`, `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/BUILD.gn:186-205` |
| AC-4.1 | R-4, R-17 | TASK-BUILD-STRUCTURE-1 | 源码审查 | `interfaces/native/BUILD.gn:18-166`, `interfaces/napi/kits/BUILD.gn:53-98`, `interfaces/ets/BUILD.gn:18-59` |
| AC-4.2 | R-4, R-18 | TASK-BUILD-STRUCTURE-1 | 源码审查 | `advanced_ui_component/BUILD.gn:42-124`, `component_ext/BUILD.gn:14-22` |
| AC-4.3 | R-5, R-19 | TASK-BUILD-STRUCTURE-1 | 源码审查 | `test/unittest/BUILD.gn:24-88`, `test/benchmark/BUILD.gn:17-40` |
| AC-4.4 | R-4, R-20 | TASK-BUILD-STRUCTURE-1 | JSON 校验、源码审查 | `bundle.json:140-301` |
| AC-5.1 | R-6, R-22 | TASK-BUILD-STRUCTURE-2 | 源码审查（ArkUI-X 参考仓） | `<ARKUI_X_ROOT>/foundation/arkui/ace_engine/ace_config.gni:332-354`, `<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/android/build/platform.gni:16-28`, `<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/ios/build/platform.gni:16-28` |
| AC-5.2 | R-6, R-23 | TASK-BUILD-STRUCTURE-2 | 源码审查（ArkUI-X 参考仓） | `<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/android/build/config.gni:14-64`, `<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/ios/build/config.gni:14-80` |
| AC-5.3 | R-6, R-24 | TASK-BUILD-STRUCTURE-2 | 源码审查（ArkUI-X 参考仓） | `<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/android/build/BUILD.gn:25-55`, `<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/ios/build/BUILD.gn:26-97` |
| AC-5.4 | R-6, R-25 | TASK-BUILD-STRUCTURE-2 | 源码审查、源码审查（ArkUI-X 参考仓） | `adapter/ohos/build/BUILD.gn:18-107`, `adapter/ohos/build/BUILD.gn:108-158`, `adapter/ohos/build/BUILD.gn:137-165`, `<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/android/build/BUILD.gn:140-202`, `<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/ios/build/BUILD.gn:256-320` |
| AC-6.1 | R-26, R-27, R-28, R-32, R-33, R-38 | TASK-BUILD-STRUCTURE-2 | 源码审查 | `ace_config.gni:365-375`, `ace_config.gni:378-385`, `adapter/ohos/build/platform.gni:17-38` |
| AC-6.2 | R-29, R-30, R-31 | TASK-BUILD-STRUCTURE-2 | 源码审查 | `frameworks/bridge/BUILD.gn:47-48`, `frameworks/bridge/BUILD.gn:84-85`, `build/ace_lib.gni:113-114`, `interfaces/native/BUILD.gn:18-32` |
| AC-6.3 | R-34, R-35 | TASK-BUILD-STRUCTURE-2 | 源码审查 | `ace_config.gni:351-376`, `build/BUILD.gn:211-244` |
| AC-6.4 | R-36, R-37, R-39 | TASK-BUILD-STRUCTURE-2 | 源码审查 | `frameworks/bridge/declarative_frontend/BUILD.gn:115-142`, `bundle.json:141-155`, `adapter/ohos/build/BUILD.gn:108-158` |


## 规则定义

> **统一规则表，取消 FR/BR/EX/RC 四分类。** 类型标签：**行为**（正常路径下的系统行为）、**边界**（输入/状态的临界点）、**异常**（非法输入或异常状态的处理）、**恢复**（系统异常后的恢复策略）。

| 规则ID | 类型 | 触发条件 | 预期行为 | 边界/约束 | 关联AC |
|--------|------|----------|----------|-----------|--------|
| R-1 | 行为 | — | 全局构建变量、part/subsystem、平台列表必须以 `ace_config.gni` 和顶层 `BUILD.gn` 为入口，不能从单个子模块 BUILD.gn 反推全局构建语义。 | — | AC-1.1, AC-1.2, AC-1.3 |
| R-2 | 行为 | — | 主库输出必须经由 `build/BUILD.gn` 和 `build/ace_lib.gni` 的聚合模板描述，不能把 core、bridge、base 的 source_set 当作最终发布库。 | — | AC-2.1, AC-2.2, AC-2.3, AC-2.4 |
| R-3 | 行为 | — | 前端生成物必须作为 GN target 参与依赖图，declarative JS、Arkoala IDL、static ABC 均需要记录 action/source_set/copy 链路。 | — | AC-3.1, AC-3.2, AC-3.3 |
| R-4 | 行为 | — | 接口包、扩展组件和部件入口必须同时检查 BUILD.gn 与 `bundle.json`，其中 `bundle.json` 负责 OpenHarmony 部件分组和 inner kit 元数据。 | — | AC-4.1, AC-4.2, AC-4.4 |
| R-5 | 行为 | — | 构建结构验证以可执行目标和构建入口为准，单测/benchmark 入口由 `test/unittest/BUILD.gn` 和 `test/benchmark/BUILD.gn` 定义。 | — | AC-4.3 |
| R-6 | 行为 | — | ArkUI-X Android/iOS 构建分析必须查看 ArkUI-X 仓同相对目录下的 Android/iOS adapter 构建目录，不能只依据 OpenHarmony 仓内 `adapter/ohos` 和 `adapter/preview` 判断平台覆盖。 | — | AC-5.1, AC-5.2, AC-5.3, AC-5.4 |
| R-7 | 行为 | — | `ace_platforms` 通过扫描 `adapter/` 并导入各 adapter 的 `platform.gni` 形成，ArkUI-X 仅接受声明 `cross_platform_support` 的平台，见 `ace_config.gni:351-376`。 | — | AC-1.1 |
| R-8 | 行为 | — | 顶层 `ace_config` 注入 include_dirs、defines、cflags、PGO/coverage/平台差异，`ace_test_config` 与 `ace_coverage_config` 提供测试与覆盖率配置，见 `BUILD.gn:18-158`、`BUILD.gn:160-214`、`BUILD.gn:216-223`。 | — | AC-1.2 |
| R-9 | 行为 | — | `ace_engine_subsystem` 固定为 `arkui`；`ace_engine_part` 在 standard system 下为 `ace_engine`，ArkUI-X 下为 `ace_engine_cross`，其他场景为 `ace_engine_full`，见 `ace_config.gni:196-209`。 | — | AC-1.3 |
| R-10 | 行为 | — | `build/BUILD.gn` 对每个 `ace_platforms` 项生成 `libace_static_<platform>`，见 `build/BUILD.gn:20-37`。 | — | AC-2.1 |
| R-11 | 行为 | — | 分离 engine 库只在 OHOS 构建分支生成，且受 `use_build_in_js_engine`、`js_engines`、`use_js_debug`、`js_pa_support` 控制，见 `build/BUILD.gn:40-85`。 | — | AC-2.2 |
| R-12 | 行为 | — | `libace_static` 固定依赖 `frameworks/base:ace_base_$platform`，并按 NG/ArkUI-X 与旧模式选择 bridge/core，见 `build/ace_lib.gni:33-51`。 | — | AC-2.3 |
| R-13 | 行为 | — | `libace_compatible` 和可选 `libace` 是共享库输出层；ASan 或未启用 `ace_engine_feature_enable_libace` 时 `libace` 为 fake group，见 `build/BUILD.gn:149-208`、`build/BUILD.gn:211-244`。 | — | AC-2.4 |
| R-14 | 行为 | — | `framework_bridge` 和 `framework_bridge_ng` 是前端 bridge 聚合模板，并按 `ace_platforms` 实例化，见 `frameworks/bridge/BUILD.gn:18-116`。 | — | AC-3.1 |
| R-15 | 行为 | — | declarative 前端通过平台条件选择 NG/旧 source，并通过 `action` 与 `gen_obj` 把 JS 资源纳入 native 构建，见 `frameworks/bridge/declarative_frontend/BUILD.gn:25-227`。 | — | AC-3.2 |
| R-16 | 行为 | — | 静态 ArkTS 生成链通过 `idlize_gen` 暴露生成依赖，通过 `components_compile_abc` 和 `components_abc` 产出 static ABC，见 `frameworks/bridge/arkts_frontend/arkoala_generator/BUILD.gn:181-186`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/BUILD.gn:186-205`。 | — | AC-3.3 |
| R-17 | 行为 | — | NDK、NAPI、ANI 输出分别由 `ace_ndk`、`napi_group`、`ace_ani_package` 聚合，见 `interfaces/native/BUILD.gn:38-166`、`interfaces/napi/kits/BUILD.gn:86-98`、`interfaces/ets/BUILD.gn:18-59`。 | — | AC-4.1 |
| R-18 | 行为 | — | 高级组件和扩展组件分别由 `advanced_ui_component` 与 `component_ext` group 聚合，见 `advanced_ui_component/BUILD.gn:70-124`、`component_ext/BUILD.gn:14-22`。 | — | AC-4.2 |
| R-19 | 行为 | — | 单测和 benchmark 分别由 `unittest`、`linux_unittest_capi`、`run_linux_unittest_capi`、`benchmark`、`benchmark_linux` 等 group/action 聚合，见 `test/unittest/BUILD.gn:24-88`、`test/benchmark/BUILD.gn:23-40`。 | — | AC-4.3 |
| R-20 | 行为 | — | `bundle.json` 的 `group_type` 与 `inner_kits` 定义部件级入口和头文件暴露，见 `bundle.json:140-301`。 | — | AC-4.4 |
| R-21 | 行为 | — | OpenHarmony 根 `build.sh` 先定位包含 `.gn` 的源码根，再设置 prebuilts Python/Node/OHPM PATH，最后调用 `build/hb/main.py build`，见 `<OH_ROOT>/build.sh:47-55`、`<OH_ROOT>/build.sh:100-123`、`<OH_ROOT>/build.sh:208-214`。 | — | AC-1.4 |
| R-22 | 行为 | — | ArkUI-X Android/iOS adapter 在 `target_os` 匹配时声明平台，并以 `cross_platform_support = true` 通过 ArkUI-X `ace_config.gni` 过滤，见 `<ARKUI_X_ROOT>/foundation/arkui/ace_engine/ace_config.gni:332-354`、`<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/android/build/platform.gni:16-28`、`<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/ios/build/platform.gni:16-28`。 | ArkUI-X 参考仓路径，不在本仓核验范围 | AC-5.1 |
| R-23 | 行为 | — | ArkUI-X Android/iOS 平台 config 通过 defines、feature flags、`platform_deps` 和 `libace_target` 承接平台差异，见 `<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/android/build/config.gni:14-64`、`<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/ios/build/config.gni:14-80`。 | ArkUI-X 参考仓路径，不在本仓核验范围 | AC-5.2 |
| R-24 | 行为 | — | ArkUI-X Android 主产物为 `libarkui_android`，iOS 主产物为 `arkui_ios` 并组合为 `libarkui_ios.framework`，见 `<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/android/build/BUILD.gn:25-55`、`<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/ios/build/BUILD.gn:26-97`。 | ArkUI-X 参考仓路径，不在本仓核验范围 | AC-5.3 |
| R-25 | 行为 | — | OHOS、ArkUI-X Android、ArkUI-X iOS 的组件库打包形态不同：OHOS 由 `component_modules` 清单展开为 `libarkui_*` 共享库并纳入 `ace_packages`，Android 使用 `arkui_*` shared library，iOS 使用 `libarkui_*.framework`，见 `adapter/ohos/build/BUILD.gn:18-107`、`adapter/ohos/build/BUILD.gn:108-158`、`adapter/ohos/build/BUILD.gn:137-165`、`<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/android/build/BUILD.gn:140-202`、`<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/ios/build/BUILD.gn:256-320`。 | OHOS 路径已核验；ArkUI-X 路径为参考仓 | AC-5.4 |
| R-26 | 异常 | — | 如果 adapter 未导出 `platforms` 或 platform 缺少 `name`，当前 `ace_config.gni` 流程不会把该 platform 加入 `ace_platforms`，见 `ace_config.gni:365-375`。 | — | AC-6.1 |
| R-27 | 异常 | — | ArkUI-X 构建下，即使 adapter 声明 platform，也必须满足 `platform.cross_platform_support` 才会加入 `ace_platforms`，见 `ace_config.gni:367-373`。 | — | AC-6.1 |
| R-28 | 异常 | — | `current_platform` 只在 `use_mingw_win`、`use_mac`、`use_linux` 场景按 host 类平台赋值，不表示 OHOS 平台选择，见 `ace_config.gni:378-385`。 | — | AC-6.1 |
| R-29 | 异常 | — | `framework_bridge` 在 `build_ohos_sdk || is_arkui_x` 时移除 `arkts_frontend` 依赖，见 `frameworks/bridge/BUILD.gn:47-48`；NG bridge 在 ArkUI-X 下也移除该依赖，见 `frameworks/bridge/BUILD.gn:84-85`。 | — | AC-6.2 |
| R-30 | 异常 | — | `ace_bridge_engine` 模板断言 `platform` 只能是 `ohos` 或 `ohos_ng`，见 `build/ace_lib.gni:113-114`。 | — | AC-6.2 |
| R-31 | 异常 | — | 只有非 ArkUI-X 场景才在 `interfaces/native/BUILD.gn` 定义 NDK headers 和 `libace_ndk_rom`，ArkUI-X 场景的 NDK 聚合由 ArkUI-X 仓 adapter 的静态 NDK target 承接，见 `interfaces/native/BUILD.gn:18-32`。 | ArkUI-X 承接路径为参考仓 | AC-6.2 |
| R-32 | 异常 | — | ArkUI-X adapter 即使存在于参考仓，也只有在 `target_os` 分别等于 `android` 或 `ios` 时才向 `platforms` 追加平台，见 `<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/android/build/platform.gni:18-28`、`<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/ios/build/platform.gni:18-28`。 | ArkUI-X 参考仓路径，不在本仓核验范围 | AC-6.1 |
| R-33 | 异常 | — | OpenHarmony 仓内 `adapter/ohos/build/platform.gni` 通过 `is_standard_system && !is_arkui_x` 判定，在 ArkUI-X 下不会声明 OHOS standard 平台，见 `adapter/ohos/build/platform.gni:17-38`。 | — | AC-6.1 |
| R-34 | 恢复 | — | 当新增平台未出现在构建图中时，应先检查对应 adapter 目录的 `build/platform.gni` 是否被 `build/search.py` 扫描到、是否导出 `platforms`、是否包含 `platform.name`，对应流程见 `ace_config.gni:351-376`。 | — | AC-6.3 |
| R-35 | 恢复 | — | 当 `libace` 未生成共享库时，应检查 `is_asan` 和 `ace_engine_feature_enable_libace`；条件不满足时当前实现生成 fake group，见 `build/BUILD.gn:211-244`。 | — | AC-6.3 |
| R-36 | 恢复 | — | 当前端生成物缺失时，应检查对应 `action` 的 outputs、deps 与输入文件，例如 state management JS 输出见 `frameworks/bridge/declarative_frontend/BUILD.gn:115-142`，static ABC 输出见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/BUILD.gn:186-205`。 | — | AC-6.4 |
| R-37 | 恢复 | — | 当部件打包缺少 framework 或 service 入口时，应检查 `bundle.json` 的 `component.build.group_type`，见 `bundle.json:141-155`。 | — | AC-6.4 |
| R-38 | 恢复 | — | 当 ArkUI-X Android/iOS 平台没有进入构建图时，应先检查对应 `target_os`、`cross_platform_support` 和 `config.gni` 导入是否满足，见 `<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/android/build/platform.gni:18-28`、`<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/ios/build/platform.gni:18-28`。 | ArkUI-X 参考仓路径，不在本仓核验范围 | AC-6.3 |
| R-39 | 恢复 | — | 当 ArkUI-X 组件库产物缺失时，应按平台检查 `component_modules` 展开和 `libace_target` 指向，OHOS 对照实现见 `adapter/ohos/build/BUILD.gn:108-158`，Android 见 `<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/android/build/BUILD.gn:140-202`，iOS 见 `<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/ios/build/BUILD.gn:256-320`。 | OHOS 路径已核验；ArkUI-X 路径为参考仓 | AC-6.4 |

---

## 验证映射

| 编号 | 对应规格项 | 验证方式 | 验证重点 |
|------|------------|----------|----------|
| VM-1 | AC-1.1, AC-1.2, AC-1.3 | 源码审查 | 平台发现、全局 config、part/subsystem 来源。断言：`ace_config.gni:351-376` 覆盖 `ace_platforms` 初始化到过滤闭环；`BUILD.gn:18-158`、`BUILD.gn:160-214`、`BUILD.gn:216-223` 分别包含 `ace_config`、`ace_test_config`、`ace_coverage_config` 定义。 |
| VM-2 | AC-2.1, AC-2.2, AC-2.3, AC-2.4 | 源码审查、目标构建 | 主库聚合与 NG/旧框架分支。可执行检查：`gn ls out/<product>/ //foundation/arkui/ace_engine/build:libace_static_ohos`、`gn ls out/<product>/ //foundation/arkui/ace_engine/build:libace` 能解析；`libace` 条件不满足时应解析为 fake group。 |
| VM-3 | AC-3.1, AC-3.2, AC-3.3 | 源码审查、增量构建 | bridge 模板、JS object、IDL 生成、ABC 输出。断言：`components_compile_abc` 的 declared outputs 为 `modules_static.abc`，`components_abc` 复制输出 `components.abc`。 |
| VM-4 | AC-4.1, AC-4.2, AC-4.4 | 源码审查、`python3 -m json.tool bundle.json` | 接口包、扩展组件、部件元数据。断言：`python3 -m json.tool bundle.json` 退出码为 0，且 `component.build.group_type` 含 `fwk_group`、`service_group`。 |
| VM-5 | AC-4.3 | 目标构建 | 单测和 benchmark 入口解析。可执行检查：`gn ls out/<product>/ //foundation/arkui/ace_engine/test/unittest:unittest` 与 `gn ls out/<product>/ //foundation/arkui/ace_engine/test/benchmark:benchmark` 能解析。 |
| VM-6 | AC-1.4 | 源码审查 | OpenHarmony 根构建入口、prebuilts 环境和 hb build 调用。 |
| VM-7 | AC-5.1, AC-5.2, AC-5.3, AC-5.4 | 源码审查（ArkUI-X 参考仓） | ArkUI-X Android/iOS 平台注入、config、主产物和组件库打包形态。断言：OHOS 侧 `adapter/ohos/build/BUILD.gn:108-158` 按 `component_modules` 展开 `libarkui_*` 共享库；ArkUI-X 侧引用标注为参考仓证据。 |
| VM-8 | AC-6.1, AC-6.2, AC-6.3, AC-6.4 | 源码审查、异常注入推演 | 异常与恢复分支。断言：`ace_config.gni:365-375` 的过滤条件可逐一推导缺失 `platforms`/`name`/`cross_platform_support` 的排除路径；`build/BUILD.gn:240-244` fake group 与 `is_asan`/`ace_engine_feature_enable_libace` 条件一一对应。 |

## API 变更分析

### 新增 API

| API 名称 | 类型 | 功能描述 | 关联 AC |
|----------|------|----------|---------|
| 无 | N/A | 本 Feature 不新增 ArkTS、C API、NAPI 或 ABI。 | AC-1.1 至 AC-5.4 |

### 变更/废弃 API

| API 名称 | 变更类型 | 关联 AC |
|----------|----------|---------|
| 无 | N/A | AC-1.1 至 AC-5.4 |

## 接口规格

### 接口定义

> 本特性为已有实现补录，接口行为定义详见上方规则定义和用户故事。

无新增接口规格。

---

## 兼容性声明

- **已有 API 行为变更:** 否。本 Feature 只补录现有 BUILD.gn 结构，不改变 ArkTS、C API、NAPI、ANI 或运行时行为。
- **配置文件格式变更:** 否。不修改 BUILD.gn/gni 或 bundle.json 格式。
- **数据存储格式变更:** 否。
- **最低支持版本:** N/A（内部构建结构补录）。
- **API 版本号策略:** N/A。外部 API 版本不受影响。

## 架构约束

| 关键约束 | 约束说明 | 影响 AC |
|----------|----------|---------|
| 平台发现集中在 `ace_config.gni` | 新平台通过 adapter 的 `platform.gni` 进入 `ace_platforms`，见 `ace_config.gni:351-376`。 | AC-1.1, AC-6.1, AC-6.3 |
| 根构建入口在 OpenHarmony 根目录 | `build.sh` 负责源码根定位、prebuilts 环境和 hb build 调用，不属于 ace_engine 子目录 BUILD.gn，见 `<OH_ROOT>/build.sh:47-55`、`<OH_ROOT>/build.sh:100-123`、`<OH_ROOT>/build.sh:208-214`。 | AC-1.4 |
| 主库聚合集中在 `build/` | `build/BUILD.gn` 生成共享库和静态聚合 target，`build/ace_lib.gni` 选择 base/core/bridge 依赖，见 `build/BUILD.gn:20-85`、`build/ace_lib.gni:20-137`。 | AC-2.1, AC-2.2, AC-2.3, AC-2.4 |
| 生成物显式声明输入输出 | JS、IDL、ABC 生成均通过 GN target 声明 outputs/deps，见 `frameworks/bridge/declarative_frontend/BUILD.gn:115-227`、`frameworks/bridge/arkts_frontend/arkoala_generator/BUILD.gn:89-140`。 | AC-3.2, AC-3.3, AC-6.4 |
| 部件入口由 `bundle.json` 承接 | `bundle.json` 的 `group_type` 和 `inner_kits` 补充 BUILD.gn 以外的部件元数据，见 `bundle.json:140-301`。 | AC-4.4, AC-6.4 |
| ArkUI-X 平台差异由 adapter 承接 | ArkUI-X Android/iOS 在参考仓同相对目录下通过 `platform.gni`、`config.gni` 和平台 BUILD.gn 定义平台、宏和产物，见 `<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/android/build/platform.gni:16-28`、`<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/android/build/config.gni:14-64`、`<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/android/build/BUILD.gn:25-55`、`<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/ios/build/platform.gni:16-28`、`<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/ios/build/config.gni:14-80`、`<ARKUI_X_ROOT>/foundation/arkui/ace_engine/adapter/ios/build/BUILD.gn:26-97`。 | AC-5.1, AC-5.2, AC-5.3, AC-5.4 |
| 不修改公共 API 或依赖 | 本补录不新增 BUILD.gn deps、不修改接口签名、不手工编辑 generated 文件。 | AC-1.1, AC-1.2, AC-1.3, AC-1.4, AC-2.1, AC-2.2, AC-2.3, AC-2.4, AC-3.1, AC-3.2, AC-3.3, AC-4.1, AC-4.2, AC-4.3, AC-4.4, AC-5.1, AC-5.2, AC-5.3, AC-5.4, AC-6.1, AC-6.2, AC-6.3, AC-6.4 |

## 非功能性需求

| 类型 | 指标/阈值 | 验证方式 | 证据 |
|------|-----------|----------|------|
| 性能 | 不引入新增构建步骤，不改变现有增量构建输入输出。 | 文档差异审查。 | 本次只更新 `design.md` 和 Feat-01 规格文档。 |
| 内存 | 不改变编译器、链接器和生成脚本内存占用。 | 文档差异审查。 | 无 BUILD.gn 变更。 |
| 安全 | 不新增外部依赖、权限或运行时入口。 | 文档差异审查。 | API 变更分析为空。 |
| 可靠性 | 本仓（OpenHarmony）内的构建结构结论可由 file:line 追溯；以 `<ARKUI_X_ROOT>` 前缀标注的 ArkUI-X 路径属于跨仓参考证据，不在本仓核验范围内。 | 源码审查。 | 本文 AC 与规则引用现有源码行，并明确区分已核验 OHOS 路径与 ArkUI-X 参考路径。 |
| 问题定位 | 根构建入口、主库、前端生成物、接口包、测试入口和 ArkUI-X adapter 均给出定位路径。 | 源码审查。 | US-1 至 US-5。 |

## 多设备适配声明

| 设备类型 | 行为差异 | 规格/约束 | 验证方式 | 证据 |
|----------|----------|-----------|----------|------|
| 手机 | 无差异 | — | — | — |
| 平板 | 无差异 | — | — | — |
| 折叠屏 | 无差异 | — | — | — |

---

## 全局特性影响

| 特性 | 适用？ | 结论 | 关联场景 |
|------|--------|------|----------|
| 无障碍 | 否 | 不改变运行时无障碍实现。 | N/A |
| 大字体 | 否 | 不改变组件布局和文本行为。 | N/A |
| 深色模式 | 否 | 不改变主题或渲染行为。 | N/A |
| 多窗口/分屏 | 否 | 不改变运行时窗口行为。 | N/A |
| 多用户 | 否 | 不改变运行时账户或数据隔离。 | N/A |
| 版本升级 | 是 | 记录当前构建结构，帮助后续升级保持 target、adapter 和 bundle 入口兼容。 | AC-2.1 至 AC-5.4 |
| 生态兼容 | 是 | NDK/NAPI/ANI、bundle 入口和 ArkUI-X Android/iOS 产物形态不变，补录有助于发布产物核对。 | AC-4.1, AC-4.4, AC-5.3, AC-5.4 |

## 行为场景（可选，Gherkin）

```gherkin
Feature: BUILD.gn 结构
  作为 ArkUI 构建维护者
  我想要追溯 ace_engine 构建图的入口、聚合和输出
  以便定位构建失败和评估后续构建变更

  Scenario: 平台列表从 adapter 发现
    Given 维护者打开 ace_config.gni
    When 检查 ace_platforms 的赋值过程
    Then 能看到 adapter 目录扫描、platform.gni 导入和 platform.name 过滤
    And ArkUI-X 场景额外要求 cross_platform_support

  Scenario: 根构建入口进入部件构建图
    Given 维护者打开 OpenHarmony 根目录 build.sh
    When 检查源码根定位、prebuilts 环境配置和 hb build 调用
    Then 能看到 build.sh 从包含 .gn 的源码根启动构建
    And 非 ohos-sdk 构建会追加 prebuilt sdk 参数后调用 build/hb/main.py build

  Scenario: 主库聚合选择 NG 或旧框架
    Given 维护者打开 build/BUILD.gn 和 build/ace_lib.gni
    When 检查 libace_static 模板和 libace_compatible/libace 目标
    Then 能看到 libace_static_<platform> 按 ace_platforms 实例化
    And ohos_ng 或 ArkUI-X 分支依赖 NG bridge/core
    And 旧模式分支依赖旧 bridge/core

  Scenario: 前端生成物进入 GN 依赖图
    Given 维护者打开 declarative_frontend 和 arkoala_generator 的 BUILD.gn
    When 检查 action、gen_obj、idlize_gen 和 components_compile_abc
    Then 能看到 JS、IDL 和 static ABC 的 declared outputs
    And dependent target 通过 deps/public_deps 追踪这些生成物

  Scenario: 发布和测试入口可定位
    Given 维护者打开 interfaces、advanced_ui_component、component_ext、test 和 bundle.json
    When 检查 group、shared_library、unittest、benchmark 和 group_type
    Then 能定位 NDK/NAPI/ANI 包、扩展组件、单测、benchmark 和部件入口

  Scenario: ArkUI-X Android 和 iOS adapter 接入构建图
    Given 维护者打开 ArkUI-X 仓的 Android/iOS adapter 构建目录
    When 检查 platform.gni、config.gni 和 BUILD.gn
    Then 能看到 Android 和 iOS 按 target_os 注入 cross_platform_support 平台
    And 能定位 libarkui_android、arkui_ios、libarkui_ios.framework 及组件库 package 形态
```

## Spec 自审清单

- [x] 无"待定""TBD""TODO"等占位符
- [x] 所有 AC 使用 WHEN/THEN 格式，可独立测试
- [x] 范围边界明确（做什么/不做什么清晰）
- [x] 无语义模糊表述（"快速""稳定""尽可能"等）
- [x] AC 与业务规则/异常规则/恢复契约交叉一致

## context-references

```yaml
context-queries:
  - repo: "OpenHarmony/foundation_arkui_ace_engine"
    query: "ace_engine BUILD.gn platform discovery libace_static aggregation"
  - repo: "OpenHarmony/foundation_arkui_ace_engine"
    query: "declarative_frontend arkoala_generator idlize_gen static abc BUILD.gn"
  - repo: "OpenHarmony/foundation_arkui_ace_engine"
    query: "interfaces native napi ets bundle.json unittest benchmark build targets"
  - repo: "ArkUI-X/foundation_arkui_ace_engine"
    query: "adapter android ios platform.gni config.gni libarkui_android arkui_ios component frameworks"
```

**关键文档：** `specs/01-architecture/01-architecture-design/01-build-system/design.md`
