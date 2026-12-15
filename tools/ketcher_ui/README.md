# Ketcher 绘图前端构建源码

`pepsynth/web/ketcher/app.js` 与 `app.css` 由此目录构建。运行时不需要 Node：
仓库已内置构建产物；只有升级 Ketcher / 改 React 外壳时才需重新构建。

## 组成

- `src/main.jsx`：React 18 外壳，挂载 `ketcher-react` 的 `<Editor>`，使用
  `ketcher-standalone`（离线 WASM Indigo，无服务端），通过 `onInit` 暴露
  `window.ketcher` 并派发 `pepsynth:ketcher-ready` 事件；保留
  `disableMacromoleculesEditor`（仅小分子编辑器）。
- `src/app.css`：页面布局 + `ketcher-react/dist/index.css`（由 main.jsx 引入）。
- `build.mjs`：esbuild 打包脚本（IIFE、压缩、目标 es2020），输出 `dist/app.js`、`dist/app.css`。
- 页面外壳与交互逻辑（`index.html`、`ui.js`）直接维护在 `pepsynth/web/ketcher/`，
  不经打包。

## 依赖

- Node.js >= 24.20（`ketcher-standalone` 的 engines 要求；构建用 v24.24.0 实测通过）
- npm 11.x

## 构建

```bash
cd tools/ketcher_ui
npm ci                         # 按 package-lock.json 安装（含 ketcher-react/-standalone 3.21.0、React 18.3.1、esbuild 0.25.12、events 3.3.0）
npm run build                  # 生成 dist/app.js（约 29 MB）与 dist/app.css（约 190 KB）
cp dist/app.js dist/app.css ../../pepsynth/web/ketcher/
```

说明：

- `ketcher-standalone@3.21.0` 的主入口（`dist/main.js`）已把 Indigo WASM 与 Web Worker
  以 base64 内嵌，因此静态资源只有 `app.js` + `app.css`，无需单独拷贝 wasm/worker 文件，
  也不访问外网。
- `events` 是 `ketcher-core` 在浏览器端用到的 Node 内置模块替代（esbuild 需要能从
  node_modules 解析到它）。
- 若升级 Ketcher 后 API 有变化，需同步核对 `main.jsx` 的 `Editor` 用法与 `ui.js`
  用到的方法（`getMolfile`、`setMolecule`）。
- 许可与第三方声明见 `pepsynth/web/ketcher/THIRD_PARTY_NOTICES.md`；
  `app.js`/`app.css` 为构建产物（约 30 MB）随仓库分发。
