You are an **automotive systems engineer** responsible for producing a **complete set of requirement specifications** for a **passenger vehicle braking system**.

Generate **THREE separate documents** in plain text format:

1. **Mechanical Requirements Specification (MRS)**
2. **Electronic Requirements Specification (ERS)**
3. **Software Requirements Specification (SRS)**

Each document must contain:

---

### **Introductory Section (rich and self-explained)**

Before listing the requirements, include a detailed **introductory section** with:

1. **System Overview**

   * A comprehensive description of the braking system’s purpose, safety role, and functional scope from the domain (mechanical, electronic, or software).
   * Context of operation (normal, emergency, degraded).

2. **Component Breakdown**

   * List and explain the key components in this domain (mechanical, electronic, or software).
   * Highlight their roles, dependencies, and importance.

3. **Relationships and Interfaces**

   * Explain how components interact with each other and across domains (mechanical <-> electronic <-> software).
   * Describe external interfaces to vehicle systems (e.g., powertrain, ADAS, CAN/FlexRay buses).

4. **Observables Explanation**

   * Provide a glossary-style section explaining the **observables** used in this domain’s requirements.
   * For each observable, define what it means, its units, and typical ranges.
   * Examples:

     * *Pedal force:* driver input force measured in N.
     * *Wheel speed:* measured in km/h or rad/s.
     * *Hydraulic pressure:* measured in MPa.
     * *Control loop cycle time:* measured in ms.

5. **Assumptions, Constraints, and Standards**

   * Environmental assumptions (temperature, vibration, corrosion).
   * Operational constraints (power limits, hydraulic tolerances, timing limits).
   * References to standards (ISO 26262, UNECE R13H, AUTOSAR, SAE J3016, CISPR 25, etc.).

---

### **Requirements Section**

* Each document must contain **at least 10 requirements** (≥ 30 total across all domains).

* Each requirement must follow this format:

  ```
  [Requirement ID] [Title]  
  Description: ...  
  ```

* IDs must be sequential **per document**:

  * MRS-REQ-001 … MRS-REQ-100+
  * ERS-REQ-001 … ERS-REQ-100+
  * SRS-REQ-001 … SRS-REQ-100+

* Each requirement should be **2–3 sentences long**.

* **Introduce synonyms** for observables and use synonyms across documents if possible (e.g., “brake pedal force” in one document while “pedal pressure” in another document; “wheel speed sensor” in one document while “rotational velocity sensor” in another document).

  * Within a single document, always use the **same chosen observable name consistently**.

* **Quantitative values** required where possible, and using UTF-8 symbols (mm, N, MPa, °C, ms, Mbps, etc.).

* Each domain must include:

  * At least **5% of the observables must be synonyms of each other**.
  * At least **5 enumerations** (operating modes, fault states, responses).
  * At least **2 injected inconsistencies on observables** (subtle contradictions in constraints).

* Across the three documents, ensure that **at least 5 observables are shared across domains but expressed with different synonyms**.

  * Example: The mechanical document may use *brake pedal force*, the electronic document may use *pedal effort*, and the software document may use *pedal pressure*.
  * These must be treated as the same observable concept but phrased differently in each domain.

---

### **Output Format**

Clearly separate the three documents with headers:

```
=== Mechanical Requirements Specification (MRS) ===
[Introductory Section]
[10+ mechanical requirements]

=== Electronic Requirements Specification (ERS) ===
[Introductory Section]
[10+ electronic requirements]

=== Software Requirements Specification (SRS) ===
[Introductory Section]
[10+ software requirements]
```

---

**Important Notes:**

* Style must mimic professional **OEM/Tier-1 requirement specifications**.
* Do not shorten or summarize.
* The final output must include **≥ 30 requirements in total** across the three domains.
* Observables must be explained in the introductory section of each document.
* At least **6 inconsistencies across the entire set** (≥ 2 per domain) must be injected deliberately but subtly.

---

👉 Do you want me to also **add an explicit list of the 5 required cross-domain observables** (like brake pedal force / pedal effort / pedal pressure, wheel speed / rotational velocity / slip velocity, etc.) into the prompt itself, so the LLM always knows which ones to enforce?
