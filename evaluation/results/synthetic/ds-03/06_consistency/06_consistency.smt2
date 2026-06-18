; Auto-generated SMT-LIB2 from requirement BNF
(set-logic QF_NRA)
(set-option :produce-models true)
(set-option :produce-unsat-cores true)
(declare-fun OPERATING_MODE () Enum)
(declare-fun brake_actuator_clamping_load () Real)
(declare-fun brake_force () Real)
(define-fun ABS ((x Real)) Real (ite (>= x 0.0) x (- x)))
(define-fun MAX ((a Real) (b Real)) Real (ite (>= a b) a b))
(define-fun MIN ((a Real) (b Real)) Real (ite (<= a b) a b))

; Ontology equalities (from 05_ontologies.json)
(assert (= brake_force brake_actuator_clamping_load))
(declare-fun brake_pedal_force () Real)
(assert (= brake_pedal_force brake_actuator_clamping_load))

; ===== Document: ERS =====
; id=5a808d64-fb21-4a41-b37a-80a69113ddfb, name=ERS-001
(assert (! (>= brake_actuator_clamping_load 600.0) :named ERS_ERS_001))

; ===== Document: SRS =====
; id=690cd4d5-1f5c-459a-8888-83b10318cb5b, name=SRS-001
(assert (! (<= brake_force 550.0) :named SRS_SRS_001))

(check-sat)
(get-model)
(get-unsat-core)
(exit)
