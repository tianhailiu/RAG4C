; Auto-generated SMT-LIB2 from requirement BNF
(set-logic QF_NRA)
(set-option :produce-models true)
(set-option :produce-unsat-cores true)
(declare-fun OPERATING_MODE () Enum)
(declare-fun brake_actuator_clamping_load () Real)
(declare-fun brake_force () Real)
(declare-fun brake_pedal_force () Real)
(define-fun ABS ((x Real)) Real (ite (>= x 0.0) x (- x)))
(define-fun MAX ((a Real) (b Real)) Real (ite (>= a b) a b))
(define-fun MIN ((a Real) (b Real)) Real (ite (<= a b) a b))

; Ontology equalities (from 05_ontologies.json)
(assert (= brake_pedal_force brake_force))

; ===== Document: MRS =====
; id=8539cb50-cd33-4636-bc17-eec91380c88b, name=MRS-001
(assert (! (<= brake_pedal_force 500.0) :named MRS_MRS_001))

; ===== Document: ERS =====
; id=08f8aa65-1c25-42f1-9e24-31d1f8c660a1, name=ERS-001
(assert (! (>= brake_actuator_clamping_load 600.0) :named ERS_ERS_001))

; ===== Document: SRS =====
; id=88c88d88-5fc4-4c2f-8f9e-6556e6c0e166, name=SRS-001
(assert (! (<= brake_force 550.0) :named SRS_SRS_001))

(check-sat)
(get-model)
(get-unsat-core)
(exit)
