# Artifact Storage

## Commit directly when

- the file is small enough for normal Git use
- licensing and confidentiality permit storage
- the artifact is important for understanding the conclusion
- the repository remains practical to clone

Good candidates include JSON packets, prompts, logs, small screenshots, contact sheets, and compressed representative outputs.

Experiment image and video binaries are ignored by default to prevent an accidental `git add -A` from committing local-only or uncleared evidence. After provenance, rights, and the immutable hash are recorded, add a cleared binary deliberately with `git add -f <path>` or store it through the selected external evidence path.

## Use Git LFS or external storage when

- video, model checkpoints, layered production files, or high-resolution source assets are large
- the evidence contains licensed or private material that should not live in the repository
- the source system already owns the durable artifact

Record an immutable manifest with:

- repository-relative logical name
- external location or source record identifier
- media type
- byte size
- SHA-256 hash
- capture or export date
- access note
- redaction state

## Never commit

- API keys, session cookies, tokens, or credential-bearing URLs
- client-confidential assets without explicit approval
- model checkpoints whose license prohibits redistribution
- caches that can be regenerated
- duplicate large outputs that add no evaluation evidence

## Evidence minimum

A conclusion must remain understandable even when a large binary is unavailable. Preserve thumbnails, measurements, observations, hashes, and enough provenance to locate the original artifact.
