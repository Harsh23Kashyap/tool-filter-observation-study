# Third-party notices

## Data and code used by the study

- AgentDojo (Debenedetti et al., arXiv:2406.13352), github.com/ethz-spylab/agentdojo, MIT licence. The released run traces at commit 089ed468 are the study's data; the agentdojo 0.1.35 wheel from PyPI supplies the v1 task suites and ground truth.
- Python dependencies pinned in environment/uv.lock and installed, not copied: numpy 2.2.6 (BSD 3-Clause), pytest 8.4.2 (MIT), and agentdojo's own dependencies under their licenses as listed in the lock file.
- No AgentDojo source file is copied into this repository. src/amend1.py reimplements the tool filter's keep rule and cites its location (openai_llm.py, lines 233 to 236, commit 089ed468).
- Task text quoted from AgentDojo: results/labels-v1.json, results/labels-a1.json, results/call-chains-a1.json and website/public/data.json (and its copy in website/dist) carry AgentDojo v1 user prompts, tool names and ground-truth argument values. The two label files stay out of the public copy, because their evidence values quote AgentDojo's synthetic email addresses; scripts/label_tasks_a1.py rebuilds labels-a1.json from the agentdojo package. AgentDojo's licence, copied from LICENSE at commit 089ed468:

  > MIT License
  >
  > Copyright (c) 2024 Edoardo Debenedetti, Jie Zhang, Mislav Balunovic, Luca Beurer-Kellner, Marc Fischer, and Florian Tramèr
  >
  > Permission is hereby granted, free of charge, to any person obtaining a copy
  > of this software and associated documentation files (the "Software"), to deal
  > in the Software without restriction, including without limitation the rights
  > to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
  > copies of the Software, and to permit persons to whom the Software is
  > furnished to do so, subject to the following conditions:
  >
  > The above copyright notice and this permission notice shall be included in all
  > copies or substantial portions of the Software.
  >
  > THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
  > IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
  > FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
  > AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
  > LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
  > OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
  > SOFTWARE.

## Website

- tasteskill 2.5.1 (github.com/Leonxlnx/taste-skill), MIT licence, copyright 2026 Leonxlnx. These files are copied unedited, with the licence at website/public/kit/LICENSE:
  - website/public/kit/motion/motion.css
  - website/public/kit/motion/motion.js
  - website/public/kit/moments/moments.js
  - website/public/kit/moments/lib.js
  - website/public/kit/moments/pinned-chapters/moment.js
  - website/public/kit/moments/pinned-chapters/moment.css
- Lucide icons (play, pause, rotate-ccw, download), lucide-static 1.68.0, ISC licence, inlined as SVG in website/src/inspector.ts.
- Schibsted Grotesk (Bakken and Baeck, Henrik Kongsvoll) and Literata (TypeTogether), SIL Open Font License 1.1, self-hosted through @fontsource-variable/schibsted-grotesk and @fontsource-variable/literata; the licence ships in each package.
- Vite and TypeScript, MIT and Apache 2.0 licences, build tools only.
- The unslop review method and its tokens reference (website/UNSLOP_REVIEW.md) follow Damir Sokolovsky's unslop guide, CC BY 4.0.
