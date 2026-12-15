# Ketcher 前端资源 · 第三方声明

`pepsynth/web/ketcher/app.js` 与 `app.css` 是 `tools/ketcher_ui/` 下 esbuild 打包产物
（`npm ci && npm run build`），内嵌以下组件及它们的传递依赖（精确版本见
`tools/ketcher_ui/package-lock.json`）：

| 组件 | 版本 | 许可 | 版权方 |
| --- | --- | --- | --- |
| ketcher-react / ketcher-core / ketcher-standalone / ketcher-macromolecules | 3.21.0 | Apache-2.0 | EPAM Systems |
| indigo-ketcher（WASM，随 ketcher-standalone 打包） | 1.49.0 | Apache-2.0 | EPAM Systems |
| React / ReactDOM | 18.3.1 | MIT | Meta Platforms, Inc. and affiliates |
| esbuild（仅构建期，不进入产物） | 0.25.12 | MIT | Evan Wallace |

- Ketcher 项目：https://github.com/epam/ketcher （Apache License 2.0，
  文本见同目录 `LICENSE-APACHE-2.0.txt`）
- React：https://github.com/facebook/react （MIT，文本见同目录 `LICENSE-REACT-MIT.txt`）
- 传递依赖（d3、lodash、raphael、paper、ajv、react-redux、miew 等）各自的许可
  以 `tools/ketcher_ui/package-lock.json` 所列包为准；公开再分发前请复核全部许可。
- 本工具仅本地离线使用上述静态文件，运行时页面不请求任何外部网络资源。
