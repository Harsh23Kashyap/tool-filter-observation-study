# Building the public viewer

From the website directory, run `npm ci`, `npm run build`, and `npm run check`.
Use `npm run preview` to open the built viewer locally.

The default build uses the committed, saved projection. The check verifies the
listed viewer inputs against the publication inventory. It does not rerun the
research or validate the original private inputs.

To regenerate and validate the research projection, supply the original inputs
described in the project documentation, then run `npm run build:research` and
`npm run check:research`. Those commands retain the original input checks and
may require the original local environment. After an intentional new public
release, update the viewer inventory to match the reviewed source files.

The current public copy is inventoried in `RELEASE_FILES.sha256` at the repository root.
The older `MANIFEST.sha256`, where present, remains a historical package record.
