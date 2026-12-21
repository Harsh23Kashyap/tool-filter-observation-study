# Rebuilding the saved-result website

The deployed static site reads its own redacted data.json. Viewing it needs neither private records nor a model service.

The source release excludes the original task-label file because its evidence text contains synthetic addresses. It also replaces workstation paths in some protocol and result records. Those publication copies are not the original sealed inputs.

For a full projection rebuild, set TOOL_FILTER_INPUTS_DIR to an authorized copy of the original package root. ORIGINAL_INPUTS.json names each required original and records its original digest plus the publication-copy digest, or null for a withheld file. The resolver checks both copies, then reads the exact original bytes. It does not accept publication bytes as a substitute for an original digest. Other inputs continue to be read directly from this source tree and checked by the governing validation records.

From website/: npm ci, then TOOL_FILTER_INPUTS_DIR=<original-package-root> npm run build and TOOL_FILTER_INPUTS_DIR=<original-package-root> npm run check. A release without those exact originals cannot claim a full projection rebuild. npm run preview serves the existing static build only after one has been built or supplied.

The original label file can be regenerated from the pinned AgentDojo inputs using the package labeler, but a regeneration is acceptable here only if its bytes match the recorded original digest. No episode generation or model call is part of the website build.

Original execution seals and validation records are not rewritten. Path-redacted documents retain their provenance pairs; original-input access is an explicit local build dependency, not part of the static deployment.
