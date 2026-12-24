# 架构设计

> 07-03-08 自定义组件异步加载功能域的架构设计文档（初始基线，5A 路径）。本域覆盖 ArkUI 自定义组件的加载时机控制：应用在组件构造窗口内经 `UIUtils.getCustomComponentContext().enableAsyncLoad(options)` 声明异步加载后，由 `CustomNodeBase` 五条件首建门控与 NONE→PENDING→LOADING→FORCED→DONE 状态机接管内容构建时机，`AsyncLoadScheduler`（OnIdle 承载 + 复用 `asyncLoadTasks_` 强制队列）驱动空闲切片与超时强制构建，占位模板只读复用共享滚动占位注册表并在完成帧同帧单次交换为真实内容。动态范式（declarative/puv2）与静态范式（ArkTS 1.2/Ani/ExtendableComponent）共享同一 JSON 配置桥与 C++ 状态机。

## 设计元数据

| 字段 | 内容 |
|------|------|
| Design ID | DESIGN-Func-07-03-08 |
| 关联需求 | 已有能力补录（无独立 requirement.md） |
| 关联 Epic | 无 |
| 目标 Feature | Feat-01（自定义组件异步加载 — enableAsyncLoad 配置化延迟构建与占位替换） |
| 复杂度 | 高 |
| 目标版本 | 动态范式 API 26.1.0（`enableAsyncLoad`/`CustomComponentAsyncLoadOptions`）；入口 `CustomComponentContext`/`getCustomComponentContext` API 26.0.0；静态范式以仓内声明 `@since 26.1.0 static` 为准 |
| Owner | ArkUI SIG |
| 状态 | Baselined（已有实现补录） |
| FuncID | 07-03-08 |
| 源码根 | `frameworks/core/components_ng/pattern/custom/`（状态机与宿主）、`frameworks/core/pipeline_ng/async_load_scheduler.cpp`（调度）、`frameworks/bridge/declarative_frontend/state_mgmt/src/lib/puv2_common/`（动态前端）、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/`（静态前端） |
| SDK 声明 | `interface/sdk-js/api/@ohos.arkui.StateManagement.d.ts:1623`（`enableAsyncLoad`）、`interface/sdk-js/api/@ohos.arkui.StateManagement.d.ts:1635`（`CustomComponentAsyncLoadOptions`）；入口 `interface/sdk-js/api/@ohos.arkui.StateManagement.d.ts:834`；静态范式仓内声明 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/utils.ts:426-444` |
| 测试入口 | `test/unittest/core/pattern/custom/custom_node_async_load_test.cpp`（状态机套件）、`test/unittest/core/pipeline/async_load_scheduler_test_ng.cpp`（调度器套件）、`frameworks/bridge/declarative_frontend/state_mgmt/test/unittest/entry/src/main/v2_tests/puv2ViewBaseTestsV2.ts:892-999`（TS 窗口语义） |
| 前置依赖 | 占位模板注册表与注册 API（`@ohos.arkui.placeholderRegister`，共享基础设施，注册表当前未单列功能域）；`PipelineContext::OnIdle`/vsync 帧驱动（03-01-01 渲染管线基线） |
| 下游影响 | List/Grid/WaterFlow/Stack 容器测量断续与异步加载共用 `asyncLoadTasks_` 队列（容器行为归各自组件域） |
| 关键错误码 | 无专属错误码；模板注册拒绝 100031 为共享注册 API 契约（`interface/sdk-js/api/@ohos.arkui.placeholderRegister.d.ts:112`） |

## 需求基线

| 项 | 补充说明 |
|----|----------|
| 能力边界 | 自定义组件异步加载 = 构造窗口配置契约 + JSON 投递桥 + CustomNodeBase 状态机 + 空闲/强制调度 + 占位模板只读消费；不含占位注册/准入/退休完整契约（共享基础设施）、不含容器测量断续策略本身（归容器域）、不含全局复用池（CustomComponentContext 其余成员归 07-03-03 复用域） |
| 语义基线 | 未调用 `enableAsyncLoad` 的组件与既有同步路径零差异；配置一经生效不可重写（首请求胜出）；DONE 为终态不可逆 |
| 兜底承诺 | 超时强制构建以无预算上限全量同步执行，组件内容必然上屏（SDK 注记：本版本不处理异步加载失败，超时为兜底，`interface/sdk-js/api/@ohos.arkui.StateManagement.d.ts:1608-1611`） |
| 公共契约 | 动态范式 `@since 26.1.0 dynamic`；静态范式以仓内声明为准（公共 SDK 未声明静态变体） |

## 上下文和现状

### 涉及仓和模块

| 仓库 | 补充架构说明 |
|------|--------------|
| arkui_ace_engine | `frameworks/core/components_ng/pattern/custom/`（CustomNodeBase/CustomNode/CustomMeasureLayoutNode/CustomNodeLayoutAlgorithm 状态机与宿主）、`frameworks/core/pipeline_ng/`（AsyncLoadScheduler + PipelineContext 挂接 + 强制队列）、`frameworks/core/components_ng/manager/scroll_placeholder/`（共享模板注册表，本域只读消费）、`frameworks/bridge/declarative_frontend/`（js_view 桥 + state_mgmt puv2 实现）、`frameworks/bridge/arkts_frontend/koala_projects/`（静态范式实现 + Ani 桥）、`frameworks/core/components_ng/layout/box_layout_algorithm.cpp`（容器测量断续共用面） |
| interface/sdk-js | `api/@ohos.arkui.StateManagement.d.ts`（enableAsyncLoad/CustomComponentAsyncLoadOptions/getCustomComponentContext 公共声明）、`api/@ohos.arkui.placeholderRegister.d.ts`（PlaceholderOptions/register 共享声明）、`api/@ohos.arkui.UIContext.d.ts`（getPlaceholderRegister 入口） |

### 调用链层级分析

| 层 | 模块 | 职责 | 修改类型 |
|----|------|------|----------|
| L1 应用源码层 | 组件构造函数体 / @ComponentInit 方法内调用 `enableAsyncLoad` | 声明异步加载配置 | 已有实现补录（Feat-01 规格化） |
| L2 SDK 声明层 | `interface/sdk-js/api/@ohos.arkui.StateManagement.d.ts:1623` | `enableAsyncLoad`/`CustomComponentAsyncLoadOptions` 公共契约（@since 26.1.0 dynamic） | 只读契约对照 |
| L3 前端上下文层（动态） | `frameworks/bridge/declarative_frontend/state_mgmt/src/lib/sdk/ui_utils.ts:117-125` + `frameworks/bridge/declarative_frontend/state_mgmt/src/lib/puv2_common/puv2_view_base.ts:508-556` | UIUtils 入口、构造窗口 WeakSet 门控、首请求胜出、冻结降级、超时解析、payload 序列化 | 已有实现补录（Feat-01 规格化） |
| L3' 前端上下文层（静态） | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/customComponent.ets:1137` + `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets:735` | CustomComponentContextImpl 公共入口、ExtendableComponent 窗口/超时/投递实现 | 已有实现补录（Feat-01 规格化） |
| L4 桥接层 | `frameworks/bridge/declarative_frontend/jsview/js_view.cpp:1513-1530`（动态 JS 绑定） + `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/ani/native/custom/custom_node_module.cpp:120-147`（Ani 静态绑定） | JSON 单参数桥：两范式共享 `CustomNodeBase::ParseAsyncLoadConfigJson`，按宿主类型分发 | 已有实现补录（Feat-01 规格化） |
| L5 模型装配层 | `frameworks/core/components_ng/base/view_partial_update_model_ng.cpp:26-64` + `frameworks/core/components_ng/base/view_partial_update_model.h:34-77` | `NodeInfoPU.asyncLoadConfig` 装配，CustomNode/CustomTitleNode/CustomAppBarNode/CustomMeasureLayoutNode 创建后 `SetAsyncLoadConfig` 投递 | 已有实现补录（Feat-01 规格化） |
| L6 状态机层 | `frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:101-401` + `custom_node.cpp` + `custom_measure_layout_node.cpp` | 五条件首建门控、状态迁移、占位挂载/摘除、完成刷新、构建入口守卫、重挂恢复 | 已有实现补录（Feat-01 规格化） |
| L7 占位管理层 | `frameworks/core/components_ng/manager/scroll_placeholder/scroll_placeholder_manager.cpp:112-240` + `frameworks/core/components_ng/manager/scroll_placeholder/scroll_placeholder_template_registry.h:56` | 共享模板注册表（只读消费：IsTemplateRegistered/AcquireTemplateInstance） | 外部依赖（本域不修改，只读复用） |
| L8 调度层 | `frameworks/core/pipeline_ng/async_load_scheduler.cpp:102-273` + `frameworks/core/pipeline_ng/pipeline_context.cpp:6910-6912`（OnIdle 消费） + `frameworks/core/pipeline_ng/pipeline_context.cpp:9188-9204`（强制队列冲刷） + `frameworks/core/pipeline_ng/pipeline_context.cpp:9316-9331`（注册封装与调度器懒创建） | 空闲注册/切片构建、vsync 检查点、强制任务、BuildScope；管线懒创建调度器与注册表 | 已有实现补录（Feat-01 规格化） |
| L9 帧驱动层 | `frameworks/core/pipeline/pipeline_base.cpp:812-842` + `frameworks/core/components_ng/render/adapter/rosen_window.cpp:111-125` | vsync 入口（OnVsyncEvent 头部检查点）与 OnIdle（空闲窗口截止时间来源） | 外部依赖（本域不修改） |
| L10 容器协作层 | `frameworks/core/components_ng/pattern/list/list_pattern.cpp:7462-7475`、`frameworks/core/components_ng/pattern/grid/grid_pattern.cpp:3853-3866`、`frameworks/core/components_ng/pattern/waterflow/water_flow_pattern.cpp:2748-2767`、`frameworks/core/components_ng/pattern/stack/stack_pattern.cpp:35-67` | 测量断续经同一 `asyncLoadTasks_` 队列再驱动布局（与超时强制共享队列与冲刷点） | 共享通道（行为归容器域） |
| L11 测试层 | `test/unittest/core/pattern/custom/custom_node_async_load_test.cpp`、`test/unittest/core/pipeline/async_load_scheduler_test_ng.cpp`、`frameworks/bridge/declarative_frontend/state_mgmt/test/unittest/entry/src/main/v2_tests/puv2ViewBaseTestsV2.ts:892-999` | 状态机/调度器/窗口语义回归 | 已有实现补录 |

> 检查结论：L1 至 L11 每层职责边界清晰——公共契约只在 L2 声明、两范式在 L4 收敛到共享解析器、L6 状态机为唯一行为真值源、L7 注册表只读复用、L8 调度不持有线程/定时器；跨层仅经 JSON 契约与 `CustomNodeBase` 公开方法耦合，无跨层违规调用。

### 适用架构规则

| Rule ID | 适用原因 | 设计结论 | 验证方式 |
|---------|----------|----------|----------|
| OH-ARCH-LAYERING | 涉及前端上下文→桥接→模型→状态机→调度→帧驱动的多层调用 | 调用方向单向自上而下；两范式在 L4 收敛共享解析器；层间仅经 JSON 契约与 CustomNodeBase 方法耦合 | 代码评审/依赖检查 |
| OH-ARCH-SUBSYSTEM | 依赖仓内 scroll_placeholder 管理器与管线帧驱动 | 只读消费共享注册表（IsTemplateRegistered/AcquireTemplateInstance），不侵入其注册/准入/退休路径 | 代码评审 |
| OH-ARCH-IPC-SAF | 纯进程内 UI 能力，无跨进程调用 | 不涉及 IPC/SA | N/A |
| OH-ARCH-API-LEVEL | 公共 API 新增（enableAsyncLoad/CustomComponentAsyncLoadOptions） | 动态范式 @since 26.1.0；无权限要求；SysCap SystemCapability.ArkUI.ArkUI.Full；静态变体以仓内声明为准 | API 评审/XTS |
| OH-ARCH-COMPONENT-BUILD | 状态机/调度器源随既有 ace_engine 部件编译 | 源文件归属既有 GN 目标（components_ng/pipeline_ng/bridge 链路），本域无新增构建目标 | 构建验证 |
| OH-ARCH-ERROR-LOG | 无专属错误码；降级路径全部 hilog 警告 | 窗口外/重复/冻结/畸形 payload/未注册占位 ID/非法指针六类降级均有 TAG 日志（ACE_STATE_MGMT 标签） | 单测/hilog |

## 不涉及项承接

| 维度 | 设计结论 |
|------|----------|
| 占位模板注册/准入/退休完整契约 | 归共享占位注册机制（`@ohos.arkui.placeholderRegister`，注册表当前未单列功能域）；本域只读消费 IsTemplateRegistered/AcquireTemplateInstance，注册侧 100031 拒绝语义不在本域展开 |
| 滚动占位壳挂载/预测/成本模型 | 归滚动占位机制（ScrollPlaceholderManager 的预测、真实构建队列、退休回流）；本域占位摘除为 RemoveChild 丢弃，不回流实例池 |
| 容器测量断续策略（List/Grid/WaterFlow/Stack 的 syncLoad/ReachResponseDeadline） | 归各容器组件域；本域仅与其共享 `asyncLoadTasks_` 队列与冲刷点（PostAsyncLoadTask/AddAsyncLoadTask） |
| 全局复用池（getReusePool/getDefaultReusePool/preRender） | 归 07-03-03 自定义组件复用域；本域仅共享 CustomComponentContext 入口闭包 |
| 自定义组件冻结完整机制 | 归 07-03-04 自定义组件冻结域；本域仅消费冻结态（跳过空闲预算 + 倒计时挂起） |
| 旧版非 NG 通道与仓颉前端的异步加载支持 | 明确不涉及：NodeInfoPU.asyncLoadConfig 对该通道保持空（同步路径） |

## 关键设计决策

| 决策 ID | 问题 | 推荐方案 | 探索过的替代方案 | 取舍理由 | 影响 |
|---------|------|----------|------------------|----------|------|
| ADR-1 | 空闲构建的驱动载体 | 被动状态模块 `AsyncLoadScheduler`：空闲路径由 PipelineContext::OnIdle 消费（deadline 扣除 2ms 阈值），强制路径复用既有 `asyncLoadTasks_` 队列（vsync 入口头部冲刷）；调度器不拥有任务/定时器/队列 | 方案一：自轮询 manager（自有线程/定时器）；方案二：逐项 PostTask 异步派发 | 自轮询被评审否决（额外线程与唤醒开销）；复用既有队列使容器测量断续与超时强制共享同一入队/请求帧/冲刷点，帧行为可预期 | 无新增线程；`AddAsyncLoadTask` 入队即请求帧 |
| ADR-2 | 首建门控的归属与形态 | `CustomNodeBase::ShouldStartAsyncLoad` 五条件单一真值源（NONE/未抑制/有配置/主树/未建），经 `TryStartAsyncLoad` 在 Render 漏斗与 Measure 入口统一触发 | 方案一：各构建入口各自判断；方案二：配置投递时立即启动异步 | 入口分散会造成行为分叉（布局路径与 Build 路径不一致）；投递时启动无法保证"首次构建"语义（组件可能尚未上树） | 同步调用方永不同步构建已延迟节点（PENDING 重入恒 true） |
| ADR-3 | 配置的跨范式传输格式 | JSON 单参数桥 `{placeholderId?, timeout, width?, height?}`，动态 JS 绑定与静态 Ani 桥共享 `CustomNodeBase::ParseAsyncLoadConfigJson`；C++ 侧全部值拷贝（AsyncLoadConfig） | 方案一：结构化多参数绑定（按范式各自定义）；方案二：持有 JS 对象引用按需读取 | 单一解析器保证两范式语义一致；值拷贝使配置独立于 JS 运行时对象生命周期；超时在 JS 侧预解析为单一整数（L2→L4 契约收窄） | 无 JS 引用穿越；畸形 payload 统一降级同步路径 |
| ADR-4 | 占位模板的存储与获取 | 只读复用共享 `ScrollPlaceholderManager` 模板注册表（与滚动占位同一注册入口 PlaceholderRegister.register）；获取时同步执行模板 builder 产新实例（不走池化克隆） | 方案一：独立异步加载占位注册表；方案二：消费注册表池化克隆实例 | 独立注册表重复建设且应用需二次注册；受限克隆协议只拷布局属性不拷绘制属性，保真起见同步构建 | 未注册 ID 不替代系统默认占位（降级无占位）；异步加载侧摘除不回流实例池 |
| ADR-5 | 嵌套异步构建的防递归策略 | BuildScope thread_local 深度计数：调度器进入构建时置 scope，期间创建的后代在 `SetAsyncLoadConfig` 时被粘滞抑制（asyncLoadSuppressed_），后代保持同步语义 | 方案一：占位/异步深度数值上限；方案二：允许嵌套异步（后代独立调度） | 深度上限无法精确表达"祖先正在异步构建"语义；嵌套异步会级联放大延迟且调度复杂度陡增；粘滞保证重投递不复活（行为确定） | thread_local 而非 static（隔离线程实例可独立运行 UI）；导出经 libace.map 防 .so 间存储分裂 |
| ADR-6 | 超时语义与强制预算 | 三档：0=预过期（下帧强制）、正数=到期强制、负数=永不（仅 idle 完成）；默认 1000ms；每帧强制上限 8（超限重入队请求下帧） | 方案一：单一到期语义（无 0/负档）；方案二：无上限强制（到期即全部同步建） | 0 档服务"确定性下帧上屏"需求；负数档服务纯空闲策略；8/帧上限防大量同时到期引发帧风暴（ENDORSE_LAYOUT_COUNT 数量结转模式） | 兜底承诺：deadline 0 全量同步构建保证必达屏幕 |
| ADR-7 | 配置生效窗口与幂等 | 构造窗口 = 构造函数体 + @ComponentInit 执行期，簿记为模块级 WeakSet（open 于 PUV2ViewBase 构造尾部、close 于 @ComponentInit 执行器 finally）；窗口内首请求胜出 | 方案一：任意时机可配置（运行时可重写）；方案二：实例字段簿记 | 运行期重写使状态机需要处理配置变更回滚；实例字段在 Object.freeze 下会抛异常（窗口关闭本身需 freeze 安全）；WeakSet 簿记冻结安全且不占实例内存 | 窗口外/重复/冻结三类调用统一静默降级 + 警告（不抛错） |
| ADR-8 | 完成后的占位/内容交换与帧刷新 | 内容先挂载、`SettleAsyncLoadDone` 同帧摘除占位（单次交换）；自然路径镜像 IfElseNode 刷新链（最近 FrameNode 祖先 ChildrenUpdatedFrom(0) + PROPERTY_UPDATE_BY_CHILD_REQUEST + 渲染树同步 + 显式 RequestFrame），强制路径走自测量脏标记 | 方案一：占位保留到下一帧再摘除；方案二：仅 MarkDirtyNode 依赖默认帧请求 | BY_CHILD_REQUEST 脏类型不带 DIFF 位不会自发请求帧，需显式 RequestFrame；同帧单次交换消除"两者皆无/两者同显"帧 | 懒容器布局算法读 GetChildrenUpdated 需要祖先 ChildrenUpdatedFrom(0) 配合 |

## 设计骨架

### 骨架范围

| 骨架项 | 目标 | 不包含 | 验证方式 |
|--------|------|--------|----------|
| 配置契约 | 构造窗口/首请求胜出/超时三档/降级语义固化 | 复用池等上下文其余成员（07-03-03） | VM-1、VM-2 |
| 投递桥 | JSON 单参数桥与共享解析器（动态/静态） | 占位注册 API 完整契约 | VM-3、VM-11 |
| 状态机 | 五条件门控与五态迁移、布局守卫、重挂恢复 | 容器测量断续策略（容器域） | VM-4、VM-6、VM-10 |
| 调度 | 空闲切片、冻结挂起、超时强制、帧限 8 | OnIdle/vsync 帧驱动本身（03-01-01） | VM-7、VM-9 |
| 占位 | 模板只读获取、建议尺寸、同帧交换 | 注册准入/退休（共享机制域） | VM-5、VM-8 |

### 骨架 Spec 拆分

| Task ID | 目标 | 受影响文件 | AC |
|---------|------|------------|-----|
| TASK-SKELETON-1 | 固化自定义组件异步加载全链路行为规格 | `07-frontend/03-custom-components/08-async-component-load/Feat-01-custom-component-async-load-spec.md` | AC-1.1 至 AC-6.3 全集 |

## 后续 Task 拆分

| Task ID | 目标 | 受影响文件 | 依赖 |
|---------|------|------------|------|
| TASK-01 | 已有实现补录：登记自定义组件异步加载 Feat-01 spec 并建立 design 基线 | `07-frontend/03-custom-components/08-async-component-load/Feat-01-custom-component-async-load-spec.md`、`07-frontend/03-custom-components/08-async-component-load/design.md` | 无 |
| TASK-02 | 测试补录：timeout 三档解析矩阵、Ani 配置投递、静态范式窗口语义专项用例 | `frameworks/bridge/declarative_frontend/state_mgmt/test/unittest/entry/src/main/v2_tests/puv2ViewBaseTestsV2.ts`、`test/unittest/core/pattern/custom/custom_node_async_load_test.cpp` | TASK-01 |

## API 签名、Kit 与权限

### 新增 API

| API 签名 | 类型 | Kit | d.ts 位置 | 权限要求 | SysCap |
|----------|------|-----|-----------|----------|--------|
| `enableAsyncLoad(options?: CustomComponentAsyncLoadOptions): void` | Public | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/@ohos.arkui.StateManagement.d.ts:1623`；静态范式仓内声明 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/utils.ts:444` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `interface CustomComponentAsyncLoadOptions { placeholder?: PlaceholderOptions; timeout?: number; }` | Public | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/@ohos.arkui.StateManagement.d.ts:1635`（placeholder `:1655`、timeout `:1673`）；动态侧结构化镜像 `frameworks/bridge/declarative_frontend/state_mgmt/src/lib/puv2_common/puv2_globalreuse.ts:53-87` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `static getCustomComponentContext<T extends BaseCustomComponent>(customComponent: T): CustomComponentContext` | Public（调用链入口，@since 26.0.0 dynamic） | ArkUI（@kit.ArkUI） | `interface/sdk-js/api/@ohos.arkui.StateManagement.d.ts:834` | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `setAsyncLoadConfig(asyncLoadConfig: string): void` | InnerApi（仓内 JS 绑定，公共 SDK 未声明） | 无 | `frameworks/bridge/declarative_frontend/jsview/js_view.cpp:1834` | 无 | N/A |
| `ParseAsyncLoadConfigJson(payload: string): shared_ptr<AsyncLoadConfig>` | InnerApi（仓内 C++ 契约，公共 SDK 未声明） | 无 | `frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:290-314` | 无 | N/A |

### 变更/废弃 API

| 原有 API | 变更类型 | 新 API | 迁移说明 |
|----------|----------|--------|----------|
| 无 | 无 | 无 | 本域为已有实现补录，未变更或废弃既有 API |

## 构建系统影响

### BUILD.gn 变更

```text
文件路径：无变更
变更说明：本域为已有实现补录。状态机/宿主源随 components_ng/pattern/custom 既有目标、调度器随 pipeline_ng 既有目标、
前端实现随 declarative_frontend/arkts_frontend 既有链路编译，本域无新增/修改构建目标。
```

### bundle.json 变更

无变更。本域不新增部件、不修改依赖关系。

## 可选设计扩展

### 架构图

```mermaid
graph TB
    subgraph 应用层
        A1["组件构造窗口内调用<br/>ctx.enableAsyncLoad(options)"]
    end
    subgraph 前端上下文层
        B1["动态范式 puv2_view_base<br/>窗口门控/首请求胜出/超时解析"]
        B2["静态范式 ExtendableComponent<br/>同一语义的 Ani 实现"]
    end
    subgraph 桥接层
        C1["JS 绑定 setAsyncLoadConfig<br/>（js_view.cpp）"]
        C2["Ani 桥 _CustomNode_SetAsyncLoadConfig<br/>（custom_node_module.cpp）"]
        C3["共享解析器<br/>ParseAsyncLoadConfigJson"]
    end
    subgraph 状态机层
        D1["CustomNodeBase<br/>五条件门控 + 五态状态机"]
        D2["CustomNode / CustomMeasureLayoutNode<br/>宿主构建入口守卫"]
    end
    subgraph 调度层
        E1["AsyncLoadScheduler<br/>空闲表 + BuildScope"]
        E2["asyncLoadTasks_ 强制队列<br/>（容器测量断续共享）"]
    end
    subgraph 共享基础设施
        F1["ScrollPlaceholderManager<br/>模板注册表（只读消费）"]
    end
    subgraph 帧驱动
        G1["OnVsyncEvent 头部检查点<br/>OnVsyncFlush + 冲刷"]
        G2["OnIdle 空闲窗口<br/>FlushIdleBuild"]
    end
    A1 --> B1
    A1 --> B2
    B1 --> C1
    B2 --> C2
    C1 --> C3
    C2 --> C3
    C3 --> D1
    D1 --> D2
    D1 --> E1
    E1 --> F1
    E1 --> G2
    E1 --> E2
    E2 --> G1
    G1 --> D2
    G2 --> D2
```

### 数据流/控制流

| 步骤 | 调用方 | 被调用方 | 数据/接口 | 说明 |
|------|--------|----------|-----------|------|
| 1 | 构造窗口内应用代码 | puv2_view_base / extendableComponent | `enableAsyncLoad(options)` | 窗口与首请求门控后序列化 payload |
| 2 | 前端实现 | JS/Ani 桥 | `setAsyncLoadConfig(JSON)` / `_CustomNode_SetAsyncLoadConfig(ptr, json)` | 动态经 NodeInfoPU 装配，静态经 peer 指针直达 |
| 3 | 桥接层 | CustomNodeBase | `ParseAsyncLoadConfigJson` → `SetAsyncLoadConfig` | 共享解析；BuildScope 内投递触发粘滞抑制 |
| 4 | 首次构建入口 | CustomNodeBase | `TryStartAsyncLoad` | 五条件门控 → PENDING + 注册空闲表项 + 挂占位 |
| 5 | OnIdle | AsyncLoadScheduler | `FlushIdleBuild(deadline-2ms)` | FIFO 预算切片构建（BuildScopeGuard 包裹） |
| 6 | vsync 入口 | AsyncLoadScheduler | `OnVsyncFlush(now)` + 强制队列冲刷 | 到期转移 + 每帧 ≤8 强制 + 预算重置 |
| 7 | 完成路径 | CustomNodeBase | `SettleAsyncLoadDone` → `FlushAsyncLoadCompletion` | DONE 终态、同帧摘占位、祖先脏标记 + RequestFrame |
| 8 | 摘除/重挂 | CustomNode | `Remove/RegisterAsyncLoadIdleEntry` | 表项移除/重注册，状态与占位保留，计时重置 |

### 时序设计

```mermaid
sequenceDiagram
    participant App as 应用（构造窗口）
    participant FE as 前端上下文（puv2/Extendable）
    participant Bridge as JS/Ani 桥
    participant SM as CustomNodeBase 状态机
    participant Sch as AsyncLoadScheduler
    participant Pipe as PipelineContext
    App->>FE: ctx.enableAsyncLoad(options)
    FE->>Bridge: setAsyncLoadConfig(JSON) / ani(ptr, json)
    Bridge->>SM: ParseAsyncLoadConfigJson → SetAsyncLoadConfig
    Note over SM: 首次构建入口：TryStartAsyncLoad 门控通过
    SM->>SM: NONE→PENDING（解析超时、挂占位）
    SM->>Pipe: RegisterAsyncLoadIdleEntry(weak)
    Pipe->>Sch: RegisterIdleEntry（一节点一活表项）
    loop 每帧
        Pipe->>Sch: OnVsyncFlush(now)（重置计数/到期转移）
        Pipe->>Sch: FlushIdleBuild(deadline-2ms)
        Sch->>SM: RunAsyncLoadOnIdle（BuildScopeGuard）
        SM->>SM: LOADING（预算耗尽则停驻切片）
        SM->>SM: 完成 → SettleAsyncLoadDone（DONE + 同帧摘占位）
        SM->>Pipe: FlushAsyncLoadCompletion（脏标记 + RequestFrame）
    end
    alt 超时到期
        Pipe->>Sch: 强制队列冲刷（每帧 ≤8）
        Sch->>SM: ForceLoad（FORCED + deadline 0 全量同步构建）
    end
```

### 数据模型设计

```typescript
// API 层（interface/sdk-js/api/@ohos.arkui.StateManagement.d.ts:1635-1673）
interface CustomComponentAsyncLoadOptions {
    placeholder?: PlaceholderOptions;   // id?: string; size?: SizeOptions
    timeout?: number;                   // 默认 1000；0/负数/正数三档
}
```

```cpp
// 框架层（frameworks/core/components_ng/base/async_load_config.h:40-56）
struct AsyncLoadConfig {
    std::string placeholderId;              // 空串 = 无占位
    std::optional<int32_t> timeoutMs;       // 缺省 = 框架默认（1000）
    std::optional<Dimension> sizeWidth;     // 建议尺寸（轴级可选）
    std::optional<Dimension> sizeHeight;
    bool HasPlaceholder() const;            // placeholderId 非空
};
// 调度层（frameworks/core/pipeline_ng/async_load_scheduler.h:42-46）
struct IdleEntry {
    WeakPtr<UINode> node;            // 弱引用（死亡即清理）
    int64_t enableTimestamp;         // （重）注册时间戳（冻结时逐帧刷新）
    int64_t resolvedTimeoutMs;       // >0 到期 / =0 预过期 / <0 永不
};
```

| 结构 | 存储方案 | 说明 |
|------|----------|------|
| AsyncLoadConfig | CustomNodeBase 成员（shared_ptr 值拷贝） | 不持久化、不跨进程 |
| IdleEntry | 调度器 `std::list`（一节点一活表项） | WeakPtr 生命周期，完成/死亡即移除 |
| asyncLoadPlaceholder_ | CustomNodeBase 成员（RefPtr 强引用） | 挂在宿主上，DONE 同帧 RemoveChild 后 Reset |

### 算法与状态机

```mermaid
stateDiagram-v2
    [*] --> NONE
    NONE --> PENDING: TryStartAsyncLoad 门控通过<br/>（五条件 + 注册空闲表项 + 挂占位）
    NONE --> NONE: 门控不通过（同步构建）
    PENDING --> LOADING: OnIdle → RunAsyncLoadOnIdle
    LOADING --> LOADING: 预算耗尽切片停驻
    LOADING --> DONE: 自然完成（NodeDidBuild settle / RunAsyncLoadOnIdle 收尾）
    PENDING --> FORCED: 超时到期（vsync 检查点转移到强制队列）
    LOADING --> FORCED: 超时到期（同上）
    FORCED --> DONE: 全量同步构建完成
    PENDING --> PENDING: 摘除主树（移除表项保状态）→ 重挂（重注册重置计时）
    DONE --> [*]: 终态（不可逆）
```

### 测试性设计

| 测试层级 | 测试目标 | Mock 策略 | 验证方式 |
|----------|----------|-----------|----------|
| 单元测试（C++ 状态机） | 门控/状态迁移/布局守卫/占位尺寸/挂起恢复 | mock 管线提供功能性 BuildScope 定义与注册表（`test/mock/frameworks/core/pipeline/mock_pipeline_context.cpp:385-410`） | `test/unittest/core/pattern/custom/custom_node_async_load_test.cpp`（套件注册于 `test/unittest/core/pattern/custom/custom_node_async_load_test.cpp:47`） |
| 单元测试（调度器） | 空闲切片/冻结/到期转移/帧限/任务守卫 | Testable 化的调度器 + mock 管线请求帧计数 | `test/unittest/core/pipeline/async_load_scheduler_test_ng.cpp`（套件注册于 `test/unittest/core/pipeline/async_load_scheduler_test_ng.cpp:64`） |
| 单元测试（TS） | 构造窗口/冻结降级/payload 推送 | stub `nativeViewPartialUpdate.setAsyncLoadConfig`（`frameworks/bridge/declarative_frontend/state_mgmt/test/unittest/entry/src/main/v2_tests/puv2ViewBaseTestsV2.ts:892-999`） | SECTION 11 三用例 |
| 设备集成 | 占位→内容交换/帧率收益 | 无 Mock | 设备 demo 走查 |

### 资源所有权矩阵

| 资源 | 创建方 | 持有方 | 销毁触发 | 实际释放 | 异常回收 |
|------|--------|--------|----------|----------|----------|
| AsyncLoadConfig | JS/Ani 桥解析 | CustomNodeBase（shared_ptr 值拷贝） | 宿主 UINode 析构 | 随宿主引用计数归零 | 畸形 payload 解析返回 nullptr（无资源） |
| IdleEntry | TryStartAsyncLoad 注册 | AsyncLoadScheduler（list，WeakPtr） | 完成/死亡/摘除/到期转移 | list erase | 检查点与消费点双处清理过期弱引用 |
| 强制任务闭包 | OnVsyncFlush 转移 | asyncLoadTasks_ 队列 | 冲刷执行/重入队 | 队列弹出 | 升级失败就地跳过 |
| 占位节点 | AcquireTemplateInstance（同步执行模板 builder） | 宿主 UINode 子树 + CustomNodeBase RefPtr | SettleAsyncLoadDone（同帧） | RemoveChild + RefPtr Reset | 摘除随宿主迁移；不回流实例池 |
| 停驻构建状态（CustomMeasureLayoutNode） | ExecuteAsyncBuild 超时 park | asyncBuildProcessor_/asyncBuildCollector_ | DONE（ReleaseAsyncBuildState） | 处理器释放（`frameworks/core/components_ng/pattern/custom/custom_measure_layout_node.h:152-156`） | 摘除保态随宿主迁移 |

### 接口参数规约

| 接口 | 参数 | 类型 | 合法范围 | 非法处理 | 边界说明 |
|------|------|------|----------|----------|----------|
| enableAsyncLoad | options.placeholder.id | string | 非空且已注册 | 空/未注册 → 无占位 + WARN | 占位可选 |
| enableAsyncLoad | options.placeholder.size | SizeOptions | 每轴 number（vp）或带单位字符串 | Resource/非法维度 → 该轴 unset | 数值=vp；带单位保留单位 |
| enableAsyncLoad | options.timeout | number | 任意有限数 | NaN → 1000；±Infinity → -1 | 正数 ceil 钳 2147483647；0=下帧强制 |
| setAsyncLoadConfig | payload | string(JSON) | JSON 对象四字段 | 空/非对象 → 清配置同步路径 | 静态/动态共享同一格式 |
| ParseAsyncLoadConfigJson | width/height | string | 可解析维度串 | 不可解析 → 该轴 unset | 与滚动占位桥一致的维度语义 |

### 线程与并发模型

| 操作 | 发起线程 | 回调线程 | 跨进程边界 | 线程安全 | 重入约束 |
|------|----------|----------|------------|----------|----------|
| enableAsyncLoad 配置投递 | UI 线程（组件构造） | 同步 | 无 | 单实例单线程构造期调用 | 窗口内首请求胜出（幂等） |
| TryStartAsyncLoad/挂占位 | UI 线程（构建/测量路径） | 同步 | 无 | 状态机仅 UI 线程触达 | PENDING 重入恒 true |
| FlushIdleBuild/强制构建 | UI 线程（vsync/idle 任务） | 同步 | 无 | BuildScope 为 thread_local（隔离线程实例互不串扰） | 构建内创建的后代粘滞抑制 |
| 模板 builder 执行 | UI 线程（获取占位时同步执行） | 同步 | 无 | 注册表按 PipelineContext 实例隔离 | 受限探针在注册期一次性执行 |

并发场景：同一 UI 实例内所有异步加载状态仅由 UI 线程触达（vsync/idle/构建均在同一 UI 任务）；隔离线程实例（多实例场景）各自持有独立调度器与 thread_local BuildScope，跨实例无共享可变状态。

## 详细设计

### 配置投递链与构造窗口

动态范式：`UIUtils.getCustomComponentContext`（`frameworks/bridge/declarative_frontend/state_mgmt/src/lib/sdk/ui_utils.ts:117-125`）对 ViewPU/ViewV2 实例返回惰性构建的上下文闭包（`frameworks/bridge/declarative_frontend/state_mgmt/src/lib/puv2_common/puv2_view_base.ts:1208-1224`，`enableAsyncLoad` 转发至 `__enableAsyncLoad__Internal`）。构造窗口簿记为模块级 WeakSet `asyncLoadWindowsOpen`（`frameworks/bridge/declarative_frontend/state_mgmt/src/lib/puv2_common/puv2_view_base.ts:96`）：窗口在 `PUV2ViewBase` 构造尾部打开（`frameworks/bridge/declarative_frontend/state_mgmt/src/lib/puv2_common/puv2_view_base.ts:264`），在 `__customComponentExecuteInit__Internal`（@ComponentInit 执行器）的 finally 块同步关闭（`frameworks/bridge/declarative_frontend/state_mgmt/src/lib/puv2_common/puv2_view_base.ts:342`）——WeakSet 簿记在实例冻结（Object.freeze）下仍可安全关闭。`__enableAsyncLoad__Internal`（`frameworks/bridge/declarative_frontend/state_mgmt/src/lib/puv2_common/puv2_view_base.ts:508-556`）依次执行：窗口门控（窗口外忽略+警告）、首请求门控（已请求忽略+警告）、冻结降级（try/catch 捕获赋值异常，降级同步语义）、payload 序列化（placeholderId 空串/非字符串降级无占位、size 逐轴字符串化、timeout 预解析）、`nativeViewPartialUpdate.setAsyncLoadConfig(JSON.stringify(payload))` 推送。超时解析 `__resolveAsyncLoadTimeoutMs__Internal`（`frameworks/bridge/declarative_frontend/state_mgmt/src/lib/puv2_common/puv2_view_base.ts:66-88`）：非数字/NaN→默认 1000、负数或 +Infinity→-1（永不）、其余 Math.ceil 后钳制 2147483647；0 保持 0。静态范式同构：`CustomComponentContextImpl.enableAsyncLoad`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/customComponent.ets:1137-1139`）转发 `ExtendableComponent.__enableAsyncLoad__Internal`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets:735`），窗口在首个携带 @ComponentInit 的结构初始化内关闭（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/customComponent.ets:653` → `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets:710`），配置在 peer 创建后、首次构建前经 `__deliverAsyncLoadConfig__Internal`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets:798-813`）投递（触发点 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/ArkComponentRoot.ets:53-54`）。

### 首建门控与异步加载状态机

`CustomNodeBase` 持有五态枚举（`frameworks/core/components_ng/pattern/custom/custom_node_base.h:102`：NONE/PENDING/LOADING/FORCED/DONE）。`SetAsyncLoadConfig`（`frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:101-114`）在 BuildScope 内投递时置粘滞抑制位并忽略配置（后代保持同步）；否则值拷贝存储。`ShouldStartAsyncLoad(onMainTree)`（`frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:149-153`）为单一真值源：`NONE && !suppressed && HasConfig && onMainTree && HasUnbuiltContent`（未建内容判定：CustomNode 为 renderFunction_ 非空，`frameworks/core/components_ng/pattern/custom/custom_node.h:92-95`；CustomMeasureLayoutNode 为无子且 !contentBuilt_，`frameworks/core/components_ng/pattern/custom/custom_measure_layout_node.h:105-108`）。`TryStartAsyncLoad`（`frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:161-197`）：PENDING 重入恒返回 true（同步调用方永不同步构建）；门控不通过或无 PipelineContext 返回 false（调用方保持同步、never stall）；通过则解析超时（`timeoutMs.value_or(1000)`，`frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:158` 默认常量）、置 PENDING（:186 唯一迁移点）、注册空闲表项（:194）、挂载占位（:195）。触发入口共三处：`CustomNode::Render` 单一漏斗（`frameworks/core/components_ng/pattern/custom/custom_node.cpp:123`）、`CustomMeasureLayoutNode::Render`（`frameworks/core/components_ng/pattern/custom/custom_measure_layout_node.cpp:74`）、`CustomNodeLayoutAlgorithm::Measure` 入口（`frameworks/core/components_ng/pattern/custom/custom_node_layout_algorithm.cpp:33`）。配置 JSON 解析 `ParseAsyncLoadConfigJson`（`frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:290-314`）四字段（placeholderId/timeout/width/height），维度经 `StringUtils::StringToDimension`（数值=vp、带单位保留），非 JSON 对象返回 nullptr；与静态 Ani 桥共享（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/ani/native/custom/custom_node_module.cpp:131`）。

### 空闲切片构建与帧预算

空闲路径：`PipelineContext::OnIdle`（`frameworks/core/pipeline_ng/pipeline_context.cpp:6877`）调用 `FlushIdleBuild(deadline - TIME_THRESHOLD)`（`frameworks/core/pipeline_ng/pipeline_context.cpp:6910-6912`，TIME_THRESHOLD=2ms 安全阈值，`frameworks/core/pipeline_ng/pipeline_context.cpp:167`）。`FlushIdleBuild`（`frameworks/core/pipeline_ng/async_load_scheduler.cpp:212-273`）：入口已超预算则请求帧后返回（:231-235）；冻结表项跳过不耗预算（:245-248）；逐项在 `BuildScopeGuard` 内执行 `RunAsyncLoadOnIdle`（:253-254，后代抑制）；完成信号（非 pending）即移除表项（:256-257）；单项后预算耗尽则 break 并请求下一帧（:261-267，空闲切片）；未排空期间持续请求帧保活（:269-270）。`RunAsyncLoadOnIdle`（`frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:199-213`）置 LOADING 并执行 `ExecuteAsyncBuild(deadline)`：CustomNode 走 `Render(deadline)`（子构建自带 deadline 感知，超时还原 renderFunction 副本停驻，`frameworks/core/components_ng/pattern/custom/custom_node.cpp:139`、`frameworks/core/components_ng/pattern/custom/custom_node.cpp:186-192`）；CustomMeasureLayoutNode 超时将 collector 与半建子树 park 到停驻栈（`frameworks/core/components_ng/pattern/custom/custom_measure_layout_node.cpp:194-199`），下次进入经 `ScopedViewStackProcessor` 续建（:182）。冻结语义：`SetJSViewActive` 仅记录 jsActive_ 供调度器冻结门使用（`frameworks/core/components_ng/pattern/custom/custom_measure_layout_node.cpp:97-112`）；vsync 检查点逐帧刷新冻结表项时间戳挂起倒计时（`frameworks/core/pipeline_ng/async_load_scheduler.cpp:182-186`），恢复后重新起算。

### 超时强制与每帧强制上限

检查点：`PipelineBase::OnVsyncEvent` 头部调用 `FlushAsyncLoadTask`（`frameworks/core/pipeline/pipeline_base.cpp:823`），后者先执行 `OnVsyncFlush(GetSysTimestamp())`（`frameworks/core/pipeline_ng/pipeline_context.cpp:9188-9204`）再冲刷强制队列。`OnVsyncFlush`（`frameworks/core/pipeline_ng/async_load_scheduler.cpp:170-210`）：重置当帧强制计数（:172）；清理死亡/非 pending 表项（:177-180）；冻结表项刷新时间戳（:182-186）；到期判定（:190-198：resolvedTimeoutMs==0 预过期、>0 且 elapsed>=timeout 到期、<0 永不）并经 `MakeForceTask` 转移到 `asyncLoadTasks_`（:203-205，入队即请求帧）。强制任务闭包（`frameworks/core/pipeline_ng/async_load_scheduler.cpp:125-165`）：节点完成/弱引用失效跳过（:127-134）；离主树跳过（:135-138）；冻结回退空闲表（:140-148，避免每 vsync 自持续请求帧）；当帧强制数达 8 重入队（:150-158，常量 `frameworks/core/pipeline_ng/async_load_scheduler.h:40`）；执行侧 `BuildScopeGuard` 包裹 `ForceLoad`（:163-165）。`ForceLoad`（`frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:215-234`）置 FORCED、以 deadline 0（无预算上限）全量同步构建、退化完成时 settle、强制路径 `FlushAsyncLoadCompletion(true)`（自测量脏标记 + 渲染树同步 + RequestFrame）。强制队列与 List/Grid/WaterFlow/Stack 测量断续共享：容器侧 PostAsyncLoadTask 再驱动布局（`frameworks/core/components_ng/pattern/list/list_pattern.cpp:7468-7473`、`frameworks/core/components_ng/pattern/grid/grid_pattern.cpp:3859-3864`、`frameworks/core/components_ng/pattern/waterflow/water_flow_pattern.cpp:2755-2765`、`frameworks/core/components_ng/pattern/stack/stack_pattern.cpp:35-50`）。

### 占位挂载、建议尺寸与同帧交换

挂载：`TryStartAsyncLoad` 置 PENDING 时 `MountAsyncLoadPlaceholder`（`frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:258-268`，单节点单占位）→ `AcquireAsyncLoadPlaceholder`（:322-350）：取宿主 PipelineContext 的 `ScrollPlaceholderManager`（懒创建于 `frameworks/core/pipeline_ng/pipeline_context.cpp:9305-9314`）；无 placeholder 配置返回 nullptr（组件不可见直到内容就绪，:330-333）；未注册 ID 记 WARN 返回 nullptr（:334-342）；`AcquireTemplateInstance` 同步执行模板 builder 产新实例（`frameworks/core/components_ng/manager/scroll_placeholder/scroll_placeholder_manager.cpp:208-240`，不走池化克隆保真）；挂到宿主（:347）并应用建议尺寸（:348）。建议尺寸 `ApplyPlaceholderSuggestedSize`（`frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:359-393`）：仅作用于 FrameNode 根（:364-368）；逐轴有效性判据（有限、>0、px 可归一化，:372-378）；合法轴经 `UpdateUserDefinedIdealSize` 设为占位根理想尺寸（:390），未设轴保持模板布局。延迟期布局：`CustomNodeLayoutAlgorithm::Measure`（`frameworks/core/components_ng/pattern/custom/custom_node_layout_algorithm.cpp:24-110`）延迟时丢弃 wrapper 副本（:34-40）、抑制 JS `onMeasureSize`（:96）走默认测量（占位子树以理想尺寸参与）；`Layout` 抑制 `onPlaceChildren`（:118）。交换与完成：内容构建完成先挂载到宿主，`SettleAsyncLoadDone`（`frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:236-256`）置 DONE（终态）、同帧 `DetachAsyncLoadPlaceholder`（:243；静态版 RemoveChild，:395-401）、释放停驻构建状态（CustomMeasureLayoutNode 覆写 `frameworks/core/components_ng/pattern/custom/custom_measure_layout_node.h:152-156`）；自然路径 `FlushAsyncLoadCompletion(false)`（`frameworks/core/components_ng/pattern/custom/custom_node.cpp:222-262`）：最近 FrameNode 祖先 `ChildrenUpdatedFrom(0)`（:244，懒容器布局算法消费）、`MarkNeedFrameFlushDirty(PROPERTY_UPDATE_BY_CHILD_REQUEST)`（:249）、`UINode::MarkNeedSyncRenderTree(true)`（:250）、显式 `RequestFrame()`（:258-261）；CustomMeasureLayoutNode 变体走自测量脏标记（`frameworks/core/components_ng/pattern/custom/custom_measure_layout_node.cpp:154-163`）。

### 静态范式（Ani）投递通道

静态范式公共入口 `CustomComponentContextImpl.enableAsyncLoad`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/customComponent.ets:1137-1139`）→ `ExtendableComponent.__enableAsyncLoad__Internal`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets:735`，窗口/首请求/超时语义与动态侧同构，默认 1000/永不 -1 常量于 :679-681、解析于 :693）。投递：peer 创建后首次构建前 `__deliverAsyncLoadConfig__Internal`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets:798-813`）将 `{timeout, placeholderId?, width?, height?}` JSON 化后调用 `ArkUIAniCustomNodeModule._CustomNode_SetAsyncLoadConfig(ptr, config)`（TS 声明 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/ani/arkts/ArkUIAniCustomNodeModule.ts:39`）。Ani 侧 `CustomNodeSetAsyncLoadConfig`（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/ani/native/custom/custom_node_module.cpp:120-147`）：ani_string 转换（:130）、共享 `ParseAsyncLoadConfigJson` 解析（:131）、按宿主 DynamicCast 分发到 `CustomNode`（:138-139）或 `CustomMeasureLayoutNode`（:142-143）、非自定义指针记警告忽略（:146）。静态范式声明（`@since 26.1.0 static`）位于仓内镜像（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/utils.ts:426-444`，PlaceholderOptions 镜像 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/@ohos.arkui.placeholderRegister.ts:39`），公共 SDK 未声明静态变体。

### 容器协作与布局路径守卫

布局守卫（防外部路径同步构建延迟内容）：`AdjustLayoutWrapperTree` 延迟期不调 Render（`frameworks/core/components_ng/pattern/custom/custom_node.cpp:330`）；`GetFrameChildByIndex`（懒容器含缓存范围预建入口）延迟期不构建（:393，缓存预建在状态仍 NONE 时保持同步语义）；`RenderCustomChild` 延迟期返回 false（:301）。容器测量断续（与强制队列共享通道，行为归容器域）：List 断续条件与再驱动（`frameworks/core/components_ng/pattern/list/list_layout_algorithm.cpp:2080-2086`、`frameworks/core/components_ng/pattern/list/list_pattern.cpp:1313-1315`、任务体 `frameworks/core/components_ng/pattern/list/list_pattern.cpp:7468-7473`）；Grid（`frameworks/core/components_ng/pattern/grid/grid_pattern.cpp:1519-1522`、:3853-3866）；WaterFlow（`frameworks/core/components_ng/pattern/waterflow/water_flow_pattern.cpp:1381-1383`、:2748-2767）；Stack 经 `BoxLayoutAlgorithm::IsAsyncLoadAvailable` 虚钩子（基类恒 false，`frameworks/core/components_ng/layout/box_layout_algorithm.cpp:344-347`；Stack 覆写要求 syncLoad==false 且理想尺寸有效，`frameworks/core/components_ng/pattern/stack/stack_layout_algorithm.cpp:105-117`）在通用测量循环内断续（`frameworks/core/components_ng/layout/box_layout_algorithm.cpp:37-42`）。注意：容器侧 syncLoad 测量断续与 enableAsyncLoad 状态机为两套机制，仅共享 `asyncLoadTasks_` 队列与命名空间。

## 风险和开放问题

| 项 | 类型 | 影响 | 处理方式 | Owner |
|----|------|------|----------|-------|
| 动态前端发布产物 `distRelease/stateMgmt.js` 滞后（未含 `enableAsyncLoad`，源码 `frameworks/bridge/declarative_frontend/state_mgmt/src/lib/puv2_common/puv2_view_base.ts:508` 已具备） | 构建 | 中 | 以源码为准记入兼容性声明；产物再生于后续构建任务回归（不阻塞规格基线） | ArkUI SIG |
| 静态范式公共 SDK 未声明静态变体（仅仓内 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/utils.ts:444` 标注 @since 26.1.0 static） | API | 低 | 以仓内声明为准（兼容性声明已注明）；SDK 静态声明同步为独立事务 | ArkUI SIG |
| 占位模板注册表与滚动占位共享（LRU 热表容量 20，`frameworks/core/components_ng/manager/scroll_placeholder/scroll_placeholder_template_registry.h:47-55` 注释），注册侧压力互相影响 | 架构 | 低 | 只读消费不放大压力；注册表容量语义归共享机制域，规格显式记录共享边界 | ArkUI SIG |
| 强制构建不做可见性判定（离屏组件到期同样强制构建上屏路径） | 架构 | 低 | 现状实现即规格：唯一内容性排除为冻结门（`frameworks/core/pipeline_ng/async_load_scheduler.cpp:140-148`）；摘除主树的节点由任务守卫跳过（`frameworks/core/pipeline_ng/async_load_scheduler.cpp:135-138`） | ArkUI SIG |
| 旧版非 NG 与仓颉通道不生效（NodeInfoPU.asyncLoadConfig 不装配） | 兼容 | 低 | 规格显式声明边界（AC-6.3）；通道接入为后续独立演进 | ArkUI SIG |
| timeout 三档解析、Ani 配置投递现无专项 ut | 测试 | 低 | 测试补录任务承接（TASK-02） | ArkUI SIG |
| 容器 syncLoad 测量断续与本特性共享 `asyncLoadTasks_` 队列与 AsyncLoad 命名，易被误读为同一机制 | 架构 | 低 | design 与规格均显式区分两套机制（仅共享队列）；命名澄清为后续重构可选项 | ArkUI SIG |

## 设计审批

- [x] 需求基线已确认，设计覆盖 P0/P1 AC
- [x] 不涉及项已承接，N/A 和展开项都有结论
- [x] 涉及仓和模块职责清楚
- [x] 调用链层级分析完整，每层覆盖到位
- [x] 适用架构规则已识别并形成设计结论
- [x] 分层和子系统边界合规
- [x] API 变更有签名、权限、错误码和兼容性说明
- [x] BUILD.gn/bundle.json 影响明确
- [x] 设计输出和后续 Task 拆分明确
- [x] 关键设计决策有理由和影响说明
- [x] 风险和开放问题有 Owner

**结论:** 通过（已有实现补录）
