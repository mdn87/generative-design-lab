$runRoot = Split-Path -Parent $PSScriptRoot
$outputRoot = Join-Path $runRoot 'output'

magick -define png:exclude-chunks=date,time `
  (Join-Path $outputRoot 'service-health.svg') `
  (Join-Path $outputRoot 'service-health-preview.png')
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

magick -define png:exclude-chunks=date,time `
  (Join-Path $outputRoot 'coordinated-response.svg') `
  (Join-Path $outputRoot 'coordinated-response-preview.png')
exit $LASTEXITCODE
