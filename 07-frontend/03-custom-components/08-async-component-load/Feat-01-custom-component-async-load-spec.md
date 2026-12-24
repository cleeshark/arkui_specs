# 特性规格

> Func-07-03-08-Feat-01 自定义组件异步加载：固化 ArkUI 自定义组件（@Component/@ComponentV2、静态范式 ExtendableComponent）通过 `UIUtils.getCustomComponentContext().enableAsyncLoad(options)` 声明异步加载的完整行为契约——构造窗口与首请求胜出语义（窗口外忽略、冻结实例降级、NaN/±Infinity/正小数超时解析）、JSON 单参数配置桥（动态/静态共享 `CustomNodeBase::ParseAsyncLoadConfigJson`）、`CustomNodeBase` 五条件首建门控与 NONE→PENDING→LOADING→FORCED→DONE 状态机、共享滚动占位模板注册表的只读占位挂载与建议尺寸、OnIdle 帧预算空闲切片构建（BuildScope 后代粘滞抑制）、超时三档（0 下帧强制 / >0 到期强制 / <0 永不）与每帧 8 个强制上限、摘除挂起/重挂恢复、以及旧版非 NG 与仓颉通道不生效的边界。

## 概述

| 属性 | 值 |
|------|-----|
| 特性名称 | 自定义组件异步加载（enableAsyncLoad 配置化延迟构建与占位替换） |
| 特性编号 | Func-07-03-08-Feat-01 |
| 所属 Epic | 无（已有实现补录） |
| 优先级 | P0 |
| 目标版本 | 动态范式 API 26.1.0（`enableAsyncLoad`/`CustomComponentAsyncLoadOptions`）；入口 `CustomComponentContext`/`getCustomComponentContext` API 26.0.0；静态范式以仓内声明 `@since 26.1.0 static` 为准 |
| SIG 归属 | ArkUI SIG |
| 状态 | Baselined |
| 复杂度 | 高 |

本特性是 ArkUI 前端层自定义组件的加载时机控制基座：应用在组件构造窗口内调用 `enableAsyncLoad` 后，框架将该组件内容的实际构建推迟到后续帧的空闲窗口（或超时强制），期间展示已注册的占位模板（或保持不可见），构建完成后同帧完成"占位摘除 + 内容挂载"的单次交换。核心实现位于 `frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:161`（首建门控与状态机）、`frameworks/core/pipeline_ng/async_load_scheduler.cpp:212`（空闲切片构建）与 `frameworks/bridge/declarative_frontend/state_mgmt/src/lib/puv2_common/puv2_view_base.ts:508`（动态范式 API 实现）。SDK 公共声明为 `interface/sdk-js/api/@ohos.arkui.StateManagement.d.ts:1623`（`enableAsyncLoad`，动态范式）与 `interface/sdk-js/api/@ohos.arkui.StateManagement.d.ts:1635`（`CustomComponentAsyncLoadOptions`）；静态范式声明在仓内镜像 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/utils.ts:444`（公共 SDK 未声明静态变体，以仓内声明为准）。

---

## 本次变更范围（Delta）

本规格为已有实现补录：将已合入主线的自定义组件异步加载链路固化为可追溯的验收规格。

| 类型 | 内容 | 说明 |
|------|------|------|
| ADDED | 动态范式 `enableAsyncLoad`/`CustomComponentAsyncLoadOptions` 公共声明 | `@since 26.1.0 dynamic`，见 `interface/sdk-js/api/@ohos.arkui.StateManagement.d.ts:1623`、`interface/sdk-js/api/@ohos.arkui.StateManagement.d.ts:1635` |
| ADDED | 构造窗口 + 首请求胜出 + 降级契约 | 窗口 WeakSet 门控、冻结实例降级、超时三档解析，见 `frameworks/bridge/declarative_frontend/state_mgmt/src/lib/puv2_common/puv2_view_base.ts:508-556` |
| ADDED | JSON 单参数配置桥（动态/静态共享解析器） | `setAsyncLoadConfig` JS 绑定与 `CustomNodeBase::ParseAsyncLoadConfigJson`，见 `frameworks/bridge/declarative_frontend/jsview/js_view.cpp:1513-1530`、`frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:290-314` |
| ADDED | `CustomNodeBase` 首建门控与异步加载状态机 | 五条件门控、NONE→PENDING→LOADING→FORCED→DONE 状态迁移，见 `frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:161-197` |
| ADDED | 共享占位模板注册表只读复用与建议尺寸 | `AcquireAsyncLoadPlaceholder` + `ApplyPlaceholderSuggestedSize`，见 `frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:322-350`、`frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:359-393` |
| ADDED | `AsyncLoadScheduler` 空闲切片构建与超时强制队列 | OnIdle 承载、每帧强制上限 8、复用 `asyncLoadTasks_` 队列，见 `frameworks/core/pipeline_ng/async_load_scheduler.cpp:212-273`、`frameworks/core/pipeline_ng/async_load_scheduler.cpp:170-210` |
| ADDED | 静态范式（Ani）投递通道 | `ArkUIAniCustomNodeModule._CustomNode_SetAsyncLoadConfig` → 共享解析器 → 双宿主分发，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/ani/native/custom/custom_node_module.cpp:120-147` |

---

## 输入文档

| 序号 | 文档 | 来源 | 关键内容 |
|------|------|------|----------|
| 1 | SDK 声明（动态范式） | `interface/sdk-js/api/@ohos.arkui.StateManagement.d.ts:1601-1623` | `enableAsyncLoad` 语义、构造窗口约束、模板注册前置、timeout 语义与"失败不处理由超时兜底"注记 |
| 2 | SDK 声明（动态范式） | `interface/sdk-js/api/@ohos.arkui.StateManagement.d.ts:1635-1673` | `CustomComponentAsyncLoadOptions` 的 placeholder/timeout 字段契约（NaN→默认、±Infinity→负值语义、正小数向上取整） |
| 3 | SDK 声明（入口） | `interface/sdk-js/api/@ohos.arkui.StateManagement.d.ts:821-834` | `UIUtils.getCustomComponentContext` 声明（@since 26.0.0 dynamic） |
| 4 | SDK 声明（占位注册） | `interface/sdk-js/api/@ohos.arkui.placeholderRegister.d.ts:31-60` | `PlaceholderOptions`（id/size）声明（@since 26.1.0 dynamic） |
| 5 | SDK 声明（占位注册） | `interface/sdk-js/api/@ohos.arkui.placeholderRegister.d.ts:105-120` | `register(id, builder)` 声明与 100031 拒绝错误码 |
| 6 | 动态范式实现 | `frameworks/bridge/declarative_frontend/state_mgmt/src/lib/puv2_common/puv2_view_base.ts` | 构造窗口、首请求胜出、冻结降级、超时解析、payload 序列化与推送 |
| 7 | JS 桥与 NG 模型 | `frameworks/bridge/declarative_frontend/jsview/js_view.cpp` | `JSSetAsyncLoadConfig` 解析与 `NodeInfoPU.asyncLoadConfig` 装配 |
| 8 | 核心状态机 | `frameworks/core/components_ng/pattern/custom/custom_node_base.cpp` | 门控、状态迁移、占位获取、建议尺寸、JSON 解析 |
| 9 | 调度器 | `frameworks/core/pipeline_ng/async_load_scheduler.cpp` | 空闲注册/切片构建、vsync 检查点、强制任务与 BuildScope |
| 10 | 管线挂接 | `frameworks/core/pipeline_ng/pipeline_context.cpp` | OnIdle 消费、强制队列冲刷、注册表懒创建 |
| 11 | 静态范式实现 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets` | 窗口/超时/投递实现（`__enableAsyncLoad__Internal` 等） |
| 12 | 单元测试 | `test/unittest/core/pattern/custom/custom_node_async_load_test.cpp`、`test/unittest/core/pipeline/async_load_scheduler_test_ng.cpp` | 状态机与调度器回归基线 |

---

## 用户故事

### US-1: 调用契约与生效窗口

**作为** 应用开发者
**我想要** 在自定义组件构造窗口内通过组件上下文调用 `enableAsyncLoad(options)` 一次性声明异步加载配置
**以便** 重型组件不再阻塞同帧兄弟组件的首建，且配置语义（窗口、幂等、降级）确定可预期

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-1.1 | WHEN 在构造窗口内（组件构造函数体或 @ComponentInit 方法执行期间）经 `UIUtils.getCustomComponentContext(component)` 获得上下文并调用 `enableAsyncLoad(options)` THEN 配置被记录（placeholderId/timeout/width/height 序列化为 JSON）并经 `setAsyncLoadConfig` 推送到 C++ 侧；入口对非 ViewPU/ViewV2 实例返回 undefined | 正常 |
| AC-1.2 | WHEN `enableAsyncLoad` 在构造窗口外被调用（aboutToAppear 及之后）THEN 调用被完全忽略（仅记录 hilog 警告），无任何可观察副作用 | 边界 |
| AC-1.3 | WHEN 同一组件实例在窗口内第二次调用 `enableAsyncLoad` THEN 首次生效的配置保持不变，后续调用被忽略并记录警告（首请求胜出，配置不可重写） | 边界 |
| AC-1.4 | WHEN 实例被 Object.freeze 冻结导致请求无法写入实例字段 THEN 赋值抛出的异常被捕获并降级为同步加载语义（警告 + 返回 void，不向调用方抛出） | 异常 |
| AC-1.5 | WHEN 解析 timeout THEN undefined/NaN 归一为默认 1000ms；负数（含 ±Infinity）归一为 -1（永不超时）；0 保持 0（下帧强制）；正数向上取整并钳制到 2147483647ms | 边界 |

### US-2: 配置投递与首建门控

**作为** 框架开发者
**我想要** 配置经统一 JSON 桥抵达 CustomNodeBase 后由单一首建门控决定是否进入异步加载
**以便** 所有构建入口（Build/布局/预建）行为一致且同步路径完全不受影响

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-2.1 | WHEN 投递的 payload 为空字符串或非 JSON 对象 THEN 配置被清空，组件保持既有同步加载路径（仅记录警告） | 异常 |
| AC-2.2 | WHEN 组件首次进入任一构建入口（Render 漏斗或 Measure 入口）且满足五条件门控（状态 NONE、未被粘滞抑制、持有配置、在主树上、内容未构建）THEN 状态迁移 NONE→PENDING、解析超时默认 1000ms、向管线注册空闲表项并挂载占位节点 | 正常 |
| AC-2.3 | WHEN 组件配置投递发生在祖先异步构建执行期间（BuildScope 内）THEN 配置被忽略且粘滞抑制位被置位，之后重挂/重投递均无法恢复该实例的异步加载（后代保持同步语义） | 边界 |
| AC-2.4 | WHEN 组件未调用 `enableAsyncLoad`（无配置）或不在主树上 THEN 不进入异步加载，构建入口保持同步构建语义 | 边界 |
| AC-2.5 | WHEN 门控通过但组件宿主无法取得 PipelineContext THEN `TryStartAsyncLoad` 返回 false，调用方保持同步语义且不阻塞 | 异常 |

### US-3: 占位模板挂载与布局抑制

**作为** 应用开发者
**我想要** 异步加载期间展示已注册的占位模板（可选建议尺寸），构建完成后被真实内容替换
**以便** 页面转场期间无空白跳变且占位布局可控

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-3.1 | WHEN 进入 PENDING 且配置的 placeholderId 非空且模板已注册 THEN 从共享 `ScrollPlaceholderManager` 模板注册表取模板实例（同步执行模板 builder）、挂载到组件宿主、单节点单占位 | 正常 |
| AC-3.2 | WHEN placeholderId 为空、未注册或模板获取失败 THEN 不显示占位（组件保持不可见直到内容就绪），仅记录 WARN 日志，不抛错误码 | 边界 |
| AC-3.3 | WHEN 建议尺寸某轴非法（非有限、非正、px 不可归一化）或序列化丢失（Resource 值降级为 unset）或占位根不是 FrameNode THEN 该轴（或整体）保持占位模板自身布局；合法轴经 `UpdateUserDefinedIdealSize` 设为占位根理想尺寸 | 边界 |
| AC-3.4 | WHEN 组件处于 PENDING/LOADING 期间被测量/布局 THEN 组件的 JS `onMeasureSize`/`onPlaceChildren` 回调被抑制，占位子树由默认测量布局路径排布 | 正常 |
| AC-3.5 | WHEN 延迟期间外部布局路径（`AdjustLayoutWrapperTree`/`GetFrameChildByIndex`/`RenderCustomChild`/prebuild）触达组件 THEN 均不同步构建其内容（守卫返回未完成），由空闲/强制路径统一构建 | 正常 |

### US-4: 空闲切片构建与自然完成

**作为** 框架开发者
**我想要** 空闲窗口按注册顺序在剩余帧预算内逐项构建延迟内容，超预算切片停驻续建
**以便** 不引入自轮询线程且重负载组件不侵占当帧渲染预算

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-4.1 | WHEN vsync 后 OnIdle 到来且空闲表非空 THEN `FlushIdleBuild` 在截止时间（扣除 2ms 阈值）内按 FIFO 逐项执行构建（BuildScopeGuard 包裹），完成的表项被移除 | 正常 |
| AC-4.2 | WHEN 单项构建在预算内未完成（子构建返回超时）THEN 半建子树停驻（CustomMeasureLayoutNode 停驻视图栈、CustomNode 保留 renderFunction 副本），状态保持 LOADING、表项保留；调度器请求下一帧继续（空闲切片） | 正常 |
| AC-4.3 | WHEN 组件处于冻结（inactive）状态 THEN 空闲构建跳过该表项且不消耗预算；超时倒计时挂起（时间戳逐帧刷新，恢复后重新起算） | 恢复 |
| AC-4.4 | WHEN 构建自然完成 THEN 状态迁移 DONE（终态）、同帧摘除占位（无"两者皆无/两者同显"的帧）、经最近 FrameNode 祖先 `ChildrenUpdatedFrom(0)` + `PROPERTY_UPDATE_BY_CHILD_REQUEST` 脏标记 + 渲染树同步 + `RequestFrame` 触发下一帧重排布 | 正常 |

### US-5: 超时强制与生命周期

**作为** 应用开发者
**我想要** 未在 timeout 内完成的异步加载被强制构建、摘挂/重挂不丢失状态
**以便** 组件内容必然上屏且路由往返等场景行为可预期

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-5.1 | WHEN 每帧 vsync 入口执行检查点（`FlushAsyncLoadTask` 头部）THEN 重置当帧强制计数、清理死亡/非 pending 表项、刷新冻结表项时间戳；到期表项（resolvedTimeout 为 0 预过期、正数到 elapsed>=timeout）被转移到强制队列并请求帧；负数永不转移 | 正常 |
| AC-5.2 | WHEN 强制任务执行且节点仍 pending、在主树且未冻结 THEN 状态迁移 FORCED，以无预算上限的全量同步构建执行（保证内容必达屏幕），完成后同帧摘除占位并触发自测量脏标记刷新 | 正常 |
| AC-5.3 | WHEN 当帧强制构建数达到 8 个 THEN 超限任务重新入队（请求下一帧），本帧不再执行（防帧风暴） | 边界 |
| AC-5.4 | WHEN 组件在 pending 状态被从主树摘除 THEN 空闲表项被移除但状态/半建子树/占位保留；重挂主树时重新注册空闲表项并重置超时计时 | 恢复 |
| AC-5.5 | WHEN 强制任务执行时节点已完成构建、弱引用失效或已离开主树 THEN 任务跳过不执行构建 | 边界 |

### US-6: 静态范式通道与通道边界

**作为** 静态范式（ArkTS 1.2/Ani）应用开发者
**我想要** ExtendableComponent 具备同一套 `enableAsyncLoad` 配置语义并经 Ani 桥投递到同一状态机
**以便** 两种范式下异步加载行为一致且共享同一份内核实现

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-6.1 | WHEN 静态范式组件在构造窗口内调用 `enableAsyncLoad` THEN 配置经 `ArkUIAniCustomNodeModule._CustomNode_SetAsyncLoadConfig(ptr, json)` 抵达 `CustomNodeSetAsyncLoadConfig`，用与动态侧共享的 `ParseAsyncLoadConfigJson` 解析后按宿主类型分发到 `CustomNode` 或 `CustomMeasureLayoutNode` | 正常 |
| AC-6.2 | WHEN Ani 桥收到的节点指针既非 CustomNode 也非 CustomMeasureLayoutNode THEN 忽略该配置并记录警告 | 异常 |
| AC-6.3 | WHEN 组件经旧版（非 NG）`ViewPartialUpdateModelImpl` 或仓颉（cj_frontend）前端创建 THEN `NodeInfoPU.asyncLoadConfig` 保持空，组件走同步路径（异步加载不对该通道生效） | 边界 |

---

## 验收追溯

| AC编号 | 关联规则 | 关联 Task | 验证方式 | 证据 |
|--------|----------|----------|----------|------|
| AC-1.1 | R-1 | 已有实现补录 | 单元测试（TS 窗口用例）+ 代码走查 | 见验证映射 VM-1 |
| AC-1.2 | R-2 | 已有实现补录 | 单元测试（窗口关闭用例） | 见验证映射 VM-1 |
| AC-1.3 | R-3 | 已有实现补录 | 代码走查 + 单元测试（冻结降级佐证） | 见验证映射 VM-1 |
| AC-1.4 | R-4 | 已有实现补录 | 单元测试（冻结实例降级） | 见验证映射 VM-1 |
| AC-1.5 | R-5 | 已有实现补录 | 代码走查 | 见验证映射 VM-2 |
| AC-2.1 | R-6 | 已有实现补录 | 单元测试 + 代码走查 | 见验证映射 VM-3 |
| AC-2.2 | R-7 | 已有实现补录 | 单元测试（门控与延迟） | 见验证映射 VM-4 |
| AC-2.3 | R-8 | 已有实现补录 | 单元测试（嵌套抑制粘滞） | 见验证映射 VM-4 |
| AC-2.4 | R-9 | 已有实现补录 | 单元测试（无配置同步建） | 见验证映射 VM-3 |
| AC-2.5 | R-10 | 已有实现补录 | 代码走查 | 见验证映射 VM-3 |
| AC-3.1 | R-11 | 已有实现补录 | 单元测试（占位建议尺寸用例） | 见验证映射 VM-5 |
| AC-3.2 | R-12 | 已有实现补录 | 代码走查 + 注册表单测 | 见验证映射 VM-5 |
| AC-3.3 | R-13 | 已有实现补录 | 单元测试（建议尺寸正负契约） | 见验证映射 VM-5 |
| AC-3.4 | R-14 | 已有实现补录 | 单元测试（布局守卫）+ 代码走查 | 见验证映射 VM-6 |
| AC-3.5 | R-15 | 已有实现补录 | 单元测试（布局守卫） | 见验证映射 VM-6 |
| AC-4.1 | R-16 | 已有实现补录 | 单元测试（调度器 FlushIdleBuild） | 见验证映射 VM-7 |
| AC-4.2 | R-17 | 已有实现补录 | 单元测试（切片保留）+ 代码走查 | 见验证映射 VM-7 |
| AC-4.3 | R-18 | 已有实现补录 | 单元测试（冻结跳过/时间戳刷新） | 见验证映射 VM-7 |
| AC-4.4 | R-19 | 已有实现补录 | 单元测试（idle 完成 settle）+ 代码走查 | 见验证映射 VM-8 |
| AC-5.1 | R-20 | 已有实现补录 | 单元测试（OnVsyncFlush 系列） | 见验证映射 VM-9 |
| AC-5.2 | R-21 | 已有实现补录 | 单元测试（ForceLoad） | 见验证映射 VM-9 |
| AC-5.3 | R-22 | 已有实现补录 | 单元测试（帧限 requeue） | 见验证映射 VM-9 |
| AC-5.4 | R-23 | 已有实现补录 | 单元测试（detach 保态） | 见验证映射 VM-10 |
| AC-5.5 | R-24 | 已有实现补录 | 单元测试（任务守卫跳过） | 见验证映射 VM-9 |
| AC-6.1 | R-25 | 已有实现补录 | 代码走查 | 见验证映射 VM-11 |
| AC-6.2 | R-26 | 已有实现补录 | 代码走查 | 见验证映射 VM-11 |
| AC-6.3 | R-27 | 已有实现补录 | 代码走查 | 见验证映射 VM-12 |

---

## 规则定义

> 类型标签：**行为**（正常路径下的系统行为）、**边界**（输入/状态的临界点）、**异常**（非法输入或异常状态的处理）、**恢复**（系统异常后的恢复策略）。

| 规则ID | 类型 | 触发条件 | 预期行为 | 边界/约束 | 关联AC |
|--------|------|----------|----------|-----------|--------|
| R-1 | 行为 | 构造窗口内调用 `enableAsyncLoad(options)` | 记录配置并将 `{placeholderId?, width?, height?, timeout}` JSON 推送到 C++（`frameworks/bridge/declarative_frontend/state_mgmt/src/lib/puv2_common/puv2_view_base.ts:508-556`）；入口仅对 ViewPU/ViewV2 实例返回上下文闭包（`frameworks/bridge/declarative_frontend/state_mgmt/src/lib/sdk/ui_utils.ts:117-125`） | 窗口为构造函数体 + @ComponentInit 执行期（WeakSet 门控，`frameworks/bridge/declarative_frontend/state_mgmt/src/lib/puv2_common/puv2_view_base.ts:96`、`frameworks/bridge/declarative_frontend/state_mgmt/src/lib/puv2_common/puv2_view_base.ts:264`、`frameworks/bridge/declarative_frontend/state_mgmt/src/lib/puv2_common/puv2_view_base.ts:342`） | AC-1.1 |
| R-2 | 边界 | 构造窗口外（aboutToAppear 起）调用 | 完全忽略并记录 hilog 警告（`frameworks/bridge/declarative_frontend/state_mgmt/src/lib/puv2_common/puv2_view_base.ts:509-513`） | 无任何可观察副作用；不抛错 | AC-1.2 |
| R-3 | 边界 | 同一实例窗口内第二次调用 | 首请求胜出：后续调用忽略并警告（`frameworks/bridge/declarative_frontend/state_mgmt/src/lib/puv2_common/puv2_view_base.ts:515-518`） | 已请求标志置位后配置不可重写 | AC-1.3 |
| R-4 | 异常 | 冻结实例上请求记录字段赋值抛异常 | 捕获后警告并返回 void，降级同步加载语义（`frameworks/bridge/declarative_frontend/state_mgmt/src/lib/puv2_common/puv2_view_base.ts:519-530`） | 降级契约：warn、return void、永不向调用方抛出 | AC-1.4 |
| R-5 | 边界 | timeout 取值解析 | 非数字/NaN→1000；<0 或 +Infinity→-1；其余 Math.ceil 后钳制 2147483647（`frameworks/bridge/declarative_frontend/state_mgmt/src/lib/puv2_common/puv2_view_base.ts:66-88`）；静态侧同一语义（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets:693`） | 0 保持 0（下帧强制）；负分数不会跨入 0 档 | AC-1.5 |
| R-6 | 异常 | payload 为空串或非 JSON 对象 | 配置清空并保持同步路径，仅警告（`frameworks/bridge/declarative_frontend/jsview/js_view.cpp:1513-1530`） | 解析器非对象返回 nullptr（`frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:290-294`） | AC-2.1 |
| R-7 | 行为 | 首次构建入口满足五条件（NONE/未抑制/有配置/主树/未建） | NONE→PENDING、超时默认 1000ms、注册空闲表项、挂载占位（`frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:161-197`） | 重入 PENDING 时恒返回 true（同步调用方永不同步构建，`frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:167-169`） | AC-2.2 |
| R-8 | 边界 | 配置投递时处于祖先异步构建 BuildScope 内 | 忽略配置并置粘滞抑制位（`frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:101-114`）；scope 为 thread_local（`frameworks/core/pipeline_ng/async_load_scheduler.cpp:83-98`） | 粘滞：重挂后重投递不能恢复（门控条件 `!asyncLoadSuppressed_`） | AC-2.3 |
| R-9 | 边界 | 无配置或不在主树 | 不进入异步加载，构建入口保持同步语义（`frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:149-153`） | 无配置组件与既有路径零差异 | AC-2.4 |
| R-10 | 异常 | 门控通过但宿主取不到 PipelineContext | `TryStartAsyncLoad` 返回 false，调用方保持同步语义不阻塞（`frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:179-182`） | "never stall" 契约 | AC-2.5 |
| R-11 | 行为 | PENDING 且 placeholderId 非空且模板已注册 | 经共享注册表取模板实例（同步执行 builder）、挂到宿主（`frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:322-350`）；单节点单占位（`frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:258-268`） | 注册表与滚动占位共享（`frameworks/core/components_ng/manager/scroll_placeholder/scroll_placeholder_manager.cpp:112-115`、`frameworks/core/components_ng/manager/scroll_placeholder/scroll_placeholder_manager.cpp:208-240`） | AC-3.1 |
| R-12 | 边界 | placeholderId 空/未注册/获取失败 | 无占位（组件不可见直到内容就绪）+ WARN 日志（`frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:330-342`） | 无错误码；不替代系统默认占位 | AC-3.2 |
| R-13 | 边界 | 建议尺寸轴非法/Resource 降级/根非 FrameNode | 该轴或整体保持模板布局；合法轴 `UpdateUserDefinedIdealSize`（`frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:359-393`） | 数值=vp、带单位串保留单位（`frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:305-312`） | AC-3.3 |
| R-14 | 行为 | PENDING/LOADING 期间测量/布局 | JS `onMeasureSize`/`onPlaceChildren` 被抑制，占位子树走默认测量布局（`frameworks/core/components_ng/pattern/custom/custom_node_layout_algorithm.cpp:96`、`frameworks/core/components_ng/pattern/custom/custom_node_layout_algorithm.cpp:118`） | 延迟时丢弃 wrapper 副本防 stale 双建（`frameworks/core/components_ng/pattern/custom/custom_node_layout_algorithm.cpp:34-40`） | AC-3.4 |
| R-15 | 行为 | 延迟期外部布局/预建路径触达 | `AdjustLayoutWrapperTree`/`GetFrameChildByIndex`/`RenderCustomChild` 均不同步构建（`frameworks/core/components_ng/pattern/custom/custom_node.cpp:330`、`frameworks/core/components_ng/pattern/custom/custom_node.cpp:393`、`frameworks/core/components_ng/pattern/custom/custom_node.cpp:301`） | 缓存范围预建在状态仍为 NONE 时保持同步语义 | AC-3.5 |
| R-16 | 行为 | OnIdle 到来且空闲表非空 | 扣除 2ms 阈值后 FIFO 预算构建，完成移除表项（`frameworks/core/pipeline_ng/pipeline_context.cpp:6910-6912`、`frameworks/core/pipeline_ng/async_load_scheduler.cpp:212-273`） | 空闲路径无逐帧数量上限（仅时间预算） | AC-4.1 |
| R-17 | 行为 | 单项构建预算内未完成 | 半建子树停驻、状态保持 LOADING、表项保留并请求下一帧（`frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:199-213`；CustomMeasureLayoutNode 停驻 `frameworks/core/components_ng/pattern/custom/custom_measure_layout_node.cpp:194-199`；CustomNode render 超时还原 `frameworks/core/components_ng/pattern/custom/custom_node.cpp:139`） | 停驻栈续建（`frameworks/core/components_ng/pattern/custom/custom_measure_layout_node.cpp:182`） | AC-4.2 |
| R-18 | 恢复 | 组件冻结（inactive） | 空闲构建跳过且不消耗预算；超时时间戳逐帧刷新挂起倒计时（`frameworks/core/pipeline_ng/async_load_scheduler.cpp:245-248`、`frameworks/core/pipeline_ng/async_load_scheduler.cpp:182-186`） | 冻结态由 `SetJSViewActive` 记录（`frameworks/core/components_ng/pattern/custom/custom_measure_layout_node.cpp:97-112`） | AC-4.3 |
| R-19 | 行为 | 构建自然完成 | DONE 终态、同帧摘除占位、自然路径经祖先 `ChildrenUpdatedFrom(0)` + `PROPERTY_UPDATE_BY_CHILD_REQUEST` + 渲染树同步 + `RequestFrame`（`frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:236-256`、`frameworks/core/components_ng/pattern/custom/custom_node.cpp:222-262`） | 同帧单次交换：无两者皆无/同显帧（`frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:238-241`） | AC-4.4 |
| R-20 | 行为 | 每帧 vsync 检查点 | 重置强制计数、清理死亡/非 pending 表项、冻结刷新时间戳、到期表项（0 预过期/正数到期）转移强制队列并请求帧（`frameworks/core/pipeline_ng/async_load_scheduler.cpp:170-210`；挂接点 `frameworks/core/pipeline/pipeline_base.cpp:823`、`frameworks/core/pipeline_ng/pipeline_context.cpp:9188-9204`） | 负数永不转移（仅 idle 完成路径） | AC-5.1 |
| R-21 | 行为 | 强制任务执行（pending + 主树 + 未冻结） | FORCED + 无预算上限全量同步构建 + 完成刷新（`frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:215-234`） | deadline 0 表示无上限，保证内容必达屏幕（超时兜底） | AC-5.2 |
| R-22 | 边界 | 当帧强制构建数达 8 | 超限任务重入队并请求下一帧（`frameworks/core/pipeline_ng/async_load_scheduler.cpp:150-158`；常量 `frameworks/core/pipeline_ng/async_load_scheduler.h:40`） | 队列入队即请求帧（`frameworks/core/pipeline_ng/pipeline_context.cpp:9182-9186`） | AC-5.3 |
| R-23 | 恢复 | pending 状态摘除主树/重挂 | 摘除移除空闲表项、状态与占位保留；重挂重注册并重置计时（`frameworks/core/components_ng/pattern/custom/custom_node.cpp:58-72`、`frameworks/core/components_ng/pattern/custom/custom_node.cpp:84-97`；一节点一活表项 `frameworks/core/pipeline_ng/async_load_scheduler.cpp:112-117`） | 半建子树与占位随节点迁移 | AC-5.4 |
| R-24 | 边界 | 强制任务遇已完成/弱引用失效/离主树 | 跳过执行（`frameworks/core/pipeline_ng/async_load_scheduler.cpp:127-138`） | "强制任务不为已离开管线的节点执行" | AC-5.5 |
| R-25 | 行为 | 静态范式窗口内调用 `enableAsyncLoad` | 经 `_CustomNode_SetAsyncLoadConfig(ptr, json)` 抵达 Ani 桥、共享 `ParseAsyncLoadConfigJson` 解析、按宿主分发 CustomNode/CustomMeasureLayoutNode（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets:798-813`、`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/ani/native/custom/custom_node_module.cpp:120-147`） | 静态范式声明 `@since 26.1.0 static`（公共 SDK 未声明静态变体，以仓内声明为准，`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/utils.ts:426-444`） | AC-6.1 |
| R-26 | 异常 | Ani 桥节点指针非自定义节点 | 忽略配置并记录警告（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/ani/native/custom/custom_node_module.cpp:146`） | DynamicCast 失败路径 | AC-6.2 |
| R-27 | 边界 | 旧版非 NG 模型或仓颉前端创建组件 | `NodeInfoPU.asyncLoadConfig` 保持空 → 同步路径（`frameworks/bridge/declarative_frontend/jsview/models/view_partial_update_model_impl.cpp:24-31`；仓颉 `frameworks/bridge/cj_frontend/cppview/native_view.cpp:102-197` 不装配该字段） | 异步加载为 NG 通道能力 | AC-6.3 |

---

## 验证映射

| 编号 | 对应规格项 | 验证方式 | 验证重点 |
|------|------------|----------|----------|
| VM-1 | R-1、R-2、R-3、R-4 / AC-1.1、AC-1.2、AC-1.3、AC-1.4 | 单元测试（TS）+ 代码走查 | `frameworks/bridge/declarative_frontend/state_mgmt/test/unittest/entry/src/main/v2_tests/puv2ViewBaseTestsV2.ts:892-999` SECTION 11：窗口内接受（:914）、窗口同步关闭（:935）、冻结实例降级（:961）；stub 化 `setAsyncLoadConfig` 验证 payload 推送 |
| VM-2 | R-5 / AC-1.5 | 代码走查 | `frameworks/bridge/declarative_frontend/state_mgmt/src/lib/puv2_common/puv2_view_base.ts:66-88`（NaN/±Infinity/ceil/钳制四档）与静态侧 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/extendableComponent.ets:693` 对照；现无 timeout 三档专项 ut；规划于测试补录任务新增（timeout 解析矩阵用例） |
| VM-3 | R-6、R-9、R-10 / AC-2.1、AC-2.4、AC-2.5 | 单元测试 + 代码走查 | `test/unittest/core/pattern/custom/custom_node_async_load_test.cpp` 无配置同步建用例；走查 `frameworks/bridge/declarative_frontend/jsview/js_view.cpp:1513-1530` 非 JSON 清空与 `frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:179-182` 无 context 兜底 |
| VM-4 | R-7、R-8 / AC-2.2、AC-2.3 | 单元测试 | `test/unittest/core/pattern/custom/custom_node_async_load_test.cpp` Build 延迟、嵌套抑制 + 粘滞用例（套件 `CustomNodeAsyncLoadTestNg`，`test/unittest/core/pattern/custom/custom_node_async_load_test.cpp:47`） |
| VM-5 | R-11、R-12、R-13 / AC-3.1、AC-3.2、AC-3.3 | 单元测试 | 占位建议尺寸正负契约用例（经 `manager->RegisterTemplate` + `AcquireAsyncLoadPlaceholder`，`test/unittest/core/pattern/custom/custom_node_async_load_test.cpp` PlaceholderSuggestedSize 系列）；注册表语义佐证 `test/unittest/core/manager/scroll_placeholder_manager_test_ng.cpp` |
| VM-6 | R-14、R-15 / AC-3.4、AC-3.5 | 单元测试 + 代码走查 | `test/unittest/core/pattern/custom/custom_node_async_load_test.cpp` 布局守卫用例；走查 `frameworks/core/components_ng/pattern/custom/custom_node_layout_algorithm.cpp:24-124` 回调抑制与默认测量路径 |
| VM-7 | R-16、R-17、R-18 / AC-4.1、AC-4.2、AC-4.3 | 单元测试（调度器） | `test/unittest/core/pipeline/async_load_scheduler_test_ng.cpp` FlushIdleBuild 系列（预算切片、未完保留、冻结跳过、清理，套件 `AsyncLoadSchedulerTestNg`，`test/unittest/core/pipeline/async_load_scheduler_test_ng.cpp:64`） |
| VM-8 | R-19 / AC-4.4 | 单元测试 + 代码走查 | `test/unittest/core/pattern/custom/custom_node_async_load_test.cpp` idle 完成用例；走查 `frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:236-256` 同帧交换契约与 `frameworks/core/components_ng/pattern/custom/custom_node.cpp:222-262` 刷新链 |
| VM-9 | R-20、R-21、R-22、R-24 / AC-5.1、AC-5.2、AC-5.3、AC-5.5 | 单元测试（调度器 + 管线） | `test/unittest/core/pipeline/async_load_scheduler_test_ng.cpp` OnVsyncFlush（到期/零/负/冻结/弱引用清理）与 ForceTask（执行/跳过/帧限 requeue）系列；`test/unittest/core/pipeline/pipeline_context_test_ng_six.cpp:227` 队列语义；`test/unittest/core/pattern/custom/custom_node_async_load_test.cpp` ForceLoad 用例 |
| VM-10 | R-23 / AC-5.4 | 单元测试 | `test/unittest/core/pattern/custom/custom_node_async_load_test.cpp` detach 保态用例（摘除挂起、重挂恢复计时） |
| VM-11 | R-25、R-26 / AC-6.1、AC-6.2 | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/ani/native/custom/custom_node_module.cpp:120-147` 共享解析与双宿主分发、非法指针告警；投递触发点 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/ArkComponentRoot.ets:53-54`；现无 ani 桥专项 ut；规划于测试补录任务新增（Ani 配置投递用例） |
| VM-12 | R-27 / AC-6.3 | 代码走查 | `frameworks/bridge/declarative_frontend/jsview/models/view_partial_update_model_impl.cpp:24-31`（legacy 不消费 asyncLoadConfig）与 `frameworks/bridge/cj_frontend/cppview/native_view.cpp:102-197`（仓颉不装配该字段）对照 `frameworks/core/components_ng/base/view_partial_update_model.h:75` 字段定义 |

---

## API 变更分析

### 新增 API

| API 名称 | 开放范围 | 入参概要 | 返回值 | 错误码范围 | 功能描述 | 关联 AC |
|----------|----------|----------|--------|------------|----------|---------|
| `enableAsyncLoad` | Public（动态范式 `@since 26.1.0 dynamic`，CustomComponentContext 契约成员，@kit ArkUI） | options?: CustomComponentAsyncLoadOptions（placeholder?: PlaceholderOptions；timeout?: number） | void | N/A（窗口外/重复调用为静默忽略 + hilog 警告，非错误码路径） | 将当前自定义组件置为异步加载：内容推迟到后续帧构建，期间展示已注册占位或保持不可见，完成后同帧替换；仅构造窗口内首次调用生效 | AC-1.1、AC-1.2、AC-1.3、AC-1.4、AC-1.5、AC-2.2 |
| `CustomComponentAsyncLoadOptions` | Public（动态范式 `@since 26.1.0 dynamic`，@kit ArkUI） | placeholder?: PlaceholderOptions（id?: string；size?: SizeOptions）；timeout?: number（默认 1000） | 接口类型（无运行时返回） | N/A | 异步加载配置：占位模板引用与建议尺寸、超时三档阈值（正数到期强制、0 下帧强制、负数永不强制） | AC-1.1、AC-1.5、AC-3.1、AC-3.2、AC-3.3 |

> 入口 API `getCustomComponentContext`（`@since 26.0.0 dynamic`，`interface/sdk-js/api/@ohos.arkui.StateManagement.d.ts:834`）与上下文接口 `CustomComponentContext`（`interface/sdk-js/api/@ohos.arkui.StateManagement.d.ts:1557`）为本特性调用链入口，先于 26.1.0 已发布（含 getReusePool/getDefaultReusePool），本特性不改变其既有行为。占位模板注册 API（`register`/`unregister`/`isRegistered`，`interface/sdk-js/api/@ohos.arkui.placeholderRegister.d.ts:120`、`interface/sdk-js/api/@ohos.arkui.placeholderRegister.d.ts:137`、`interface/sdk-js/api/@ohos.arkui.placeholderRegister.d.ts:154`）与 `getPlaceholderRegister`（`interface/sdk-js/api/@ohos.arkui.UIContext.d.ts:5827`）为跨域共享基础设施，其注册准入（100031 拒绝）完整契约不在本域展开。仓内运行时桥 `setAsyncLoadConfig`（JS 绑定，`frameworks/bridge/declarative_frontend/jsview/js_view.cpp:1834`）与 `ParseAsyncLoadConfigJson`（`frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:290-314`）为公共 SDK 未声明的仓内契约，以仓内声明为准；静态范式变体公共 SDK 未声明，以仓内声明为准（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/utils.ts:444`）。

### 变更/废弃 API

| API 名称 | 变更类型 | 影响场景 | 迁移指引 | 关联 AC |
|----------|----------|----------|----------|---------|
| 无 | 无 | 本特性为已有实现补录，未变更或废弃既有 API | N/A | N/A |

---

## 接口规格

### 接口定义

**[ArkTS API] enableAsyncLoad**

| 属性 | 值 |
|------|-----|
| 函数签名 | `enableAsyncLoad(options?: CustomComponentAsyncLoadOptions): void` |
| 返回值 | void — 配置方法，无返回语义 |
| 开放范围 | Public（CustomComponentContext 契约成员；动态范式声明 `interface/sdk-js/api/@ohos.arkui.StateManagement.d.ts:1623`，`@since 26.1.0 dynamic`；静态范式以仓内声明为准 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/utils.ts:426-444`） |
| 错误码 | N/A（窗口外/重复/冻结为静默降级 + hilog 警告；SDK 注记：本版本不处理异步加载失败，超时强制为兜底，`interface/sdk-js/api/@ohos.arkui.StateManagement.d.ts:1608-1611`） |
| 关联 AC | AC-1.1、AC-1.2、AC-1.3、AC-1.4、AC-2.2 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| options | CustomComponentAsyncLoadOptions | 否 | undefined（无占位 + 默认超时 1000ms） | 仅构造窗口内首次调用生效；配置一经生效不可重写 |
| options.placeholder.id | string | 配置占位时必填且非空 | 无 | 须为经 `register` 注册的模板 ID，否则降级为无占位 |
| options.placeholder.size | SizeOptions | 否 | 无 | 每轴 number=vp、带单位字符串保留单位、Resource 降级为 unset；非法轴保持模板布局 |
| options.timeout | number | 否 | undefined → 1000ms | 0=下帧强制；负数（含 ±Infinity）=永不强制；正数向上取整、上限 2147483647ms；NaN=默认值 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | 构造窗口内首次调用 | 配置记录并推送 C++，组件首建进入异步加载 | AC-1.1 |
| 2 | aboutToAppear 及之后调用 | 忽略 + 警告，无副作用 | AC-1.2 |
| 3 | 窗口内第二次调用 | 首请求胜出，忽略 + 警告 | AC-1.3 |
| 4 | 冻结实例上调用 | 降级同步语义，警告且不抛出 | AC-1.4 |
| 5 | timeout 为 0 / 负数 / 正小数 | 分别解析为下帧强制 / 永不强制 / 向上取整毫秒 | AC-1.5 |

**[ArkTS 接口] CustomComponentAsyncLoadOptions**

| 属性 | 值 |
|------|-----|
| 函数签名 | `interface CustomComponentAsyncLoadOptions { placeholder?: PlaceholderOptions; timeout?: number; }` |
| 返回值 | 接口类型（纯数据声明） |
| 开放范围 | Public（动态范式声明 `interface/sdk-js/api/@ohos.arkui.StateManagement.d.ts:1635`，`@since 26.1.0 dynamic`；placeholder 字段 `interface/sdk-js/api/@ohos.arkui.StateManagement.d.ts:1655`、timeout 字段 `interface/sdk-js/api/@ohos.arkui.StateManagement.d.ts:1673`；动态侧结构化类型镜像 `frameworks/bridge/declarative_frontend/state_mgmt/src/lib/puv2_common/puv2_globalreuse.ts:53-87`） |
| 错误码 | N/A |
| 关联 AC | AC-1.1、AC-1.5、AC-3.1、AC-3.2、AC-3.3 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| placeholder | PlaceholderOptions | 否 | undefined（无占位） | id 引用 UI 实例级注册表模板；size 为占位根建议尺寸 |
| timeout | number | 否 | undefined | NaN 按默认值处理；±Infinity 按负值（永不超时）处理 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | placeholder 未配置或 id 空/未注册 | 异步加载期间不展示占位 | AC-3.2 |
| 2 | size 某轴合法 | 该轴作为占位根理想尺寸参与测量 | AC-3.3 |
| 3 | size 某轴非法或 Resource | 该轴保持模板自身布局 | AC-3.3 |

**[ArkTS API] getCustomComponentContext（调用链入口）**

| 属性 | 值 |
|------|-----|
| 函数签名 | `static getCustomComponentContext<T extends BaseCustomComponent>(customComponent: T): CustomComponentContext` |
| 返回值 | CustomComponentContext — 组件实例级上下文闭包 |
| 开放范围 | Public（声明 `interface/sdk-js/api/@ohos.arkui.StateManagement.d.ts:834`，`@since 26.0.0 dynamic`；动态实现 `frameworks/bridge/declarative_frontend/state_mgmt/src/lib/sdk/ui_utils.ts:117-125`） |
| 错误码 | N/A |
| 关联 AC | AC-1.1 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| customComponent | BaseCustomComponent | 是 | 无 | 非 ViewPU/ViewV2 实例（含非对象）返回 undefined |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | 传入 @Component(V1)/@ComponentV2 实例 | 返回惰性构建的上下文闭包（含 enableAsyncLoad 转发） | AC-1.1 |
| 2 | 传入非组件对象 | 返回 undefined | AC-1.1 |

**[跨域依赖] register（占位模板注册）**

| 属性 | 值 |
|------|-----|
| 函数签名 | `register(id: string, builder: WrappedBuilder<[]>): void` |
| 返回值 | void |
| 开放范围 | Public（声明 `interface/sdk-js/api/@ohos.arkui.placeholderRegister.d.ts:120`，`@since 26.1.0 dynamic`；注册表经 `interface/sdk-js/api/@ohos.arkui.UIContext.d.ts:5827` 获取；动态侧桥 `frameworks/bridge/declarative_frontend/engine/jsi/nativeModule/arkts_native_scroll_placeholder_bridge.cpp:185-231`） |
| 错误码 | BusinessError 100031 — 注册被拒（builder 未标记 @Builder({ isPlaceholder: true }) 等，`interface/sdk-js/api/@ohos.arkui.placeholderRegister.d.ts:112`） |
| 关联 AC | AC-3.1、AC-3.2 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| id | string | 是 | 无 | 模板 ID；空/未注册 ID 在消费侧降级为无占位 |
| builder | WrappedBuilder<[]> | 是 | 无 | 须为经 wrapBuilder 包装的全局无参 @Builder({ isPlaceholder: true }) 函数 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | 合法注册后 enableAsyncLoad 引用该 ID | PENDING 时取模板实例挂载为占位 | AC-3.1 |
| 2 | 未注册即引用 / 注册被拒 | 消费侧无占位 + WARN | AC-3.2 |

**[仓内运行时] setAsyncLoadConfig（JS 桥）/ CustomNodeBase::ParseAsyncLoadConfigJson**

| 属性 | 值 |
|------|-----|
| 函数签名 | `setAsyncLoadConfig(asyncLoadConfig: string): void`（JS 绑定，注册于 `frameworks/bridge/declarative_frontend/jsview/js_view.cpp:1834`）；C++ 侧 `static std::shared_ptr<AsyncLoadConfig> ParseAsyncLoadConfigJson(const std::string& payload)` |
| 返回值 | void / shared_ptr<AsyncLoadConfig>（非 JSON 对象返回 nullptr） |
| 开放范围 | InnerApi（公共 SDK 未声明的仓内契约，以仓内声明为准，`frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:290-314`；Ani 侧共享 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/ani/native/custom/custom_node_module.cpp:131`） |
| 错误码 | N/A（畸形 payload 为清空配置 + 警告） |
| 关联 AC | AC-2.1、AC-6.1 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| payload | string(JSON) | 是 | 无 | 字段：placeholderId(string)、timeout(number)、width/height(string，数值=vp、带单位保留) |
| asyncLoadConfig | shared_ptr<AsyncLoadConfig> | 否 | null（保持同步路径） | 值拷贝成员：placeholderId/timeoutMs/sizeWidth/sizeHeight（`frameworks/core/components_ng/base/async_load_config.h:40-56`） |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | 合法 JSON 对象 | 解析为 AsyncLoadConfig 值拷贝并存储 | AC-2.1 |
| 2 | 空串/非对象 | 配置清空、同步路径、警告 | AC-2.1 |
| 3 | width/height 非可解析维度 | 该轴保持 unset | AC-3.3 |

---

## 兼容性声明

- **已有 API 行为变更:** 否。本特性为已有实现补录；未调用 `enableAsyncLoad` 的组件与既有同步路径零差异（`frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:149-153` 门控含 HasAsyncLoadConfig 条件）。
- **配置文件格式变更:** 否。
- **数据存储格式变更:** 否。异步加载配置为运行时内存结构（值拷贝，无 JS 对象引用穿越，`frameworks/core/components_ng/base/async_load_config.h:25-38`），不持久化。
- **最低支持版本:** 动态范式 API 26.1.0（`enableAsyncLoad`/`CustomComponentAsyncLoadOptions`，`interface/sdk-js/api/@ohos.arkui.StateManagement.d.ts:1623`）；调用链入口 `CustomComponentContext`/`getCustomComponentContext` API 26.0.0（`interface/sdk-js/api/@ohos.arkui.StateManagement.d.ts:1557`、`interface/sdk-js/api/@ohos.arkui.StateManagement.d.ts:834`）。
- **API 版本号策略:** 动态范式按 `@since 26.1.0 dynamic` 标注；静态范式公共 SDK 未声明静态变体，以仓内声明为准（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/utils.ts:444` 标注 `@since 26.1.0 static`）；占位注册依赖 `@ohos.arkui.placeholderRegister` 全量 `@since 26.1.0 dynamic`。
- **仓内声明与公共 SDK 的关系:** JS 绑定 `setAsyncLoadConfig`、C++ `ParseAsyncLoadConfigJson`、`AsyncLoadConfig` 结构为公共 SDK 未声明的仓内契约，以仓内声明为准（`frameworks/bridge/declarative_frontend/jsview/js_view.cpp:1513-1530`、`frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:290-314`）。
- **前端通道边界:** 旧版非 NG `ViewPartialUpdateModelImpl` 与仓颉（cj_frontend）通道不装配 `NodeInfoPU.asyncLoadConfig`，异步加载不对其生效（`frameworks/bridge/declarative_frontend/jsview/models/view_partial_update_model_impl.cpp:24-31`、`frameworks/bridge/cj_frontend/cppview/native_view.cpp:102-197`）；动态前端发布产物 `distRelease/stateMgmt.js` 当前为滞后构建（未含 `enableAsyncLoad`，源码 `frameworks/bridge/declarative_frontend/state_mgmt/src/lib/puv2_common/puv2_view_base.ts:508` 已具备），以源码为准并记入风险。
- **共享基础设施:** 占位模板注册表与滚动占位机制共享（`frameworks/core/components_ng/manager/scroll_placeholder/scroll_placeholder_manager.cpp:112-115`），本域只读消费，注册/准入/退休完整契约不在本域展开。

---

## 架构约束

| 关键约束 | 约束说明 | 影响 AC |
|----------|----------|---------|
| 构造窗口 + 首请求胜出 | 配置仅构造函数体/@ComponentInit 期间首次调用生效，窗口簿记为模块级 WeakSet（不受实例冻结影响） | AC-1.2、AC-1.3、AC-1.4 |
| 单一首建漏斗与五条件门控 | 所有构建入口共用 `TryStartAsyncLoad` 单一真值源（NONE/未抑制/配置/主树/未建），同步调用方永不同步构建已延迟节点 | AC-2.2、AC-2.4 |
| 嵌套粘滞抑制 | BuildScope 为 thread_local，祖先异步构建中创建的后代粘滞降级为同步（以抑制取代深度限制） | AC-2.3 |
| OnIdle 承载 + 复用强制队列 | 调度器为被动状态模块（无自轮询/无自有定时器）；空闲走 OnIdle、强制复用既有 `asyncLoadTasks_` 队列（与 List/Grid/WaterFlow/Stack 测量断续共享同一入队与冲刷点） | AC-4.1、AC-5.1、AC-5.3 |
| 共享模板注册表只读复用 | 异步加载占位取用与滚动占位壳挂载消费同一 `ScrollPlaceholderManager` 注册表；未注册 ID 不替代系统默认占位 | AC-3.1、AC-3.2 |
| DONE 终态与同帧单次交换 | 内容挂载与占位摘除发生在同一帧内（SettleAsyncLoadDone 顺序保证），无两者皆无/两者同显帧 | AC-4.4 |
| 值拷贝配置边界 | 配置经 JSON 序列化跨越 JS/Ani→C++ 边界，全部值拷贝，不持有 JS 对象引用 | AC-1.1、AC-2.1 |
| 超时兜底必达屏幕 | 强制路径 deadline 0 无预算上限全量同步构建；每帧强制上限 8 防帧风暴 | AC-5.2、AC-5.3 |

---

## 非功能性需求

| 类型 | 指标/阈值 | 验证方式 | 证据 |
|------|-----------|----------|------|
| 性能 | 空闲构建以剩余帧预算为上限（截止时间扣除 2ms 阈值）；强制构建每帧 ≤8 个；未配置组件零开销（门控短路）；冻结组件不消耗空闲预算 | 单元测试 + 代码走查 | `frameworks/core/pipeline_ng/pipeline_context.cpp:6910-6912`、`frameworks/core/pipeline_ng/async_load_scheduler.h:40`、`frameworks/core/pipeline_ng/async_load_scheduler.cpp:245-248` |
| 内存 | 空闲表项持 WeakPtr（过期弱引用在检查点与消费点清理）；配置为值拷贝（不持 JS 引用）；占位节点在 DONE 终局随 RemoveChild 释放 | 代码走查 + 单元测试 | `frameworks/core/pipeline_ng/async_load_scheduler.cpp:177-180`、`frameworks/core/components_ng/base/async_load_config.h:25-38`、`frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:270-278` |
| 可靠性 | 超时兜底保证内容必达屏幕；摘挂保态重挂恢复；无 context / 无宿主路径均不阻塞（never stall）；畸形配置降级为同步路径 | 单元测试 | `frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:215-234`、`frameworks/core/components_ng/pattern/custom/custom_node.cpp:58-72`、`frameworks/core/components_ng/pattern/custom/custom_node_base.cpp:179-182` |
| 可测试性 | 状态机与调度器均有专用 gtest 套件；mock 管线提供功能性 BuildScope 定义；TS 侧窗口语义有专项用例 | 单元测试 | `test/unittest/core/pattern/custom/custom_node_async_load_test.cpp:47`、`test/unittest/core/pipeline/async_load_scheduler_test_ng.cpp:64`、`test/mock/frameworks/core/pipeline/mock_pipeline_context.cpp:385-410`、`frameworks/bridge/declarative_frontend/state_mgmt/test/unittest/entry/src/main/v2_tests/puv2ViewBaseTestsV2.ts:892-999` |

---

## 多设备适配声明

| 设备类型 | 行为差异 | 规格/约束 | 验证方式 | 证据 |
|----------|----------|-----------|----------|------|
| 手机 | 基准形态 | 调度语义仅依赖帧预算与空闲窗口，与设备形态无关 | 公共用例 | 无 |
| 平板 | 无行为差异 | 与手机共用同一门控/调度/占位链路 | 公共用例 | 无 |
| 折叠屏 | 无行为差异 | 帧预算随刷新率自适应（OnIdle 截止时间来自当前窗口刷新周期），行为契约不变 | 公共用例 | `frameworks/core/components_ng/render/adapter/rosen_window.cpp:115` |

---

## 全局特性影响

| 特性 | 适用？ | 结论 | 关联场景 |
|------|--------|------|----------|
| 无障碍 | 是 | 占位模板作为临时子树进入渲染树，构建完成后同帧替换为真实内容，无障碍树随渲染树同步更新；框架不额外通知占位切换 | AC-3.1、AC-4.4 |
| 大字体 | 否 | 建议尺寸按轴独立解析（数值=vp），与字体缩放无耦合；未设轴保持模板布局（模板自身适配大字体） | AC-3.3 |
| 深色模式 | 否 | 占位模板深浅色适配由模板自身决定，异步加载机制不干预 | 无 |
| 多窗口/分屏 | 是 | 调度器与模板注册表均为每 PipelineContext 实例独立（懒创建），多 UI 实例互不串扰 | AC-4.1、AC-3.1 |
| 多用户 | 否 | 全部状态为应用进程内内存结构 | 无 |
| 版本升级 | 是 | 动态范式 `@since 26.1.0`；入口上下文 API `@since 26.0.0`；低版本调用不存在该成员（编译期不可用） | AC-1.1 |
| 生态兼容 | 是 | 静态范式以仓内声明为准（公共 SDK 未声明静态变体）；占位注册 API 标注 @crossplatform；旧版非 NG 与仓颉通道不生效（同步路径） | AC-6.1、AC-6.3 |

---

## Spec 自审清单

- [x] 全文未出现任何占位符标记
- [x] 所有 AC 使用 WHEN/THEN 格式，可独立测试
- [x] 范围边界明确（做什么/不做什么清晰）
- [x] 无语义模糊表述
- [x] AC 与规则表交叉一致（每个 AC 至少关联一条规则，每条规则至少关联一个 AC）
- [x] 规则表每条通过 5 项质量检查

---

## context-references

```yaml
context-queries:
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "CustomNodeBase TryStartAsyncLoad ShouldStartAsyncLoad async load state machine PENDING LOADING FORCED DONE"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "AsyncLoadScheduler FlushIdleBuild OnVsyncFlush MakeForceTask FORCE_LIMIT_PER_FRAME build scope thread_local"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "PUV2ViewBase enableAsyncLoad construction window asyncLoadWindowsOpen resolve timeout payload serialization"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "AcquireAsyncLoadPlaceholder ScrollPlaceholderManager template registry AcquireTemplateInstance suggested size ideal size"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "CustomNodeSetAsyncLoadConfig ani custom node module ParseAsyncLoadConfigJson static paradigm ExtendableComponent deliver"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "NodeInfoPU asyncLoadConfig ViewPartialUpdateModelNG CreateNode SetAsyncLoadConfig suppression InBuildScope"
```

**关键文档：**

- `interface/sdk-js/api/@ohos.arkui.StateManagement.d.ts:1601-1673`：`enableAsyncLoad` 与 `CustomComponentAsyncLoadOptions` 动态范式公共声明（@since 26.1.0 dynamic）。
- `interface/sdk-js/api/@ohos.arkui.placeholderRegister.d.ts:31-60`、`interface/sdk-js/api/@ohos.arkui.placeholderRegister.d.ts:105-154`：`PlaceholderOptions` 与模板注册 API 声明（@since 26.1.0 dynamic，100031 拒绝码）。
- `frameworks/core/components_ng/pattern/custom/custom_node_base.cpp`：异步加载状态机、门控、占位获取与 JSON 解析全量实现。
- `frameworks/core/pipeline_ng/async_load_scheduler.cpp`：空闲切片构建、vsync 检查点、强制任务与 BuildScope。
- `frameworks/bridge/declarative_frontend/state_mgmt/src/lib/puv2_common/puv2_view_base.ts`：动态范式构造窗口与配置投递实现。
- `test/unittest/core/pattern/custom/custom_node_async_load_test.cpp`、`test/unittest/core/pipeline/async_load_scheduler_test_ng.cpp`：状态机与调度器回归基线。
