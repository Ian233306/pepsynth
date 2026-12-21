"""PyInstaller windowed 入口：pepsynth 桌面版（阶段一）。

打包产物 dist/pepsynth/pepsynth.exe 无控制台，只解析 --workspace / --port 两个参数；
规则与静态资源从打包目录只读读取，可写数据只进工作区（默认用户 Documents）。
"""

from __future__ import annotations

import sys

from pepsynth.desktop import run


def main() -> int:
    workspace = None
    port = 0
    args = sys.argv[1:]
    i = 0
    while i < len(args):
        if args[i] == "--workspace" and i + 1 < len(args):
            workspace = args[i + 1]
            i += 2
        elif args[i] == "--port" and i + 1 < len(args):
            try:
                port = int(args[i + 1])
            except ValueError:
                port = 0
            i += 2
        else:
            i += 1
    return run(workspace=workspace, port=port)


if __name__ == "__main__":
    sys.exit(main())
