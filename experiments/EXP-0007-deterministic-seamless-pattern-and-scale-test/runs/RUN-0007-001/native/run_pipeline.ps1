$ErrorActionPreference = "Stop"

$runDirectory = Split-Path -Parent (Split-Path -Parent $PSCommandPath)
$generator = Join-Path $runDirectory "native/generate_pattern.py"
$verifier = Join-Path $runDirectory "native/verify_pattern.py"

python $generator
python $verifier
