# 系统图像解码器将网站截图转换为 FlashBox PNG。
param([Parameter(Mandatory=$true)][string]$SourcePath,[Parameter(Mandatory=$true)][string]$TargetPath)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
$image=[System.Drawing.Image]::FromFile($SourcePath)
try { $image.Save($TargetPath,[System.Drawing.Imaging.ImageFormat]::Png) }
finally { $image.Dispose() }

