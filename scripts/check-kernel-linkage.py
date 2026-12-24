"""检查 iOS Release 归档中内核的嵌入位置、加载路径及符号来源。"""

from pathlib import Path
import subprocess
import sys


def inspect(*args):
    return subprocess.check_output(["xcrun", *args], text=True)


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def check_client(binary, runpath, symbols):
    commands = inspect("otool", "-l", binary)
    require("__gopclntab" not in commands, f"{binary.name} 静态链接了 Go 运行时")
    require(f"path {runpath} (offset " in commands, f"{binary.name} 缺少 {runpath}")
    require("name @rpath/SiYuanKernel.framework/SiYuanKernel " in commands,
            f"{binary.name} 未链接共享内核")
    imports = inspect("nm", "-um", binary)
    for symbol in symbols:
        require(f" {symbol} (from SiYuanKernel)" in imports, f"{binary.name} 未从共享内核导入 {symbol}")


def check_app(app):
    kernel = app / "Frameworks/SiYuanKernel.framework/SiYuanKernel"
    require(list(app.rglob("SiYuanKernel.framework")) == [kernel.parent], "主应用应只嵌入一份共享内核")
    require("__gopclntab" in inspect("otool", "-l", kernel), "共享框架缺少 Go 运行时")
    require("APP_EXTENSION_SAFE" in inspect("otool", "-hv", kernel), "共享框架未启用扩展安全检查")
    check_client(app / "siyuan-ios", "@executable_path/Frameworks",
                 ["_MobileStartKernel", "_OBJC_CLASS_$_ORTEnv"])
    check_client(app / "PlugIns/ShorthandShare.appex/ShorthandShare", "@executable_path/../../Frameworks",
                 ["_MobileHTML2Markdown", "_MobileFilepathBase", "_MobileFilterUploadFileName", "_MobileAssetName"])
    print("主应用和分享扩展共用一份内核，链接检查通过")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("python3 scripts/check-kernel-linkage.py <siyuan-ios.app>")
    check_app(Path(sys.argv[1]))
