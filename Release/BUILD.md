# 在本地重建补丁

将工程放在 StaticHanHua 工作区的 `Projects/s-p-l-i-t`，使用 Windows Steam v1.009 原版游戏。工作区需提供 Python 3.12、GDRE Tools 2.6.4、HDiffPatch 5.1.3、Noto Sans SC 可变字体，以及已安装 Pillow、fontTools 和图像工作流依赖的环境。

从 StaticHanHua 根目录运行以下命令。将 `$original` 设置为原版 EXE 的绝对路径，原版 SHA-256 见[构建清单](../Verification/font-build_manifest.json)。

```powershell
$p = (Resolve-Path 'Projects/s-p-l-i-t').Path
$gdre = (Resolve-Path 'Tools/GDRETools/v2.6.4/gdre_tools.exe').Path
$py = (Resolve-Path 'Tools/image_text/.venv-gpu/Scripts/python.exe').Path
$font = (Resolve-Path 'Tools/Fonts/NotoSC/NotoSansSC-variable.ttf').Path
& $gdre --headless "--recover=$original" "--output=$p/Analysis/recovered"
```

运行 `extract_text.py` 时指定新的 CSV 目标，以便在本地重新生成原文。在临时目录输出并核对新映射和仓库中的正式映射，随后将生成的原文 CSV 放回工程根目录。

```powershell
& $py "$p/extract_text.py" "$p/Analysis/recovered" "$p/Analysis/text-rebuild/s-p-l-i-t_text.csv"
& $py "$p/Release/prepare_textures.py"
& $py "$p/build_godot_patch.py" $original $gdre $font "$p/Analysis/image-patch-rebuilt" "$p/Analysis/rebuilt-font650"
New-Item -ItemType Directory -Force "$p/Analysis/first-release"
& 'Tools/HDiffPatch/windows64/hdiffz.exe' -c-zstd-19 $original "$p/Analysis/rebuilt-font650/split.exe" "$p/Analysis/first-release/split.hdiff"
```

从原版副本在本地生成 PCK 和 Windows EXE。发布包只包含需要原版文件才能重建的差分、安装工具和说明。正式打包依赖本地翻译工作流的发布授权记录，并使用与该记录绑定的 EXE。[打包入口](package_release.py)

回放覆盖干净安装、重复安装、已知旧补丁升级、正常卸载及损坏载荷拒绝。[回放脚本](verify_installer.py) [验收记录](../Verification/release-installer.json)
