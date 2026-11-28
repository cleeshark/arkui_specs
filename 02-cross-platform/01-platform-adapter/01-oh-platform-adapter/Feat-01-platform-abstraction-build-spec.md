# 特性规格

## 概述

| 属性 | 值 |
|------|-----|
| 特性名称 | 平台抽象基类与构建适配 |
| 特性编号 | Func-02-01-01-Feat-01 |
| 所属 Epic | 跨平台适配层 |
| 优先级 | P1 |
| 目标版本 | API 9+ |
| SIG 归属 | ArkUI SIG |
| 状态 | Baselined |
| 复杂度 | 标准 |

## 本次变更范围（Delta）

> 全新特性补录，无存量变更。本节跳过。

## 输入文档

- 源码路径：`adapter/ohos/entrance/` + `adapter/ohos/build/` + `frameworks/core/common/`
- 设计文档：`02-cross-platform/01-platform-adapter/01-oh-platform-adapter/design.md`

## 用户故事

### US-1: Container 抽象基类与 AceContainer 适配

**作为** ACE 引擎开发者
**我想要** Container 抽象基类定义完整的容器生命周期和查询接口，OHOS AceContainer 实现所有接口并集成 Rosen Window 和多实例管理
**以便** 多运行模式容器行为可追溯、可验证

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-1.1 | WHEN AceContainer(Container+JsMessageDispatcher) 构造 THEN 实现所有 Container 纯虚方法 + JsMessageDispatcher Dispatch/DispatchPluginError | 正常 |
| AC-1.2 | WHEN AceContainer::Initialize THEN 仅条件性调用 InitializeFrontend（DECLARATIVE_JS/STATIC_HYBRID_DYNAMIC/DYNAMIC_HYBRID_STATIC 类型跳过前端初始化）；管线/TaskExecutor/AssetManager 在 UIContentImpl::CommonInitialize 中分别初始化，不在 Initialize() 中 | 正常 |
| AC-1.3 | WHEN AceContainer::Destroy THEN 管线先销毁（异步 PostTask 到 UI 线程），前端后销毁（异步 PostTask 到 JS 线程）；子容器只销毁管线并提前返回；View 在 DestroyView() 中独立销毁 | 正常 |
| AC-1.4 | WHEN AceContainer::IsMainWindow/IsSubWindow/IsDialogWindow THEN 返回对应窗口类型标识 | 正常 |
| AC-1.5 | WHEN AceContainer::IsFormRender/IsUseStageModel THEN 返回卡片渲染/Stage模型标识 | 正常 |
| AC-1.6 | WHEN AceContainer::IsFreeMultiWindow/IsSceneBoardWindow THEN 返回自由多窗/场景板标识 | 正常 |
| AC-1.7 | WHEN DialogContainer(AceContainer子类) THEN IsDialogContainer()返回 true | 正常 |
| AC-1.8 | WHEN PaContainer(Container子类) THEN 无 UI 渲染，仅数据/服务能力 | 正常 |
| AC-1.9 | WHEN ContainerScope RAII 构造 THEN 设置当前实例 ID；析构恢复 | 正常 |
| AC-1.10 | WHEN Container::Current() THEN 返回当前线程的 Container 实例 | 正常 |
| AC-1.11 | WHEN ContainerType 枚举 THEN 非连续赋值：STAGE=1/FA=2/PA_SERVICE=3/PA_DATA=4/PA_FORM=5/FA_SUBWINDOW=6/DC=7/WINDOW_FREE=9(值8缺失)/COMPONENT_SUBWINDOW=10/PLUGIN_SUBCONTAINER=20，ID 范围分区每种 100000 个 ID | 边界 |
| AC-1.12 | WHEN AceContainer::Dispatch THEN 当前为空实现（保留 JsMessageDispatcher 接口占位，直接返回，不做任何分发）；WHEN DispatchSync THEN 空函数体 no-op（resData/position 输出为零值） | 正常 |

### US-2: AceApplicationInfo 适配

**作为** ACE 引擎开发者
**我想要** AceApplicationInfoImpl 正确桥接 OHOS 应用信息管理
**以便** Locale、API 版本判定和 RTL 行为可追溯

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-2.1 | WHEN AceApplicationInfo::GetInstance() THEN 返回 OHOS AceApplicationInfoImpl 单例 | 正常 |
| AC-2.2 | WHEN SetLocale THEN 通过 ResourceManager + Localization 设置语言 | 正常 |
| AC-2.3 | WHEN ChangeLocale THEN 调用 OHOS ResourceManager 更新语言 | 正常 |
| AC-2.4 | WHEN GreatOrEqualTargetAPIVersion THEN 比较目标 API 版本 | 正常 |
| AC-2.5 | WHEN IsRightToLeft THEN 判断 RTL 方向 | 正常 |

### US-3: PlatformWindow 抽象与工厂

**作为** ACE 引擎开发者
**我想要** PlatformWindow 抽象基类定义 VSync 和根节点接口，PlatformWindow::Create 无条件返回 Platform::RSWindow，实际渲染后端选择在 AceContainer::SetView 中通过 ENABLE_ROSEN_BACKEND 宏决定
**以便** 渲染后端选择路径可定位、可验证

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-3.1 | WHEN PlatformWindow::Create(AceView*) THEN 无条件返回 Platform::RSWindow（无构建目标条件分支）；实际渲染后端选择在 AceContainer::SetView 中通过 ENABLE_ROSEN_BACKEND 编译宏决定：启用时直接创建 NG::RosenWindow（跳过 PlatformWindow::Create），未启用时走 PlatformWindow::Create → Platform::RSWindow 旧管线路径 | 正常 |
| AC-3.2 | WHEN RequestFrame/RegisterVsyncCallback THEN 请求/注册 VSync | 正常 |
| AC-3.3 | WHEN SetRootRenderNode THEN 设置根渲染节点 | 正常 |
| AC-3.4 | WHEN PlatformResRegister::OnMethodCall THEN 处理平台方法调用 | 正常 |
| AC-3.5 | WHEN JsMessageDispatcher::Dispatch THEN OHOS AceContainer 实现当前为空（与 AC-1.12 一致，保留接口占位）；WHEN DispatchSync THEN 空函数体 no-op | 正常 |

### US-4: 构建系统适配（GN 宏体系）

**作为** ACE 引擎开发者
**我想要** `adapter/ohos/build/` 的 platform/common/config/config_ng gni 与根目录 `ace_config.gni` 正确控制平台选择、宏定义和编译变体
**以便** OHOS/ohos_ng/ArkUI-X/Preview 变体边界可定位、可复现

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-4.1 | WHEN is_ohos_standard_system=true THEN 启用 OHOS 标准系统变体 | 正常 |
| AC-4.2 | WHEN is_arkui_x=true THEN CROSS_PLATFORM 宏定义，禁用 OHOS 子系统调用 | 正常 |
| AC-4.3 | WHEN enable_rosen_backend=true THEN ENABLE_ROSEN_BACKEND 宏 | 正常 |
| AC-4.4 | WHEN ohos_ng 变体 THEN NG_BUILD 定义，禁用 form/plugin | 正常 |
| AC-4.5 | WHEN 根 ace_config.gni 扫描 adapter/ THEN 每个适配器目录的 platform.gni 注册 platforms 列表 | 正常 |
| AC-4.6 | WHEN #ifndef CROSS_PLATFORM THEN 排除 OHOS 子系统调用(~50+位置) | 边界 |
| AC-4.7 | WHEN #ifdef ENABLE_ROSEN_BACKEND THEN 选择 Rosen 路径(~30+位置) | 边界 |
| AC-4.8 | WHEN Preview 平台构建 THEN 使用 adapter/preview/ 实现 | 正常 |

### US-5: UIContentImpl 入口适配

**作为** ACE 引擎开发者
**我想要** UIContentImpl 作为 OHOS 系统级入口委托到 AceContainer
**以便** 系统入口与容器实现解耦、生命周期可追溯

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-5.1 | WHEN UIContentImpl::Initialize THEN 委托 InitializeInner→CommonInitialize（~675 行初始化编排链），依次完成：设备属性/API 版本/新管线判定/AssetManager 创建/Container 创建与配置/View 创建与后端选择(SetView)/窗口监听注册/安全区初始化/LocalStorage 配置 等 30+ 步骤；AceContainer::Initialize() 仅是其中一步条件性调用 | 正常 |
| AC-5.2 | WHEN RunPage/RunPageByName THEN 运行页面 | 正常 |
| AC-5.3 | WHEN Destroy THEN 销毁 AceContainer | 正常 |
| AC-5.4 | WHEN Foreground/Background THEN 前后台切换 | 正常 |
| AC-5.5 | WHEN OnConfigurationUpdated THEN 配置变更传播 | 正常 |

## 验收追溯

| AC编号 | 关联规则 | 关联 Task | 验证方式 | 证据 |
|----|----------|-----------|----------|------|
| AC-1.1, AC-1.2, AC-1.3, AC-1.4, AC-1.5, AC-1.6, AC-1.7, AC-1.8, AC-1.9, AC-1.10, AC-1.11, AC-1.12 | R-1, R-2, R-3, R-4, R-5, R-6, R-7, R-8, R-9, R-10, R-11, R-12 | TASK-F01-01 | 源码审查、单测 | `adapter/ohos/entrance/ace_container.h:126`, `adapter/ohos/entrance/ace_container.h:365-367`, `adapter/ohos/entrance/ace_container.cpp:2547-2552`, `frameworks/core/common/js_message_dispatcher.h:26-44`, `frameworks/core/common/container_consts.h:22-38`, `adapter/ohos/entrance/dialog_container.h:35-42`, `adapter/ohos/entrance/pa_container.h:52`, `test/unittest/base/container_test.cpp`, `test/unittest/frameworks/core/common/container_scope_test.cpp` |
| AC-2.1, AC-2.2, AC-2.3, AC-2.4, AC-2.5 | R-13, R-14, R-15, R-16, R-17 | TASK-F01-02 | 源码审查、单测 | `adapter/ohos/entrance/ace_application_info.h:31-40`, `adapter/ohos/entrance/ace_application_info.cpp:40-85`, `frameworks/core/common/ace_application_info.h:123-176`, `adapter/preview/entrance/ace_application_info.h` |
| AC-3.1, AC-3.2, AC-3.3, AC-3.4, AC-3.5 | R-18, R-19, R-20, R-21, R-22 | TASK-F01-03 | 源码审查、单测 | `frameworks/core/common/platform_window.h:43-54`, `frameworks/core/common/platform_res_register.h:29-39`, `adapter/ohos/build/common.gni:195-197` |
| AC-4.1, AC-4.2, AC-4.3, AC-4.4, AC-4.5, AC-4.6, AC-4.7, AC-4.8 | R-23, R-24, R-25, R-26, R-27, R-28, R-29, R-30 | TASK-F01-04 | 编译检查、源码审查 | `adapter/ohos/build/platform.gni:17-38`, `adapter/ohos/build/common.gni:195-197`, `adapter/ohos/build/config_ng.gni:19`, `adapter/ohos/osal/BUILD.gn:37`, `ace_config.gni:351-376` |
| AC-5.1, AC-5.2, AC-5.3, AC-5.4, AC-5.5 | R-31, R-32, R-33, R-34, R-35 | TASK-F01-05 | 源码审查、集成测试 | `adapter/ohos/entrance/ui_content_impl.cpp:1404`, `adapter/ohos/entrance/ui_content_impl.cpp:1521`, `adapter/ohos/entrance/ui_content_impl.cpp:2455` |

## 规则定义

| 规则ID | 类型 | 触发条件 | 预期行为 | 边界/约束 | 关联AC |
|--------|------|----------|----------|-----------|--------|
| R-1 | 行为 | AceContainer 构造 | 实现 Container+JsMessageDispatcher | 双继承 | AC-1.1 |
| R-2 | 行为 | Initialize | 仅条件性调用 InitializeFrontend；DECLARATIVE_JS 等类型跳过；管线/TaskExecutor/AssetManager 在 CommonInitialize 中初始化 | CommonInitialize 委托链 | AC-1.2 |
| R-3 | 行为 | Destroy | 管线→前端（均异步 PostTask），子容器仅销毁管线 | 异步派发，非同步顺序 | AC-1.3 |
| R-4 | 行为 | IsMainWindow/IsSubWindow/IsDialogWindow | 返回窗口类型 | ContainerType 决定 | AC-1.4 |
| R-5 | 行为 | IsFormRender/IsUseStageModel | 返回卡片/Stage标识 | form/components_support 标志 | AC-1.5 |
| R-6 | 行为 | IsFreeMultiWindow/IsSceneBoardWindow | 返回自由多窗/场景板 | 多窗和SceneBoard标志 | AC-1.6 |
| R-7 | 行为 | DialogContainer | IsDialogContainer=true | 继承 AceContainer | AC-1.7 |
| R-8 | 行为 | PaContainer | 无UI，仅数据/服务 | 无前端/管线 | AC-1.8 |
| R-9 | 行为 | ContainerScope RAII | 设置/恢复实例ID | ContainerScope 不可拷贝 | AC-1.9 |
| R-10 | 行为 | Container::Current() | 返回当前线程Container | 线程局部存储 | AC-1.10 |
| R-11 | 边界 | ContainerType 枚举 | 非连续赋值，值8缺失，PLUGIN=20 | STAGE=1,FA=2,...,DC=7,WINDOW_FREE=9,COMPONENT_SUBWINDOW=10,PLUGIN=20 | AC-1.11 |
| R-12 | 行为 | Dispatch/DispatchSync | `AceContainer::Dispatch` 当前为空实现（保留 JsMessageDispatcher 接口占位，直接返回）；`DispatchSync` 空函数体 no-op | OHOS 侧无消息分发实现，接口契约见 js_message_dispatcher.h 纯虚声明 | AC-1.12 |
| R-13 | 行为 | GetInstance() | 返回 OHOS AceApplicationInfoImpl | 静态工厂 | AC-2.1 |
| R-14 | 行为 | SetLocale | ResourceManager+Localization | locale 格式: language-country | AC-2.2 |
| R-15 | 行为 | ChangeLocale | OHOS ResourceManager locale 更新 | 同步更新 | AC-2.3 |
| R-16 | 行为 | GreatOrEqualTargetAPIVersion | 比较目标版本号 | apiTargetVersion_ 字段 | AC-2.4 |
| R-17 | 行为 | IsRightToLeft | 判断 RTL | 基于 locale 语言代码 | AC-2.5 |
| R-18 | 行为 | PlatformWindow::Create | 无条件返回 Platform::RSWindow；后端选择在 AceContainer::SetView ENABLE_ROSEN_BACKEND 宏 | OHOS 生产构建走 NG::RosenWindow，Create 不被调用 | AC-3.1 |
| R-19 | 行为 | RequestFrame/RegisterVsyncCallback | 请求/注册VSync | 平台特定实现 | AC-3.2 |
| R-20 | 行为 | SetRootRenderNode | 设置根节点 | 旧管线使用 | AC-3.3 |
| R-21 | 行为 | PlatformResRegister::OnMethodCall | 处理平台方法 | Referenced 基类 | AC-3.4 |
| R-22 | 行为 | JsMessageDispatcher::Dispatch/DispatchSync | `AceContainer::Dispatch` 当前为空实现（直接返回，接口占位）；`DispatchSync` 空函数体 no-op | 接口契约由 js_message_dispatcher.h 纯虚声明；OHOS 实现见 ace_container.cpp | AC-3.5 |
| R-23 | 行为 | is_ohos_standard_system | 启用 OHOS 标准变体 | `adapter/ohos/build/platform.gni:19`：`is_standard_system && !is_arkui_x` | AC-4.1 |
| R-24 | 行为 | is_arkui_x | CROSS_PLATFORM 宏 | `adapter/ohos/osal/BUILD.gn:37` 定义；禁用50+OHOS子系统调用 | AC-4.2 |
| R-25 | 行为 | enable_rosen_backend | ENABLE_ROSEN_BACKEND 宏 | `adapter/ohos/build/common.gni:195-197` 定义；30+代码路径选择 | AC-4.3 |
| R-26 | 行为 | ohos_ng 变体 | NG_BUILD+禁用form/plugin | NG_BUILD 见 `adapter/ohos/build/config_ng.gni:19`；变体条件 `!is_asan && ace_engine_feature_enable_libace` 见 `adapter/ohos/build/platform.gni:36-38` | AC-4.4 |
| R-27 | 行为 | 平台发现迭代 | 注册 platforms 列表 | 根 `ace_config.gni:351-376` 扫描 `adapter/` 子目录并导入各 `build/platform.gni` | AC-4.5 |
| R-28 | 边界 | #ifndef CROSS_PLATFORM | 排除 OHOS 子系统调用 | ~50+位置 | AC-4.6 |
| R-29 | 边界 | #ifdef ENABLE_ROSEN_BACKEND | 选择 Rosen 路径 | ~30+位置 | AC-4.7 |
| R-30 | 行为 | Preview 平台构建 | 使用 adapter/preview/ | mingw/mac/linux 条件 | AC-4.8 |
| R-31 | 行为 | UIContentImpl::Initialize | 委托 CommonInitialize ~675 行编排链（30+ 步骤） | 仅"创建 AceContainer 并初始化"严重低估复杂度 | AC-5.1 |
| R-32 | 行为 | RunPage/RunPageByName | 运行页面 | 通过 AceContainer | AC-5.2 |
| R-33 | 行为 | Destroy | 销毁 AceContainer | 清理所有资源 | AC-5.3 |
| R-34 | 行为 | Foreground/Background | 前后台切换 | 委托 AceContainer | AC-5.4 |
| R-35 | 行为 | OnConfigurationUpdated | 配置变更传播 | 委托 AceContainer | AC-5.5 |

## 验证映射

| 编号 | 对应规格项 | 验证方式 | 验证重点 |
|------|------------|----------|----------|
| VM-1 | AC-1.1, AC-1.2, AC-1.3, AC-1.4, AC-1.5, AC-1.6, AC-1.7, AC-1.8, AC-1.9, AC-1.10, AC-1.11, AC-1.12 | 源码审查、单测 | 生命周期、窗口类型、RAII、双继承。断言：`AceContainer : public Container, public JsMessageDispatcher` 见 `adapter/ohos/entrance/ace_container.h:126`；`Dispatch` 空实现见 `adapter/ohos/entrance/ace_container.cpp:2547-2552`；`DispatchSync` 空函数体见 `adapter/ohos/entrance/ace_container.h:365-367`；ContainerType 枚举值与 ID 分区见 `frameworks/core/common/container_consts.h:22-38`。既有用例 `test/unittest/base/container_test.cpp`、`test/unittest/frameworks/core/common/container_scope_test.cpp` 可回归。 |
| VM-2 | AC-2.1, AC-2.2, AC-2.3, AC-2.4, AC-2.5 | 源码审查、单测 | Locale、API版本、RTL。断言：`AceApplicationInfoImpl` 类声明见 `adapter/ohos/entrance/ace_application_info.h:31`，`ChangeLocale`/`SetLocale` 实现见 `adapter/ohos/entrance/ace_application_info.cpp:40-85`；`GreatOrEqualTargetAPIVersion`/`IsRightToLeft` 基类声明见 `frameworks/core/common/ace_application_info.h:123-176`；Preview 同名实现见 `adapter/preview/entrance/ace_application_info.h`。 |
| VM-3 | AC-3.1, AC-3.2, AC-3.3, AC-3.4, AC-3.5 | 源码审查、单测 | 工厂、VSync、根节点、消息分发。断言：`PlatformWindow::Create` 无条件分支见 `frameworks/core/common/platform_window.h:43`；`OnMethodCall` 纯虚见 `frameworks/core/common/platform_res_register.h:39`；Dispatch/DispatchSync 与 VM-1 断言一致。 |
| VM-4 | AC-4.1, AC-4.2, AC-4.3, AC-4.4, AC-4.5, AC-4.6, AC-4.7, AC-4.8 | 编译检查、源码审查 | 宏定义、变体、跨平台。可执行检查：`gn ls out/<product>/ "//!adapter/ohos/entrance:ace_ohos_standard_entrance_ohos(//build/toolchain/ohos:ohos_arm64)"` 能解析 entrance source_set（模板见 `adapter/ohos/entrance/BUILD.gn:18-30`、实例化 `adapter/ohos/entrance/BUILD.gn:243`）；宏定义位置断言：`adapter/ohos/build/platform.gni:17-38`（is_ohos_standard_system/ohos_ng 声明）、`adapter/ohos/build/common.gni:195-197`（ENABLE_ROSEN_BACKEND）、`adapter/ohos/build/config_ng.gni:19`（NG_BUILD）、`adapter/ohos/osal/BUILD.gn:37`（CROSS_PLATFORM）、`ace_config.gni:351-376`（平台发现）。 |
| VM-5 | AC-5.1, AC-5.2, AC-5.3, AC-5.4, AC-5.5 | 源码审查、集成测试 | 入口委托、配置变更。断言：`UIContentImpl::InitializeInner`/`Initialize` 见 `adapter/ohos/entrance/ui_content_impl.cpp:1404`、`adapter/ohos/entrance/ui_content_impl.cpp:1521`；`CommonInitialize` 编排链入口见 `adapter/ohos/entrance/ui_content_impl.cpp:2455`。 |

## API 变更分析

N/A，框架内部适配层，无 SDK API 变更。

## 接口规格

### 接口定义

**Container::Initialize**

| 属性 | 值 |
|------|-----|
| 函数签名 | `void AceContainer::Initialize()` |
| 返回值 | `void` |
| 开放范围 | InnerApi |
| 错误码 | N/A |
| 行为说明 | 仅条件性调用 InitializeFrontend()；DECLARATIVE_JS/DECLARATIVE_CJ/STATIC_HYBRID_DYNAMIC/DYNAMIC_HYBRID_STATIC 类型跳过前端初始化，函数体为空。管线/TaskExecutor/AssetManager 在 UIContentImpl::CommonInitialize 中分别初始化 |
| 关联 AC | AC-1.2 |

**UIContentImpl::Initialize**

| 属性 | 值 |
|------|-----|
| 函数签名 | `UIContentErrorCode UIContentImpl::Initialize(OHOS::Rosen::Window* window, const std::string& url, napi_value storage)` |
| 返回值 | `UIContentErrorCode` |
| 开放范围 | InnerApi |
| 错误码 | 返回 UIContentErrorCode 枚举 |
| 行为说明 | 委托 InitializeInner→CommonInitialize（~675 行编排链），依次完成 30+ 初始化步骤：设备属性、API 版本判定、AssetManager 创建、Container 创建与配置、View 创建与后端选择、窗口监听、安全区、LocalStorage 等。AceContainer::Initialize() 仅是其中一步条件性调用 |
| 关联 AC | AC-5.1 |

## 兼容性声明

- **已有 API 行为变更:** 否
- **配置文件格式变更:** 否
- **数据存储格式变更:** 否
- **最低支持版本:** API 9
- **API 版本号策略:** InnerApi

## 架构约束

| 关键约束 | 约束说明 | 影响 AC |
|----------|----------|---------|
| Container+JsMessageDispatcher 双继承 | AceContainer 实现两个抽象基类，见 `adapter/ohos/entrance/ace_container.h:126` | AC-1.1 |
| ContainerType ID 范围分区 | 每种类型100000个ID，见 `frameworks/core/common/container_consts.h:22-38` | AC-1.11 |
| OHOS/Preview 链接时选择 | 同名 `AceApplicationInfoImpl` 分别位于 `adapter/ohos/entrance/ace_application_info.h` 与 `adapter/preview/entrance/ace_application_info.h`，链接时选择 | AC-2.1 |
| CROSS_PLATFORM 宏 ~50+位置 | 定义于 `adapter/ohos/osal/BUILD.gn:37`，禁用 OHOS 子系统调用 | AC-4.6 |
| ohos/ohos_ng 双变体 | 平台声明见 `adapter/ohos/build/platform.gni:17-38`，NG_BUILD 见 `adapter/ohos/build/config_ng.gni:19` | AC-4.4 |

## 非功能性需求

| 类型 | 指标/阈值 | 验证方式 | 证据 |
|------|-----------|----------|------|
| 可测试性 | AceContainer 可通过 Mock Window/Frontend 测试 | 单测 | `adapter/ohos/entrance/ace_container.h`、`test/unittest/base/container_test.cpp` |
| 构建验证 | ohos/ohos_ng 双变体均编译通过 | GN 构建 | `adapter/ohos/build/platform.gni:17-38`、`adapter/ohos/build/config_ng.gni:19` |

## 多设备适配声明

无差异。所有设备类型使用相同的构建和容器逻辑。

## 全局特性影响

| 特性 | 适用？ | 结论 | 关联场景 |
|------|--------|------|----------|
| 无障碍 | 否 | 适配层不直接影响 | N/A |
| 大字体 | 否 | 适配层不直接影响 | N/A |
| 深色模式 | 否 | 适配层不直接影响 | N/A |
| 多窗口/分屏 | 是 | ContainerType 支持多窗口类型 | AC-1.4 |
| 版本升级 | 是 | AceApplicationInfo API 版本比较影响行为分支 | AC-2.4 |
| 生态兼容 | 是 | CROSS_PLATFORM 控制 ArkUI-X 跨平台能力 | AC-4.2 |

## Spec 自审清单

- [x] 无"待定""TBD""TODO"等占位符
- [x] 所有 AC 使用 WHEN/THEN 格式
- [x] 范围边界明确
- [x] 无语义模糊表述
- [x] AC 与规则表交叉一致
- [x] 规则表每条通过 5 项质量检查

## context-references

```yaml
context-queries:
  - repo: "openharmony/ace_engine"
    query: "Container+JsMessageDispatcher 双继承模式和 AceContainer/DialogContainer/PaContainer 三种容器子类"
  - repo: "openharmony/ace_engine"
    query: "OHOS/Preview 同类名 AceApplicationInfoImpl 链接时选择机制"
  - repo: "openharmony/ace_engine"
    query: "adapter/ohos/build platform.gni common.gni config_ng.gni GN 宏体系和 ohos/ohos_ng 双变体构建"
  - repo: "openharmony/ace_engine"
    query: "UIContentImpl 作为 OHOS 系统级入口委托到 AceContainer 的初始化和生命周期"
```

**关键文档：** ace_engine `adapter/ohos/entrance/` + `adapter/ohos/build/` + `frameworks/core/common/`
