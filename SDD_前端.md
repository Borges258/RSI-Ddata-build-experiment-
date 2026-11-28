# 前端 Flow 代码编写规范

本文档用于本项目的前端代码补充与维护。项目基于 Umi/React/TypeScript，前端页面和组件大量采用“`wrapper.tsx` 组织逻辑、`index.tsx` 渲染布局、`actions` 承接事件、`flows` 执行业务流程”的生成式结构。

核心原则：先理解流程契约和目录职责，再补代码。不要只看一个空的 `FlowCode*.tsx` 或 action 文件就开始写。

## 项目结构

当前项目主要目录职责如下：

1. `config/`：Umi 配置、路由、代理和默认设置。
2. `src/pages/<Page>/`：页面级模块，例如 `Main`。
3. `src/pages/<Page>/index.tsx`：页面布局渲染，尽量只放 JSX 和展示绑定。
4. `src/pages/<Page>/wrapper.tsx`：页面逻辑入口，负责 `useState`、`useSelector`、`useEffect`、事件装配和 props 下发。
5. `src/pages/<Page>/actions/`：页面事件和数据变化响应入口，通常调用 flow 或更新页面状态。
6. `src/pages/<Page>/flows/<FlowName>/`：页面级流程，包含 `flow.json`、`index.tsx` 和 `codes/FlowCode*.tsx`。
7. `src/pages/<Page>/models/`：页面 Redux/DVA 状态、action 和 reducer。
8. `src/components/<Component>/`：组件模块，结构通常与页面类似。
9. `src/components/<Component>/index.tsx`：组件纯展示。
10. `src/components/<Component>/wrapper.tsx`：组件状态、事件和 effect 装配。
11. `src/components/<Component>/actions/`：组件事件处理和初始化动作。
12. `src/components/<Component>/flows/`：组件内部业务流程。
13. `src/components/<Component>/types/`：组件特有业务类型。
14. `src/layouts/<Layout>/`：布局层逻辑和初始化流程，例如登录用户、WebSocket。
15. `src/flows/<domain>/<FlowName>/`：后端 flow facade，通常包含 `index.ts`、`flow.json`、`types/`。
16. `src/services/<domain>/`：普通 CRUD/服务请求封装，使用 `src/utils/axios`。
17. `src/types/`：生成或共享类型，组件和页面优先从这里引用稳定类型。
18. `src/models/`：组件级或布局级 DVA model。
19. `src/utils/axios/`：标准接口请求封装，返回 `StandardResponse`。

## 开始前先读

补前端代码前，按这个顺序看：

1. 当前文件上下游：谁调用它，谁消费它的返回值。
2. 对应 `flow.json`：确认流程 `params`、`results`、`nodes`、`routes`。
3. `wrapper.tsx`：确认 action/flow 是通过事件触发，还是通过 `useEffect` 数据变化触发。
4. `types.tsx`、`setter.tsx`、业务类型文件：确认 props、setter 和实体字段。
5. `models/action.tsx` 和 `models/reducer.tsx`：确认全局状态更新方式。
6. 全局搜索同名字段或方法：用 `rg` 查引用，避免误以为某个值会被初始化。

前端代码也要服从 flow JSON 的流程契约。JSON 是编排和参数名的来源，`FlowCode*.tsx` 是节点实现。

## Flow 节点规范

一个 `FlowCode*.tsx` 通常对应 `flow.json` 中的一个节点。

1. 入参接口必须和节点 `params.name` 对齐。
2. 出参接口必须和节点 `results.name` 对齐。
3. `notnull: true` 的入参不应随手写业务默认值掩盖错误调用。
4. `notnull: false` 或 UI 允许为空的字段，可以使用默认值。
5. 一个节点只做当前节点负责的事，不把上下游节点职责混进来。
6. 业务逻辑优先写在生成代码的“开始流程/结束流程”范围内。
7. 能确定类型时，不要让出参保持 `any`。
8. 需要映射数据时，先 import 源类型和目标类型，再显式转换。

示例：把后端用户对话详情转换成侧栏对话卡片时，应明确返回 `DialogueCard[]`，而不是 `any`。

```ts
import type { UserConversationDetail } from '@/flows/com.horsecoder.im/QueryUserConversationListBasedOnUserIdList/types/UserConversationDetail';
import type { DialogueCard } from '@/types/com.horsecoder.platform.mall.umi.chat/dialogueCardSingleItem/DialogueCard';

export interface FlowCodeConvertDialogueCardListResults {
  dialogueCardList: DialogueCard[];
}
```

字段映射时要写清楚来源：

1. `imConversationId` 来自后端会话 ID。
2. `userConversationId` 来自用户对话关系 ID。
3. `recentMessageContent` 来自 `latestMessage.content`。
4. `lastMessageTime` 优先来自最新消息时间。
5. `unreadMessageCount` 如果后端没有返回，使用 UI 默认值 `0`，并标记这是业务待补字段。

## Action 规范

`actions/` 文件是事件和数据变化的桥，不是组件布局文件。

1. 不在 action 里写 JSX。
2. 事件 action 可以调用 flow、修改本组件 setter、dispatch Redux action 或做轻量副作用。
3. `useEffect` 触发的 action 要能处理 `undefined` 入参。
4. 调用 flow 时保留 `.catch` 或 `try/catch`，不要让异步错误静默。
5. 能同步返回就同步返回；需要异步时明确 `Promise<void>`。
6. 不直接依赖过期闭包数据，必要数据从参数传入。

生成代码区域通常长这样：

```ts
/*
 * 参考代码生成区域
 * 可以删除或者注释
 * 不可编辑后直接使用
 */
/*
 * end
 */
/*
 * 自定义代码区域
 * [YOUR CODE HERE]
 */
```

业务补充优先写在自定义区域。不要无故大面积重排生成代码，减少后续生成器覆盖时的冲突。

## Wrapper 和组件职责

`wrapper.tsx` 是逻辑容器，`index.tsx` 是展示组件。

`wrapper.tsx` 负责：

1. `useDispatch`、`useSelector`。
2. `useState` 和 setter 对象。
3. `useMemo` 组装 actions。
4. `useEffect` 触发初始化和数据变化逻辑。
5. 把数据和 actions 传给 `index.tsx`。

`index.tsx` 负责：

1. JSX 结构。
2. 绑定 props 数据。
3. 绑定 `props.actions.*` 事件。
4. 使用组件库控件和样式类。

不要把接口请求、复杂转换、全局状态更新直接塞进 `index.tsx`。

## 状态管理

本项目常见状态分三类：

1. 组件内部状态：`useState`，通过 `setter.tsx` 暴露给 actions。
2. 页面全局状态：`src/pages/<Page>/models/action.tsx` + reducer。
3. 布局或运行时全局对象：例如 `window.CHAT`。

使用建议：

1. 只影响当前组件显示的状态，优先用本组件 setter。
2. 多个组件都需要消费的数据，使用页面或布局 model。
3. WebSocket 这类跨页面运行时对象，应集中在布局初始化流程里维护。
4. 更新数组或对象列表时，优先创建新数组/新对象，避免 React 不重渲染。
5. 如果只是给当前对象挂一个缓存字段，例如生成后的头像 URL，可以同步设置组件状态，不要只依赖对象突变。

## WebSocket 与全局对象

`window.CHAT` 这类对象需要特别谨慎。

1. 先确认初始化位置，例如 `FlowCodeInitializeWebsocketConnection.tsx`。
2. 使用前检查 `window.CHAT` 是否存在。
3. 明确哪些字段是 Map，哪些字段是数组，哪些字段会在 `onclose` 清空。
4. 历史消息和 WebSocket 新消息合并时，要确认历史消息是否同步给 `CHAT.messageList`。
5. WebSocket 回调里不要直接读 React 组件局部状态，应该通过 `dispatch` 或 `window.CHAT` 中注册的当前会话信息更新。
6. 切换会话时，清理对应会话的缓存消息，不要清空其他会话的未读缓存。

示例判断：

```ts
if (window.CHAT) {
  window.CHAT.currentConversationId = conversationId;
  window.CHAT.messageList = processedMessages;
}
```

## 接口请求规范

普通标准接口优先使用 `src/utils/axios`：

```ts
return request('/app-im/api/engine/flow', {
  method: 'POST',
  data: {
    flowId: '@com.horsecoder.im/FLOW_QUERY_USER_CONVERSATION_LIST_BASED_ON_USER_ID_LIST',
    params: { ...params },
  },
});
```

文件上传可以使用 `fetch + FormData`，不要手动设置 `Content-Type: multipart/form-data`，浏览器会自动带 boundary。

```ts
const formData = new FormData();
formData.append('file', avatarBlob, fileName);
formData.append('user', 'agent');

const response = await fetch(`${baseUrl}/upload`, {
  method: 'POST',
  headers: {
    accept: '*/*',
  },
  body: formData,
});
```

对象存储上传返回格式固定时，按固定格式解析，不要写过度泛化的猜测逻辑。

```ts
type StorageUploadResponse = {
  result: boolean;
  status: number;
  message?: string;
  data?: {
    user?: string;
    fileName?: string;
  };
};
```

上传成功后用后端返回的 `data.fileName` 拼下载接口：

```ts
function buildDownloadUrl(fileName: string) {
  return `${baseUrl}/download?fileName=${encodeURIComponent(fileName)}&user=agent`;
}
```

注意：

1. 上传接口返回的 `fileName` 可能包含 `=`，拼 URL 时必须 `encodeURIComponent`。
2. 如果页面是 HTTPS，而下载地址是 HTTP，浏览器可能因为 mixed content 拦截，应优先走代理或 HTTPS 地址。
3. IP、用户标识、base URL 不建议散落在业务逻辑里，至少集中成常量；更好是放到配置或环境变量。

## 头像生成与上传规范

对话头像这类前端生成资源，推荐流程：

1. 如果实体已有 `avatar`，直接使用。
2. 如果没有头像，根据对话名称生成占位头像。
3. 名称最多取 4 个可见字符。
4. 用稳定 hash 从颜色表中选择背景色，保证同名头像颜色稳定。
5. 用 canvas 生成 PNG Blob。
6. 先把本地 `dataUrl` 设置到 UI，保证立即显示。
7. 后台上传对象存储，成功后用下载链接替换 UI。
8. 上传失败时保留本地头像或显示空状态，不要阻塞列表渲染。

这个流程适合在组件 action 中实现，因为它只影响当前组件头像显示。

## 类型规范

1. 类型引用使用 `import type`。
2. 组件业务类型优先放在 `src/components/<Component>/types/`。
3. 稳定共享类型从 `src/types/` 引用。
4. 后端 flow 返回类型从 `src/flows/<domain>/<FlowName>/types/` 引用。
5. 不确定字段不要长期使用 `any`。如果后端实际返回字段多于生成类型，定义局部扩展类型。

示例：

```ts
type UserConversationDetailWithUiFields = UserConversationDetail & {
  avatar?: string;
  unreadMessageCount?: number;
};
```

比到处写 `(item as any).avatar` 更容易维护。

## 数据转换规范

做列表转换时，先写清楚目标类型，再逐字段映射。

1. ID 字段不要混用：业务 ID、用户关系 ID、IM 会话 ID 要区分。
2. 名称字段要明确展示优先级，例如 `conversationName || name || '未命名对话'`。
3. 时间字段要明确来源：最新消息时间、会话更新时间、创建时间不要随手替代。
4. 状态字段不要擅自翻译成 UI 文案，除非目标类型就是文案。
5. 可选 UI 字段可以给默认值，例如未读数默认 `0`。
6. 排序依据必须来自需求语义，例如对话列表通常按最新消息或会话更新时间排序。

## UI 编写规范

1. 继续沿用现有 Ant Design、classnames/clsx 和 less 样式组织方式。
2. 组件里的布局代码保持在 `index.tsx`。
3. 业务动作保持在 `actions` 或 `flows`。
4. 样式类沿用已有命名，不为小改动重构整套结构。
5. 列表渲染应提供稳定 `key`，优先使用实体 ID。
6. `img` 头像等资源要有安全 fallback，避免空地址导致重复请求当前页面。
7. UI 展示字段尽量在转换层准备好，组件只负责展示。

## 错误处理

1. 初始化 action 允许失败时，用 `console.error` 记录并设置安全 UI 状态。
2. 用户主动触发的失败，可以用 `antd` 的 `message.error`。
3. 后端接口失败要保留后端 `message`，不要统一吞成“失败”。
4. 异步初始化不要阻塞首屏展示，例如头像可以先显示本地生成结果，再等待上传。

## 验证规范

改完至少做一项局部验证：

1. 单文件 ESLint：

```bash
./node_modules/.bin/eslint --ext .ts,.tsx --format=pretty path/to/file.tsx
```

2. TypeScript 检查：

```bash
npm run tsc
```

如果 `npm run tsc` 被仓库已有错误挡住，要记录具体文件和错误，不要误报为本次改动失败。

3. 格式和尾随空格：

```bash
git diff --check
```

4. 涉及页面交互时，启动 dev server 手工验证关键路径。

## 提交前检查清单

1. 是否读过对应 `flow.json`。
2. 入参、出参名称是否和 flow 契约一致。
3. 是否改对了层级：展示在 `index.tsx`，逻辑在 `wrapper/actions/flows`。
4. 类型是否尽量具体，避免新增无意义 `any`。
5. 可选字段是否有安全默认值。
6. `notnull: true` 字段是否没有被错误默认值掩盖。
7. API 响应格式是否按真实后端格式解析。
8. 文件上传是否使用 `FormData`，且没有手动设置 multipart `Content-Type`。
9. URL 参数是否做了 `encodeURIComponent`。
10. 状态更新是否会触发 React 重渲染。
11. WebSocket 或 `window.CHAT` 读写是否确认了初始化和清理逻辑。
12. 列表转换是否区分了业务 ID、用户对话 ID 和 IM 会话 ID。
13. 是否跑过局部 lint/tsc 或说明了为什么没跑通。
