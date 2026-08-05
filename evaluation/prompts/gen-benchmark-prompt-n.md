You are an automotive systems engineer. 
Your task is to generate a synthetic benchmark dataset of requirement specifications for subsystems of a modern passenger vehicle.
The output is a text file with only English ASCII characters.

Instructions:
- Generate exactly [N] requirements in one text document.
- The document must contain four sections: one system-model section followed by three requirement sections:
  1. System Model
  2. Mechanical Requirements Specification (MRS)
  3. Electronic Requirements Specification (ERS)
  4. Software Requirements Specification (SRS)

- Distribute the [N] requirements evenly across the MRS, ERS, and SRS sections.

- Each requirement must:
  - Follow the format:
    [Requirement ID]
    Description: ...
  - Be 1 sentence long.
  - Contain exactly one **numerical constraint** over an observable, using ASCII units and operators.

- Each observable's numerical value must not separated by commas.
- Every canonical observable must appear at least once in canonical form and once with a synonym across the at least two requirement sections.
- Inject exactly one inconsistency (contradictory value or bounds, or a cross-requirement-section conflict).
- **As many unique observables as possible** in the generated texts.

---

Output Format:
=====System Model=====
[System descriptions]

===Mechanical Requirements Specification (MRS)===
[MRS-001]
Description: ...
...
[MRS-N/3]
Description: ...

===Electronic Requirements Specification (ERS)===
[ERS-001]
Description: ...
...
[ERS-N/3]
Description: ...

===Software Requirements Specification (SRS)===
[SRS-001]
Description: ...
...
[SRS-N/3]
Description: ...

=== Ground Truth Metadata ===
Summary: A total number of observables in the text; a total number of synonyms used in the text; consistency or inconsistency status.
Observables: List all observables in the text.
Synonyms: For each observable, list all synonyms used in the text.
Inconsistencies: For each inconsistency, describe the conflict explicitly.

Formatting rules:
- Generate one text document only; do not label or generate separate documents.
- Put the system overview and system/component descriptions only under `=====System Model=====`.
- Use exactly one section header for each specification and place the requirements directly below its header.
- Put `=== Ground Truth Metadata ===` after the SRS section as the final section of the document.
- Make the metadata exhaustive and derive it only from the generated System Model, MRS, ERS, and SRS content.
- Include every observable, every synonym-to-observable mapping, and the exact single injected inconsistency in the metadata.
- Put each requirement ID on its own line, followed immediately by its `Description:` line.
- Use sequential IDs beginning at 001 within each requirement section: `[MRS-001]`, `[ERS-001]`, and `[SRS-001]`.
- Do not add a title, Markdown fences, tables, or any content outside these five sections.
