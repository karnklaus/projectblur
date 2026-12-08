$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot
$modelDirectory = Join-Path $projectRoot "models\opencv\sface"
$modelPath = Join-Path $modelDirectory "face_recognition_sface_2021dec.onnx"
$modelUrl = "https://github.com/opencv/opencv_zoo/raw/refs/heads/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx"
$expectedSha256 = "0BA9FBFA01B5270C96627C4EF784DA859931E02F04419C829E83484087C34E79"

New-Item -ItemType Directory -Force -Path $modelDirectory | Out-Null

if (-not (Test-Path -LiteralPath $modelPath)) {
    Invoke-WebRequest -Uri $modelUrl -OutFile $modelPath
}

$actualSha256 = (Get-FileHash -Algorithm SHA256 -LiteralPath $modelPath).Hash
if ($actualSha256 -ne $expectedSha256) {
    throw "SFace model hash mismatch at $modelPath. Expected $expectedSha256 but found $actualSha256."
}

Write-Host "SFace model verified at: $modelPath"
