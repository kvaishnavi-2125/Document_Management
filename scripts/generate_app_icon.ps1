Add-Type -AssemblyName System.Drawing

$root = Split-Path -Parent $PSScriptRoot
$flutterRoot = Join-Path $root "frontend_flutter"
$iconDirectory = Join-Path $flutterRoot "assets"
New-Item -ItemType Directory -Path $iconDirectory -Force | Out-Null

function New-DocVaultIcon {
    $bitmap = [System.Drawing.Bitmap]::new(
        1024,
        1024,
        [System.Drawing.Imaging.PixelFormat]::Format32bppArgb
    )
    $graphics = [System.Drawing.Graphics]::FromImage($bitmap)
    $graphics.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $graphics.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    $graphics.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality

    $backgroundBrush = [System.Drawing.Drawing2D.LinearGradientBrush]::new(
        [System.Drawing.Rectangle]::new(0, 0, 1024, 1024),
        [System.Drawing.Color]::FromArgb(79, 70, 229),
        [System.Drawing.Color]::FromArgb(37, 99, 235),
        45
    )
    $graphics.FillRectangle($backgroundBrush, 0, 0, 1024, 1024)

    $pageShadow = [System.Drawing.Drawing2D.GraphicsPath]::new()
    Add-RoundedRectangle $pageShadow 246 187 548 650 58
    $graphics.FillPath(
        [System.Drawing.SolidBrush]::new([System.Drawing.Color]::FromArgb(55, 15, 23, 72)),
        $pageShadow
    )

    $page = [System.Drawing.Drawing2D.GraphicsPath]::new()
    $page.AddPolygon(
        [System.Drawing.Point[]]@(
            [System.Drawing.Point]::new(270, 165),
            [System.Drawing.Point]::new(620, 165),
            [System.Drawing.Point]::new(755, 300),
            [System.Drawing.Point]::new(755, 810),
            [System.Drawing.Point]::new(705, 860),
            [System.Drawing.Point]::new(270, 860),
            [System.Drawing.Point]::new(220, 810),
            [System.Drawing.Point]::new(220, 215)
        )
    )
    $graphics.FillPath(
        [System.Drawing.SolidBrush]::new([System.Drawing.Color]::White),
        $page
    )

    $fold = [System.Drawing.Drawing2D.GraphicsPath]::new()
    $fold.AddLine(620, 165, 620, 300)
    $fold.AddLine(620, 300, 755, 300)
    $fold.CloseFigure()
    $graphics.FillPath(
        [System.Drawing.Drawing2D.LinearGradientBrush]::new(
            [System.Drawing.Point]::new(620, 165),
            [System.Drawing.Point]::new(755, 300),
            [System.Drawing.Color]::FromArgb(224, 231, 255),
            [System.Drawing.Color]::FromArgb(199, 210, 254)
        ),
        $fold
    )

    $linePen = [System.Drawing.Pen]::new(
        [System.Drawing.Color]::FromArgb(199, 210, 254),
        22
    )
    $linePen.StartCap = [System.Drawing.Drawing2D.LineCap]::Round
    $linePen.EndCap = [System.Drawing.Drawing2D.LineCap]::Round
    $graphics.DrawLine($linePen, 310, 390, 650, 390)
    $graphics.DrawLine($linePen, 310, 470, 590, 470)
    $graphics.DrawLine($linePen, 310, 550, 550, 550)

    $badgeBrush = [System.Drawing.Drawing2D.LinearGradientBrush]::new(
        [System.Drawing.Rectangle]::new(530, 600, 245, 245),
        [System.Drawing.Color]::FromArgb(20, 184, 166),
        [System.Drawing.Color]::FromArgb(13, 148, 136),
        45
    )
    $graphics.FillEllipse($badgeBrush, 530, 600, 245, 245)
    $checkPen = [System.Drawing.Pen]::new([System.Drawing.Color]::White, 30)
    $checkPen.StartCap = [System.Drawing.Drawing2D.LineCap]::Round
    $checkPen.EndCap = [System.Drawing.Drawing2D.LineCap]::Round
    $graphics.DrawLines(
        $checkPen,
        [System.Drawing.Point[]]@(
            [System.Drawing.Point]::new(592, 718),
            [System.Drawing.Point]::new(654, 774),
            [System.Drawing.Point]::new(722, 670)
        )
    )

    $outputPath = Join-Path $iconDirectory "docvault_icon.png"
    $bitmap.Save($outputPath, [System.Drawing.Imaging.ImageFormat]::Png)
    $checkPen.Dispose()
    $badgeBrush.Dispose()
    $linePen.Dispose()
    $fold.Dispose()
    $page.Dispose()
    $pageShadow.Dispose()
    $backgroundBrush.Dispose()
    $graphics.Dispose()
    return $bitmap
}

function Get-PngBytes {
    param([System.Drawing.Bitmap]$Source, [int]$Size)
    $resized = [System.Drawing.Bitmap]::new($Size, $Size)
    $graphics = [System.Drawing.Graphics]::FromImage($resized)
    $graphics.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $graphics.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    $graphics.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality
    $graphics.DrawImage($Source, 0, 0, $Size, $Size)
    $stream = [System.IO.MemoryStream]::new()
    $resized.Save($stream, [System.Drawing.Imaging.ImageFormat]::Png)
    $bytes = $stream.ToArray()
    $stream.Dispose()
    $graphics.Dispose()
    $resized.Dispose()
    return ,$bytes
}

$source = New-DocVaultIcon
try {
    $windowsIconPath = Join-Path $flutterRoot "windows\runner\resources\app_icon.ico"
    $sizes = @(16, 24, 32, 48, 64, 128, 256)
    $frames = @()
    foreach ($size in $sizes) {
        $frames += ,(Get-PngBytes $source $size)
    }

    $icoStream = [System.IO.MemoryStream]::new()
    $writer = [System.IO.BinaryWriter]::new($icoStream)
    $writer.Write([UInt16]0)
    $writer.Write([UInt16]1)
    $writer.Write([UInt16]$sizes.Count)
    $offset = 6 + (16 * $sizes.Count)
    for ($index = 0; $index -lt $sizes.Count; $index++) {
        $size = $sizes[$index]
        $frame = $frames[$index]
        $dimensionByte = if ($size -eq 256) { [byte]0 } else { [byte]$size }
        $writer.Write($dimensionByte)
        $writer.Write($dimensionByte)
        $writer.Write([byte]0)
        $writer.Write([byte]0)
        $writer.Write([UInt16]1)
        $writer.Write([UInt16]32)
        $writer.Write([UInt32]$frame.Length)
        $writer.Write([UInt32]$offset)
        $offset += $frame.Length
    }
    foreach ($frame in $frames) {
        $writer.Write($frame)
    }
    $writer.Flush()
    [System.IO.File]::WriteAllBytes($windowsIconPath, $icoStream.ToArray())
    $writer.Dispose()
    $icoStream.Dispose()

    $androidSizes = @{
        "mipmap-mdpi" = 48
        "mipmap-hdpi" = 72
        "mipmap-xhdpi" = 96
        "mipmap-xxhdpi" = 144
        "mipmap-xxxhdpi" = 192
    }
    foreach ($directory in $androidSizes.Keys) {
        $target = Join-Path $flutterRoot "android\app\src\main\res\$directory\ic_launcher.png"
        $png = Get-PngBytes $source $androidSizes[$directory]
        [System.IO.File]::WriteAllBytes($target, $png)
    }

    $iosDirectory = Join-Path $flutterRoot "ios\Runner\Assets.xcassets\AppIcon.appiconset"
    $contents = Get-Content (Join-Path $iosDirectory "Contents.json") -Raw | ConvertFrom-Json
    foreach ($entry in $contents.images) {
        if (-not $entry.filename) { continue }
        $baseSize = [double](($entry.size -split "x")[0])
        $scale = [double](($entry.scale -replace "x", ""))
        $size = [int][Math]::Round($baseSize * $scale)
        $target = Join-Path $iosDirectory $entry.filename
        [System.IO.File]::WriteAllBytes($target, (Get-PngBytes $source $size))
    }
}
finally {
    $source.Dispose()
}
