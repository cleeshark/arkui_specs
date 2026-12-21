# 架构设计

> 确认目标仓和模块的架构约束、关键设计决策、Spec 拆分方向。

## 设计元数据

| 字段 | 内容 |
|------|------|
| Design ID | DESIGN-Func-04-26-01 |
| 关联需求 | 已有能力补录（无独立 requirement.md） |
| 关联 Epic | 取色能力 (04-26) |
| 目标 Feature | Feat-01（全局取色器 colorPickerController） |
| 复杂度 | 复杂 |
| 目标版本 | API Level 26.1.0 dynamic（ArkTS）；API Level 26.1.0（NDK C API） |
| Owner | ArkUI SIG / ArkUI Framework |
| 状态 | Baselined（已有实现补录） |

## 需求基线

| 项 | 补充说明 |
|----|----------|
| 能力边界 | 全局取色 = 跨窗口取默认显示器任意像素颜色；不含应用内取色弹窗组件与 Web 表单取色器 |
| 双通道一致性 | ArkTS `pickForResult` 与 NDK `OH_ArkUI_ColorPickerController_PickForResult` 共享同一服务端实现，行为（互斥、超时、采样语义）必须一致 |
| 结果语义 | 颜色分量、色彩空间、抬笔时间戳、HDR 亮度四类信息一次回调交付，无中间状态查询 |
| 安全基线 | 屏幕截图数据不出 ui service 与取色应用边界；调用方零权限要求 |

## 上下文和现状

### 涉及仓和模块

| 仓库 | 补充架构说明 |
|------|--------------|
| arkui_ace_engine | `interfaces/napi/kits/color_picker_controller`（ArkTS NAPI 绑定）、`interfaces/native`（NDK C API 实现）、`interfaces/inner_api/ui_service_manager`（IDL 客户端契约与错误码）、`adapter/ohos/services/uiservice`（SA 7001 服务端与取色覆盖层） |
| interface/sdk-js | `api/@ohos.arkui.colorPickerController.d.ts`（公开 ArkTS 契约：PickedColorInfo 与 pickForResult，规格对照） |
| 系统依赖（外部） | DisplayManager（截图/HDR 双图）、Rosen RenderService/WindowManager（覆盖层窗口与渲染）、MMI（输入事件分发）、graphics color_manager（色彩空间枚举） |

### 调用链层级分析

| 层 | 模块 | 职责 | 修改类型 |
|----|------|------|----------|
| L1 ArkTS 应用层 | `colorPickerController.pickForResult` 调用方 | 发起全局取色并消费 Promise | 已有实现补录 |
| L2 NAPI 绑定层 | `interfaces/napi/kits/color_picker_controller/js_color_picker_controller.cpp` | 参数解析/默认值/屏幕范围校验、Promise 建立、tsfn 回送、65s 兜底定时器 | 已有实现补录 |
| L2' NDK C API 层 | `interfaces/native/native_interface_color_picker.cpp` | C 入口参数校验、双路径回调（uv loop / binder）、结果访问器 | 已有实现补录 |
| L3 InnerAPI 客户端层 | `interfaces/inner_api/ui_service_manager/include/ui_service_mgr_client_idl.h` 与 `adapter/ohos/services/uiservice/src/ui_service_mgr_client_idl.cpp` | SA 7001 连接、IPC 代理获取、funcResult 业务错误码透传 | 已有实现补录 |
| L4 Binder IPC 层 | `interfaces/inner_api/ui_service_manager/IUIServiceMgrNew.idl`、`interfaces/inner_api/ui_service_manager/IColorPickerCallback.idl` | 跨进程请求（同步返回 + funcResult）与 oneway 结果回调 | 已有实现补录 |
| L5 服务端 SA 层 | `adapter/ohos/services/uiservice/src/ui_mgr_service_idl.cpp` | 权限闸口（对所有应用放行）、单请求互斥、事件循环投递、截图获取、60s 看门狗、结果分发 | 已有实现补录 |
| L6 取色覆盖层 | `adapter/ohos/services/uiservice/src/pick_color_overlay.cpp` | 全屏系统窗口、冻结画面渲染、取色环绘制、输入事件处理、颜色/亮度采样 | 已有实现补录 |
| L7 系统能力层 | DisplayManager / RenderService / MMI / PixelMap | 截图（含 HDR 双图）、窗口合成、输入分发、像素读取 | 外部依赖（不修改） |

> 检查结论：L1 至 L7 每层职责边界清晰——参数校验全部前置在客户端（L2/L2'），服务端（L5/L6）只做业务互斥与采样；跨层调用仅沿 IDL 契约（L4）传递，无跨层违规。

### 适用架构规则

| Rule ID | 适用原因 | 设计结论 | 验证方式 |
|---------|----------|----------|----------|
| OH-ARCH-LAYERING | 涉及 NAPI/NDK→InnerAPI→SA→覆盖层的多层调用 | 调用方向单向自上而下；结果沿回调链反向回送；层间仅经 IDL 接口耦合 | 代码评审/依赖检查 |
| OH-ARCH-SUBSYSTEM | 跨子系统访问 DisplayManager（窗口子系统）与 MMI | 经系统公开接口调用，无直接子系统内部依赖 | 代码评审 |
| OH-ARCH-IPC-SAF | 跨进程 SA（7001）IPC 调用与 oneway 回调 | 结果回调为 oneway，错误码经 funcResult 与 errCode 双通道回传，客户端兜底超时防回调丢失 | 集成测试 |
| OH-ARCH-API-LEVEL | 新增 Public ArkTS API 与 NDK C API | @since 26.1.0 dynamic；无权限要求；SysCap SystemCapability.ArkUI.ArkUI.Full | API 评审/XTS |
| OH-ARCH-COMPONENT-BUILD | NAPI 模块、C API 源与 SA 配置注册 | 模块均已在 ace_engine 部件 BUILD.gn 与 bundle.json 登记 | 构建验证 |
| OH-ARCH-ERROR-LOG | 客户端/服务端/覆盖层全链路日志与错误码 | "pickforresult" 前缀日志贯穿；错误码 401/801/100001 与 UI_SERVICE_* 分域 | 单测/hilog |

## 不涉及项承接

| 维度 | 设计结论 |
|------|----------|
| Web 表单取色器（input type=color） | 走 HDS 组件链路（`frameworks/core/components_ng/pattern/web/source/hds_color_picker_wrapper.ets:16-76`），与本特性的 ui service 全局取色为独立实现，不共用链路，本设计不展开 |
| 应用内取色弹窗组件（ColorPickerDialog 等） | 属组件层能力，不涉及全局截图与覆盖层，不在本域范围 |
| 多显示器选择 | 当前仅支持默认显示设备（GetDefaultDisplay/GetDefaultDisplayId），不支持指定显示器参数 |
| 请求撤销 API | 未提供主动撤销接口；取消仅由用户输入（POINTER_ACTION_CANCEL）或超时触发 |
| 结果持久化与历史 | 不持久化取色结果 |

## 关键设计决策

| 决策 ID | 问题 | 推荐方案 | 探索过的替代方案 | 取舍理由 | 影响 |
|---------|------|----------|------------------|----------|------|
| ADR-1 | ArkTS 与 NDK 双入口如何共享实现 | 两入口各自做参数校验后，共用 `UIServiceMgrClientIdl::PickColorForResult` 一条 IPC 链路与同一服务端取色实现 | 方案一：各自独立服务端；方案二：NDK 转调 NAPI | 单一服务端保证互斥/超时/采样语义天然一致；转调 NAPI 会引入 JS 环境依赖，不适合 NDK 线程模型 | 互斥与超时契约对两通道等价 |
| ADR-2 | 全局取色如何在跨窗口场景冻结屏幕并保住截图安全 | 服务端（SA 7001，持有截屏权限）截取全屏截图，创建 `WINDOW_TYPE_SCREEN_CONTROL` 全屏自绘覆盖层显示冻结画面与取色环；截图仅在服务端内部使用 | 方案一：调用方应用自行截屏取色；方案二：悬浮窗方案 | 应用侧截屏需要敏感权限且无法覆盖系统窗口；服务端方案零权限开放且屏幕内容不出服务端边界，仅回传最终颜色值 | 应用零权限；安全性由服务端集中保证 |
| ADR-3 | 结果异步回送的线程模型 | 三通道：NAPI 经 threadsafe function 固定回 JS 线程；C API 检测调用线程 uv 默认事件循环——有 loop 经 uv_async 回调用线程事件循环、无 loop 直接在 binder 线程回调 | 方案一：C API 统一回 binder 线程由调用方切换；方案二：C API 强制要求调用方传入 loop | 分路径既满足 ArkUI native 主线程回调线程亲和，又避免无 loop 调用方永远收不到回调；线程契约在头文件声明 | C API 线程契约成为对外承诺（AC-4.3/AC-4.4） |
| ADR-4 | 回调丢失（ui service 死亡等）时如何避免 Promise 永久挂起 | 双层超时：服务端 60s 看门狗（`PICK_COLOR_TIMEOUT_MS`）结束请求；NAPI 客户端 65s 兜底定时器（`PICK_CLIENT_TIMEOUT_MS`）reject 并 abort tsfn；`settled`/`delivered` 原子防双 settle | 方案一：仅依赖服务端超时；方案二：客户端更短的超时 | 服务端超时无法覆盖 IPC 链路死亡场景；客户端兜底略晚于服务端超时使正常路径优先送达真实结果 | Promise 必然 settle 成为可验收契约（AC-3.3） |
| ADR-5 | HDR 内容的颜色与亮度来源 | 服务端优先 `GetScreenHDRshot` 取 SDR 基图 + scRGB 半浮点 HDR 图；HDR 图可用时颜色按最大通道增益归一化量化回 8bit、亮度取 `max(maxRGB, 1.0)` 的 2.2 次幂；无 HDR 图回退 SDR 采样且亮度恒 1.0 | 方案一：仅 SDR 截图；方案二：亮度经系统亮度服务查询 | 双图方案在同一帧内取色与亮度，避免跨源不一致；SDR 恒 1.0 与 NDK 头文件声明一致 | SDR/HDR 语义成为结果契约（AC-5.1/AC-5.2） |
| ADR-6 | 错误码经哪条通道回传 | 同步可判定错误（参数 null/越界）在客户端直接拒绝（ArkTS throw 401 / C API 返回 401）；异步业务错误经回调 errCode 回传（ArkTS reject / C API callback(errCode, nullptr) 且函数返回 0） | 方案一：全部错误经回调回传；方案二：全部错误同步返回 | 参数错误无需建立异步上下文，尽早失败；业务错误发生时异步上下文已建立，经回调避免双通道歧义 | 错误码通道语义成为接口契约（AC-2.x、AC-3.2、AC-4.1） |
| ADR-7 | 取色请求的并发控制 | 服务端全局单请求互斥：binder 线程快速失败 + 事件循环任务串行重检（双重检查），第二请求立即以 `UI_SERVICE_PICK_COLOR_FAILED` 结束 | 方案一：队列排队；方案二：多覆盖层并存 | 全屏覆盖层在物理上仅允许一个；排队会引入不可预期的等待语义 | 并发行为成为契约（AC-3.1） |

## 设计骨架

### 骨架范围

| 骨架项 | 目标 | 不包含 | 验证方式 |
|--------|------|--------|----------|
| ArkTS 通道（NAPI 绑定） | 参数解析、默认值、Promise 与 tsfn 回送、兜底超时 | 应用侧业务封装 | VM-1、VM-2、VM-3 |
| NDK 通道（C API） | 入口校验、双路径回调、结果访问器 | JS 互操作 | VM-6、VM-7 |
| IPC 链路（InnerAPI + IDL） | SA 连接、请求与 oneway 回调契约、错误码透传 | 其他 ui service 指令 | VM-4 |
| 服务端取色实现 | 权限闸口、互斥、截图、覆盖层、看门狗 | 截图能力本身的实现 | VM-1、VM-4、VM-5 |
| 采样与色彩语义 | SDR/HDR 采样、亮度、色彩空间映射 | 色彩管理算法本身 | VM-8 |

### 骨架 Spec 拆分

| Task ID | 目标 | 受影响文件 | AC |
|---------|------|------------|-----|
| TASK-SKELETON-1 | 固化全局取色器双通道与全链路行为规格 | `04-common-capability/26-color-picking/01-global-color-picking/Feat-01-global-color-picker-spec.md` | AC-1.1 至 AC-5.5 全集 |

## 后续 Task 拆分

| Task ID | 目标 | 受影响文件 | 依赖 |
|---------|------|------------|------|
| TASK-01 | 已有实现补录：登记全局取色器 spec 与 design 基线 | `04-common-capability/26-color-picking/01-global-color-picking/Feat-01-global-color-picker-spec.md`、`04-common-capability/26-color-picking/01-global-color-picking/design.md` | 无 |
| TASK-02 | 测试补录：参数矩阵/双路径回调/纯函数（映射、半浮点、亮度）单测 | `interfaces/napi/kits/color_picker_controller`、`interfaces/native`、`adapter/ohos/services/uiservice` 对应测试目录 | TASK-01 |

## API 签名、Kit 与权限

### 新增 API

| API 签名 | 类型 | Kit | d.ts 位置 | 权限要求 | SysCap |
|----------|------|-----|-----------|----------|--------|
| `pickForResult(x?: number, y?: number, showValue?: boolean): Promise<PickedColorInfo>` | Public | ArkUI（@kit.ArkUI） | interface/sdk-js/api/@ohos.arkui.colorPickerController.d.ts | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `ArkUI_ErrorCode OH_ArkUI_ColorPickerController_PickForResult(int32_t x, int32_t y, bool showValue, OH_ArkUI_PickForResultCallback callback)` | Public | ArkUI NDK | interfaces/native/native_type.h | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `uint32_t OH_ArkUI_PickedColorInfo_GetAlpha(const OH_ArkUI_PickedColorInfo *info)` | Public | ArkUI NDK | interfaces/native/native_type.h | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `uint32_t OH_ArkUI_PickedColorInfo_GetRed(const OH_ArkUI_PickedColorInfo *info)` | Public | ArkUI NDK | interfaces/native/native_type.h | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `uint32_t OH_ArkUI_PickedColorInfo_GetGreen(const OH_ArkUI_PickedColorInfo *info)` | Public | ArkUI NDK | interfaces/native/native_type.h | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `uint32_t OH_ArkUI_PickedColorInfo_GetBlue(const OH_ArkUI_PickedColorInfo *info)` | Public | ArkUI NDK | interfaces/native/native_type.h | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `OH_ArkUI_ColorSpace OH_ArkUI_PickedColorInfo_GetColorSpace(const OH_ArkUI_PickedColorInfo *info)` | Public | ArkUI NDK | interfaces/native/native_type.h | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `uint64_t OH_ArkUI_PickedColorInfo_GetTimestamp(const OH_ArkUI_PickedColorInfo *info)` | Public | ArkUI NDK | interfaces/native/native_type.h | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `float OH_ArkUI_PickedColorInfo_GetBrightness(const OH_ArkUI_PickedColorInfo *info)` | Public | ArkUI NDK | interfaces/native/native_type.h | 无 | SystemCapability.ArkUI.ArkUI.Full |
| `ErrCode UIServiceMgrClientIdl::PickColorForResult(int32_t x, int32_t y, bool showValue, const sptr<IColorPickerCallback>& colorCallback)` | InnerAPI | 无 | interfaces/inner_api/ui_service_manager/include/ui_service_mgr_client_idl.h | 无（SA 侧权限见 ui_service.cfg） | N/A |

### 变更/废弃 API

| 原有 API | 变更类型 | 新 API | 迁移说明 |
|----------|----------|--------|----------|
| 无 | 无 | 无 | 本域为全新能力补录，无变更或废弃 |

## 构建系统影响

### BUILD.gn 变更

```text
文件：interfaces/napi/kits/color_picker_controller/BUILD.gn
变更说明：已有实现补录（无新增变更）。napi_colorpickercontroller_static 模板
编译 js_color_picker_controller.cpp，标准系统平台依赖 ui_service_mgr InnerAPI
（interfaces/napi/kits/color_picker_controller/BUILD.gn:17-46）；
模块经 interfaces/napi/kits/napi_lib.gni:54 登记为 "arkui/color_picker_controller"。

文件：interfaces/native/BUILD.gn
变更说明：已有实现补录（无新增变更）。native_interface_color_picker.cpp 已列入
NDK 源清单（interfaces/native/BUILD.gn:73）。

文件：adapter/ohos/services/uiservice/BUILD.gn 与 ui_service.cfg
变更说明：已有实现补录（无新增变更）。SA 7001（ui_service）配置持有
ohos.permission.CAPTURE_SCREEN 与 ohos.permission.INTERCEPT_INPUT_EVENT
（adapter/ohos/services/uiservice/ui_service.cfg）。
```

### bundle.json 变更

无新增变更：NAPI 模块、C API 源与 ui_service SA 配置均归属既有 `ace_engine` 部件（`bundle.json:12-14`），`ui_service.cfg` 已登记于 `bundle.json:153`。

## 可选设计扩展

### 架构图

```mermaid
graph TB
    subgraph 应用进程
        A[ArkTS 应用 pickForResult]
        B[NDK 模块 OH_ArkUI_ColorPickerController_PickForResult]
    end
    subgraph 应用进程NAPI与C层
        C[NAPI 绑定 js_color_picker_controller<br/>参数校验/默认值/Promise/tsfn/65s兜底]
        D[C API native_interface_color_picker<br/>参数校验/双路径回调/结果访问器]
    end
    subgraph ui_service进程SA7001
        E[UIServiceMgrClientIdl IDL客户端]
        F[UIMgrServiceIdl 服务端<br/>权限闸口/单请求互斥/60s看门狗]
        G[PickColorOverlay 取色覆盖层<br/>全屏窗口/渲染/输入/采样]
    end
    subgraph 系统能力
        H[DisplayManager 截图与HDR双图]
        I[RenderService与WindowManager]
        J[MMI 输入事件]
    end
    A --> C
    B --> D
    C --> E
    D --> E
    E -->|IUIServiceMgrNew IPC| F
    F --> G
    G --> H
    G --> I
    G --> J
    F -->|IColorPickerCallback OnColorPicked oneway| E
    E --> C
    E --> D
```

### 数据流/控制流

| 步骤 | 调用方 | 被调用方 | 数据/接口 | 说明 |
|------|--------|----------|-----------|------|
| 1 | ArkTS/NDK 应用 | NAPI 绑定/C API 层 | pickForResult(x,y,showValue) / PickForResult(...) | 客户端参数校验，失败即同步拒绝 |
| 2 | NAPI/C 层 | IDL 客户端 | `UIServiceMgrClientIdl::PickColorForResult` | 首次调用触发 SA 7001 连接 |
| 3 | IDL 客户端 | 服务端 | `IUIServiceMgrNew::PickColorForResult` IPC | 同步返回 IPC 状态，业务码经 funcResult 回传 |
| 4 | 服务端 | 覆盖层 | 截图 + PickColorOverlay | 事件循环任务内完成截图与覆盖层创建 |
| 5 | MMI | 覆盖层 | PointerEvent（DOWN/MOVE/UP/CANCEL） | 触点钳制写入原子变量，唤醒渲染 |
| 6 | 覆盖层 | 服务端 | FinishCallback（颜色/色彩空间/亮度/时间戳） | 抬笔或取消触发 |
| 7 | 服务端 | IDL 客户端 | `OnColorPicked` oneway 回调 | 经 FinishPickColorRequest 分发并清理互斥状态 |
| 8 | IDL 客户端 | NAPI/C 层 | tsfn 调用 / uv_async 信号 / binder 直调 | 线程模型按通道分支 |
| 9 | NAPI/C 层 | 应用 | Promise resolve / callback(0, result) | `settled`/`delivered` 原子保证恰好一次 |

### 时序设计

```mermaid
sequenceDiagram
    participant App as 应用(JS线程)
    participant Napi as JSPickForResult
    participant Client as UIServiceMgrClientIdl
    participant Svc as UIMgrServiceIdl(SA7001)
    participant Ov as PickColorOverlay
    App->>Napi: pickForResult(x,y,showValue)
    Napi->>Napi: 参数解析与屏幕范围校验
    Napi-->>App: 返回 Promise
    Napi->>Client: PickColorForResult(x,y,showValue,cb)
    Client->>Svc: IUIServiceMgrNew IPC
    Svc-->>Client: ERR_OK + funcResult=0
    Svc->>Svc: 事件循环任务(互斥重检)
    Svc->>Svc: GetScreenHDRshot/GetScreenshot
    Svc->>Ov: 创建覆盖层(冻结画面+取色环)
    Note over Ov: 用户触摸移动/抬起
    Ov->>Svc: FinishCallback(颜色,色彩空间,亮度,时间戳)
    Svc->>Svc: FinishPickColorRequest(销毁覆盖层,清理互斥)
    Svc-->>Client: OnColorPicked(oneway)
    Client->>Napi: tsfn 调用(JS线程)
    Napi-->>App: Promise resolve(PickedColorInfo)
```

### 数据模型设计

| 数据结构 | 层 | 定义 | 说明 |
|----------|----|------|------|
| `PickedColorInfo` | ArkTS（SDK 契约） | interface/sdk-js/api/@ohos.arkui.colorPickerController.d.ts:33-80 | `{color: {alpha,red,green,blue}, colorSpace, timestamp, brightness?}` |
| `ColorPickResult` | NAPI 内部 | `interfaces/napi/kits/color_picker_controller/js_color_picker_controller.cpp:59-68` | errCode/color/colorSpace/brightness/timestamp 五字段载荷 |
| `ColorPickContext` | NAPI 内部 | `interfaces/napi/kits/color_picker_controller/js_color_picker_controller.cpp:70-85` | env/deferred/tsfn/timeoutTimer/settled/tsfnRef_，tsfn 自引用保活至 TsfnFinalize |
| `CapickRequest` | C API 内部 | `interfaces/native/native_interface_color_picker.cpp:57-77` | callback/结果字段/delivered 原子/uv_async/loopMode |
| `PickedColorInfoImpl` | C API 内部 | `interfaces/native/native_interface_color_picker.cpp:47-55` | 结果结构体，经 reinterpret_cast 以 OH_ArkUI_PickedColorInfo 暴露 |
| `DrawParams` | 覆盖层内部 | `adapter/ohos/services/uiservice/include/pick_color_overlay.h:134-150` | 每帧绘制状态（环心/采样点/半径/放大倍率/颜色/标签文本） |
| `OH_ArkUI_ColorSpace` | NDK 契约 | `interfaces/native/native_type.h:7378-7447` | 26 个 API 枚举值，与图形 ColorSpaceName 公共区间同值 |

### 算法与状态机

取色请求状态机（服务端视角）：

```mermaid
stateDiagram-v2
    [*] --> Requested: PickColorForResult IPC
    Requested --> Rejected: 互斥重检失败/参数失败
    Requested --> OverlayActive: 截图成功且覆盖层创建
    OverlayActive --> Confirmed: POINTER_ACTION_UP
    OverlayActive --> Cancelled: POINTER_ACTION_CANCEL
    OverlayActive --> Timeout: 60s看门狗触发
    Confirmed --> Finished: FinishPickColorRequest分发结果
    Cancelled --> Finished: errCode=PICK_ERR_GENERIC
    Timeout --> Finished: errCode=UI_SERVICE_PICK_COLOR_TIMEOUT
    Rejected --> [*]
    Finished --> [*]
```

亮度计算（`adapter/ohos/services/uiservice/src/pick_color_overlay.cpp:1283-1294`）：
`brightness = max(max(r,g,b), 1.0) ^ 2.2`，其中 r/g/b 为 HDR 图该点半浮点线性 scRGB 通道；无 HDR 图时恒返回 1.0。

HDR 颜色量化（`adapter/ohos/services/uiservice/src/pick_color_overlay.cpp:1258-1281`）：半浮点通道按最大通道增益（`HdrMaxGain`，`adapter/ohos/services/uiservice/src/pick_color_overlay.cpp:1251-1257`）归一化后量化回 8bit。

### 测试性设计

| 测试层级 | 测试目标 | Mock 策略 | 验证方式 |
|----------|----------|-----------|----------|
| 单元测试 | 参数解析（ParseOptionalPosition/ParseOptionalBoolean/CheckArgs）、色彩空间映射（ConvertColorSpaceNameToApi）、半浮点解码（HalfToFloat）、亮度计算 | 纯函数直测，无需 Mock | 现无专用 ut；规划于测试补录任务新增（TASK-02） |
| 单元测试 | C API 访问器 null 安全、双路径回调分支 | Mock uv loop 存活状态 | 同上 |
| 集成测试 | 互斥、超时、取消、IPC 失败路径 | Mock/断开 SA 连接、延迟回调注入 | 设备故障注入用例 |
| 系统测试 | 端到端取色正确性（SDR/HDR） | 真机触屏 + 已知色卡 | 设备手工验证 + hilog |

### 异常传播时序图

```mermaid
sequenceDiagram
    participant App as 应用(JS线程)
    participant Napi as NAPI层
    participant Timer as 65s兜底定时器
    participant Svc as 服务端
    participant Late as 迟到的OnColorPicked
    App->>Napi: pickForResult
    Napi->>Timer: ArmPickTimeout
    Note over Svc: ui_service死亡或回调丢失
    Timer->>Napi: OnPickTimeout
    Napi->>Napi: settled交换为true
    Napi-->>App: reject(100001)
    Napi->>Napi: abort tsfn
    Late->>Napi: OnColorPicked(binder线程)
    Note over Napi: settled已为true,丢弃迟到结果
```

### 资源所有权矩阵

| 资源 | 创建方 | 持有方 | 销毁触发 | 实际释放 | 异常回收 |
|------|--------|--------|----------|----------|----------|
| threadsafe function | NAPI 层（JSPickForResult） | ColorPickContext.tsfn | CallJsOnColorPicked 后 release / 兜底 abort | JS 线程串行 release/abort，无双重释放 | tsfnRef_ 自引用保活至 TsfnFinalize |
| uv 兜底定时器 | NAPI 层（ArmPickTimeout） | ColorPickContext.timeoutTimer | 回调送达或超时触发 | uv_close 回调 delete | TsfnFinalize 亦会关闭定时器 |
| CapickRequest | C API 层 | shared_ptr（回调 impl 持有） | 回调送达/超时/失败 | DeleteRequest 经 shared_ptr 析构 | delivered 原子防重复释放 |
| 覆盖层窗口 | PickColorOverlay | 服务端 pendingPickColorOverlay_ | FinishPickColorRequest | overlay->Destroy()（渲染线程 join 后清理窗口） | 看门狗超时同样走 Finish 路径 |
| 截图 PixelMap | 服务端（HandlePickColorForResult） | 覆盖层成员 | 覆盖层析构 | shared_ptr 引用计数 | GetScreenHDRshot 失败回退 GetScreenshot |
| IDL 回调对象 | 各客户端层 | binder IPC 持有 | 进程侧 settle 后释放 | sptr 引用计数 | 迟到回调在 settled 后被丢弃 |

### 接口参数规约

| 接口 | 参数 | 类型 | 合法范围 | 非法处理 | 边界说明 |
|------|------|------|----------|----------|----------|
| pickForResult | x | number（可选） | [0, 屏幕宽度]（显示设备可达时） | 非 number/负数/越界抛 401 | 缺省取屏宽二分之一；设备不可达回退 100 且免校验 |
| pickForResult | y | number（可选） | [0, 屏幕高度]（显示设备可达时） | 非 number/负数/越界抛 401 | 缺省取屏高二分之一；设备不可达回退 100 且免校验 |
| pickForResult | showValue | boolean（可选） | true/false | 非 boolean 抛 401 | 缺省 false |
| OH_ArkUI_ColorPickerController_PickForResult | x | int32_t | [0, 屏幕宽度] | 越界返回 401 | 显示设备不可达时跳过校验 |
| OH_ArkUI_ColorPickerController_PickForResult | y | int32_t | [0, 屏幕高度] | 越界返回 401 | 显示设备不可达时跳过校验 |
| OH_ArkUI_ColorPickerController_PickForResult | callback | 函数指针 | 非 null | null 返回 401 | 成功时恰好回调一次 |
| 结果访问器 | info | const OH_ArkUI_PickedColorInfo* | 回调期内非空指针 | null 返回安全默认值 | 回调返回后指针失效 |

### 线程与并发模型

| 操作 | 发起线程 | 回调线程 | 跨进程边界 | 线程安全 | 重入约束 |
|------|----------|----------|------------|----------|----------|
| pickForResult | JS 线程 | JS 线程（tsfn 回送） | 是（binder） | settled 原子防双 settle | 全局单请求互斥 |
| OnColorPicked（NAPI 通道） | ui service binder 线程 | — | 是 | tsfn 引用计数 | 迟到回调被 settled 拦截 |
| 兜底定时器 | JS 事件循环 | JS 事件循环 | 否 | 与 CallJsOnColorPicked 串行于 JS 线程 | 只触发一次 settle |
| OH_ArkUI_ColorPickerController_PickForResult | 任意调用线程 | 有 uv loop：调用线程事件循环；无 loop：binder 线程 | 是（binder） | delivered 原子防双回调 | 全局单请求互斥 |
| 服务端 HandlePickColorForResult | SA 事件处理线程（handler_） | — | 否（已入进程） | uiMutex_ 保护 pending 状态 | 事件循环任务天然串行 |
| 覆盖层渲染 | 渲染线程（默认构建）/handler 线程（统一渲染构建） | — | 否 | 原子触点变量 + renderMutex_ | 一帧一刷新 |
| 覆盖层输入 | 输入分发线程 | — | 否 | 原子触点变量 | DOWN/MOVE/UP/CANCEL 之外事件忽略 |

并发场景：

| 场景 | 行为 |
|------|------|
| 同进程并发两次 pickForResult | 第二次请求经服务端互斥立即失败（UI_SERVICE_PICK_COLOR_FAILED） |
| 跨进程并发取色 | 同上（互斥为 SA 级全局） |
| 结果送达与兜底超时竞争 | settled/delivered 原子保证恰好一次 settle，后到者丢弃 |
| 取色进行中调用方进程退出 | tsfn abort / binder 回调对象释放，服务端看门狗超时自清理 |

## 详细设计

### ArkTS 通道参数解析与默认值（JSPickForResult）

入口 `interfaces/napi/kits/color_picker_controller/js_color_picker_controller.cpp:298-401`。默认坐标先取默认显示设备中心（316-324 行，`GetDefaultDisplay` 成功时 x=宽/2、y=高/2）；随后 `ParseOptionalPosition`（433-461 行）按序解析第 0/1 个可选参数——undefined/null 视为缺省保留默认值，非 number 或负数抛 401；`ParseOptionalBoolean`（463-482 行）解析 showValue。参数个数由 `CheckArgs`（414-423 行）限定最多 3（argcMax 定义于 `interfaces/napi/kits/color_picker_controller/js_color_picker_controller.h:41`）。显式坐标在显示设备可达时进行屏幕范围校验，越界抛 401（334-340 行）；显示设备不可达时跳过校验，由服务端输入路径钳制兜底。

### NAPI 异步回送与生命周期管理

标准系统路径（344-389 行）创建 Promise 与 threadsafe function：`context->tsfnRef_` 自引用先于 tsfn 创建布置，保证排队 JS 调用与兜底定时器不会访问已释放上下文；`ArmPickTimeout`（184-202 行）在 JS 事件循环上布置 65 秒兜底定时器。`OnColorPicked`（106-128 行，binder 线程）经 tsfn 将 `ColorPickResult` 转发到 JS 线程；`CallJsOnColorPicked`（247-283 行）以 `settled.exchange(true)` 抢占 settle 权，成功时 `BuildPickedInfo`（223-245 行）组装结果对象——`color` 经 `CreateColorValue`（204-221 行）按 0xAARRGGBB 位移拆解为 alpha/red/green/blue 四个 uint32 字段——随后释放 tsfn 的 JS 线程引用。`OnPickTimeout`（162-182 行）兜底路径 reject 并 abort tsfn。IPC 失败时 `RejectWithContext`（285-295 行）同步 reject。非标准系统路径（390-396 行）直接 reject 801。

### NDK C API 双路径回调模型

入口 `interfaces/native/native_interface_color_picker.cpp:265-322`。参数校验：callback 为 null 同步返回 401（268-270 行）；显示设备可达且坐标越界同步返回 401（275-279 行）。随后以 `ThreadHasUvLoop`（194-198 行）判定调用线程是否持有存活 uv 默认事件循环：loop 模式初始化 uv_async（289-296 行），结果回调 `CapickAsyncCallback`（145-155 行）在调用线程事件循环执行；无 loop 模式由 `CapickCallbackImpl::OnColorPicked`（157-192 行，binder 线程）直接调用用户回调。IPC 失败时现场以 callback(err, nullptr) 调用一次且函数返回 0（306-311 行）。`delivered` 原子保证恰好一次交付；请求对象经 shared_ptr + DeleteRequest（200-213 行）管理生命周期。结果访问器（222-262 行）对 null info 返回安全默认值。

### IDL 客户端与错误码通道

客户端 `adapter/ohos/services/uiservice/src/ui_service_mgr_client_idl.cpp:154-187`：colorCallback 为 null 返回 `UI_SERVICE_CALLBACK_INVALID`；SA 7001 未连接时 `Connect` 建立连接（连接失败返回 `UI_SERVICE_NOT_CONNECTED`/`GET_UI_SERVICE_FAILED`）；IPC 返回值报告 IPC 状态，业务结果经 funcResult 透传——IDL 约定保证业务错误与 IPC 错误可区分且可跨进程转移。错误码枚举见 `interfaces/inner_api/ui_service_manager/include/ui_service_mgr_errors.h:34-44`（含 `UI_SERVICE_PICK_COLOR_FAILED`/`UI_SERVICE_PICK_COLOR_TIMEOUT`）。回调契约 `OnColorPicked` 为 oneway（`interfaces/inner_api/ui_service_manager/IColorPickerCallback.idl:16-18`），天然适配"先应答后结果"的取色语义。

### 服务端取色流程与单请求互斥

服务端入口 `adapter/ohos/services/uiservice/src/ui_mgr_service_idl.cpp:369-407`：参数与互斥快速失败后投递事件循环任务。`HandlePickColorForResult`（409-489 行）在任务内重检互斥（binder 线程快速失败与事件循环串行重检构成双重检查，第二请求以 `UI_SERVICE_PICK_COLOR_FAILED` 经回调结束）；优先 `GetScreenHDRshot` 取双图，失败回退 `GetScreenshot`；创建 `PickColorOverlay` 并登记 pending 状态；布置 60 秒看门狗（`PICK_COLOR_TIMEOUT_MS`，37 行）。`FinishPickColorRequest`（507-532 行）统一收尾：校验 overlay 身份防陈旧完成、清理互斥状态、销毁覆盖层、分发 `OnColorPicked`。`HandlePickColorTimeout`（491-505 行）在用户超时未完成时以 `UI_SERVICE_PICK_COLOR_TIMEOUT` 结束。权限闸口（266-277 行）对 `COMMAND_PICK_COLOR_FOR_RESULT` 放行非系统应用——截图仅在服务端与取色应用内部使用，调用方仅获得最终颜色值。

### 取色覆盖层交互与确认模型

覆盖层为 `WINDOW_TYPE_SCREEN_CONTROL` 全屏窗口（`adapter/ohos/services/uiservice/src/pick_color_overlay.cpp:326-334`），以冻结截图为背景。输入处理（572-615 行）仅响应 DOWN/MOVE/UP/CANCEL：DOWN/MOVE 将触点钳制到 [0, 宽度-1]×[0, 高度-1] 后写入原子变量并置脏；UP/CANCEL 记录抬笔单调时钟毫秒时间戳与确认错误码（UP 为 0，CANCEL 为 `PICK_ERR_GENERIC`=1，常量见 83-102 行）并请求确认。渲染循环（616-653 行）由 vsync（默认构建）或输入事件（统一渲染构建）驱动，条件变量等待保证触点静止时不空转；确认时以最后触点（无触点用初始位置）采样并经 FinishCallback 回投服务端事件循环。采样（`SampleColor`，1164-1186 行）对越界坐标返回纯黑 0xFF000000，按 BGRA/RGBA 字节序自适应组装 0xAARRGGBB。

### SDR/HDR 采样与亮度计算

HDR 图可用时 `SampleHdrColor`（1258-1281 行）读取该点 4 通道半浮点（`HalfToFloat`，1189-1226 行，含次正规数与 Inf/NaN 形态保持），按最大通道增益（`HdrMaxGain`，1251-1257 行）归一化后量化回 8bit。亮度 `ComputeBrightness`（1283-1294 行）为 `max(max(r,g,b), 1.0)` 的 2.2 次幂（nit），无 HDR 图时恒 1.0（SDR 白点）。截图色彩空间在覆盖层初始化时读取一次并随结果回传。设计为双路径渲染：`RS_ENABLE_UNI_RENDER`（统一渲染平台）经 rs canvas node 录制绘制命令，默认路径在 CPU 上直渲窗口缓冲——两路径仅合成通道不同，采样与交互语义一致。

### 色彩空间映射（ColorSpaceName → OH_ArkUI_ColorSpace）

`ConvertColorSpaceNameToApi`（`interfaces/native/native_interface_color_picker.cpp:82-119`）：图形 `ColorSpaceName` 与 API 枚举在公共区间（0-25）同值直转；H_LOG（37）映射 `OH_ARKUI_COLOR_SPACE_BT2020_LOG_LIMIT`、H_LOG_FULL（38）映射 `OH_ARKUI_COLOR_SPACE_BT2020_LOG_FULL`；其余值（含无 API 对应项）返回 `OH_ARKUI_COLOR_SPACE_UNKNOWN`。ArkTS 侧直接透传服务端原始数值，由 SDK 类型 `colorSpaceManager.ColorSpace` 解释。

## 风险和开放问题

| 项 | 类型 | 影响 | 处理方式 | Owner |
|----|------|------|----------|-------|
| SDK 文档声明 x/y 默认值 100，实现为默认显示设备中心 | API | 中 | 已在 spec 兼容性声明显式记录差异；SDK 文档修订另行跟踪 | ArkUI SIG |
| SDK 文档声明坐标超限取屏幕宽高（clamp），实现为抛 401 | API | 中 | 同上，以实现为准并显式记录 | ArkUI SIG |
| SDK 文档声明 brightness 默认值 0，实现为 SDR 恒 1.0（NAPI 侧注释亦写 0，与实现不一致） | API | 低 | 以实现为准；注释与文档修订另行跟踪 | ArkUI SIG |
| SDK 声明含 @crossplatform 标注，实现仅标准系统可用 | API | 中 | 已在 spec 兼容性声明记录；非标准系统 801/100001 行为成为契约 | ArkUI SIG |
| 全局取色无专用单元测试 | 测试 | 中 | TASK-02 测试补录任务（参数矩阵/双路径回调/纯函数单测） | ArkUI Framework |
| 服务端单请求全局互斥为容量约束 | 架构 | 低 | 契约化（AC-3.1）；如需并发容量需另立特性 | ArkUI Framework |
| 双路径渲染（统一渲染/默认）需分别验证帧行为 | 测试 | 低 | 覆盖层渲染语义一致，采样与交互行为共用同一验收面 | ArkUI Framework |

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
