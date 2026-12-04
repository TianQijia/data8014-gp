param(
    [string]$Source = (Join-Path $PSScriptRoot 'topic-46b-revised.pptx'),
    [string]$Output = ''
)

# PowerPoint's PDF export shows the first GIF frame. Replace each known embedded
# animation with its completed frame in a temporary package before exporting.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem

if (-not [IO.Path]::IsPathRooted($Source)) { $Source = Join-Path (Get-Location).Path $Source }
if ($Output -and -not [IO.Path]::IsPathRooted($Output)) { $Output = Join-Path (Get-Location).Path $Output }
$sourcePath = [IO.Path]::GetFullPath($Source)
if (-not $Output) { $Output = [IO.Path]::ChangeExtension($sourcePath, '.pdf') }
$outputPath = [IO.Path]::GetFullPath($Output)
if (-not [IO.File]::Exists($sourcePath)) { throw "Source presentation not found: $sourcePath" }
if ([IO.Path]::GetExtension($outputPath) -ine '.pdf') { throw 'Output must have a .pdf extension.' }
if ($sourcePath -eq $outputPath) { throw 'Source and output must be different files.' }
$outputDir = [IO.Path]::GetDirectoryName($outputPath)
if (-not [IO.Directory]::Exists($outputDir)) { throw "Output directory not found: $outputDir" }

$assetsDir = Join-Path $PSScriptRoot 'assets\animations'
$stills = @{}
foreach ($name in @('rtc', 'tcr', 'q1_setup', 'q3_edit')) {
    $gif = Join-Path $assetsDir "anim_${name}_once.gif"
    $png = Join-Path $assetsDir "anim_${name}_once_final.png"
    if (-not [IO.File]::Exists($gif) -or -not [IO.File]::Exists($png)) {
        throw "Missing animation or completed still for '$name' in $assetsDir"
    }
    $hash = (Get-FileHash -LiteralPath $gif -Algorithm SHA256).Hash
    if ($stills.ContainsKey($hash)) { throw "Duplicate animation asset hash: $gif" }
    $stills[$hash] = $png
}

$tempDir = Join-Path ([IO.Path]::GetTempPath()) ('presentation-export-' + [guid]::NewGuid().ToString('N'))
$tempPdf = Join-Path $outputDir ('.presentation-export-' + [guid]::NewGuid().ToString('N') + '.pdf')
$presentation = $null
$app = $null
$zip = $null
try {
    [void][IO.Directory]::CreateDirectory($tempDir)
    $tempDeck = Join-Path $tempDir 'export.pptx'
    [IO.File]::Copy($sourcePath, $tempDeck)
    $zip = [IO.Compression.ZipFile]::Open($tempDeck, [IO.Compression.ZipArchiveMode]::Update)
    $gifEntries = @($zip.Entries | Where-Object { $_.FullName -match '\.gif$' })
    if ($gifEntries.Count -eq 0) { throw 'No embedded GIFs found; check the source presentation.' }
    $replacements = @{}
    $matchedHashes = @{}
    foreach ($entry in $gifEntries) {
        $stream = $entry.Open()
        $sha = [Security.Cryptography.SHA256]::Create()
        try { $hash = ([BitConverter]::ToString($sha.ComputeHash($stream))).Replace('-', '') }
        finally { $sha.Dispose(); $stream.Dispose() }
        if (-not $stills.ContainsKey($hash)) { throw "Unrecognized embedded GIF: $($entry.FullName) (SHA-256 $hash)" }
        $newName = $entry.FullName + '.static.png'
        if ($null -ne $zip.GetEntry($newName)) { throw "Temporary image path already exists: $newName" }
        $newEntry = $zip.CreateEntry($newName)
        $write = $newEntry.Open()
        try {
            $read = [IO.File]::OpenRead($stills[$hash])
            try { $read.CopyTo($write) } finally { $read.Dispose() }
        } finally { $write.Dispose() }
        $replacements[$entry.FullName] = 0
        $matchedHashes[$hash] = $true
    }
    if ($matchedHashes.Count -ne $stills.Count) { throw 'The presentation does not contain all four expected animations.' }

    # Resolve relationship targets against their source part, without relying on
    # PowerPoint's internal media numbering. Leave shape XML and layering intact.
    foreach ($relEntry in @($zip.Entries | Where-Object { $_.FullName -match '(^|/)_rels/[^/]+\.rels$' })) {
        if ($relEntry.FullName -eq '_rels/.rels') { $basePath = '' }
        elseif ($relEntry.FullName -match '^(.*)/_rels/[^/]+\.rels$') { $basePath = $Matches[1] + '/' }
        else { throw "Unexpected relationships path: $($relEntry.FullName)" }
        $stream = $relEntry.Open()
        $xml = New-Object System.Xml.XmlDocument
        $xml.PreserveWhitespace = $true
        try { $xml.Load($stream) } finally { $stream.Dispose() }
        $changed = $false
        foreach ($rel in $xml.DocumentElement.ChildNodes) {
            if ($rel.LocalName -ne 'Relationship' -or $rel.GetAttribute('TargetMode') -eq 'External') { continue }
            $target = $rel.GetAttribute('Target')
            $baseUri = New-Object System.Uri ("http://package/" + $basePath)
            $resolved = New-Object System.Uri ($baseUri, $target)
            $part = [Uri]::UnescapeDataString($resolved.AbsolutePath.TrimStart('/'))
            if ($replacements.ContainsKey($part)) {
                if ($rel.GetAttribute('Type') -ne 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/image' -or $target -match '[?#]') {
                    throw "Unsupported GIF relationship in $($relEntry.FullName): $target"
                }
                $rel.SetAttribute('Target', $target + '.static.png')
                $replacements[$part]++
                $changed = $true
            }
        }
        if ($changed) {
            $stream = $relEntry.Open()
            try { $stream.SetLength(0); $xml.Save($stream) } finally { $stream.Dispose() }
        }
    }
    foreach ($part in @($replacements.Keys)) {
        if ($replacements[$part] -eq 0) { throw "Embedded GIF has no image relationship: $part" }
    }
    $typesEntry = $zip.GetEntry('[Content_Types].xml')
    if ($null -eq $typesEntry) { throw 'Presentation has no content types manifest.' }
    $stream = $typesEntry.Open()
    $types = New-Object System.Xml.XmlDocument
    $types.PreserveWhitespace = $true
    try { $types.Load($stream) } finally { $stream.Dispose() }
    $pngDefault = @($types.DocumentElement.ChildNodes | Where-Object { $_.LocalName -eq 'Default' -and $_.GetAttribute('Extension') -eq 'png' })
    if ($pngDefault.Count -gt 1 -or ($pngDefault.Count -eq 1 -and $pngDefault[0].GetAttribute('ContentType') -ne 'image/png')) {
        throw 'Unexpected PNG content type in presentation.'
    }
    if ($pngDefault.Count -eq 0) {
        $node = $types.CreateElement('Default', $types.DocumentElement.NamespaceURI)
        $node.SetAttribute('Extension', 'png')
        $node.SetAttribute('ContentType', 'image/png')
        [void]$types.DocumentElement.AppendChild($node)
        $stream = $typesEntry.Open()
        try { $stream.SetLength(0); $types.Save($stream) } finally { $stream.Dispose() }
    }
    # Slide 5 uses successive native exits and relative motion paths. Resolve
    # their completed state on the temporary copy before PowerPoint exports.
    $slideEntry = $zip.GetEntry('ppt/slides/slide5.xml')
    $presentationEntry = $zip.GetEntry('ppt/presentation.xml')
    if ($null -eq $slideEntry -or $null -eq $presentationEntry) { throw 'Missing slide 5 or presentation properties.' }
    $slide = New-Object System.Xml.XmlDocument
    $slide.PreserveWhitespace = $true
    $stream = $slideEntry.Open()
    try { $slide.Load($stream) } finally { $stream.Dispose() }
    $properties = New-Object System.Xml.XmlDocument
    $stream = $presentationEntry.Open()
    try { $properties.Load($stream) } finally { $stream.Dispose() }
    $ns = New-Object System.Xml.XmlNamespaceManager($slide.NameTable)
    $ns.AddNamespace('p', 'http://schemas.openxmlformats.org/presentationml/2006/main')
    $ns.AddNamespace('a', 'http://schemas.openxmlformats.org/drawingml/2006/main')
    $size = $properties.GetElementsByTagName('sldSz', 'http://schemas.openxmlformats.org/presentationml/2006/main')
    if ($size.Count -ne 1) { throw 'Missing presentation dimensions.' }
    $width = [double]$size[0].GetAttribute('cx')
    $height = [double]$size[0].GetAttribute('cy')
    $timing = $slide.SelectSingleNode('/p:sld/p:timing', $ns)
    if ($null -eq $timing) { throw 'Slide 5 has no animation timing.' }
    $visibility = @{}
    foreach ($set in $timing.SelectNodes('.//p:set', $ns)) {
        $target = $set.SelectSingleNode('./p:cBhvr/p:tgtEl/p:spTgt', $ns)
        $attr = $set.SelectSingleNode('./p:cBhvr/p:attrNameLst/p:attrName', $ns)
        $value = $set.SelectSingleNode('./p:to/p:strVal', $ns)
        if ($null -eq $target -or $null -eq $attr -or $attr.InnerText -ne 'style.visibility' -or
            $null -eq $value -or $value.GetAttribute('val') -notin @('visible', 'hidden')) {
            throw 'Unsupported slide 5 visibility animation.'
        }
        $visibility[$target.GetAttribute('spid')] = $value.GetAttribute('val')
    }
    $culture = [Globalization.CultureInfo]::InvariantCulture
    $number = '([+-]?(?:\d+(?:\.\d*)?|\.\d+))'
    foreach ($motion in $timing.SelectNodes('.//p:animMotion', $ns)) {
        $path = $motion.GetAttribute('path')
        if ($motion.GetAttribute('origin') -ne 'layout' -or $motion.GetAttribute('pathEditMode') -ne 'relative' -or
            $path -notmatch "^M\s+0\s+0\s+L\s+$number\s+$number\s+E\s*$") {
            throw "Unsupported slide 5 motion path: $path"
        }
        $dx = [double]::Parse($Matches[1], $culture) * $width
        $dy = [double]::Parse($Matches[2], $culture) * $height
        $target = $motion.SelectSingleNode('./p:cBhvr/p:tgtEl/p:spTgt', $ns)
        if ($null -eq $target) { throw 'Motion has no shape target.' }
        $id = $target.GetAttribute('spid')
        $shapeId = $slide.SelectSingleNode("//p:cNvPr[@id='$id']", $ns)
        if ($null -eq $shapeId) { throw "Motion target $id is missing." }
        $shape = $shapeId.ParentNode.ParentNode
        $offset = $shape.SelectSingleNode('./p:spPr/a:xfrm/a:off | ./p:grpSpPr/a:xfrm/a:off', $ns)
        if ($null -eq $offset) { throw "Motion target $id has no supported offset." }
        $offset.SetAttribute('x', [string][long][Math]::Round([double]$offset.GetAttribute('x') + $dx))
        $offset.SetAttribute('y', [string][long][Math]::Round([double]$offset.GetAttribute('y') + $dy))
    }
    foreach ($id in $visibility.Keys) {
        if ($visibility[$id] -eq 'hidden') {
            $shapeId = $slide.SelectSingleNode("//p:cNvPr[@id='$id']", $ns)
            if ($null -eq $shapeId) { throw "Visibility target $id is missing." }
            $shape = $shapeId.ParentNode.ParentNode
            [void]$shape.ParentNode.RemoveChild($shape)
        }
    }
    [void]$timing.ParentNode.RemoveChild($timing)
    $stream = $slideEntry.Open()
    try { $stream.SetLength(0); $slide.Save($stream) } finally { $stream.Dispose() }
    $zip.Dispose()
    $zip = $null

    # Open only the temporary copy, without a presentation window. Never close
    # other presentations or quit a PowerPoint instance the user may be using.
    $app = New-Object -ComObject PowerPoint.Application
    $presentation = $app.Presentations.Open($tempDeck, $true, $false, $false)
    $presentation.SaveAs($tempPdf, 32)
    if (-not [IO.File]::Exists($tempPdf) -or (Get-Item -LiteralPath $tempPdf).Length -eq 0) {
        throw 'PowerPoint did not produce a PDF.'
    }
    $presentation.Close()
    [void][Runtime.InteropServices.Marshal]::ReleaseComObject($presentation)
    $presentation = $null
    if ([IO.File]::Exists($outputPath)) {
        $backupPdf = $tempPdf + '.backup'
        [IO.File]::Replace($tempPdf, $outputPath, $backupPdf)
        [IO.File]::Delete($backupPdf)
    } else {
        [IO.File]::Move($tempPdf, $outputPath)
    }
    Write-Host "Exported: $outputPath"
}
finally {
    if ($null -ne $zip) { $zip.Dispose() }
    if ($null -ne $presentation) {
        try { $presentation.Close() } finally { [void][Runtime.InteropServices.Marshal]::ReleaseComObject($presentation) }
    }
    if ($null -ne $app) { [void][Runtime.InteropServices.Marshal]::ReleaseComObject($app) }
    if ([IO.File]::Exists($tempPdf)) { [IO.File]::Delete($tempPdf) }
    if ([IO.Directory]::Exists($tempDir)) { [IO.Directory]::Delete($tempDir, $true) }
}
