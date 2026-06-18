; Auto-generated SMT-LIB2 from requirement BNF
(set-logic QF_NRA)
(set-option :produce-models true)
(set-option :produce-unsat-cores true)
(declare-fun OPERATING_MODE () Enum)
(declare-fun accumulator_voltage () Real)
(declare-fun brake_disc_thickness () Real)
(declare-fun braking_rotor_thickness () Real)
(declare-fun chassis_yield_strength () Real)
(declare-fun data_bus_throughput () Real)
(declare-fun diagnostic_response_time () Real)
(declare-fun ecu_cycle_time () Real)
(declare-fun electronic_control_unit_clock_frequency () Real)
(declare-fun steering_column_torque () Real)
(define-fun ABS ((x Real)) Real (ite (>= x 0.0) x (- x)))
(define-fun MAX ((a Real) (b Real)) Real (ite (>= a b) a b))
(define-fun MIN ((a Real) (b Real)) Real (ite (<= a b) a b))

; Ontology equalities (from 05_ontologies.json)
(assert (= braking_rotor_thickness brake_disc_thickness))
(assert (= electronic_control_unit_clock_frequency ecu_cycle_time))

; ===== Document: MRS =====
; id=a3603d4f-5122-40dc-b38a-7a3655e1fce9, name=MRS-001
(assert (! (>= brake_disc_thickness 25.0) :named MRS_MRS_001))
; id=8ae78a59-1a51-4601-b03e-b3ac2b1d2765, name=MRS-002
(assert (! (<= steering_column_torque 150.0) :named MRS_MRS_002))
; id=d4815ce7-e7c7-47d3-ba2f-533122285c2d, name=MRS-003
(assert (! (>= chassis_yield_strength 250.0) :named MRS_MRS_003))

; ===== Document: ERS =====
; id=2af41940-cdd0-4dce-a43f-24c431d91867, name=ERS-001
(assert (! (<= braking_rotor_thickness 20.0) :named ERS_ERS_001))
; id=beb60256-8b21-4e01-8ede-6ba1e4c46478, name=ERS-002
(assert (! (>= accumulator_voltage 12.0) :named ERS_ERS_002))
; id=93aca24f-b850-4c48-b9d0-fdd45b996fb7, name=ERS-003
(assert (! (= electronic_control_unit_clock_frequency 200.0) :named ERS_ERS_003))

; ===== Document: SRS =====
; id=c264a220-ef56-4b38-8087-8fe85f98c660, name=SRS-001
(assert (! (<= diagnostic_response_time 50.0) :named SRS_SRS_001))
; id=226f86e5-977e-4638-8656-e6bdf8d2221d, name=SRS-002
(assert (! (>= data_bus_throughput 100.0) :named SRS_SRS_002))
; id=f0aa0e11-9c41-4ff0-81f4-864e765fef40, name=SRS-003
(assert (! (<= ecu_cycle_time 5.0) :named SRS_SRS_003))

(check-sat)
(get-model)
(get-unsat-core)
(exit)
