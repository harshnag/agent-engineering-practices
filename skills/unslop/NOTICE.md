# Notice

`unslop` is an original synthesis. It adapts ideas, the pattern taxonomy, and some
examples and word lists from the sources below. The skill as a whole is covered by
the repository's MIT licence; the notices here apply to the adapted material.

- blader/humanizer v3, MIT License, Copyright (c) Siqi Chen.
  https://github.com/blader/humanizer
  Version 4.0.0 (2026-11-10) reversed humanizer's no-invention rule and now
  tells the model to add true specifics it knows. `unslop` keeps the
  no-invention rule, because an editor cannot verify what a model claims to
  know, and the fidelity check exists to catch exactly that kind of addition.
- hardikpandya/stop-slop, MIT License, Copyright (c) Hardik Pandya.
  https://github.com/hardikpandya/stop-slop
- etodanik/deslop, MIT License, Copyright (c) 2026 Danny Povolotski.
  https://github.com/etodanik/deslop
  Ideas taken: the before/after fidelity check, the bloated and
  over-compressed profiles, the overcorrection list, the question-heading
  measurement. `scripts/fidelity.py` follows the shape of its
  `scripts/check_invariants.py` (an extract step and a compare step) and starts
  from its negation and hedge word lists; no code was copied. The Graphite
  reference values in `scripts/slop_scan.py` are figures taken from its copy of
  the Graphite feature data.
- stephenturner/skill-deslop, MIT License, Copyright (c) 2026 Stephen D. Turner.
  https://github.com/stephenturner/skill-deslop
  (the scientific-writing guidance in `references/contexts.md`; rewritten)
- AminBlg/SimpleEnglish, MIT License, Copyright (c) 2026 AminBlg.
  https://github.com/AminBlg/SimpleEnglish
  Ideas taken for `references/instructions.md` and the step checks in
  `scripts/slop_scan.py`: splitting procedures from descriptions with 20- and
  25-word limits, no telegraph style, condition-first and warning-first steps,
  one name per thing, and its deterministic lint design. Its rule to rewrite
  "should" as "must" and "may" as "can" is deliberately not adopted. No
  dictionary content was copied.
- danyuchn/asd-ste100-skill, MIT License, Copyright (c) 2026 Dustin Yuchen Teng.
  https://github.com/danyuchn/asd-ste100-skill
  Ideas taken: keep the strength of every modal verb, and write agent
  instructions so a model cannot misread them. (swfsql/asd-ste100-skill is a
  copy of this project.)
- Dodaios/ste80-humanizer, MIT License, Copyright (c) 2026 Dodaios.
  https://github.com/Dodaios/ste80-humanizer
  Idea taken: treat the STE length limits as soft ceilings.
- ASD-STE100 Simplified Technical English, Issue 9 (2025), (c) ASD. Rules are
  paraphrased. No text, dictionary entries, word lists or examples are
  reproduced, because the standard forbids reproduction "in whole or in part"
  without written authority from ASD. ASD-STE100 is a trademark of ASD; this
  project is not affiliated with or endorsed by ASD. The standard is free from
  https://www.asd-ste100.org.
- RFC 2119 (Bradner, 1997) and RFC 8174 (Leiba, 2017), BCP 14; ISO/IEC
  Directives Part 2 (verbal forms); EARS, Mavin, Wilkinson, Harwood and Novak,
  IEEE RE 2009; INCOSE Guide to Writing Requirements v4 (2023). Cited and
  paraphrased.
- Shubert, Spyridakis, Holmback and Coney (1995), Journal of Technical Writing
  and Communication; Chervak, Drury and Ouellette (1996); O'Brien (2003), EAMT;
  Marzouk and Hansen-Schirra (2019), Machine Translation 33; Kuhn (2014),
  Computational Linguistics 40(1). Findings cited.
- Wikipedia: Signs of AI writing, WikiProject AI Cleanup, CC BY-SA 4.0.
  https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing
  (ideas, pattern names and era dating; descriptions rewritten)
- tropes.fyi by Ossama Chaib (ossama.is), CC BY 4.0. https://tropes.fyi
  (pattern names referenced; descriptions rewritten)
- sam-paech/antislop-sampler, Apache License 2.0.
  https://github.com/sam-paech/antislop-sampler
  Licence text: https://www.apache.org/licenses/LICENSE-2.0. Word and phrase
  lists in `references/vocabulary.md` and `scripts/slop_scan.py` were selected
  from these lists and modified.
- EQ-Bench Creative Writing v3 leaderboard data, https://eqbench.com. No licence
  is stated for the data, so the fiction lists cite it as a source and were
  selected and rewritten rather than copied.
- Graphite, "AI Tells" (Druck, Paredes & Smith, 2026) and its Opus 5.5 update.
  https://graphite.io/research/ai-tells. Figures cited, no data copied; the
  page states no licence for the dataset.
- Reinhart et al., "Do LLMs write like humans? Variation in grammatical and
  rhetorical styles", PNAS 122 (2025) e2422455122. Findings cited only
  (CC BY-NC-ND 4.0).
- Clark, Martin & Mahowald (2026), "Why is AI-generated language so hard to
  understand?", arXiv:2610.29162. Findings cited.
- Terčon & Dobrovoljc (2025), "Linguistic Characteristics of AI-Generated Text:
  A Survey", arXiv:2510.05136. Findings cited.
- Paech et al. (2025), "Antislop", arXiv:2510.15061. Figures cited.
- Russell et al. (2025), arXiv:2501.15654, on how well frequent LLM users
  detect AI-generated text.
- Research Integrity and Peer Review (Springer, 2026), a study of AI editing
  of 1,501 dental abstracts.
  https://link.springer.com/article/10.1186/s41073-026-00269-0. Figures cited.
- Kobak et al. (2025), "Delving into LLM-assisted writing in biomedical
  publications through excess vocabulary", Science Advances 11(27).
- Juzek & Ward (2025), "Why Does ChatGPT 'Delve' So Much?", COLING 2025,
  ACL Anthology 2025.coling-main.426.
- Geng, Dong & Poibeau (2026), arXiv:2603.25638, on vocabulary shifts in arXiv
  titles and abstracts. Findings cited.
- ScriptGrain (2026), https://scriptgrain.com/research/the-ai-tells-moved,
  a single-author, not peer-reviewed analysis of 2.1 million arXiv abstracts.
  Figures cited, marked as secondary.
- Anthropic, "Prompting Claude Fable 5.1" (the "mannered prose" pattern);
  paraphrased.
- potapov.dev, "Detecting AI Slop: A Code Review Checklist"; dabit3/deslop;
  CodeRabbit's analysis of AI-authored pull requests.

## MIT License (blader/humanizer, hardikpandya/stop-slop, etodanik/deslop, stephenturner/skill-deslop, AminBlg/SimpleEnglish, danyuchn/asd-ste100-skill, Dodaios/ste80-humanizer)

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
