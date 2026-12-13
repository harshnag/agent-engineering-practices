# Vocabulary and phrase lists

Words are the weakest signal because they drift with each model release. Treat them as evidence only in clusters: three or more from these lists in a short passage, or one word repeated across a document. A formal word outside these lists is not a tell.

The lists below are tagged by era. The 2023–2024 spike words are fading: "delve" went from 0.35% of arXiv abstracts to 0.02% (ScriptGrain 2026, a single-author analysis of 2.1 million abstracts), and Geng, Dong and Poibeau (2026) report newer models abandoning "delve" and "intricate". Only 6 of the top 50 style words of 2024 and 2026 overlap. Weigh old-era words lightly in text written after mid-2025, and expect this file to go stale.

Sources: excess-vocabulary studies of PubMed and arXiv abstracts (Kobak et al. 2025, "Delving into LLM-assisted writing in biomedical publications through excess vocabulary", Science Advances 11(27); Juzek & Ward, COLING 2025), Reinhart et al. (PNAS 2025), Graphite's "AI Tells" (2026), Wikipedia's "Signs of AI writing", blader/humanizer, tropes.fyi, stop-slop, the antislop-sampler lists (Apache-2.0), and EQ-Bench's Creative Writing v3 data. Word lists were selected and rewritten, not copied.

## Tier A: the 2023–2024 spike words (GPT-4 era; fading)

Reinhart et al. measured several of these against human text in GPT-4o output: tapestry 155 times, intricate 119 times, underscore 107 times, camaraderie 162 times, amidst 100 times, palpable 95 times.

delve, tapestry, testament, underscore (verb), pivotal, intricate / intricacies, meticulous / meticulously, showcase, garner, bolster, foster / fostering, interplay, realm, multifaceted, commendable, noteworthy, invaluable, embark, beacon, enduring, vibrant, bustling, nestled, ever-evolving, landscape (abstract), navigate (figurative), unwavering, profound, resonate, elevate, harness, unleash, unlock (figurative), seamless / seamlessly, robust (figurative), leverage (verb), streamline, holistic, paramount, symphony (figurative), mosaic (figurative), crucible, cornerstone, linchpin, game-changer, cutting-edge, groundbreaking

Keep technical senses: "robust estimator", "landscape orientation", "gated by a feature flag", "leverage ratio".

## Current-model words and phrases (mid-2025 onward)

These come from Graphite's 2026 comparison of nine models against 10,000 pre-2022 web articles, Wikipedia's dated vocabulary lists, and 2026 studies of arXiv abstracts. They are more common in human text than the old spike words, so they need a cluster.

- Claude family (Opus 5): genuinely, quietly, "is straightforward", "less like a ... and more like".
- GPT family (GPT-6): practical, dependable, broader, steady, clearer, multifaceted, prioritize, echoed, universally, "not simply", "rather than relying". GPT-5 era: emphasizing, enhance, highlighting, showcasing.
- Gemini family (3.1): highly, incredibly, massive, furthermore, "whether you are".
- Across families: "matters because", "this distinction matters", "without requiring", "without sacrificing", "another dimension", "together, these", "ultimately, this".
- Academic abstracts, 2026 (weight lightly outside papers): underexplored, grounded, aligns, synthesizes, structurally, reproducible, vanishes, via, beyond.

The Graphite multipliers for these run from about 4 to over 300 times human. Graphite warns against judging any single text by individual tells.

## Tier B: common in AI text, normal in human text

crucial, key (adjective), vital, essential, significant, valuable, enhance, ensure, align with, highlight (verb), emphasize, comprehensive, dynamic, innovative, transformative, empower, facilitate, utilize, optimize, insights, journey (figurative), ecosystem (figurative), framework (figurative), paradigm, synergy, nuanced, subtle, newfound, countless, myriad, plethora, a wide array of, a diverse range of

## Stock phrases

- in today's fast-paced / digital / ever-changing world
- in the realm of
- it's important to note / it's worth noting / it bears mentioning
- plays a crucial / pivotal / key role in
- a testament to
- stands as / serves as a reminder
- a rich tapestry of
- navigating the complexities of
- the ever-evolving landscape of
- at the end of the day
- when it comes to
- in a world where
- at its core
- not only ... but also
- whether you're a X or a Y
- dive into / deep dive / let's dive in
- unlock the full potential / unleash the power of
- take X to the next level
- a game-changer for
- a double-edged sword
- only time will tell
- the future looks bright

## Magic adverbs and filler transitions

quietly, deeply, fundamentally, truly, genuinely, remarkably, incredibly, profoundly, effortlessly, seamlessly, inherently, inevitably, ultimately, arguably, notably, importantly, interestingly, crucially, essentially, basically, literally, actually (as emphasis), simply (as emphasis), really (as emphasis)

Moreover, Furthermore, Additionally, In addition, That being said, With that in mind, On the other hand (with no first hand), In essence, Ultimately

## Business and tech jargon swaps

| Instead of | Try |
|---|---|
| leverage | use |
| utilize | use |
| facilitate | help, run, let |
| navigate (challenges) | handle, deal with |
| unpack | explain |
| lean into | accept, commit to |
| double down | commit further |
| circle back | return to |
| deep dive | close look, analysis |
| move the needle | change the result |
| actionable insights | findings you can act on (or name them) |
| best-in-class / world-class | name the comparison |
| robust (figurative) | reliable, tested, name the property |
| seamless | name what doesn't break |
| empower users to | let users |
| going forward / moving forward | from now on, or cut |

## Chat residue (delete on sight)

Great question; Certainly; Of course; Absolutely; Sure thing; I'd be happy to; Happy to help; I hope this helps; I hope this clarifies; Let me know if; Feel free to; Don't hesitate to; Would you like me to; Shall I; Want me to; Is there anything else; As an AI; As a large language model; I don't have personal opinions, but; Here's a [comprehensive] overview; You're absolutely right; Good catch

Stray artifacts: `citeturn0search0`, `[oaicite:N]`, `:contentReference[oaicite:N]{index=N}`, `utm_source=chatgpt.com`, `【N†source】`

## Fiction slop

Fiction has its own list. EQ-Bench's creative-writing slop analysis and the Antislop paper (Paech et al. 2025, which measured "elara" at over 85,000 times the human rate in one model) found these heavily over-represented in model fiction.

Names, older models: Elara, Kael, Elias, Silas, Thorne, Lyra, Seraphina, Aria, Evelyn, Amelia, Clara, Lila, Lena, Lily, Liam, Ethan, Samantha, Marcus, Jaxon, Zephyr, "a young woman named..."

Names, current models (EQ-Bench Creative Writing v3, December 2026): Okonkwo, Okafor, Halloran, Priya, Wren, Lindqvist, Varga, Venn, Harker; Kaelen and Vance in Gemini-family output.

Words, current models: unhurried, flagstones, sternum, forearms, plinth, faintly, guttering; precise-sounding numbers used as texture ("eleven minutes", "four hundred years").

Phrases, current models: close enough to smell; said nothing; a long moment; like a held breath; a real one; voice dropping an octave.

Words, older models: whispered, murmured, gaze, shadows, flicker(ed/ing), echo(ed/ing), shimmering, glow, faint, scent, etched, crimson, obsidian, towering, swirling, pulsed, unease, dread, anticipation, newfound, testament, unwavering, tapestry, symphony, palpable, visceral

Phrases, older models:
- took a deep breath / taking a deep breath, steeling herself
- voice barely above a whisper / voice barely audible
- couldn't help but feel / wonder / notice
- couldn't shake the feeling that
- a shiver ran down her spine / sent a chill down
- heart pounding in her chest / heart hammered against his ribs
- the air was thick with (tension / the scent of)
- words hung in the air / silence hung heavy
- casting long shadows / the sun dipped below the horizon
- eyes wide with a mixture of fear and
- a smile playing on his lips / a grin spreading across her face
- brow furrowed in concentration
- let out a breath she didn't know she was holding
- something shifted / something akin to
- days turned into weeks
- ready to face whatever challenges lay ahead
- a renewed sense of purpose
- knew one thing for certain
- dust motes danced in the light
- mind racing with possibilities

Structural fiction tells: every scene ends on a reflective line or a lesson; characters explain their feelings in dialogue ("I feel betrayed because..."); triads of sensory detail in every paragraph; conflict resolved through a heartfelt conversation; villains who monologue their motive; the ending wraps up neatly with hope; "It was a reminder that..."
