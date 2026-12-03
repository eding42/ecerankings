# October publication-linked evidence capture

Research date: 2026-11-13. Scope: October only. This file records public/indexed issue-level evidence and access attempts. It is not a harvest and contains no institution inference from current profiles.

## Search capture and access

MIT Press journal catalog search result, `https://mitpressjournals.mit.edu/shop/journal/?issn=0162-2870`, identifies **October**, quarterly, ISSN `0162-2870`, E-ISSN `1536-013X`. Search-result text observed: “Quarterly (spring, summer, autumn, winter)” and “Founded: 1976.”

Publisher landing page `https://direct.mit.edu/octo` and DOI-linked article landing pages returned HTTP 403 in the prior pilot. This session's ordinary indexed web searches found no direct.mit.edu/octo results. No access controls were bypassed. A 403 is an access failure and yields no absence finding.

## Recent issue 194 (December 2025)

Public indexed catalog record: EBSCOhost library catalog search result at `https://vufind2.lib.aegean.gr/EDS/Search?lookfor=%22Jameson%22&type=SU` lists “Cultural Revolution After Jameson,” Hal Foster, **October. Fall2025, Issue 194, p61-67. 7p.** This independently supports issue label and one item's placement. It is not the full issue TOC and does not provide institutional affiliation text.

Search result `https://scispace.com/journals/october-36cx8cba/2025` identifies “Line as Language, or, What Is Mel Bochner Translating?” as an October 2025 journal article, DOI `10.1162/octo.a.533`, by Emily Apter. The page supplies abstract text, with no affiliation visible in the captured result. It is an aggregator, not publisher evidence.

The pilot's DOI-level API reconciliation remains: Crossref 7 records, OpenAlex 7 records, DOI/title matches 7/7; 7 author slots. Crossref affiliation slots 0/7; OpenAlex institution-bearing slots 2/7. Publisher-specific author slots inspected 0/7. Those API numbers are not upgraded by the indexed snippets above.

Issue membership/count and complete item categories remain unverified against the official publisher TOC. The snippet shows at least one article, not the contents of all seven records. Thus conversations, translations, reviews, memorials, and editorial material cannot be comprehensively distinguished for 194 from this capture.

## Older issue evidence around 2016

Issue 158 is the October 2016 issue. Public search result for DeepDyve's journal archive, `https://www.deepdyve.com/browse/journals/0162-2870/2016/vspring-2016/i156?rows=10&start=0`, lists 2016 **Issue 158 (Oct)** and other issues, establishing the issue-number mapping but not its contents.

JSTOR's indexed TOC for **Vol. 155, Winter 2016** (`https://www.jstor.org/stable/i40157233`) is a different issue and was not misrepresented as issue 158. It demonstrates why year-only archive search is insufficient: volume/issue matching is needed before transferring contents.

No publication-linked article-end bio or contributor note for issue 158 was retrieved. Therefore issue-158 publisher affiliation author-slot denominator is **not observed**, not zero. No institution strings are evidenced here.

## Older issue evidence around 2020

JSTOR indexed TOC, `https://www.jstor.org/stable/e48505303`, identifies **October, Vol. 171, Winter 2020**, published by The MIT Press. Its visible TOC lists: an erratum; “Duchamp with Mallarmé” (Thierry Davila and Nicholas Huckle); “Three Aral Sea Films and the Soviet Ecology” (Alec Brookes); “The ‘Cinema Remarks’…” (Kate Rennebohm); “Folds in the Fabric…” (Kevin Lotery); “Ends and Means: A Conversation with Geeta Kapur” (Saloni Mathur and Geeta Kapur); “Heritage and Debt” (David Joselit); “Between the Book and the Lamp” (Rosalind E. Krauss); “Period Piece” (Joan Copjec); “For Douglas Crimp” (Sherrie Levine); “On Douglas Crimp” (Nick Mauss); “Pictures of You” (Johanna Burton); “An Appreciation of Douglas Crimp” (David Joselit); and “What Would Douglas Crimp Say?” (Louise Lawler).

This is direct evidence from an issue TOC that article-type distinctions matter: erratum, conversation, short pieces, and memorial/appreciation material occur alongside research-like essays. The record does not show author affiliations or publication-linked bios. Publisher author-slot denominator for this indexed TOC is not fully computable from its snippet (the complete issue list includes 14 numbered entries, including front/back matter potentially outside the snippet); affiliation evidence tested **0 slots**.

No exact article-end contributor notes or bios were captured. The JSTOR TOC is useful for issue membership/type checking but is not a substitute for the requested publisher-linked affiliation evidence.

## Measured results and interpretation

| Evidence surface | Measured denominator | Literal institution evidence captured | Result |
|---|---:|---:|---|
| Crossref issue-194 DOI author slots (pilot) | 7 | 0 | 0/7 deposited affiliation strings |
| OpenAlex issue-194 author slots (pilot) | 7 | 2 institution-bearing authorships | 2/7; not raw publisher text |
| Publisher article pages / author notes | 0 observable slots | 0 | HTTP 403; unmeasured, not zero coverage |
| JSTOR indexed issue-171 TOC authors | Not fully slot-audited | 0 | Names and item types only; institution coverage unmeasured |
| Issue 158 indexed catalog | No item authors/slots captured | 0 | Issue-number evidence only; affiliation coverage unmeasured |

No literal institutional string is asserted in this capture because none of the publication-linked records retrieved exposed one. Author names and editorially meaningful item labels are recorded above as visible text, not converted into affiliation claims.

## Sustainable path and blockers

The reproducible next step is to obtain ordinary authorized access to MIT Press Direct through a normally accessible browser/network or library login, then capture each issue TOC and each DOI landing page's visible author details/bio text with URL, capture date, exact quote, and DOI-author mapping. Start with issue 194, then choose the exact 2016 and 2020 issue records and audit each included author slot. If the evidence appears only in issue/article PDFs, use the repository's `verify-pdf-affiliations` process and verify rendered page images at top level before accepting any extraction.

Public indexed JSTOR TOCs can sustainably support issue composition and type exclusions where exact issue identity is established. They do not, from the snippets captured here, supply the publication-linked institutional biographies needed for affiliation recovery. Access failure is the remaining blocker, not evidence of absence. No live cache, affiliation map, registry, or site data were changed.

## Reproduction URLs

- MIT Press catalog: https://mitpressjournals.mit.edu/shop/journal/?issn=0162-2870
- MIT Press Direct journal: https://direct.mit.edu/octo
- JSTOR Vol. 171, Winter 2020 TOC: https://www.jstor.org/stable/e48505303
- DeepDyve archive page listing 2016 Issue 158: https://www.deepdyve.com/browse/journals/0162-2870/2016/vspring-2016/i156?rows=10&start=0
- EBSCOhost library search result for Fall 2025 Issue 194 item: https://vufind2.lib.aegean.gr/EDS/Search?lookfor=%22Jameson%22&type=SU
- SciSpace 2025 journal listing for DOI 10.1162/octo.a.533: https://scispace.com/journals/october-36cx8cba/2025
