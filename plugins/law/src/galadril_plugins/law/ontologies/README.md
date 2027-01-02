# Legal ontology

Law 0.5.0 supplies shared vocabulary to independently installed applications.
Use a new installation for this generation. Keep earlier definition pins
with their original installations. Deploy in dependency order.

| Module | Version | Scope |
| --- | --- | --- |
| [law.core](core.gol) | 0.10.0 | Legal orders, matters, proceedings, parties, decisions, legal sources and operational records |
| [law.filings](filings.gol) | 0.10.0 | Filings, revisions, claims and authors |
| [law.arguments](arguments.gol) | 0.10.0 | Arguments and their supporting authorities |
| [law.evidence](evidence.gol) | 0.10.0 | Allegations, assessments, documentary exhibits and judicial findings |
| [law.litigation](litigation.gol) | 0.10.0 | Procedural events, notices and provisional deadlines |
| [law.correspondence](correspondence.gol) | 1.4.0 | Optional integration with Utils 1.1.0 |

## Jurisdiction and authority

A legal order can draw on several traditions. A matter can have different
governing orders for different proceedings and issues. Record a separate
`GoverningLaw` for each allocation. The court hearing a dispute does not
by itself determine the applicable law.

A research note identifies a versioned source and its dates. Associate
an `AuthorityCitation` with that note and the relevant order through
`AuthorityTreatment`. Record the proposition, exact passage, treatment,
weight, reasoning and assessment date. Cite a provision or a decision when
appropriate. The applying decision is distinct from the decision it cites.
For example, one court might distinguish a prior holding that another
court followed. Preserve both assessments. The source has no global weight.

The Registry compiler test builds an independent common-law module that
imports only the shared foundations. Its holding references the decision,
citation and legal order and separates the ratio from optional dicta.
A civil-law consumer can instead cite a versioned provision in its analysis.
Neither consumer needs a particular national procedure or the mail plugin.

## Party identity and participation

Version 0.7.0 added the optional restricted field `Party.party_kind`. Use
`natural_person` for an individual and `legal_person` for an organization
with legal personality. Use `other` for another known category. Leave
unclassified parties unset when migrating a 0.6.0 graph. Never derive the
kind from a name, an address or the presence of a representative. Republish
the dependent imports and migrate linked records together under fresh pins.

Representation belongs to each appearance. An explicit `self_represented`
participation has no representative. A missing mode makes no assertion.
Keep private residential addresses in the signer's vault.

## Linked proceedings

A Case groups matters for work. Each Proceeding keeps its own docket, court,
acts, filings, grounds, exhibits, procedural calendar and participants. Resolve
Party by established identity and use a separate Appearance and Participation
for each capacity. Official identifiers must include their issuing namespace.
Never infer identity or procedural status from a shared name.

A ProceedingLink runs from working proceeding A (source) to cited proceeding B
(target). The optional position belongs to A. A formal joinder requires an
identified judicial act covering both proceedings with an affirmative reviewed
formal_joinder finding. A common judgment alone does not establish joinder.
Legacy ProceedingAppeals and ProceedingRelated remain historical assertions.
Neither implies a confirmed ProceedingLink.

The [domain contracts](../links.py) match typed, already authorized signals.
An isolated mention yields at most reference_only. An identical act or file
can justify a suggestion, and a shared party can corroborate an independent
signal. Every automatic suggestion awaits review. Reject or supersede through
a new revision. Store a corrected link with replaces pointing to the former
one. The change confers no permissions and has no effect on a court record.

An ExhibitReference points to an Exhibit in B and its exact Library document.
Page numbers are inclusive and one-based. Optional offsets mark a half-open
range in the pinned extraction. Never persist an excerpt or attach a copy.
A selected reference has no local number. A separate production receipt
records the number in A. Communication requires its own receipt and the
specific parties served in A. A recipient absent from that record has no
proven communication. Source communication never carries over.

For example, the [CADA regression](../../../../../tests/test_law_links.py)
links a challenge to a second-year examination decision to a separate
challenge to a refusal to disclose A/B statistics. A's ground E identifies
the dependency. Selection of B's pages 2–3 leaves A's inventory unchanged.
A recorded production assigns A's number 7. A further receipt tracks service.
No test performs a filing, transmits a document or grants a right.

The host must restrict candidates before matching and check current access
to both proceedings, the relevant ground or decision, the exhibit and its
Library document on each use. Never disclose a signal to an agent solely
because its sender could read it. The restrictions field identifies the
source policy and cannot replace current authorization.

## Private working documents

Use the [review contracts](../proceedings.py) for original documents and
their private assessments. A WorkDocument starts as available to the
authorized host. Its attachment remains subject to Library access on each
read. Consultation requires an actual fresh read. Keep any exclusion reason
private and reconsider by recording a further consultation. The prior
assessment stays in its historical revision.

Selection and admission to a draft schedule remain distinct. The host
supplies the complete authorized number register for the exact proceeding
and producing party. Continue above the highest positive decimal number.
Do not recycle gaps, renumber earlier exhibits, or automatically convert
nonstandard historical numbers. Recheck the register before recording a
production. The in-memory number calculation cannot serialize concurrent
writes.

A reference to B keeps B's proceeding, exhibit, revision and confirmed
link. Any change in authority or source version requires renewed review.
For a regular production with an independently authorized local copy,
record the production receipt, a distinct local Exhibit and Library ID
and an explicitly approved public title. The host verifies file identity
and independent rights. The projection preserves A, the producing party,
the number, digest, source revision when known and local production date.
It omits B's identifiers, the original title, private assessments and links.
After loss of access to B, re-read only the autonomous copy under its own
permissions in A. A document ID or a matching digest cannot grant access.
Communication requires its own receipt and named participants.

## Joinder review

JoinderReview is private. A recommendation requires a confirmed substantive
connection, a reasoned assessment and affirmative checks on the internal
matter, parties, capacities, jurisdiction, procedures and stages, common
subject and issues, proper administration, strategy, client interest,
deadlines and urgency. These are internal recommendation criteria. The
host verifies underlying facts, capacity and procedural status afresh.

A filed request needs an independently verified filing. It proves no
judicial finding. Record an effective joinder only after checking a
decision covering both proceedings, its explicit reviewed classification
and an exact supporting passage in its reasons or operative part. This can
occur without a request or recommendation. Dismissed and moot assessments
preserve their own reasons. No assessment joins records or serves evidence.

## Versions and migration

Version 0.10.0 adds four independent entities and optional provenance fields.
Publish dependent imports under fresh pins, including law.correspondence 1.4.0
if installed. Preserve the earlier installation when review is incomplete.
The new timestamps use UTC strings with nine fractional digits. The GOL
instance validator currently admits primitive strings for these fields, while
the Python contract enforces the date, zone and canonical spelling.

Use [plan_migration](../link_migration.py) only on authorized active heads
from a single installation, workspace, owner and publication. Supply exact
target pins and distinct stable request IDs. Review the returned SDK batch
and submit the whole connected aggregate via Gateway, subject to its live
checks. For rollback, select the previous publication and prepare another
batch from current heads with new request IDs. Existing bodies, documents,
roles and assertions are preserved in both directions. A rollback with
new-only fields or entities fails closed. Keep those heads pinned and switch
back to the earlier preserved installation instead of discarding data.
Never split a linked batch to bypass the size or endpoint checks.

Version 0.9.0 added typed procedural receipts to law.core. Keep each release
as a separate TimelineEntry. CaseTimeline binds the recipient, earlier request
or decision. A ProceduralEvent can reference its timeline entry. Event and
availability timestamps carry a UTC offset. A postponement preserves the earlier
date even when no replacement is known. A hearing list is not proof of attendance.
Do not collapse an advance direction, an oral summary or proposed disposition
into JudicialDecision.disposition. Keep private plans outside Filing. Its ordered
requested_measures refer to the public requests only.

Version 0.8.0 introduced canonical module names. A definition under another
ontology ID requires separate installation and authorization. Never rewrite a
previous pin. The optional `Filing.brief_number` is the number assigned to the
brief in the proceedings. Document revisions still use `revision_number`.
`Exhibit.produced_on` is the actual production date, independent of the date
of the source document. Omit an unknown value.

The vocabulary uses neutral codes for procedural stage, representation,
decision type and filing kind. Preserve the original definition pins and
review each translation before submitting a linked replacement. Recheck
the active generations of dependent packages even when their own local
vocabulary is unchanged. Source revision and generation remain part of
every definition pin.

Record representation on a participation linked through `Appearance` to a
party and a proceeding. The historical `PartyRepresentative` relation alone
cannot establish that a mandate applies in any specific proceeding.
A dependent application must review the original scope. No activation
automatically converts a mandate or reclassifies a filing.
