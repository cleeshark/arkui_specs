# 特性规格

## 概述

| 属性 | 值 |
|------|-----|
| 特性名称 | 全局取色器（colorPickerController） |
| 特性编号 | Func-04-26-01-Feat-01 |
| 所属 Epic | 取色能力 (04-26) |
| SIG 归属 | ArkUI SIG / ArkUI Framework |
| 优先级 | P1 |
| 目标版本 | API Level 26.1.0 dynamic |
| 复杂度 | 复杂 |
| 状态 | Baselined |

本特性为 ArkUI 提供跨窗口的全局取色能力：应用调用 `pickForResult`（ArkTS，模块 `arkui.colorPickerController`）或 `OH_ArkUI_ColorPickerController_PickForResult`（NDK C API）后，系统 ui service（SA 7001）截取默认显示器全屏截图并以全屏覆盖层冻结屏幕画面，取色环出现在指定初始位置并跟随手指或触控笔移动，用户抬起时以最后触点颜色回调结果。结果包含颜色分量（alpha/red/green/blue）、截图色彩空间、抬笔时刻时间戳与 HDR 亮度（nit）。

ArkTS 侧入口为 `interfaces/napi/kits/color_picker_controller/js_color_picker_controller.cpp:298-401`（`JSPickForResult`，NAPI 模块名 `arkui.colorPickerController`，见 `interfaces/napi/kits/color_picker_controller/js_color_picker_controller.cpp:497-511`）；NDK 侧入口为 `interfaces/native/native_interface_color_picker.cpp:265-322`。两者共用同一条 InnerAPI IPC 链路：`UIServiceMgrClientIdl::PickColorForResult`（`interfaces/inner_api/ui_service_manager/include/ui_service_mgr_client_idl.h:66-78`）经 `IUIServiceMgrNew` IDL 接口（`interfaces/inner_api/ui_service_manager/IUIServiceMgrNew.idl:31`）到达服务端 `UIMgrServiceIdl::PickColorForResult`（`adapter/ohos/services/uiservice/src/ui_mgr_service_idl.cpp:369-407`），结果经 `IColorPickerCallback::OnColorPicked` oneway 回调（`interfaces/inner_api/ui_service_manager/IColorPickerCallback.idl:16-18`）异步回送。公共 SDK 声明见 `interface/sdk-js/api/@ohos.arkui.colorPickerController.d.ts:101-129`。

本特性同时支持 SDR 与 HDR 格式：服务端优先获取 HDR 双图（SDR 基图 + scRGB 半浮点 HDR 图），HDR 图可用时颜色与亮度从 HDR 图采样（`adapter/ohos/services/uiservice/src/ui_mgr_service_idl.cpp:409-489`）；无 HDR 图时回退 SDR 截图采样。

---

## 本次变更范围（Delta）

本规格为已有实现补录：将已合入的全局取色器链路固化为可追溯的验收规格。

| 类型 | 内容 | 说明 |
|------|------|------|
| ADDED | ArkTS 模块 `arkui.colorPickerController` 及 `pickForResult(x?, y?, showValue?): Promise<PickedColorInfo>` | 公开 API，@since 26.1.0 dynamic；实现见 `interfaces/napi/kits/color_picker_controller/js_color_picker_controller.cpp:298-401` |
| ADDED | NDK C API `OH_ArkUI_ColorPickerController_PickForResult` | 公开 C API，@since 26.1.0；声明见 `interfaces/native/native_type.h:7571-7572` |
| ADDED | NDK 结果访问器 `OH_ArkUI_PickedColorInfo_GetAlpha/GetRed/GetGreen/GetBlue/GetColorSpace/GetTimestamp/GetBrightness` | 公开 C API，声明见 `interfaces/native/native_type.h:7465-7533` |
| ADDED | InnerAPI IDL 扩展 `IUIServiceMgrNew::PickColorForResult` 与 `IColorPickerCallback::OnColorPicked` | 跨进程链路，见 `interfaces/inner_api/ui_service_manager/IUIServiceMgrNew.idl:31` |
| ADDED | 服务端取色实现（SA 7001 内截图、全屏覆盖层、互斥与看门狗） | 见 `adapter/ohos/services/uiservice/src/ui_mgr_service_idl.cpp:369-407` |

---

## 输入文档

| 序号 | 文档 | 来源 | 关键内容 |
|------|------|------|----------|
| 1 | SDK 声明 | `interface/sdk-js/api/@ohos.arkui.colorPickerController.d.ts:33-80` | `PickedColorInfo` 接口（color/colorSpace/timestamp/brightness） |
| 2 | SDK 声明 | `interface/sdk-js/api/@ohos.arkui.colorPickerController.d.ts:101-129` | `pickForResult` 函数签名与 @since 26.1.0 dynamic 标注 |
| 3 | NAPI 实现 | `interfaces/napi/kits/color_picker_controller/js_color_picker_controller.cpp:298-401` | 参数解析、默认值、Promise 建立与 IPC 发起 |
| 4 | C API 实现 | `interfaces/native/native_interface_color_picker.cpp:265-322` | 双路径回调模型与屏幕范围校验 |
| 5 | C API 声明 | `interfaces/native/native_type.h:7378-7447` | `OH_ArkUI_ColorSpace` 枚举 |
| 6 | InnerAPI 声明 | `interfaces/inner_api/ui_service_manager/include/ui_service_mgr_client_idl.h:66-78` | 客户端 `PickColorForResult` 契约 |
| 7 | IDL | `interfaces/inner_api/ui_service_manager/IColorPickerCallback.idl:16-18` | `OnColorPicked` oneway 回调契约 |
| 8 | 服务端实现 | `adapter/ohos/services/uiservice/src/ui_mgr_service_idl.cpp:409-489` | 截图、覆盖层创建、单请求互斥、60s 看门狗 |
| 9 | 覆盖层实现 | `adapter/ohos/services/uiservice/src/pick_color_overlay.cpp:572-615` | 输入事件处理与抬笔确认模型 |
| 10 | 错误码 | `frameworks/base/error/error_code.h:23-36` | 401/801/100001 错误码常量 |

---

## 用户故事

### US-1: 应用开发者发起全局取色并取得拾取结果

**作为** 应用开发者
**我想要** 调用一次 `pickForResult` 后在屏幕任意位置（跨窗口）拾取一个颜色并拿到结构化结果
**以便** 在设计/绘图/取色工具类应用中直接复用系统级取色，无需自行截屏与识色

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-1.1 | WHEN 应用在标准系统上调用 `pickForResult` 且 ui service（SA 7001）可达 THEN 调用立即返回 Promise；服务端截取默认显示器全屏截图并以全屏覆盖层（`WINDOW_TYPE_SCREEN_CONTROL` 全屏窗口）冻结屏幕画面，取色环出现在初始位置 | 正常 |
| AC-1.2 | WHEN 用户以手指或触控笔按下并移动 THEN 取色环跟随触点移动，环内实时显示放大取景与当前触点颜色；`showValue` 为 true 时在触点对侧显示 RGB 值标签 | 正常 |
| AC-1.3 | WHEN 用户抬起（`POINTER_ACTION_UP`）THEN Promise 以 `PickedColorInfo` resolve：`color` 为按 0xAARRGGBB 拆解的 `{alpha, red, green, blue}`（0-255）对象、`colorSpace` 为截图色彩空间值、`timestamp` 为抬笔时刻单调时钟毫秒值、`brightness` 为该点亮度（nit）；同时取色覆盖层销毁、屏幕恢复 | 正常 |
| AC-1.4 | WHEN 设备没有触摸屏/触控笔交互（SDK 声明仅支持触摸屏/触控笔设备）且取色请求已发起 THEN 请求保持挂起，直至走超时路径结束 | 边界 |

### US-2: 参数校验与默认值行为可预期

**作为** 应用开发者
**我想要** `pickForResult` 的可选参数有明确定义的默认值和可预期的参数错误行为
**以便** 省略参数时获得合理初始位置，传错参数时获得明确错误而不是静默失败

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-2.1 | WHEN 调用时不传 x/y（或传 undefined/null）且默认显示设备可达 THEN 初始位置 x 取默认显示设备宽度的二分之一、y 取默认显示设备高度的二分之一；默认显示设备不可达时回退固定值 100（px）；`showValue` 缺省为 false | 正常 |
| AC-2.2 | WHEN x 或 y 传入非 number 类型或负数 THEN 同步抛出参数错误（错误码 401，`ERROR_CODE_PARAM_INVALID`），不发起 IPC 请求 | 异常 |
| AC-2.3 | WHEN 默认显示设备可达且显式坐标超出 [0, 屏幕宽度] 或 [0, 屏幕高度] 范围 THEN 同步抛出 401，错误信息为 "x must be in [0, screen width] and y must be in [0, screen height]" | 异常 |
| AC-2.4 | WHEN `showValue` 传入非 boolean 类型 THEN 同步抛出 401 | 异常 |
| AC-2.5 | WHEN 调用传入参数个数超过 3 THEN 同步抛出 401，错误信息为 "The number of parameters must be at most 3." | 异常 |

### US-3: 异常、并发与超时行为受控

**作为** 应用开发者
**我想要** 取色失败（服务不可达、并发冲突、用户取消、超时）时 Promise 必然以明确错误结束
**以便** 业务侧可靠地恢复 UI 状态，不会出现永久挂起的调用

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-3.1 | WHEN 另一次全局取色请求正在进行（服务端存在未完成的取色请求）THEN 第二次请求立即结束：ArkTS 侧 Promise reject、C API 侧 callback 以非零 errCode 且 result 为 null 调用，错误码为 `UI_SERVICE_PICK_COLOR_FAILED` | 异常 |
| AC-3.2 | WHEN ui service SA 7001 连接失败或 IPC 调用失败 THEN ArkTS 侧 Promise reject 携带实际 IPC/业务错误码；C API 侧在调用现场同步以 callback(errCode, nullptr) 调用一次且函数返回值仍为 0（`ARKUI_ERROR_CODE_NO_ERROR`） | 异常 |
| AC-3.3 | WHEN 用户在服务端 60 秒（`PICK_COLOR_TIMEOUT_MS`）内未完成取色 THEN 服务端看门狗以 `UI_SERVICE_PICK_COLOR_TIMEOUT` 结束请求；若回调链路异常导致结果丢失，ArkTS 侧 65 秒（`PICK_CLIENT_TIMEOUT_MS`）客户端兜底定时器以 100001（`ERROR_CODE_INTERNAL_ERROR`）reject Promise；迟到的 `OnColorPicked` 不会造成 Promise 二次 settle | 恢复 |
| AC-3.4 | WHEN 取色过程中发生 `POINTER_ACTION_CANCEL` THEN 取色以通用失败错误码（`PICK_ERR_GENERIC` = 1）结束，ArkTS 侧 Promise reject、C API 侧 callback(errCode, nullptr)，覆盖层销毁 | 异常 |
| AC-3.5 | WHEN 在非标准系统平台（ArkTS NAPI 编译宏 `OHOS_STANDARD_SYSTEM` 未定义）调用 THEN ArkTS 侧立即 reject 801（`ERROR_CODE_SYSTEMCAP_ERROR`）；C API（`OHOS_PLATFORM` 未定义）同步返回 100001（`ARKUI_ERROR_CODE_INTERNAL_ERROR`）；两者均不发起 IPC | 边界 |

### US-4: NDK 开发者通过 C API 完成同一取色

**作为** NDK（C/C++）开发者
**我想要** 通过 `OH_ArkUI_ColorPickerController_PickForResult` 与结果访问器完成与 ArkTS 等价的全局取色
**以便** 在原生模块中获得一致的系统能力，不依赖 JS 环境

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-4.1 | WHEN 调用 `OH_ArkUI_ColorPickerController_PickForResult` 时 callback 为空指针 THEN 同步返回 401（`ARKUI_ERROR_CODE_PARAM_INVALID`），不发起取色请求 | 异常 |
| AC-4.2 | WHEN 默认显示设备可达且显式坐标超出屏幕范围 THEN 同步返回 401，不发起取色请求 | 异常 |
| AC-4.3 | WHEN 调用线程持有存活的 uv 默认事件循环（如 ArkUI native 主线程）且取色成功 THEN 结果回调在该调用线程的事件循环上执行（经 uv_async 信号） | 正常 |
| AC-4.4 | WHEN 调用线程没有存活的 uv 事件循环 THEN 结果回调直接在 ui service 的 binder 线程上执行，调用方负责后续线程切换 | 边界 |
| AC-4.5 | WHEN 取色成功 THEN callback 以 errCode 0 和非空 result 调用恰好一次；result 仅在回调执行期间有效，回调返回后不可继续持有；通过 `OH_ArkUI_PickedColorInfo_GetAlpha/GetRed/GetGreen/GetBlue/GetColorSpace/GetTimestamp/GetBrightness` 读取分量 | 正常 |
| AC-4.6 | WHEN 任一结果访问器传入的 info 指针为 null THEN 返回安全默认值（数值分量 0、色彩空间 `OH_ARKUI_COLOR_SPACE_UNKNOWN`、亮度 0.0），不崩溃 | 边界 |

### US-5: SDR/HDR 色彩信息语义明确

**作为** 取色结果的消费方
**我想要** 结果中的 colorSpace 与 brightness 在 SDR 与 HDR 内容上有确定的语义
**以便** 正确区分显示内容类型并在 HDR 场景做亮度相关处理

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-5.1 | WHEN 屏幕显示 HDR 内容且 HDR 截图可用 THEN 拾取颜色与亮度从 scRGB 半浮点 HDR 图采样：颜色为半浮点通道按最大通道增益归一化后量化回 8bit 的值，brightness 为 `max(maxRGB, 1.0)` 的 2.2 次幂（nit，最小 1.0） | 正常 |
| AC-5.2 | WHEN HDR 截图不可用（SDR 屏幕或 HDR 拍摄失败回退 SDR 截图）THEN 颜色从 SDR 截图采样，brightness 为 1.0，colorSpace 报告截图色彩空间值（SDR 截图为 SRGB = 4） | 边界 |
| AC-5.3 | WHEN 采样坐标超出截图边界 THEN 采样结果为纯黑 0xFF000000 | 边界 |
| AC-5.4 | WHEN 触点坐标超出屏幕范围（覆盖层输入路径）THEN 触点坐标被收敛到 [0, 宽度-1] 与 [0, 高度-1] 后采样 | 边界 |
| AC-5.5 | WHEN 服务端报告的截图色彩空间值落在 `OH_ArkUI_ColorSpace` 映射表内（含 H_LOG=37 映射 `OH_ARKUI_COLOR_SPACE_BT2020_LOG_LIMIT`、H_LOG_FULL=38 映射 `OH_ARKUI_COLOR_SPACE_BT2020_LOG_FULL` 特例）THEN C API 侧返回对应 API 枚举值；无对应项返回 `OH_ARKUI_COLOR_SPACE_UNKNOWN` | 正常 |

---

## 验收追溯

| AC编号 | 关联规则 | 关联 Task | 验证方式 | 证据 |
|--------|----------|----------|----------|------|
| AC-1.1 | R-1 | 已有实现补录 | 设备手工验证 + hilog | 见验证映射 VM-1 |
| AC-1.2 | R-2 | 已有实现补录 | 设备手工验证 + hilog | 见验证映射 VM-1 |
| AC-1.3 | R-3 | 已有实现补录 | 设备手工验证 + hilog | 见验证映射 VM-2 |
| AC-1.4 | R-4 | 已有实现补录 | 设备/形态分析 | 见验证映射 VM-9 |
| AC-2.1 | R-5 | 已有实现补录 | 参数矩阵用例 | 见验证映射 VM-3 |
| AC-2.2 | R-6 | 已有实现补录 | 参数矩阵用例 | 见验证映射 VM-3 |
| AC-2.3 | R-7 | 已有实现补录 | 参数矩阵用例 | 见验证映射 VM-3 |
| AC-2.4 | R-8 | 已有实现补录 | 参数矩阵用例 | 见验证映射 VM-3 |
| AC-2.5 | R-9 | 已有实现补录 | 参数矩阵用例 | 见验证映射 VM-3 |
| AC-3.1 | R-10 | 已有实现补录 | 设备并发用例 | 见验证映射 VM-4 |
| AC-3.2 | R-11 | 已有实现补录 | 设备/故障注入用例 | 见验证映射 VM-4 |
| AC-3.3 | R-12 | 已有实现补录 | 设备超时用例 + 代码走查 | 见验证映射 VM-5 |
| AC-3.4 | R-13 | 已有实现补录 | 设备用例 | 见验证映射 VM-4 |
| AC-3.5 | R-14 | 已有实现补录 | 平台条件编译走查 | 见验证映射 VM-3 |
| AC-4.1 | R-15 | 已有实现补录 | C API 参数用例 | 见验证映射 VM-6 |
| AC-4.2 | R-15 | 已有实现补录 | C API 参数用例 | 见验证映射 VM-6 |
| AC-4.3 | R-16 | 已有实现补录 | C API 线程模型用例 | 见验证映射 VM-6 |
| AC-4.4 | R-16 | 已有实现补录 | C API 线程模型用例 | 见验证映射 VM-6 |
| AC-4.5 | R-17 | 已有实现补录 | C API 生命周期用例 | 见验证映射 VM-7 |
| AC-4.6 | R-17 | 已有实现补录 | C API 生命周期用例 | 见验证映射 VM-7 |
| AC-5.1 | R-18 | 已有实现补录 | HDR 设备用例 + 亮度计算走查 | 见验证映射 VM-8 |
| AC-5.2 | R-19 | 已有实现补录 | SDR 设备用例 | 见验证映射 VM-8 |
| AC-5.3 | R-20 | 已有实现补录 | 边界采样走查 | 见验证映射 VM-8 |
| AC-5.4 | R-21 | 已有实现补录 | 输入钳制走查 | 见验证映射 VM-8 |
| AC-5.5 | R-22 | 已有实现补录 | 映射表用例 | 见验证映射 VM-8 |

---

## 规则定义

> 类型标签：**行为**（正常路径下的系统行为）、**边界**（输入/状态的临界点）、**异常**（非法输入或异常状态的处理）、**恢复**（系统异常后的恢复策略）。

| 规则ID | 类型 | 触发条件 | 预期行为 | 边界/约束 | 关联AC |
|--------|------|----------|----------|-----------|--------|
| R-1 | 行为 | 标准系统上调用 `pickForResult`/`OH_ArkUI_ColorPickerController_PickForResult` 且 ui service 可达 | ArkTS 返回 Promise；服务端经 `GetScreenHDRshot`（失败回退 `GetScreenshot`）取得默认显示器截图，创建 `WINDOW_TYPE_SCREEN_CONTROL` 全屏覆盖层冻结画面并在初始位置显示取色环 | 截图为空时以 `UI_SERVICE_PICK_COLOR_FAILED` 结束；初始位置见 R-5 | AC-1.1 |
| R-2 | 行为 | 取色过程中触点按下（`POINTER_ACTION_DOWN`）或移动（`POINTER_ACTION_MOVE`） | 触点坐标经钳制后更新到原子变量，取色环重绘并实时采样显示当前颜色；`showValue` 为 true 时绘制 RGB 值标签 | 渲染由 vsync 或输入事件驱动，触点静止时不空转唤醒 | AC-1.2 |
| R-3 | 行为 | 用户抬起（`POINTER_ACTION_UP`）确认取色 | 以最后触点（无触点时用初始位置）采样颜色、色彩空间、亮度与抬笔时间戳，经 `OnColorPicked`→tsfn/callback 链路回送：ArkTS 以 `PickedColorInfo` resolve，C API 以 callback(0, result) 调用；覆盖层销毁并恢复屏幕 | 抬笔时间戳取 `POINTER_ACTION_UP` 时刻单调时钟毫秒值，早于结果送达时刻 | AC-1.3 |
| R-4 | 边界 | 设备无触摸屏/触控笔交互且取色已发起 | 请求挂起，直至 60s 服务端看门狗或 65s 客户端兜底超时结束 | SDK 声明仅支持触摸屏/触控笔设备 | AC-1.4 |
| R-5 | 行为 | 调用 `pickForResult` 时 x/y 缺省、undefined 或 null | 初始位置取默认显示设备宽高的二分之一；默认显示设备不可达时回退固定 100（px）且跳过屏幕范围校验；`showValue` 缺省 false | ArkTS 默认值与 SDK 文档声明存在差异，见"兼容性声明" | AC-2.1 |
| R-6 | 异常 | x/y 非 number 类型或为负数 | `ParseOptionalPosition` 判定失败，同步抛出 401（`ERROR_CODE_PARAM_INVALID`） | 负数边界：value < 0 即拒绝；undefined/null 视为缺省 | AC-2.2 |
| R-7 | 异常 | 默认显示设备可达且显式坐标 x < 0、x > 屏宽、y < 0 或 y > 屏高 | 同步抛出 401，错误信息 "x must be in [0, screen width] and y must be in [0, screen height]" | 与 SDK 文档声明的"超限取屏宽"不一致，以实现为准（见兼容性声明） | AC-2.3 |
| R-8 | 异常 | `showValue` 非 boolean 类型 | `ParseOptionalBoolean` 判定失败，同步抛出 401 | undefined/null 视为缺省 false | AC-2.4 |
| R-9 | 异常 | 调用参数个数大于 3 | `CheckArgs` 判定失败，同步抛出 401，错误信息 "The number of parameters must be at most 3." | argcMax = 3 | AC-2.5 |
| R-10 | 异常 | 服务端已存在未完成的取色请求时再次发起 | 第二请求立即失败：服务端在 binder 线程快速失败与事件循环任务重检双重检查后，经 `OnColorPicked` 以 `UI_SERVICE_PICK_COLOR_FAILED` 结束 | 全局单请求互斥；覆盖层销毁后可再次发起 | AC-3.1 |
| R-11 | 异常 | ui service SA 7001 连接失败、代理获取失败或 IPC 调用返回非 ERR_OK | ArkTS 侧 Promise reject 携带实际错误码（如 `UI_SERVICE_NOT_CONNECTED`、`GET_UI_SERVICE_FAILED`）；C API 侧在调用现场以 callback(errCode, nullptr) 调用一次且函数返回 0 | 连接错误码见 `interfaces/inner_api/ui_service_manager/include/ui_service_mgr_errors.h:34-44` | AC-3.2 |
| R-12 | 恢复 | 取色发起后结果未在时限内送达 | 服务端 60s 看门狗（`PICK_COLOR_TIMEOUT_MS`）以 `UI_SERVICE_PICK_COLOR_TIMEOUT` 结束请求；ArkTS 客户端 65s 兜底定时器（`PICK_CLIENT_TIMEOUT_MS`）以 100001 reject Promise 并 abort tsfn；`settled` 原子标志保证 Promise 恰好 settle 一次，迟到回调被丢弃 | 客户端兜底晚于服务端超时，正常路径先收到服务端超时结果 | AC-3.3 |
| R-13 | 异常 | 取色过程中收到 `POINTER_ACTION_CANCEL` | 确认错误码置 `PICK_ERR_GENERIC`（=1），按确认流程回调失败结果，覆盖层销毁 | 与抬笔确认共用同一确认通路 | AC-3.4 |
| R-14 | 边界 | 非标准系统平台调用 | ArkTS 侧（`OHOS_STANDARD_SYSTEM` 未定义）直接 reject 801（`ERROR_CODE_SYSTEMCAP_ERROR`）；C API 侧（`OHOS_PLATFORM` 未定义）同步返回 100001 | 均不发起 IPC | AC-3.5 |
| R-15 | 异常 | C API 调用时 callback 为空指针，或默认显示设备可达且坐标超出屏幕范围 | 同步返回 401（`ARKUI_ERROR_CODE_PARAM_INVALID`），不发起请求 | 显示设备不可达时跳过范围校验，由服务端兜底钳制 | AC-4.1、AC-4.2 |
| R-16 | 行为 | C API 结果回送 | 调用线程持有存活 uv 默认事件循环时经 uv_async 在该线程事件循环回调；无事件循环时直接在 binder 线程回调，调用方负责线程切换 | 线程判定见 `ThreadHasUvLoop`（`interfaces/native/native_interface_color_picker.cpp:194-198`） | AC-4.3、AC-4.4 |
| R-17 | 行为 | C API 取色成功或回调后访问结果 | 成功时 callback(0, result) 恰好一次，result 仅回调期内有效；任一访问器传入 null info 时返回安全默认值（0 / `OH_ARKUI_COLOR_SPACE_UNKNOWN` / 0.0） | errCode 非 0 时 result 为 nullptr | AC-4.5、AC-4.6 |
| R-18 | 行为 | HDR 截图可用（屏幕显示 HDR 内容） | 颜色与亮度从 scRGB 半浮点 HDR 图采样：颜色按最大通道增益归一化后量化回 8bit；brightness = `max(maxRGB, 1.0)` 的 2.2 次幂（nit），最小 1.0 | 亮度计算见 `adapter/ohos/services/uiservice/src/pick_color_overlay.cpp:1283-1294` | AC-5.1 |
| R-19 | 边界 | HDR 截图不可用（SDR 屏幕或 HDR 拍摄失败） | 颜色从 SDR 截图采样（BGRA/RGBA 字节序自适应）；brightness 为 1.0；colorSpace 报告截图色彩空间值（SDR 为 SRGB = 4） | 亮度语义与 SDK 文档"默认值 0"不一致，以实现为准（见兼容性声明） | AC-5.2 |
| R-20 | 边界 | 采样坐标超出截图边界（x < 0、y < 0、x ≥ 宽度或 y ≥ 高度） | SDR 采样返回纯黑 0xFF000000 | `PICK_COLOR_BLACK` 常量定义见 `adapter/ohos/services/uiservice/src/pick_color_overlay.cpp:83` | AC-5.3 |
| R-21 | 边界 | 覆盖层输入触点坐标超出屏幕 | 触点坐标钳制到 [0, 宽度-1] 与 [0, 高度-1] 后用于采样与绘制 | 钳制发生在写入原子变量之前 | AC-5.4 |
| R-22 | 行为 | 服务端回送色彩空间值后 C API 读取 `colorSpace` | 图形 `ColorSpaceName` 值映射到 `OH_ArkUI_ColorSpace`：公共区间（0-25）直接对应，H_LOG（37）映射 `OH_ARKUI_COLOR_SPACE_BT2020_LOG_LIMIT`，H_LOG_FULL（38）映射 `OH_ARKUI_COLOR_SPACE_BT2020_LOG_FULL`，其余返回 `OH_ARKUI_COLOR_SPACE_UNKNOWN` | 映射见 `interfaces/native/native_interface_color_picker.cpp:82-119` | AC-5.5 |

---

## 验证映射

| 编号 | 对应规格项 | 验证方式 | 验证重点 |
|------|------------|----------|----------|
| VM-1 | R-1、R-2 / AC-1.1、AC-1.2 | 设备手工验证 + hilog | 触屏设备运行取色 demo，观察全屏冻结画面与取色环跟随；hilog 过滤 "pickforresult service enter" 与 "pickforresult JSPickForResult enter"；现无专用 ut；规划于测试补录任务新增（NAPI 入口参数矩阵用例） |
| VM-2 | R-3 / AC-1.3 | 设备手工验证 + hilog | 抬笔后 Promise resolve，字段值与触点屏幕颜色一致；hilog 过滤 "pickforresult resolve promise on js thread"；现无专用 ut；规划于测试补录任务新增（BuildPickedInfo 字段拆解用例） |
| VM-3 | R-5、R-6、R-7、R-8、R-9、R-14 / AC-2.1、AC-2.2、AC-2.3、AC-2.4、AC-2.5、AC-3.5 | 参数矩阵用例 | 构造缺省/undefined/null/非法类型/负数/越界/超量参数与平台条件编译走查，断言 401/801/100001 与错误信息文本；现无专用 ut；规划于测试补录任务新增（ParseOptionalPosition/ParseOptionalBoolean/CheckArgs 单测） |
| VM-4 | R-10、R-11、R-13 / AC-3.1、AC-3.2、AC-3.4 | 设备并发/取消用例 + 故障注入 | 首次取色未完成时二次调用断言立即失败；取色中触发取消；断开 ui service 后调用断言 reject 实际错误码；现无专用 ut；规划于测试补录任务新增（服务端互斥双重检查用例） |
| VM-5 | R-12 / AC-3.3 | 设备超时用例 + 代码走查 | 发起取色后不触摸等待超时，断言 Promise 在时限内 reject 且仅 settle 一次；走查 settled 原子与 TsfnFinalize 释放路径 | 
| VM-6 | R-15、R-16 / AC-4.1、AC-4.2、AC-4.3、AC-4.4 | C API 参数与线程模型用例 | callback 传 null、坐标越界断言同步 401；带 uv loop 与无 loop 两种调用线程断言回调线程归属；现无专用 ut；规划于测试补录任务新增（C API 双路径回调用例） |
| VM-7 | R-17 / AC-4.5、AC-4.6 | C API 生命周期用例 | 成功回调读取 7 个分量并核对值；info 传 null 断言安全默认值不崩溃；现无专用 ut；规划于测试补录任务新增（访问器 null 安全用例） |
| VM-8 | R-18、R-19、R-20、R-21、R-22 / AC-5.1、AC-5.2、AC-5.3、AC-5.4、AC-5.5 | HDR/SDR 设备用例 + 映射表用例 | HDR 屏幕取色核对 brightness ≥ 1.0 与色彩空间；SDR 屏幕断言 brightness = 1.0；走查越界采样与触点钳制边界；构造 ColorSpaceName 全区间值断言映射结果；现无专用 ut；规划于测试补录任务新增（ConvertColorSpaceNameToApi/HalfToFloat/ComputeBrightness 纯函数单测） |
| VM-9 | R-4 / AC-1.4 | 设备/形态分析 | 无触摸输入设备形态上取色请求挂起直至超时路径结束；以 SDK 声明与输入通路走查佐证 |

---

## API 变更分析

### 新增 API

| API 名称 | 开放范围 | 入参概要 | 返回值 | 错误码范围 | 功能描述 | 关联 AC |
|----------|----------|----------|--------|------------|----------|---------|
| `pickForResult` | Public（ArkTS 契约，@kit ArkUI） | x?: number，y?: number，showValue?: boolean（均可选） | `Promise<PickedColorInfo>` | 参数错误同步抛 401；非标准系统 reject 801；服务端/内部错误 reject 对应业务码或 100001 | 发起全局取色，取色环跟随手指/触控笔，抬笔返回拾取结果 | AC-1.1、AC-1.3、AC-2.1、AC-2.2、AC-2.3、AC-2.4、AC-2.5、AC-3.5 |
| `OH_ArkUI_ColorPickerController_PickForResult` | Public（NDK 契约） | x: int32_t，y: int32_t，showValue: bool，callback: OH_ArkUI_PickForResultCallback | `ArkUI_ErrorCode`（0 成功；401 参数错误；非 OHOS 平台 100001） | 同步返回 401/100001；业务错误经 callback 的 errCode 传入 | NDK 发起全局取色 | AC-4.1、AC-4.2、AC-4.3、AC-4.4、AC-3.5 |
| `OH_ArkUI_PickedColorInfo_GetAlpha` | Public（NDK 契约） | info: const OH_ArkUI_PickedColorInfo* | uint32_t（0-255） | N/A（null 时返回 0） | 读取拾取颜色 alpha 分量 | AC-4.5、AC-4.6 |
| `OH_ArkUI_PickedColorInfo_GetRed` | Public（NDK 契约） | info: const OH_ArkUI_PickedColorInfo* | uint32_t（0-255） | N/A（null 时返回 0） | 读取拾取颜色 red 分量 | AC-4.5、AC-4.6 |
| `OH_ArkUI_PickedColorInfo_GetGreen` | Public（NDK 契约） | info: const OH_ArkUI_PickedColorInfo* | uint32_t（0-255） | N/A（null 时返回 0） | 读取拾取颜色 green 分量 | AC-4.5、AC-4.6 |
| `OH_ArkUI_PickedColorInfo_GetBlue` | Public（NDK 契约） | info: const OH_ArkUI_PickedColorInfo* | uint32_t（0-255） | N/A（null 时返回 0） | 读取拾取颜色 blue 分量 | AC-4.5、AC-4.6 |
| `OH_ArkUI_PickedColorInfo_GetColorSpace` | Public（NDK 契约） | info: const OH_ArkUI_PickedColorInfo* | `OH_ArkUI_ColorSpace` | N/A（null 时返回 UNKNOWN） | 读取截图色彩空间 | AC-4.5、AC-4.6、AC-5.5 |
| `OH_ArkUI_PickedColorInfo_GetTimestamp` | Public（NDK 契约） | info: const OH_ArkUI_PickedColorInfo* | uint64_t（ms） | N/A（null 时返回 0） | 读取抬笔确认时间戳 | AC-4.5、AC-4.6 |
| `OH_ArkUI_PickedColorInfo_GetBrightness` | Public（NDK 契约） | info: const OH_ArkUI_PickedColorInfo* | float（nit） | N/A（null 时返回 0.0） | 读取 HDR 亮度 | AC-4.5、AC-4.6、AC-5.1、AC-5.2 |

### 变更/废弃 API

| API 名称 | 变更类型 | 影响场景 | 迁移指引 | 关联 AC |
|----------|----------|----------|----------|---------|
| 无 | 无 | 本特性为全新能力补录，未变更或废弃既有 API | N/A | N/A |

---

## 接口规格

### 接口定义

**[ArkTS] colorPickerController.pickForResult**

| 属性 | 值 |
|------|-----|
| 函数签名 | `function pickForResult(x?: number, y?: number, showValue?: boolean): Promise<PickedColorInfo>` |
| 返回值 | `Promise<PickedColorInfo>` — resolve 携带 `{color, colorSpace, timestamp, brightness?}` |
| 开放范围 | Public（ArkTS 契约，@kit ArkUI；模块声明见 interface/sdk-js/api/@ohos.arkui.colorPickerController.d.ts:101-129） |
| 错误码 | 401（参数错误，同步抛出）；801（非标准系统 reject）；业务错误码/100001（reject） |
| 关联 AC | AC-1.1、AC-1.3、AC-2.1、AC-2.2、AC-2.3、AC-2.4、AC-2.5、AC-3.5 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| x | number | 否 | 默认显示设备宽度的二分之一（显示设备不可达时 100） | number 类型且 ≥ 0；显式值须在 [0, 屏幕宽度]，越界抛 401 |
| y | number | 否 | 默认显示设备高度的二分之一（显示设备不可达时 100） | number 类型且 ≥ 0；显式值须在 [0, 屏幕高度]，越界抛 401 |
| showValue | boolean | 否 | false | boolean 类型，否则抛 401 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | 标准系统、参数合法且 ui service 可达 | 返回 Promise；服务端截图并显示取色覆盖层；抬笔后 resolve `PickedColorInfo` | AC-1.1、AC-1.3 |
| 2 | x/y/showValue 任一缺省、undefined 或 null | 使用对应默认值，调用正常 | AC-2.1 |
| 3 | x/y 非 number 或负数 | 同步抛 401，无 Promise 副作用 | AC-2.2 |
| 4 | 显式坐标越界（显示设备可达） | 同步抛 401 | AC-2.3 |
| 5 | showValue 非 boolean | 同步抛 401 | AC-2.4 |
| 6 | 参数个数 > 3 | 同步抛 401 | AC-2.5 |
| 7 | 非标准系统平台 | 返回的 Promise reject 801 | AC-3.5 |
| 8 | 取色过程中用户抬笔 | resolve `{color: {alpha,red,green,blue}, colorSpace, timestamp, brightness}` | AC-1.3 |

**[NDK] OH_ArkUI_ColorPickerController_PickForResult**

| 属性 | 值 |
|------|-----|
| 函数签名 | `ArkUI_ErrorCode OH_ArkUI_ColorPickerController_PickForResult(int32_t x, int32_t y, bool showValue, OH_ArkUI_PickForResultCallback callback)` |
| 返回值 | `ArkUI_ErrorCode` — 0 成功（结果异步经 callback 送达）；401 参数错误；100001 非平台支持/内部错误 |
| 开放范围 | Public（NDK 契约；声明见 interfaces/native/native_type.h:7571-7572） |
| 错误码 | ARKUI_ERROR_CODE_NO_ERROR(0)、ARKUI_ERROR_CODE_PARAM_INVALID(401)、ARKUI_ERROR_CODE_INTERNAL_ERROR(100001)；业务错误经 callback errCode 传入 |
| 关联 AC | AC-4.1、AC-4.2、AC-4.3、AC-4.4、AC-4.5 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| x | int32_t | 是 | 无 | 显式坐标须在 [0, 屏幕宽度]，越界同步返回 401（显示设备不可达时跳过校验） |
| y | int32_t | 是 | 无 | 显式坐标须在 [0, 屏幕高度]，越界同步返回 401（显示设备不可达时跳过校验） |
| showValue | bool | 是 | 无 | false 时不显示 RGB 值标签 |
| callback | 函数指针 | 是 | 无 | 不可为 null，为 null 同步返回 401 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | callback 为 null | 同步返回 401，不发起请求 | AC-4.1 |
| 2 | 坐标越界（显示设备可达） | 同步返回 401，不发起请求 | AC-4.2 |
| 3 | 调用线程持有存活 uv 默认事件循环 | 返回 0；结果经 uv_async 在该线程事件循环上回调 | AC-4.3 |
| 4 | 调用线程无 uv 事件循环 | 返回 0；结果直接在 binder 线程回调 | AC-4.4 |
| 5 | IPC/业务失败 | 现场 callback(errCode, nullptr) 调用一次，函数返回 0 | AC-3.2 |
| 6 | 取色成功 | callback(0, result) 恰好一次；result 仅回调期内有效 | AC-4.5 |
| 7 | 非 OHOS 平台编译 | 同步返回 100001 | AC-3.5 |

**[NDK] 结果访问器（7 个 getter）**

| 属性 | 值 |
|------|-----|
| 函数签名 | `uint32_t GetAlpha/GetRed/GetGreen/GetBlue(const OH_ArkUI_PickedColorInfo*)`；`OH_ArkUI_ColorSpace GetColorSpace(const OH_ArkUI_PickedColorInfo*)`；`uint64_t GetTimestamp(const OH_ArkUI_PickedColorInfo*)`；`float GetBrightness(const OH_ArkUI_PickedColorInfo*)` |
| 返回值 | 颜色分量（0-255）、色彩空间枚举、毫秒时间戳、nit 亮度 |
| 开放范围 | Public（NDK 契约；声明见 interfaces/native/native_type.h:7465-7533） |
| 错误码 | N/A（null 入参返回安全默认值） |
| 关联 AC | AC-4.5、AC-4.6 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| info | const OH_ArkUI_PickedColorInfo* | 是 | 无 | 仅在 PickForResult 回调执行期间有效；null 时返回安全默认值（0/UNKNOWN/0/0.0） |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | 回调内以有效 result 调用各 getter | 返回该次拾取的分量/色彩空间/时间戳/亮度 | AC-4.5 |
| 2 | 任一 getter 传入 null | 返回安全默认值，不崩溃 | AC-4.6 |

---

## 兼容性声明

- **已有 API 行为变更:** 否。本特性为全新能力补录，无既有 API 行为变化。
- **配置文件格式变更:** 否。
- **数据存储格式变更:** 否。取色结果不持久化。
- **最低支持版本:** API Level 26.1.0（dynamic）。
- **API 版本号策略:** ArkTS `pickForResult` 标注 @since 26.1.0 dynamic（`interface/sdk-js/api/@ohos.arkui.colorPickerController.d.ts:101-129`）；NDK C API 标注 @since 26.1.0（`interfaces/native/native_type.h:7571-7572`）。
- **SDK 声明与实现差异（显式记录，不以声明覆盖实现）:**
  - SDK 文档声明 x/y "Default value: 100"，实现为默认显示设备中心（宽高的二分之一），100 仅为显示设备不可达时的回退值（`interfaces/napi/kits/color_picker_controller/js_color_picker_controller.cpp:316-324`、`interfaces/napi/kits/color_picker_controller/js_color_picker_controller.cpp:41`）；NDK 头文件声明与实现一致。
  - SDK 文档声明坐标超限时"使用实际屏幕宽度/高度"，实现为越界直接抛 401（`interfaces/napi/kits/color_picker_controller/js_color_picker_controller.cpp:334-340`）；服务端不做该钳制。
  - SDK 文档声明 brightness "Default value: 0"，实现为 SDR 内容返回 1.0（`adapter/ohos/services/uiservice/src/pick_color_overlay.cpp:1283-1294`）；NDK 头文件注释（SDR 为 1）与实现一致，NAPI 侧注释（SDR 为 0）与实现不一致，以实现为准。
  - SDK 声明含 @crossplatform 标注，实现仅在标准系统（`OHOS_STANDARD_SYSTEM`/`OHOS_PLATFORM`）可用，其他平台 ArkTS reject 801、C API 返回 100001（`interfaces/napi/kits/color_picker_controller/js_color_picker_controller.cpp:390-396`、`interfaces/native/native_interface_color_picker.cpp:318-321`）。
- **权限兼容:** 应用无需任何权限即可调用；截屏与输入拦截权限由 ui service SA 持有（`adapter/ohos/services/uiservice/ui_service.cfg`），调用方仅获得最终颜色值。

---

## 架构约束

| 关键约束 | 约束说明 | 影响 AC |
|----------|----------|---------|
| 对所有应用开放 | 服务端权限闸口对 `COMMAND_PICK_COLOR_FOR_RESULT` 放行非系统应用；截图仅在 ui service 内部使用，不向调用方暴露屏幕内容（`adapter/ohos/services/uiservice/src/ui_mgr_service_idl.cpp:266-277`） | AC-1.1 |
| 全局单请求互斥 | 服务端同一时刻仅允许一个未完成取色请求（双重检查），并发第二请求立即失败 | AC-3.1 |
| 双层超时 | 服务端 60s 看门狗 + NAPI 客户端 65s 兜底，保证 Promise 必然 settle | AC-3.3 |
| 回调线程契约 | NAPI 结果固定回送 JS 线程（tsfn）；C API 按调用线程事件循环状态决定回调线程 | AC-4.3、AC-4.4 |
| 结果生命周期 | C API result 指针仅在回调执行期间有效；回调后由请求对象释放路径回收 | AC-4.5 |
| 屏幕范围校验前置 | ArkTS/C API 在客户端完成显式坐标范围校验（显示设备可达时），服务端输入路径再做钳制 | AC-2.3、AC-4.2、AC-5.4 |

---

## 非功能性需求

| 类型 | 指标/阈值 | 验证方式 | 证据 |
|------|-----------|----------|------|
| 性能 | 取色环渲染按显示刷新率驱动（默认构建 vsync 一帧一刷新，统一渲染构建按输入事件驱动），触点静止时渲染线程条件变量等待、不空转唤醒 | 代码走查 + 设备帧率观察 | `adapter/ohos/services/uiservice/src/pick_color_overlay.cpp:643-651` |
| 安全 | 截屏权限（`ohos.permission.CAPTURE_SCREEN`）与输入拦截权限由 ui service SA 持有；截图数据不出服务端与取色应用边界，调用方仅获得颜色值 | 配置走查 + 代码走查 | `adapter/ohos/services/uiservice/ui_service.cfg`、`adapter/ohos/services/uiservice/src/ui_mgr_service_idl.cpp:266-277` |
| 可靠性 | `settled`/`delivered` 原子标志防双 settle；NAPI tsfn 自引用 + TsfnFinalize 释放防 use-after-free；C API shared_ptr + DeleteRequest 管理请求生命周期 | 代码走查 + 超时用例 | `interfaces/napi/kits/color_picker_controller/js_color_picker_controller.cpp:150-182`、`interfaces/native/native_interface_color_picker.cpp:200-213` |
| 可观测性 | 全链路 "pickforresult" 前缀日志覆盖入口、IPC、截图、确认与回送各阶段 | hilog 过滤验证 | `interfaces/napi/kits/color_picker_controller/js_color_picker_controller.cpp:341-342`、`adapter/ohos/services/uiservice/src/ui_mgr_service_idl.cpp:409-489` |
| 可测试性 | 参数解析、色彩空间映射、半浮点解码、亮度计算均为纯函数可单测；现无专用 ut，规划于测试补录任务新增 | 测试补录任务 | 见验证映射 VM-3、VM-8 |

---

## 多设备适配声明

| 设备类型 | 行为差异 | 规格/约束 | 验证方式 | 证据 |
|----------|----------|-----------|----------|------|
| 手机 | 基准形态 | 触摸屏/触控笔交互；以默认显示设备为取色范围 | 设备用例 | `adapter/ohos/services/uiservice/src/pick_color_overlay.cpp:572-615` |
| 平板 | 无行为差异 | 与手机共用同一链路与契约 | 公共用例 | 无 |
| 折叠屏 | 无行为差异 | 取色范围始终取默认显示设备（`GetDefaultDisplay`），不随折叠态变化 | 设备用例 | `interfaces/napi/kits/color_picker_controller/js_color_picker_controller.cpp:317` |
| 无触摸输入设备 | 请求挂起直至超时 | SDK 声明仅支持触摸屏/触控笔设备 | 形态分析 | `interface/sdk-js/api/@ohos.arkui.colorPickerController.d.ts:83-96` |

---

## 全局特性影响

| 特性 | 适用？ | 结论 | 关联场景 |
|------|--------|------|----------|
| 无障碍 | 是（覆盖层未接入） | 取色覆盖层为 ui service 自绘系统窗口，当前实现未接入 ArkUI 无障碍树，以实现为准 | AC-1.1 |
| 大字体 | 否 | 取色环为固定像素尺寸的自绘 UI，不随应用字体缩放 | N/A |
| 深色模式 | 否 | 覆盖层显示冻结的屏幕画面，采样结果与深浅色模式无关 | N/A |
| 多窗口/分屏 | 是 | 取色覆盖层覆盖默认显示器全屏画面（含所有窗口），抬笔后恢复 | AC-1.1、AC-1.3 |
| 多用户 | 是（不区分） | 服务端为系统 SA（SA 7001），按设备维度服务，不区分用户 | AC-1.1 |
| 版本升级 | 是 | 能力自 API 26.1.0（dynamic）起提供；InnerAPI IDL 随系统同迭代 | AC-3.5 |
| 生态兼容 | 是 | ArkTS 与 NDK 双通道共享同一服务端实现，行为一致 | AC-4.3、AC-4.5 |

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
    query: "colorPickerController NAPI module registration and pickForResult parameter handling"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "UIMgrServiceIdl PickColorForResult screenshot overlay watchdog and single request mutex"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "PickColorOverlay input event sampling HDR half float brightness computation"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "IUIServiceMgrNew IColorPickerCallback IDL contract and ui_service_mgr error codes"
```

**关键文档：**

- `interface/sdk-js/api/@ohos.arkui.colorPickerController.d.ts:33-80`：PickedColorInfo 接口声明。
- `interface/sdk-js/api/@ohos.arkui.colorPickerController.d.ts:101-129`：pickForResult 函数声明与 @since 标注。
- `interfaces/napi/kits/color_picker_controller/js_color_picker_controller.cpp:298-401`：ArkTS 通道完整实现。
- `interfaces/native/native_interface_color_picker.cpp:265-322`：NDK 通道完整实现。
- `adapter/ohos/services/uiservice/src/ui_mgr_service_idl.cpp:409-489`：服务端截图与覆盖层流程。
- `adapter/ohos/services/uiservice/src/pick_color_overlay.cpp:1164-1186`：SDR 采样实现。
- `adapter/ohos/services/uiservice/src/pick_color_overlay.cpp:1283-1294`：亮度计算实现。
