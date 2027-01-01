# Legal ontology

Law 0.5.0 supplies shared vocabulary to independently installed applications.
Use a new installation for this generation. Keep earlier definition pins
with their original installations. Deploy in dependency order.

| Module | Version | Scope |
| --- | --- | --- |
| [law.core](core.gol) | 0.9.0 | Legal orders, matters, proceedings, parties, decisions, legal sources and operational records |
| [law.filings](filings.gol) | 0.9.0 | Filings, revisions, claims and authors |
| [law.arguments](arguments.gol) | 0.9.0 | Arguments and their supporting authorities |
| [law.evidence](evidence.gol) | 0.9.0 | Allegations, assessments, documentary exhibits and judicial findings |
| [law.litigation](litigation.gol) | 0.9.0 | Procedural events, notices and provisional deadlines |
| [law.correspondence](correspondence.gol) | 1.3.0 | Optional integration with Utils 1.1.0 |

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

## Versions and migration

Version 0.9.0 adds typed procedural receipts to law.core. Keep each release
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
