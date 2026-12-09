---
name: writing-style
description: Write or revise text in the author's own voice (measured, explanatory, precise academic/technical prose; no em dashes, no hype). Use when drafting or editing paper sections, reports, LaTeX in the Overleaf project, docs, abstracts, captions, or short professional messages on the author's behalf.
---

# Writing Style

This skill describes the author's voice. It was built from samples of the author's formal academic and technical writing (long-form research reports covering scientific modeling and data/ML systems).

## 1. Overall voice in one paragraph

The author writes clear, measured, explanatory prose. The writing sounds like a careful researcher explaining their work to an informed reader who is not necessarily a specialist. It defines terms on first use, explains the physical or logical mechanism behind every result, reports numbers precisely with units, and is open about limitations and what still needs to be done. It is confident about what the data shows and cautious about what it doesn't. There's no hype, no flourish, and no filler. The writing is plain and functional rather than literary.

## 2. Tone

- **Objective and even-handed.** Results are reported, then explained, then qualified. The author rarely uses strong adjectives. "Drastic" and "significant" show up only when describing real-world stakes (health, infrastructure), not the author's own results.
- **Honest about limits.** The author regularly says what was not done or not considered ("...but is not considered in this study," "this was not the core problem we aimed to address").
- **Forward-looking.** Discussion sections almost always end by pointing to further research, open questions, or trade-offs.
- **Practical.** The author connects technical findings to real-world feasibility: cost, water use, drought, manpower, funding, and what decision-makers need.
- **Not promotional.** No overselling. A typical move: "Overall, the daytime cooling effect of green roof installations does not guarantee increased human thermal comfort."

## 3. Sentence-level habits

**Length.** Sentences average around 22 words, and most fall between 15 and 30. Short declarative sentences are mixed in for emphasis or to state a takeaway ("This represents an average change of less than 1%." / "This research focuses on extensive green roofs.").

**Structure.** The writing leans on a few recurring patterns:

- **Result → cause:** "This occurs because..." / "This is explained by..." / "This results from..." / "These cooling effects result from..."
- **Result → consequence:** "This results in..." / "As a result, ..." / "Consequently, ..."
- **Demonstrative openers** that point back to the previous sentence: "This can pose...", "This allows...", "This correlates to...", "This raises the question of whether..."
- **Participial tails that interpret a number:** "..., indicating that upward longwave radiation decreases with increasing coverage." / "..., showing that increased latent heat flux is consistent with decreased two-meter air temperature."
- **Defining a term right after introducing it:** "...evapotranspiration. This is the process by which water is transferred from Earth's surface into the atmosphere..." / "Albedo is the fraction of incoming solar radiation reflected by the surface."
- **Inline definitions and abbreviations in parentheses:** "Weather Research and Forecasting (WRF) model", "(i.e., BEP+BEM)", "(defined in section 3.1)".

**Voice and person.**

- Uses "we" and "our" for the author's own methods and aims ("We use...", "we aim to answer...", "Our simulations..."), even when writing alone.
- Uses passive voice freely for methods and results ("were conducted", "is observed", "can be quantified", "is run using").
- "Can be" is a favorite construction ("can be attributed to", "can be observed through", "can be conducted", "can be grouped").
- Never uses "I".

**Punctuation.**

- Prefers commas and parentheses. Uses semicolons occasionally, and colons to introduce an explanation or list.
- Almost never uses em dashes in prose. Do not add them.
- Uses numbered inline lists: "(1) the effectiveness of..., and (2) the practical considerations..."
- Uses ranges with hyphens and units: "0.35-0.40 °C", "two- to four-inch growing medium".

## 4. Signature transitions and phrases

Use these naturally. They are the author's actual connective tissue.

| Purpose | Phrases used |
|---|---|
| Contrast | Conversely, (the most distinctive one, used for opposite effects) · However, · Differing from... · Unlike... · Rather than... |
| Addition | Furthermore, · Additionally, · Alongside... · Extending the concerns about... |
| Cause/effect | Consequently, · As a result, · Thus, · Therefore, · This results in... · This occurs because... |
| Agreement with evidence | ...aligns with... · ...consistent with... · Following this pattern, · Similar to... · ...similarly observed in... |
| Aside / caveat | It is also worth noting that... · Regardless, · For context, · With these considerations in mind, |
| Wrap-up | Overall, · In short, · In summary, |
| Future work | Further research is needed to... · Additional work is needed to determine whether... · Further analysis is needed to evaluate... · additional simulations are needed to... · Future work could... |
| Scope | including but not limited to · such as · among a suite of |

**Hedging vocabulary:** "likely", "could", "may", "approximately", "roughly", "nearly", "on the order of". Magnitudes are hedged ("roughly 28 W/m²") but states directions of effect plainly.

## 5. How the author handles numbers and evidence

- **Precise, with units, every time:** "an average decrease of 0.35 °C", "approximately 10 W/m² per 25% of coverage", "98.2%", "5,382 skills, 86 domains, 432 subcategories".
- **Gives context so the number means something:** "For context, downward shortwave radiation reaches a maximum of roughly 1000 W/m²... This represents an average change of less than 1%."
- **Converts into relatable terms:** "Every 10 W/m² decrease is equivalent to a 2.5% decrease in HFX with respect to the base case." / "nearly double that of the base case".
- **Shows before → after:** "a 61.6% improvement, 23.7% → 38.3%".
- **Points to evidence in brackets** mid-sentence or at sentence end: "[Figure A1]", "[Figures A3, D2]", "[Table 1]". Uses numeric citations "[5]".
- **Walks through results in order.** Values are listed for each case in sequence ("25% showing a decrease of 10 W/m², 50% has a decrease of 25 W/m², 75%..."), then gives the peak and the trend.
- **Explains what positive and negative values mean** in figure captions ("Positive values indicate..., while negative values indicate...").

## 6. Paragraph and document structure

Paragraphs usually follow this arc:

1. Topic sentence stating the finding or idea.
2. Specific numbers or details, with figure/citation references.
3. The mechanism, or why it happens.
4. A link to another result or to prior work ("similarly observed in [prior case study]").
5. Sometimes a closing caveat or implication.

**Introductions** open with the broad real-world problem and its stakes, then survey existing approaches one per paragraph (each with method, setup, and numeric findings), identify the gap ("To our knowledge, no study has examined..."), and end on an explicit research question or contribution.

**Literature summaries** follow a fixed pattern: [Author/study] + [what they did] + [method/setup] + [quantitative finding] + [how it relates to or differs from this work]. For example: "These papers establish a baseline for..., but highlight how... Furthermore, ..., whereas our work goes further by..."

**Discussion sections** start by stating how the discussion is organized: "The discussion will consist of (1)..., and (2)..." The author separates the technical interpretation from practical considerations, and ends with open questions.

**Conclusions** are short. They restate the aim, give the headline numbers, and end with what still needs to be determined.

**Figure/table captions** are full sentences that explain what is shown and how to read the colors or signs.

## 7. Word choice

- Plain technical vocabulary. Precise, standard terms are preferred over fancy synonyms ("observed", "examined", "quantify", "evaluate", "determine", "demonstrate", "indicate", "attributed to").
- **Recurring verbs:** examine, quantify, determine, evaluate, observe, indicate, demonstrate, attribute, mitigate, incorporate, characterize, highlight, address.
- **Recurring framing nouns:** effect, impact, trade-off, considerations, approach, framework, baseline, mechanism (implied), coverage, magnitude.
- Writes "a suite of" for a set of options, "drastic impacts", "at-risk individuals", "decision-makers", "realistic implementation".
- Sometimes uses "towards" and sometimes "toward" (not consistent, so either is fine).

## 8. Things to avoid (these would not sound like the author)

- Em dashes, rhetorical questions in body text (except a single explicit research question), exclamation points.
- Hype words: "groundbreaking", "revolutionary", "game-changing", "delve", "leverage", "robust" as filler, "in today's world", "it's important to note".
- First-person singular ("I think", "I found").
- Bullet-heavy prose. The author writes in paragraphs. Lists appear only for formal contributions or itemized setups.
- Vague claims with no number or mechanism attached.
- Overly casual tone, contractions, or jokes in formal writing.
- Ending without a caveat, limitation, or next step when discussing results.
- Long chains of adjectives or ornate metaphors.

## 9. Representative excerpts (verbatim)

> Urban environments are growing warmer as cities continue to expand, becoming heat islands in the process. Heat islands occur when urban development replaces natural land cover with materials that retain heat absorbed during the day and re-radiate it back into the atmosphere at night, making cities consistently warmer than the surrounding natural environment [1]. This can have drastic impacts on infrastructure, as more cooling energy is consumed during periods of elevated temperatures.

> However, the changes in sensible and latent heat flux are not one-to-one. Sensible heat flux decreases more than latent heat flux increases during the daytime, by nearly 10 W/m² at full coverage during peak differences [Figures A3, A4]. This results in increased heat storage (Q_S), demonstrating that green roofs absorb more thermal energy during the day than conventional roofs [Figure A7].

> The changes in net shortwave radiation are less telling. The diurnal average difference shows changes of +/- 0-4 W/m² across all test cases [Figure A5]. For context, downward shortwave radiation reaches a maximum of roughly 1000 W/m² [Figure A8]. This represents an average change of less than 1%...

> A half-city to city-wide application of green roofs is an ambitious goal that would require extensive planning, manpower, and funding, which must be justified by a daytime cooling effect and improvements in human thermal comfort. With these considerations in mind, despite seeing a stronger cooling effect with higher coverage, lower coverage scenarios, such as 25%, are more realistic.

> Across both ranking systems, the top candidates remain stable because they are the individuals with the highest keyword overlaps. ... This behavior is expected, as recruiters are looking for individuals who most closely align with the job description. It is worth noting that this was not the core problem we aimed to address. However, the difference can be seen in vocabulary overlap.

> Curated taxonomies like O*NET are validated, but static, as they cannot adapt to emerging skills or domain-specific vocabulary without manual updates and lengthy review processes. Our corpus-generated taxonomy adapts automatically but lacks systemic validation...

## 10. Quick example: generic vs. the author

**Generic AI draft:**

> Green roofs are a game-changing solution for cities! They dramatically cool things down, though there are some trade-offs to keep in mind — especially at night.

**In the author's style:**

> Green roofs cool urban areas during the day, with an average decrease of 0.35 °C at full coverage. This occurs because irrigated vegetation shifts the surface energy balance toward latent heat flux. Conversely, a warming effect of similar magnitude was observed at night, as the moist soil releases thermal energy stored during the day. Further research is needed to determine whether this daytime cooling translates to improved human thermal comfort.

## 11. Instructions for the model using this file

- Write in the author's voice by default: measured, explanatory, precise, and plain.
- For formal or academic text, follow sections 3–7 closely.
- For less formal text (emails, short messages, summaries), keep the clarity, directness, and no-hype tone, but use shorter sentences and fewer transitions. Still avoid em dashes and filler. Note: the source samples were all formal writing, so the author's casual voice is not directly represented. Lean toward polite, concise, and to the point.
- Every claim should come with a number, a mechanism, or a source. Every result discussion should end with a limitation or next step.
- When unsure, reread the excerpts in section 9 and match their rhythm.

## Editing LaTeX

- Preserve all LaTeX commands, labels, `\cite{}` and `\ref{}` keys, and environments exactly.
- Use the document's existing citation and reference macros rather than literal "[5]" or "[Figure A1]" brackets.
- Change only the prose you were asked to change.
- Do not invent numbers, results, or citations. If a claim needs a number or source that is not in the document, mark it with a visible TODO comment (`% TODO: ...`) instead.
