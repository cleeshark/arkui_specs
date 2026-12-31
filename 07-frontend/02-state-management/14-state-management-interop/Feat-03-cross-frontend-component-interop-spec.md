# 特性规格

> Func-07-02-14-Feat-03 跨前端组件互操作：固化静态/动态前端组件互嵌的行为契约——`compatibleComponent`（@memo 工厂：ViewStackProcessor push/pop 包装动态组件创建 CompatiblePeerNode 静态 peer + 主题作用域 + active 变更监听）、`compatibleStaticComponent`（静态 BaseCustomComponent 包装供动态侧渲染：createInteropView + createInteropProxyNode 延迟销毁）、`InteropExtendableComponent` 适配器（代理 findProvider/findProvide/addProvide/setActive/localStorage 到动态侧）、registerUpdate/ResetInteropExtendableComponent 回调、freeze 传播（isCompFreezeAllowed_）。

## 概述

| 属性 | 值 |
|------|-----|
| 特性名称 | 跨前端组件互操作 |
| 特性编号 | Func-07-02-14-Feat-03 |
| 所属 Epic | 无（已有实现补录） |
| 优先级 | P0 |
| 目标版本 | 引擎内部机制（不暴露公共 API） |
| SIG 归属 | ArkUI SIG |
| 状态 | Baselined |
| 复杂度 | 高 |

组件互操作双向：**动态组件嵌入静态树**（`compatibleComponent` @memo 工厂——init 期间经动态 ViewStackProcessor push/pop 产 nodePtr，包装为 `CompatiblePeerNode`（持动态 view + active 监听 + 主题适配））；**静态组件嵌入动态树**（`compatibleStaticComponent`（factory → [update 闭包, ptr]）——经 `createInteropView(staticComponent)` 创建动态侧 ViewInterop、`createInteropProxyNode` 建代理节点（ownerElmtId 挂接 + 延迟销毁））。`InteropExtendableComponent` 适配器将静态组件的能力代理到动态侧。实现位于 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:67-207` 与 `component/interopExtendableComponent.ets`。

---

## 本次变更范围（Delta）

本规格为已有实现补录：将已合入主线的跨前端组件互操作行为固化为可追溯的验收规格。

| 类型 | 内容 | 说明 |
|------|------|------|
| ADDED | compatibleComponent @memo 工厂 | 动态组件嵌入静态树（ViewStackProcessor + CompatiblePeerNode），见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:120-156` |
| ADDED | CompatiblePeerNode | 静态侧 peer（view 持有 + active 监听 + dispose），见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:67-95` |
| ADDED | compatibleStaticComponent | 静态组件嵌入动态树（createInteropView + createInteropProxyNode），见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:158-207` |
| ADDED | InteropExtendableComponent 适配器 | 能力代理到动态侧，见 `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interopExtendableComponent.ets` |

---

## 输入文档

| 序号 | 文档 | 来源 | 关键内容 |
|------|------|------|----------|
| 1 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:67-117` | CompatiblePeerNode 与 createInteropProxyNode |
| 2 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:120-156` | compatibleComponent @memo 工厂 |
| 3 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:158-207` | compatibleStaticComponent |
| 4 | 实现源码 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interopExtendableComponent.ets` | InteropExtendableComponent 适配器（findProvider/findProvide/addProvide/setActive/localStorage 代理） |
| 5 | 知识库 | `docs/kb/frontend/state_management/static-interop-bridge.md` | 组件互操作路由与回调清单 |

---

## 用户故事

### US-1: 动态组件嵌入静态树

**作为** 使用动态范式组件的静态应用开发者
**我想要** 静态树中嵌入动态组件的创建与更新链路确定
**以便** 混合范式 UI 组合可靠

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-1.1 | WHEN `compatibleComponent(init, update, component?)` 在静态树中执行 THEN @memo 工厂创建期：经 `ArkUIAniModule._CreateViewStackProcessor` 建栈 → `createInteropView(staticComponent ?? ExtendableComponent.current)`（动态侧 ViewInterop 实例）→ init(viewInterop) 执行动态组件创建（期间 currentScope 暂存清空防误依赖）→ `_PopViewStackProcessor` 取 nodePtr + 删栈 → `CompatiblePeerNode.create(nodePtr, dynamicComponent)` 包装 → setStaticParent 挂 active 监听（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:120-150`） | 正常 |
| AC-1.2 | WHEN @memo 更新期执行 THEN `applyWithThemeForCompatibleComponent(node.view)` → `update(node.view)` → `popWithThemeForCompatibleComponent()`（主题作用域包裹动态更新）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:151-155`） | 正常 |
| AC-1.3 | WHEN CompatiblePeerNode 创建 THEN 持动态 view（ESValue）并置 `isCompFreezeAllowed_ = true`（允许冻结传播）；setStaticParent 注册 `onActiveChange`（静态父 active 变化 → view.setActiveInternal）；dispose 解除监听并清理（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:67-95`） | 正常 |
| AC-1.4 | WHEN ViewStackProcessor 创建/弹出失败（ptr 空） THEN 抛 Error（'compatibleComponent error: failed to create ViewStackProcessor'）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:133-136`） | 异常 |

### US-2: 静态组件嵌入动态树

**作为** 使用静态范式组件的动态应用开发者
**我想要** 动态树中嵌入静态组件的包装与更新链路确定
**以便** 反向混合组合可靠

| AC编号 | 验收标准 | 类型 |
|--------|----------|------|
| AC-2.1 | WHEN `compatibleStaticComponent(factory, options?)` 调用 THEN 创建静态组件实例（BaseCustomComponent 派生）→ `createInteropView(staticComponent)`（经 ESValue 全局，ownerElmtId 决定代理形态）→ 返回 `[update 闭包, ptrForDynamic]`：update 闭包执行主题恢复 + `__updateStruct(options)` 更新（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:158-207`） | 正常 |
| AC-2.2 | WHEN ownerElmtId 存在 THEN `createInteropProxyNode(rootPtr, instanceId, ownerElmtId)` 建代理节点（ArkInteropProxyNodePeer + addChild 挂根 + destroy 事件销毁 UI 分离根 + setTimeout(0) 延迟 dispose）；ownerElmtId 缺省直接用 rootPtr（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:102-117`、`:200-201`） | 边界 |
| AC-2.3 | WHEN 动态侧渲染静态包装组件 THEN `InteropExtendableComponent` 适配器将 findProvider/findProviderV2/addProvide/addProvider/setActive/localStorage 等能力代理到动态侧（动态树内的静态组件行为完整）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interopExtendableComponent.ets`） | 正常 |
| AC-2.4 | WHEN registerUpdateInteropExtendableComponent/registerResetInteropExtendableComponent 装配（openInterop 序列） THEN 动态侧持有静态组件更新/重置的回调入口（动态树驱动静态组件 __updateStruct/重置）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:221-222`） | 正常 |

---

## 验收追溯

| AC编号 | 关联规则 | 关联 Task | 验证方式 | 证据 |
|--------|----------|----------|----------|------|
| AC-1.1 | R-1 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-1.2 | R-2 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-1.3 | R-3 | 已有实现补录 | 代码走查 | 见验证映射 VM-1 |
| AC-1.4 | R-4 | 已有实现补录 | 代码走查（异常路径） | 见验证映射 VM-1 |
| AC-2.1 | R-5 | 已有实现补录 | 代码走查 | 见验证映射 VM-2 |
| AC-2.2 | R-6 | 已有实现补录 | 代码走查 | 见验证映射 VM-2 |
| AC-2.3 | R-7 | 已有实现补录 | 代码走查 | 见验证映射 VM-2 |
| AC-2.4 | R-8 | 已有实现补录 | 代码走查 | 见验证映射 VM-2 |

---

## 规则定义

> 类型标签：**行为**（正常路径下的系统行为）、**边界**（输入/状态的临界点）、**异常**（非法输入或异常状态的处理）、**恢复**（系统异常后的恢复策略）。

| 规则ID | 类型 | 触发条件 | 预期行为 | 边界/约束 | 关联AC |
|--------|------|----------|----------|-----------|--------|
| R-1 | 行为 | compatibleComponent 创建期 | CreateViewStackProcessor → createInteropView → init（currentScope 暂存清空 :140-144）→ PopViewStackProcessor → CompatiblePeerNode.create → setStaticParent（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:120-150`） | component 缺省取 ExtendableComponent.current | AC-1.1 |
| R-2 | 行为 | @memo 更新期 | applyWithThemeForCompatibleComponent → update → popWithTheme（主题作用域包裹）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:151-155`） | 主题适配（深色模式联动） | AC-1.2 |
| R-3 | 行为 | CompatiblePeerNode | view 持有 + isCompFreezeAllowed_ = true + onActiveChange（setActiveInternal）+ dispose 解监听（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:67-95`） | 冻结传播（isReuse 参数语义） | AC-1.3 |
| R-4 | 异常 | ViewStackProcessor 创建失败 | 抛 Error（快速失败）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:133-136`） | 全局缺失同样抛（:128-131） | AC-1.4 |
| R-5 | 行为 | compatibleStaticComponent | factory 创建 → createInteropView → [update 闭包, ptr] 返回（update：主题恢复 + __updateStruct）（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:158-207`） | dynamic 侧以闭包+指针消费 | AC-2.1 |
| R-6 | 边界 | createInteropProxyNode | ownerElmtId 存在：代理节点（addChild + destroy 事件 + setTimeout 延迟 dispose）；缺省：rootPtr 直用（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:102-117`） | destroyed 标志防重复销毁 | AC-2.2 |
| R-7 | 行为 | InteropExtendableComponent 适配器 | findProvider/findProviderV2/addProvide/addProvider/setActive/localStorage 代理到动态侧（`frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interopExtendableComponent.ets`） | 动态树内静态组件行为完整（Provider/Consumer 跨范式可见） | AC-2.3 |
| R-8 | 行为 | registerUpdate/Reset 回调 | openInterop 序列装配（:224-225）——动态侧驱动静态组件更新/重置 | 与 Feat-01 R-1 装配契约联动 | AC-2.4 |

---

## 验证映射

| 编号 | 对应规格项 | 验证方式 | 验证重点 |
|------|------------|----------|----------|
| VM-1 | R-1、R-2、R-3、R-4 / AC-1.1、AC-1.2、AC-1.3、AC-1.4 | 代码走查 | `interop.ets:67-156` 全量（peer/工厂/异常） |
| VM-2 | R-5、R-6、R-7、R-8 / AC-2.1、AC-2.2、AC-2.3、AC-2.4 | 代码走查 + 设备走查 | `interop.ets:158-207` 与 `interopExtendableComponent.ets` 走查；混合组件渲染用例归引擎集成测试承载 |

---

## API 变更分析

### 新增 API

| API 名称 | 开放范围 | 入参概要 | 返回值 | 错误码范围 | 功能描述 | 关联 AC |
|----------|----------|----------|--------|------------|----------|---------|
| 无公共 API | — | — | — | — | 组件互操作为引擎内部机制；compatibleComponent/compatibleStaticComponent/CompatiblePeerNode/InteropExtendableComponent 均为仓内契约 | 全部 |

### 变更/废弃 API

| API 名称 | 变更类型 | 影响场景 | 迁移指引 | 关联 AC |
|----------|----------|----------|----------|---------|
| 无 | 无 | 本特性为已有实现补录，未变更或废弃既有 API | N/A | N/A |

---

## 接口规格

### 接口定义

**[仓内运行时] compatibleComponent（@memo）**

| 属性 | 值 |
|------|-----|
| 函数签名 | `/** @memo */ compatibleComponent(init: (parent: ESValue) => CompatibleComponentInfo, update: (instance: ESValue) => void, component?: ExtendableComponent): void;` |
| 返回值 | void（@memo 增量更新语义） |
| 开放范围 | InnerApi（`interop.ets:120-156`） |
| 错误码 | N/A（全局/栈失败抛 Error） |
| 关联 AC | AC-1.1、AC-1.2、AC-1.4 |

**参数约束**

| 参数 | 类型 | 必填 | 默认值 | 约束条件 |
|------|------|------|--------|---------|
| init | (parent) => {name, component} | 是 | 无 | 动态组件创建闭包 |
| update | (instance) => void | 是 | 无 | 动态组件更新闭包 |
| component | ExtendableComponent | 否 | current | 宿主静态组件 |

**行为场景**

| # | 触发条件 | 预期行为 | 关联 AC |
|---|----------|----------|---------|
| 1 | 首次渲染 | peer 创建（动态组件入静态树） | AC-1.1 |
| 2 | 依赖变更 | 主题包裹 update | AC-1.2 |
| 3 | 静态父 active 变化 | view.setActiveInternal 传播 | AC-1.3 |

---

## 兼容性声明

- **已有 API 行为变更:** 否。本特性为已有实现补录，无既有 API 行为变化。
- **配置文件格式变更:** 否。
- **数据存储格式变更:** 否。
- **最低支持版本:** 引擎内部机制（无公共 API）。
- **API 版本号策略:** 仓内契约。
- **主题联动:** compatibleComponent 更新链经 ArkThemeScopeManager（深色/主题模式切换在混合组件链路保持一致）。
- **冻结传播语义:** CompatiblePeerNode 置 isCompFreezeAllowed_ = true——动态组件冻结跟随静态父（active 监听通道）；完整冻结契约归 07-03-04。

---

## 架构约束

| 关键约束 | 约束说明 | 影响 AC |
|----------|----------|---------|
| @memo 增量语义 | compatibleComponent 走静态 @memo 更新链 | AC-1.1、AC-1.2 |
| currentScope 隔离 | init 期间动态组件创建不收集静态依赖 | AC-1.1 |
| 双向包装 | CompatiblePeerNode（动态入静态）/compatibleStaticComponent（静态入动态） | 全部 |
| 生命周期桥接 | active 监听 + dispose 解除 + 延迟销毁 | AC-1.3、AC-2.2 |
| 主题作用域 | 更新链主题包裹 | AC-1.2、AC-2.1 |
| 适配器完整代理 | InteropExtendableComponent 能力代理 | AC-2.3 |

---

## 非功能性需求

| 类型 | 指标/阈值 | 验证方式 | 证据 |
|------|-----------|----------|------|
| 性能 | @memo 增量更新（无全量重建）；ViewStackProcessor 即建即删 | 代码走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:133-147` |
| 内存 | peer dispose 解监听 + 代理节点 destroy 事件 + 延迟销毁防泄漏 | 代码走查 | `interop.ets:90-94`、`:102-117` |
| 可靠性 | destroyed 标志防重复销毁；栈失败快速抛错 | 代码走查 | `interop.ets:106-112` |
| 可观测性 | StateMgmtDFX.functionTrace（compatibleComponent 入口） | 代码走查 | `interop.ets:126` |
| 可测试性 | 混合组件渲染归引擎集成测试；mock 桩支撑单元路径 | 设备走查 | `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/stateManagement/mock/interop_component_mock.ts` |

---

## 多设备适配声明

| 设备类型 | 行为差异 | 规格/约束 | 验证方式 | 证据 |
|----------|----------|-----------|----------|------|
| 手机 | 基准形态 | 组件互操作与设备形态无关 | 公共用例 | 无 |
| 平板 | 无行为差异 | 与手机共用同一链路与契约 | 公共用例 | 无 |
| 折叠屏 | 无行为差异 | 组件互操作不随折叠态变化 | 公共用例 | 无 |

---

## 全局特性影响

| 特性 | 适用？ | 结论 | 关联场景 |
|------|--------|------|----------|
| 无障碍 | 否 | 组件互操作不改变无障碍语义（两侧各自承载） | N/A |
| 大字体 | 否 | 互操作机制与字体缩放无关 | N/A |
| 深色模式 | 是 | 更新链主题作用域包裹（混合链路深色一致） | AC-1.2 |
| 多窗口/分屏 | 否 | 进程内组件树 | N/A |
| 多用户 | 否 | 进程内结构 | N/A |
| 版本升级 | 是 | 引擎内部机制随版本演进 | 全局 |
| 生态兼容 | 是 | 动态/静态组件双向互嵌的进程内基座 | 全局 |

---

## Spec 自审清单

- [x] 全文未出现任何占位符标记
- [x] 所有 AC 使用 WHEN/THEN 格式，可独立测试
- [x] 范围边界明确（组件互嵌归本特性；状态代理归 Feat-04；Builder 归 Feat-05；冻结完整契约归 07-03-04）
- [x] 无语义模糊表述
- [x] AC 与规则表交叉一致（每个 AC 至少关联一条规则，每条规则至少关联一个 AC）
- [x] 规则表每条通过 5 项质量检查

---

## context-references

```yaml
context-queries:
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "arkoala compatibleComponent memo CompatiblePeerNode ViewStackProcessor createInteropView"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "compatibleStaticComponent createInteropProxyNode ArkInteropProxyNodePeer destroy event delayed dispose"
  - repo: "OpenHarmony/arkui_ace_engine"
    query: "InteropExtendableComponent findProvider addProvide setActive localStorage proxy dynamic side adapter"
```

**关键文档：**

- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interop.ets:67-207`：双向包装实现。
- `frameworks/bridge/arkts_frontend/koala_projects/arkoala-arkts/arkui-ohos/src/component/interopExtendableComponent.ets`：适配器实现。
- `docs/kb/frontend/state_management/static-interop-bridge.md`：组件互操作路由。
