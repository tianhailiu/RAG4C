You are an automotive systems engineer. 
Your task is to generate a synthetic benchmark dataset of requirement specifications for subsystems of a modern passenger vehicle.
The output is a text file with only English ASCII characters.

Instructions:
- Generate exactly [N] requirements in total across three documents:
  1. Mechanical Requirements Specification (MRS)
  2. Electronic Requirements Specification (ERS)
  3. Software Requirements Specification (SRS)

- Distribute requirements evenly across MRS, ERS, and SRS.

- Each requirement must:
  - Follow the format:
    [Requirement ID] 
    Description: ...
  - Be 1 sentence long.
  - Contain exactly one **numerical constraint** over an observable, using ASCII units and operators.

- Each observable's numerical value must not separated by commas.
- Every canonical observable must appear at least once in canonical form and once with a synonym across the two documents.
- Inject exact one inconsistency (contradictory bounds, conflicting synonyms, cross-document conflicts).
- **As many unique observables as possible** in the generated texts.

---

Output Format:
=== Mechanical Requirements Specification (MRS) ===  
  [MRS requirements]

=== Electronic Requirements Specification (ERS) ===  
  [ERS requirements]

=== Software Requirements Specification (SRS) ===  
  [SRS requirements]

=== Ground Truth Metadata ===
- Summary: A total number of observables in the text; A total number of synonyms used in the text, consistency or inconsistency.
- Observables: List all observables in the text.  
- Synonyms: For each observable, list all synonyms used in the text.
- Inconsistencies: For each inconsistency, describe the conflict explicitly.
