# A link only onto a node the mention names (PHX-1122)

> **Abstract.** *Question.* PHX-1120 judged 400 links of the 2Wiki mesh, drawn
> from those PHX-1118's accrual did not move: 60 sat on an existing node that
> does not bear the mention's name, and where two blind judges agree they were
> wrong 45 times in 54. All of them passed the PHX-1051 v2 guard, which admits a
> link when a tag the mention shares with the node token-overlaps the label, or
> when the resolver remembers the label for the node. *Method.* A names guard,
> built as a switch beside v2: a description or tag link is admitted only onto a
> node whose name — the label it was created with — is the mention's label once
> case, Latin, Greek and Cyrillic diacritics, abbreviation marks and apostrophes
> are set aside and a hyphen, dash or comma is read as a space, or onto one the
> reader tied to the mention from both sides with the same numerals; never onto
> a paragraph-concept node. The rule took three passes against PHX-1120's judged
> links, each reviewed. The bundled Hesiod demo was rebuilt under v2, `names`
> and `names_entities` (the guard for entity mentions only); the 2Wiki mesh
> under the two guards from the readings PHX-1118's v2 build was replayed from.
> Then PHX-1051's identity controls and PHX-1120's audit: a seeded sample of
> 2,000 of the 6,249 mentions that moved to a node of another name, all 351 that
> moved to another node of the same name, and a fresh base rate of 400 links.
> *Result.* Of all 43,118 links, 6,450 (15.0%) sit on an existing node of
> another name under v2 and 351 (0.8%) under names. Of 400 random links under
> names, 2 do, both right; in v2's sample 60 did, 51 of them wrong to the same
> judge. Of the 2,000 sampled moves, 1,519 left a wrong node for the right one
> and 9 went the other way where two judges agree (κ = 0.94; per label 1,264
> against 8). The cost is
> fragmentation, and smaller than the gross count: of the 327 moves Claude
> judged right on both sides, 280 leave the node v2 had in place beside a new one of the
> mention's name — about 875 of the 6,249 (796 to 953 at 95%) — and within a
> name 10 of the 351 do. Entity nodes grew by 14% (28,432 → 32,436), many of the
> new ones corrections: 1,127 of the 1,607 moves Claude judged better minted
> their own node.
> Questions whose gold answer stands on two or more nodes went from 10 to 30;
> 6 of the 20 added are one entity on two nodes, 14 are homonyms or senses now
> kept apart (*Oxford* the city and the university). A link onto a node that
> bears the name is wrong about as often as before (6 of 98 where both judges
> agree; v2 6 of 77), nearly always a homonym, and a node of one name minted for another entity
> still draws mentions — Australia's national cricket team six of the
> country's in the sample. On the Hesiod demo, where many names are epithets,
> the two judges agree on 28 moves better, none worse, 15 fragmented
> (κ = 0.78). In one answer sitting against v2, the typed Constellation goes
> from 47.1% to 51.7% under names (90 / 44, p = 9 × 10⁻⁵) and to 51.5% under
> names_entities (85 / 41); with the yes/no sentence in the prompt the gain is
> 1.4 points and cannot be told from chance (72 / 58), on the sources arm with
> the sentence 2.1 (69 / 48, p = 0.06), on the sources arm without it nothing
> (60 / 62); no arm loses significantly. *Limits.* A sample; one answer
> sitting; one reading model; a name written another way fragments unless the reader tied
> the two from both sides (*Louis XV of France* beside *Louis XV*); homonyms
> pass; paragraph-concept placements are counted, not judged. *Decision.* The
> default stays v2. The guard is a switch of the linker and the reader
> (`naming_guard`), exposed on the benchmark's ingest script
> (`--naming-guard`); whether it replaces v2 is for human review, since it
> changes the linker's identity rule (PHX-1051): it meets the ticket's two
> criteria on wrong placements, not the one on fragmentation, and of its
> answers only the typed Constellation without the yes/no sentence gains
> clearly.

**Status:** 2026-11-10, identity measured with one judge on 2Wiki;
2026-11-28, the second judge and the answer sitting. PHX-1122 done; the
default is for human review.
**Instrument:** `scripts/mesh_qa_mesh_ingest.py --naming-guard names` and
`--naming-guard names_entities` built `data/mesh-2wiki-names` and
`data/mesh-2wiki-names-entities`; v2 is PHX-1118's `data/mesh-2wiki-off`.
`scripts/mesh_mention_audit.py collect --same-name` and its blind batches;
`scripts/mesh_identity_controls.py`, which now also counts where the
paragraph concepts landed. Reports: the `IngestRunReport`s
`01M6Z034M29WFAD0TZRYHA0Z44` (names) and `01M6YZR1A0FQTPJZPF1RZJSGGM`
(names_entities); under `data/run_reports/phx1122/` the controls, the audit
items, the sample, the base-rate items, Claude's verdicts, the summaries of the
sample and of the base rate (`audit_summary_names_sample.json`,
`base_summary_names.json`; with deepseek-chat's verdicts beside them,
`audit_judgments_deepseek_names_sample.jsonl`, `base_judgments_deepseek_names.jsonl`,
`audit_summary_names_sample_two_judges.json`, `base_summary_names_two_judges.json`),
and the demo's items, verdicts and summary as `demo_*`.
**Code:** the two 2Wiki builds ran at `a9d525b`, whose linker and resolver are
this branch's byte for byte; the reader, the replay, `ingest_cached_readings`
and the ingest script differ by PHX-1121's accrual switches, off in these
builds, and its `--log-level` flag. v2 is PHX-1118's build of 2026-10-26.
PHX-1121's `named-kept` build — its guards on `efb798e`, an ancestor of
`a9d525b` — made every one of that build's 43,118 link decisions again
([`accrual_guards.md`](accrual_guards.md)), so the v2 side is what the code's
v2 does. The demo's three builds ran at `a9d525b` and were rebuilt at this
branch's head with the same node and edge counts.

## The rule, and how it got there

The PHX-1051 v2 guard admits an eager link onto a candidate when a tag the
mention shares with the candidate token-overlaps the mention's label, or when
the resolver already remembers the label for the candidate. PHX-1120's sample
of the 2Wiki mesh found that door wide open: 60 re-mentions sat on a node of
another name, and of the 54 the two judges agree on, 45 are wrong. Every one of
the 45 came through a shared tag. In 21 the tag is the label itself: a related
entity's name (*New York City* on *Queens*, *Jens Bjørneboe* on his novel), a
category the label names, a namesake carrying the label. In 22 the tag shares a
word with the label without naming it: a category or a title (*film festival*
took *Seattle International Film Festival* onto *Newport International Film
Festival*, *King of England* took *Richard I of England* onto *Henry VIII*), a
namesake's name, or the entity type the reader adds as a tag (*Grammy Award*
onto one of its categories through "award"). In 2 it is a sibling whose name
differs in a numeral or a year: *John I, Lord of Polanen* on *John II*, *The
Bat* of 1926 on the play of 1920.

The names guard admits a link by the candidate's name: the label it was
created with, which the reader puts first in its tags and no later link
changes. A mention is admitted if its label is that name once case, Latin,
Greek and Cyrillic diacritics, abbreviation marks and apostrophes are set
aside and a hyphen, dash or comma is read as a space (`U.S.` = `US`,
`México` = `Mexico`, `K.J. Apa` = `KJ Apa`); a letter that is not a base letter
with a mark, such as the `ø` of *Bjørneboe*, stays what it is. It is also
admitted if the reader tied the two together from both sides: the mention
tagged with the node's name, the node created with the mention's label among
its tags, and the same numerals (`Siam` onto `Thailand`, not `Edward III` onto
`Edward II`). A label the resolver remembers no longer admits a link; it still
adds its small weight to the score of a candidate the name admits. A
paragraph-concept node is created without its label among its tags — its first
tag is a topic ("film", "career") or, when the reading gave none, the reader's
marker — so it bears no name, and the guard refuses any candidate that carries
the marker: no mention links onto a paragraph-concept node. A paragraph concept
is itself named like any mention. The guard touches the description and tag
tiers; the Q-ID path is unchanged.

It took three passes, each reviewed by four lenses with three skeptics per
finding; the first two passes' figures are the reviews', from the PHX-1120
items and the 2Wiki readings:

1. **Variants.** The first rule also admitted a plural, a qualifier on a name
   specific enough on its own, and an acronym. The review reproduced wrong
   merges in each: `King James I of Scotland` onto `King James I` (James VI
   and I) — of the 41 qualifier links the rule would add on 2Wiki at a score
   that clears the linker, about 18 are namesakes; `Back in Black` onto `Back
   to Black`, `The Rolling Stones` onto `Rolling Stone`; `NY` onto `Neil
   Young`. On PHX-1120's judged sample the variants had kept 41 right links
   against 1 wrong, but that sample holds only links v2 made, so it cannot
   show what they admit that v2 refused. They went.
2. **The fold.** The second rule dropped a leading "the" and ran words
   together. The review found it admitting merges v2 had refused: `The
   Predator` (2018) onto `Predator` (1987) at 0.910, `The Iron Man` (1924)
   onto `Iron Man` (2008), `Golmaal` onto `Gol Maal`. On the judged sample
   the two fold steps kept no right link the stricter fold loses. They went.
3. **The rule above**, applied to PHX-1120's judged links (its second pass,
   `data/run_reports/phx1122/judged_links_v2.jsonl`; the links that minted their
   own node set apart). Of the control sample's 131 decided links, v2 kept 80
   right and 51 wrong; the names rule refuses 45 of the 51 and 7 of the 80 —
   *Charles Dickens* onto *Dickens*, *Louis XV of France* onto *Louis XV*,
   *Episcopal Church (USA)* onto *Episcopal Church*. Of the 1,744 decided links
   of the mentions PHX-1120 audited, those accrual moved, in both its builds, it
   refuses 1,177 of 1,198 wrong and 141 of 546 right.

A refused candidate is skipped, not the mention: the mention links onto another
candidate that bears its name if one clears the linker's score, and mints a node
if none does. The rule's cost is therefore fragmentation, and, where another
node bears the name, a homonym. The substrate's identity doctrine is eager when
the evidence is clear and emergent when it is not: a candidate node can be
merged later, while a wrong fusion is "expensive to undo"
([`MESH_SUBSTRATE.md`](../MESH_SUBSTRATE.md), identity). That is the trade the
measurement weighs.

## How it was measured

**Builds.** The 2Wiki mesh under three guards from the same 6,119 cached
readings, accrual off in all: v2 (PHX-1118's `off`), `names`, and
`names_entities`. The third exists because `names` changes two layers at
once: where entity mentions link, and where paragraph concepts land. Under v2,
1,360 of the 4,510 paragraph concepts share a paragraph-concept node with other
paragraphs and 2,070 sit on an entity's node. `names_entities` applies the
guard to entity mentions and leaves paragraph concepts under v2. Its entity
layer is `names'` but for one mention: the 6,249 moves by name are the same
mentions with the same nodes on both sides, and the same-name moves differ by
*Hyderabad*, 351 against 350.

**The audit** is PHX-1120's, with PHX-1121's extension that matches a node
across builds by the mention that minted it, so a move between two nodes of
one name counts too. A node no link decision minted cannot be matched: 8
mentions that left a v2 paragraph-concept node count as not moved. There are
too many moves to judge them all, so the items are a sample: 2,000 of the 6,249
mentions that moved to a node of another name (seed 1122), all 351 that moved
to another node of the same name, and 400 mentions sampled as not moved, each
judged on its v2 node. Claude Opus 5.5 judged them in 128 blind batches of a
Claude Code workflow — one candidate node at a time, never both, each node
shown with the description it was created with. deepseek-chat, PHX-1120's
other judge, judged the same items on 2026-11-28 through the project's
provider, one call per judgment (0.31 EUR); the demo's moves had both judges
before its balance ran out on 2026-11-08.

**The base rate.** PHX-1120's base rate is 400 links of the v2 build, drawn
(seed 0) from the 42,156 mentions whose node kept its name between PHX-1118's
two builds. The ticket asks for a fresh control sample of mentions that did not
move; between v2 and names those are the mentions both guards place alike, so
their errors say nothing about where the names build differs. The base rate
here is therefore 400 links drawn at random from all 43,118 of the names build
(seed 1122), each judged on its node. For a like-for-like comparison, v2's
base rate is PHX-1120's sample re-read with the same single judge. The two
frames differ by the 962 mentions accrual moved; over all links, by the same
name test, v2's share on a node of another name is the same 15.0% the sample
shows. The control the ticket names is in the sample's items too — 400
mentions that did not move, each judged on its node — and reads, where both
judges agree, 3 right and 1 wrong on a node of another name and 2 wrong of 84
decided named re-mentions (6 disagreements).

**Identity controls.** PHX-1051's (`scripts/mesh_identity_controls.py`):
entity count, in-degree, gold names, where the mentions moved against v2, and
now where each paragraph's concept landed — the target of the paragraph's
`summarised_as` edge, since a paragraph concept writes no link-decision row and
the audit cannot see it.

## On the Hesiod demo

The bundled demo is 95 paragraphs of Hesiod's Theogony, replayed from recorded
readings. It is the corpus where the names guard should cost most: Hesiod
often names a god by an epithet. Under v2 the demo holds 723 consolidated
nodes, 539 of them entity nodes besides 88 paragraph-concept nodes; under names
752, 569 and 87 (+5.6% entity nodes). `names_entities` has names' node counts
and the same 918 entity link decisions; one paragraph concept, *Titanomachy*
(paragraph 51), lands where v2 put it, on *battle of the gods and Titans*,
rather than on *Titanomachy*, and the edge count differs by one. 93 of the
demo's 95 paragraph concepts carry no tag but the reader's marker, so v2 has
almost no shared tag to admit them by either. No name stands on two entity
nodes in any of the three builds.

53 mentions sit on a node of another name under names than under v2. Both
judges saw each mention with one of its two nodes at a time, blind to the
guard (Cohen's κ = 0.78 over 106 judgments; deepseek-chat one call per
judgment, Claude Opus 5.5 in four blind batches). Where they agree:

| | mentions |
|---|---:|
| v2's node wrong, names' node right | 28 |
| both right — the entity now has a second node | 15 |
| v2's node right, names' node wrong | 0 |
| judges disagree | 10 |

Among the 28: twelve mentions of *Ocean* that v2 put on the *boundless sea*
(the raging sea among the first things) and two on *sea*; *Iapetus* twice on
"Son of Iapetus"; three different unions — *marriage*, *marriage of Hephaestus
and Aglaea*, *union of Cytherea and Anchises* — on "embrace of Coeus"; *Crete*
on *Iasion*; *Hecatoncheires* on *Obriareus*; *depths of the sea* on "golden
house". The 15 are the cost of a name written another way: epithets — *Athena*
beside "bright-eyed daughter of a mighty father", *Aphrodite* beside
*Cytherea*, *Uranus* beside "starry Heaven", *Olympian Zeus* beside *Zeus*,
the *Muses* twice beside "ready-voiced daughters of great Zeus", *Desire*
beside *Himerus* — and a pronoun (*Cronus* beside "him"), a word order
(*apples of gold* beside *golden apples*), an article (*the gleaming stars*
beside *gleaming stars*), a role (*mother* beside "speaker (mother)").

## On the 2Wiki mesh — identity

| | v2 | names | names_entities |
|---|---:|---:|---:|
| consolidated nodes | 35,906 | 41,890 | 39,853 |
| entity nodes | 28,432 | 32,436 | 32,435 |
| paragraph-concept nodes | 1,354 | 3,334 | 1,298 |
| mentioned nodes | 28,464 | 32,436 | 32,435 |
| mentioned from 2+ / 3+ passages | 5,725 / 2,347 | 5,002 / 1,805 | 5,002 / 1,805 |
| entity questions whose gold answer stands on no node / one / 2+ (of 836) | 121 / 705 / 10 | 82 / 724 / 30 | 82 / 725 / 29 |
| mentions on a node of another name than under v2 | — | 6,249 | 6,249 |
| mentions on another node of the same name | — | 351 | 350 |

The controls' own `entity_nodes` field counts every node that is not a source
anchor, paragraph concepts included (29,786, 35,770 and 33,733); the table
splits it. Under v2, 32 of the mentioned nodes are paragraph-concept nodes an
entity mention linked onto; under either guard none is.

The generic hubs come apart: *Newport International Film Festival* holds 123
mentions under v2 and 1 under names, *University of Parma* 72 and 1, *St
Antony's College, Oxford* 30 and 1, *BAFTA Award for Best Film* 26 and 1,
*Pennsylvania* 41 and 7, *Eton* 34 and 6. Names that had no node of their own
get one — counted over the nodes that bear the name, *Italy* goes from 0 to 47
mentions, *Germany* 0 → 46, *New York City* 0 → 51 — and names that had one
gain the mentions v2 had put elsewhere: *Canada* 10 → 48, *London* 23 → 57
(now on two nodes), *United States* 80 → 121. Under v2 those mentions sat
mostly on a place inside the one named — *Rome* held 24 of Italy's 47,
*Brandenburg* 19 of Germany's 46, *Queens* 18 of New York City's 52 — some on a
building, an institution or another city (*Broadway*, *Buenos Aires*), and some
on the same place under another name (*New York, New York*).

Of about 4,000 more entity nodes, most are such corrections: in the sample,
1,127 of the moves judged better minted their own node, and 193 of those judged
right on both sides did. The 1,980 more paragraph-concept nodes are paragraph
concepts no longer sharing a node. The gold-name control counts questions: 30
of 836 have an answer standing on two or more nodes, against 10, and the 30 are
17 answers (v2: 6). Of the 11 answers new to the count, four are one entity on
two nodes — *London*, *China*, *Denmark*, *Hong Kong*, 6 questions — where a
mention of the name met its node below the linker's score and minted another;
six are homonyms now on nodes of their own — *America* the band and the place,
*Australia* and its cricket team, *Cambridge* the constituency and the
university, *Derbyshire* the county and its cricket club, *Hyderabad* and its
cricket team, *Oxford* the city and the university, 9 questions; and *British*
the nationality beside the colonial authorities, 5. *Paris*, counted in both
builds, gains a second node of the city under names. Both run reports say
`poor`, as PHX-1118's and PHX-1121's did: their low-tier ratio is 0.75 under
either guard against 0.66 under v2, above the report's threshold of 0.60.

### Where the mentions went

Two judges, as in PHX-1120: Claude Opus 5.5 in blind batches, one candidate
node at a time, and deepseek-chat through the project's provider, one call per
judgment. They agree on 97.1% of the 5,102 judgments of the sample (κ = 0.94).

| of the judged items | by name (2,000 of 6,249): Claude | deepseek-chat | both | within a name (351): Claude | deepseek-chat | both |
|---|---:|---:|---:|---:|---:|---:|
| v2's node wrong, names' node right | 1,607 | 1,540 | **1,519** | 9 | 11 | **8** |
| v2's node right, names' node wrong | 9 | 13 | **9** | 25 | 30 | **21** |
| both right | 327 | 395 | 313 | 314 | 307 | 302 |
| — of which names keeps v2's node beside a new one | 280 | | | 10 | | |
| both wrong | 47 | 52 | 43 | 2 | 3 | 1 |
| unclear, or the judges disagree | 10 | 0 | 116 | 1 | 0 | 19 |

The split of the right-on-both-sides moves into those that leave a second node
and those that do not is read from the nodes' names, on Claude's verdicts
alone. Per label, since mentions of one label tend to move together: of the
1,638 labels among the 2,000 sampled moves, 1,340 moved net better and 8 net
worse by Claude, 1,282 and 9 by deepseek-chat, and 1,264 and 8 counting only
the moves both judges agree on (sign test, p < 10⁻¹⁰⁰ each); among the
same-name moves 5 against 16 by Claude (p = 0.027), 5 against 12 where both
agree (p = 0.14). Of the 400 mentions sampled as not moved, each judged on its
v2 node, Claude calls 3 wrong, deepseek-chat 8, both 3; one of the 400, *film*
at paragraph 5700, did leave a paragraph-concept node, and Claude judged it
unclear.

**What got better** (Claude's verdicts). 1,127 of the 1,607 now sit on a node they minted
themselves, where v2 had put them on another entity's; of the rest, 476 linked
onto a node of their name and 4 onto one the reader tied to them from both
sides (*United States* onto *USA*). Among the most frequent in the sample:
*United States* off *Pennsylvania* (11), *Canada* off *Nova Scotia* (10), *New
York City* off *Queens* (9), *Italy* off *Rome* and off *Siderno*, *Vienna* off
*Vienna-Meidling*, *Germany* off the *Rhineland* (6 each), *Germany* off
*Brandenburg*, *Edinburgh* off *Castle Hill*, *Library of Congress* off the
*United States National Film Registry* (5 each). Over all 6,249 moves the
sample puts the better ones at about 5,000 (4,931 to 5,111 at 95%).

**What fragmented.** In 280 of the 327 moves right on both sides, the names
build keeps the node v2 had and adds one of the mention's name: a qualifier
(*Louis XV of France* beside *Louis XV*, *Constantine II of Greece* beside
*Constantine II*), a full form (*Denmark* beside *Kingdom of Denmark*), a
spelling (*Sybilla of Burgundy* beside *Sibylla of Burgundy*, *Muhammad bin
Saud* beside *Muhammad ibn Saud*), a former name or another name (*Leningrad*
beside *St. Petersburg*, *Catherine II* beside *Catherine the Great*, *Dutch
Republic* beside *United Provinces*), a plural (*Emmy Award* beside *Emmy
Awards*), a disambiguator (*Casablanca (1942 film)* beside *Casablanca*). The
qualifiers and plurals among them are the variants the first pass admitted and
the review found joining different entities too; spellings and other names no
pass admitted. Over all 6,249 moves that is about 875 (796 to 953 at 95%). The
other 47 add no node: 27 go between two names both builds hold (*Academy Award*
and *Academy Awards*), 10 between two spellings the fold now reads as one name
(*México* and *Mexico*), 8 stay on one node per build (*U.S. Navy*, then
*United States Navy*), and 2 from two v2 nodes to one (*Saint-Petersburg* onto
*St. Petersburg*). Within a name, 284 of the 314 go between the one node each
build holds of the name, which only another mention minted: under names the
first *World War II* minted it, where v2 had put that mention on the
*Napoleonic Wars*, and the later ones followed. In 20 both builds hold two nodes
of the name; in 10 names holds one more.

**What got worse.** By name, 9 of 2,000: namesakes (*Otto I* onto Otto I of
Pomerania, *Thomas* onto Thomas, Count of Perche, *Ameena Begum* onto a
Bangladeshi politician, *Prussia* onto the Baltic region, *Sicily* onto the
Aragonese kingdom where v2 had it on *Trinacria*), the art form onto a film
titled *Cinema* (2), and *León*, the Iberian kingdom, twice onto *Léon* in
Brittany — the accent fold joining two places. Within a name, 25 of 351, the
homonym the guard cannot see: a node of the name minted for another entity
draws mentions of the one the name usually means — Australia's national
cricket team six mentions of the country, Scotland's two, the Cannes Film
Festival under the name *Cannes* two of the city's, *Paris* the Trojan prince
one; among the rest namesakes (*Margaret of Cleves*, *Margaret of Guelders*,
*Elizabeth Willoughby*) and a word in another sense (*soldier*, *films*,
*director*). PHX-1120 found the same shape in *Paris*; neither guard tells
homonyms apart.

### The base rate

| link, of 400 drawn at random | v2: PHX-1120's sample, from the 42,156 links accrual did not move (seed 0), Claude | names: from all 43,118 links (seed 1122), Claude | names, deepseek-chat | names, both agree |
|---|---|---|---|---|
| minted its own node | 261 right | 296 right | 296 right | 296 right |
| linked to an existing node it names | 72 right, 7 wrong | 94 right, 8 wrong | 94 right, 8 wrong | **92 right, 6 wrong** (4 disagree) |
| linked to an existing node of another name | 9 right, 51 wrong | 2 right, 0 wrong | 2 right, 0 wrong | **2 right, 0 wrong** |
| wrong in all | 58 | 8 | 8 | 6 |

*Named* is PHX-1120's test: the label equals the node's name after case,
accents and punctuation are set aside. With both judges, PHX-1120's v2 rows
read 71 / 6 (2 disagreements) and 9 / 45 (6). On the names build the two
judges agree on 396 of the 400 (κ = 0.74; the four are *Marie of Burgundy*,
*1919*, *Russia* and *Murali*). The two links of another name
under names are ties the reader made from both sides: *Anhalt-Bernburg* onto
*Principality of Anhalt-Bernburg*, *Nice Guys* onto *High Hopes*, a title of
the same film. Of the 8 wrong named links, 7 are homonyms or namesakes, as
PHX-1120's six agreed ones were — *Napoleon* the Tamil actor on the emperor,
*Russia* of 1904 on modern Russia, *Teplice* the town on its football club,
*Dark River* of 1952 on the 2017 film, *Burgundy* the duchy on the county,
*Agnes*, *Murali* — and one, *soldier*, is a particular man on the generic
concept. Re-mentions — the links accrual draws on — fall from 139 of 400 to
104; over all links, from 14,686 to 10,682.

### Paragraph concepts

| of 4,510 paragraph concepts | v2 | names | names_entities |
|---|---:|---:|---:|
| alone among paragraph concepts on a node of its own | 1,080 | 3,334 | 1,038 |
| on a paragraph-concept node shared with other paragraphs | 1,360 | 0 | 1,281 |
| on an entity node | 2,070 | 1,176 | 2,191 |

Under v2, 274 paragraph-concept nodes are shared, the largest by 99
paragraphs of 99 different articles — Luke Goss, Jackie Kong, Sophie Marceau —
on the node created for "an overview of Luke Goss's career": 86 of the 99
concepts are labelled careers, 13 filmographies. Under names no mention links
onto a paragraph-concept node. A paragraph concept lands on an entity node only
when its label names it: by the same name in 1,171 of the 1,176, by a tie the
reader made from both sides in 5 (*Safavid Empire* on *Safavid dynasty*). Name
equality lets homonyms through here too: the 1968 Hungarian film's paragraph
and the 2013 Australian film's both sit on the *Forbidden Ground* node minted
for the 2013 film, and *The Man Without a Face* of 1935 holds the 1993 film's
paragraph. Where a paragraph concept lands is not judged here.

## What was measured — the answers

One sitting on 2026-11-28, shared with PHX-1121's four builds: PHX-1118's five arms on v2 (PHX-1118's
`data/mesh-2wiki-off`), names and names_entities, 1,000 questions, from a
snapshot of `main` at `ddee0d3` (the read path is this branch's; the guard acts
only when a mesh is written), deepseek-chat named (served by deepseek-flash),
no fallback; 5,000 answers per build, none failed, 1.01 to 1.15 USD per build.
Run files `data/run_reports/qa_constellation/2wiki_1000_guards_{off,names,names-entities}.json`.

| exact match (ceiling) | v2 | names | names_entities |
|---|---:|---:|---:|
| passages | 45.3 (55.4) | 45.5 (55.4) | 44.7 (55.4) |
| constellation_typed | 47.1 (61.0) | **51.7** (61.5) | 51.5 (61.2) |
| constellation_typed_yn | 50.7 (61.0) | 52.1 (61.5) | 52.0 (61.2) |
| constellation_sources | 52.5 (68.0) | 52.3 (67.4) | 51.5 (67.7) |
| constellation_sources_yn | 53.2 (68.0) | 55.3 (67.4) | 54.6 (67.7) |

| better / worse against v2 (p) | names | names_entities |
|---|---|---|
| constellation_typed | **90 / 44 (9 × 10⁻⁵)** | 85 / 41 (1 × 10⁻⁴) |
| constellation_typed_yn | 72 / 58 (0.25) | 65 / 52 (0.27) |
| constellation_sources | 60 / 62 (0.93) | 54 / 64 (0.41) |
| constellation_sources_yn | 69 / 48 (0.064) | 59 / 45 (0.20) |
| passages (the same prompts in every build) | 31 / 29 (0.90) | 18 / 24 (0.44) |

The two guards are not told apart by their answers (names against
names_entities 35 / 33 on the typed Constellation; the identical-prompt
passages arm differs 22 / 14 between the same two builds): an effect of the
paragraph-concept layer, which only names changes, is not detected in any
arm. The gain on the
typed Constellation is mostly on entity answers (48.3% → 53.0%, 70 / 31;
yes/no 16 / 11, dates 4 / 2), and the ceiling there barely moves (71.7% →
72.0%). Over all questions, of the 90 it gains, 41 had the gold in both
builds' material, 20 only in the guard's and 29 in neither; of the 44 it
loses, 15, 13 only in v2's, and 16. The net +46 is +26 where both held the
gold, +7 where one did, +13 where neither did; our reading, not tested: more
of it is read than found. The same arm with the yes/no sentence was already at
51.0% on entity answers under v2, and the guard adds little to it (52.3%,
57 / 46). Of the guard's 70 entity gains on the typed arm, 22 are among the 40
the sentence gains under v2: the two overlap, and most of the guard's repairs
are not the sentence's. Read after the fact on 110 yes/no questions: on the
sources arm with the sentence the guard gains there (64.5% → 73.6%, 13 / 3),
on the sources arm without it it loses there (7 / 14) — not a stable effect.

The answers do not weigh the corrections against the fragmentation one by
one; they say that in this sitting no arm loses significantly under the guard
(the lowest point estimate is −1.0 on the sources arm under names_entities,
54 / 64, p = 0.41), and one gains.

## Against the acceptance

- *Agreed wrong placements on a differently named node below PHX-1120's 45 of
  400.* Met: none of 400 where both judges agree (2 such links, both right to
  both), on a fresh random draw of the names build rather than a control of
  mentions that did not move (see the base rate).
- *The wrong rate among named re-mentions no higher than its 6 of 77 decided.*
  Met: 6 of 98 decided where both judges agree, 6.1% against 7.8%; by either
  judge alone 8 of 102, 7.8%.
- *Without fragmenting the entities that are linked correctly today.* Not met:
  about 875 moves by name and 10 of the 351 within a name put a mention of an
  entity on a second node, and four gold answers now stand on two nodes of one
  entity. Entity nodes grow by 14%, most of it corrections.
- *The answer arms against an unchanged baseline.* Measured, one sitting:
  the typed Constellation gains 4.6 points under names (90 / 44,
  p = 9 × 10⁻⁵); with the yes/no sentence 1.4 (72 / 58, p = 0.25); no arm
  loses significantly.

## What this does not show

- **Two judges, one of them the reading model.** deepseek-chat read the
  corpus and judges where its mentions went; Claude Opus 5.5 is the other. They
  agree at κ = 0.94 on the sample, 0.74 on the base rate, 0.78 on the demo.
- **A sample.** 2,000 of 6,249 moves by name; the counts over all moves carry
  the margins given. The base rates are 400 links each, drawn on different
  builds from different frames. Whether a move leaves a second node is read
  from the nodes' names, which stand for the nodes only approximately.
- **One answer sitting**, in which identical prompts change their score on
  about 5% of the questions; whether the gain survives the yes/no sentence is
  not shown.
- **Paragraph concepts are counted, not judged.** That 99 careers and
  filmographies on one node are wrong is a reading of the table, not a verdict.
- **Names written another way.** A variant the reader did not tie from both
  sides fragments, and the fragments wait for a consolidation pass that merges
  candidates; none was run on these builds.
- **Homonyms.** A node bearing the name is admitted whoever it is; within a
  name the guard lost 25 against 9 gains by Claude, 21 against 8 where both
  judges agree (per label 5 against 12, p = 0.14). The accent fold adds one pair of its
  own (*León*, *Léon*).
- **One corpus, one reading model, a small demo.** The readings are
  deepseek-chat's; the demo has 53 moves. 2Wiki names its entities by their
  article titles, which suits a names guard; the demo, which does not, is the
  check in the other direction.
- **The demo's join is not shipped.** `collect` reads 2Wiki's passages, so the
  demo's moves were joined by a scratch script on the two builds' link-decision
  rows (paragraph, label, occurrence); its items and both judges' verdicts are
  under `data/run_reports/phx1122/demo_*`.

## How to re-run

```bash
# the two builds (v2 is PHX-1118's data/mesh-2wiki-off), about seven hours of running time each on a busy machine
.venv/bin/python scripts/mesh_qa_mesh_ingest.py --root data/mesh-2wiki-names --fresh --naming-guard names
.venv/bin/python scripts/mesh_qa_mesh_ingest.py --root data/mesh-2wiki-names-entities --fresh --naming-guard names_entities
# the identity controls, paragraph-concept placement included, per build, and where the mentions went against v2
# (the same for data/mesh-2wiki-off and data/mesh-2wiki-names-entities)
.venv/bin/python scripts/mesh_identity_controls.py --root data/mesh-2wiki-names --json data/run_reports/phx1122/controls_names.json
.venv/bin/python scripts/mesh_identity_controls.py --root data/mesh-2wiki-off --against data/mesh-2wiki-names --dataset '' \
  --json data/run_reports/phx1122/controls_diff_names.json
# the audit items against v2, and the base rate: the build against itself, 400 links
.venv/bin/python scripts/mesh_mention_audit.py collect --a data/mesh-2wiki-off --b data/mesh-2wiki-names --same-name --seed 1122 \
  --out data/run_reports/phx1122/audit_items_names.jsonl
.venv/bin/python scripts/mesh_mention_audit.py collect --a data/mesh-2wiki-names --b data/mesh-2wiki-names --seed 1122 --control 400 \
  --out data/run_reports/phx1122/base_items_names.jsonl
# the sample: 2,000 of the moves by name, every other item kept
.venv/bin/python - <<'EOF'
import json, random
R = "data/run_reports/phx1122"
items = [json.loads(line) for line in open(f"{R}/audit_items_names.jsonl")]
moved = sorted(i["id"] for i in items if i["group"] == "moved")
keep = set(random.Random(1122).sample(moved, 2000))
with open(f"{R}/audit_items_names_sample.jsonl", "w") as out:
    for i in items:
        if i["group"] != "moved" or i["id"] in keep:
            out.write(json.dumps(i, ensure_ascii=False) + "\n")
EOF
# blind batches; the judge answers each with [{unit_id, verdict, reason}]
.venv/bin/python scripts/mesh_mention_audit.py export-blind --items data/run_reports/phx1122/audit_items_names_sample.jsonl \
  --out-dir <dir> --key data/run_reports/phx1122/blind_names_key.json --seed 1122
.venv/bin/python scripts/mesh_mention_audit.py import-blind <dir>/answers/*.json --key data/run_reports/phx1122/blind_names_key.json \
  --judge "<who judged>" --out data/run_reports/phx1122/audit_judgments_claude_names_sample.jsonl
.venv/bin/python scripts/mesh_mention_audit.py summarise --items data/run_reports/phx1122/audit_items_names_sample.jsonl \
  --judgments data/run_reports/phx1122/audit_judgments_claude_names_sample.jsonl \
  --json data/run_reports/phx1122/audit_summary_names_sample.json
# the base rate the same way: export-blind --seed 1123 into blind_names_base_key.json,
# base_judgments_claude_names.jsonl, base_summary_names.json.
# The second judge, once its balance allows, on both item sets:
for pair in audit_items_names_sample:audit_judgments_deepseek_names_sample base_items_names:base_judgments_deepseek_names; do
  THEOGONY_LLM__PROVIDER=deepseek THEOGONY_LLM__MODEL_ID=deepseek-chat \
    .venv/bin/python scripts/mesh_mention_audit.py judge --items data/run_reports/phx1122/${pair%%:*}.jsonl \
    --out data/run_reports/phx1122/${pair##*:}.jsonl
done
# then summarise with --second for the agreed counts
```

The counts the summariser does not print — pass 3, the base-rate split, the
per-label counts — come from the recorded files:

```python
import json, random, re, unicodedata
from collections import Counter, defaultdict
from theogony.mesh.eval.qa_mesh import sign_test_p
from theogony.mesh.ingestion.concept_resolver import naming_rule

R = "data/run_reports/phx1122"

# pass 3: the names rule applied to PHX-1120's judged links
c = Counter()
for r in map(json.loads, open(f"{R}/judged_links_v2.jsonl")):
    if r["signal"] == "emergent" or r["agreed"] not in ("same", "different"):
        continue
    tags = r["node_tags"] or [""]
    kept = "paragraph_concept" not in tags and naming_rule(
        r["mention_label"], tags[0], mention_tags=r["mention_tags"], node_tags=tags) is not None
    c[(r["group"], r["agreed"], "kept" if kept else "refused")] += 1
print(c)

# the base rate by PHX-1120's name test
def fold(s):
    s = "".join(ch for ch in unicodedata.normalize("NFKD", s) if not unicodedata.combining(ch)).casefold()
    return " ".join(re.sub(r"[^\w\s]", "", s).split())
verdict = {r["item_id"]: r["verdict"] for r in map(json.loads, open(f"{R}/base_judgments_claude_names.jsonl"))}
split = Counter()
for i in map(json.loads, open(f"{R}/base_items_names.jsonl")):
    kind = ("minted" if i["a"]["signal"] == "emergent"
            else "named" if fold(i["mention"]["label"]) == fold(i["a"]["name"]) else "other name")
    split[(kind, verdict[i["id"]])] += 1
print(split)

# per label, over the sampled moves
v = defaultdict(dict)
for r in map(json.loads, open(f"{R}/audit_judgments_claude_names_sample.jsonl")):
    v[r["item_id"]][r["side"]] = r["verdict"]
net = defaultdict(int)
for i in map(json.loads, open(f"{R}/audit_items_names_sample.jsonl")):
    if i["group"] == "moved":
        a, b = v[i["id"]].get("a"), v[i["id"]].get("b")
        net[i["mention"]["label"]] += (a, b) == ("different", "same")
        net[i["mention"]["label"]] -= (a, b) == ("same", "different")
up, down = sum(x > 0 for x in net.values()), sum(x < 0 for x in net.values())
print(up, down, sign_test_p(up, down))
```

The demo's builds come from the shipped readings, no key:

```python
import asyncio
from pathlib import Path

from theogony.config.settings import Settings
from theogony.mesh import frames
from theogony.mesh.ingestion.replay import load_readings, replay_text
from theogony.mesh.runtime.oneiros_tick import MeshRuntime
from theogony.seeds import DEMO_CORPUS, demo_corpus_path, demo_readings_path

settings = Settings()
text = demo_corpus_path().read_text(encoding="utf-8")
readings = load_readings(demo_readings_path())
for guard in ("v2", "names", "names_entities"):
    runtime = MeshRuntime(Path(f"data/demo-{guard}"), semantic_dim=settings.embedding.dim,
                          frame_dim=frames.DEFAULT_FRAME_DIM)
    asyncio.run(replay_text(runtime, text, readings, source_type=DEMO_CORPUS.source_type,
                            source_identifier=DEMO_CORPUS.source_identifier, title=DEMO_CORPUS.title,
                            anchor=DEMO_CORPUS.anchor, compact_every=50, settings=settings,
                            naming_guard=guard))
    runtime.compact()
```
