## 概述

* 报告问题/咨询讨论请到 [SiYuan issues](https://github.com/siyuan-note/siyuan/issues)
* 欢迎参与代码贡献

## 搭建步骤

1. 参考[思源笔记开发指南](https://github.com/siyuan-note/siyuan/blob/master/.github/CONTRIBUTING.zh-CN.md)编译内核
2. 拷贝资源文件到 app 目录中
   * appearance
   * guide
   * stage
   * changelogs

## 检查 iOS 归档

主应用和闪念速记分享扩展从主应用的 `Frameworks` 目录加载同一份 `SiYuanKernel.framework`。只有这个框架链接 gomobile 静态库和 ONNX Runtime。两个客户端保留 `import Iosk` 获取接口声明，编译时禁用对 Iosk 的自动链接。

归档后运行以下命令，确认内核只嵌入一次，主应用和扩展都能通过各自的加载路径找到所需接口。

```sh
python3 scripts/check-kernel-linkage.py "SiYuan.xcarchive/Products/Applications/siyuan-ios.app"
```
