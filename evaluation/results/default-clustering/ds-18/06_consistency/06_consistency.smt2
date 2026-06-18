; Auto-generated SMT-LIB2 from requirement BNF
(set-logic QF_NRA)
(set-option :produce-models true)
(set-option :produce-unsat-cores true)
(declare-fun OPERATING_MODE () Enum)
(declare-fun airbag_deployment_time () Real)
(declare-fun alternator_output_current () Real)
(declare-fun battery_capacity () Real)
(declare-fun corrective_torque () Real)
(declare-fun following_distance () Real)
(declare-fun headlamp_power_consumption () Real)
(declare-fun infotainment_display_brightness () Real)
(declare-fun motor_torque_sensor () Real)
(declare-fun route_calculation_time () Real)
(declare-fun speedometer_refresh_time () Real)
(declare-fun state_of_charge () Real)
(declare-fun steering_wheel_torque () Real)
(declare-fun stopping_distance () Real)
(declare-fun suspension_deflection () Real)
(declare-fun trunk_volume () Real)
(declare-fun vehicle_curb_weight () Real)
(declare-fun wheel_slip () Real)
(define-fun ABS ((x Real)) Real (ite (>= x 0.0) x (- x)))
(define-fun MAX ((a Real) (b Real)) Real (ite (>= a b) a b))
(define-fun MIN ((a Real) (b Real)) Real (ite (<= a b) a b))

; Ontology equalities (from 05_ontologies.json)
(assert (= steering_wheel_torque corrective_torque))

; ===== Document: MRS =====
; id=6aa2cbf3-5cf4-4ef0-8025-b5216a5458d0, name=MRS-002
(assert (! (>= trunk_volume 450.0) :named MRS_MRS_002))
; id=309087c5-f847-4601-ad68-45d9fbee9842, name=MRS-003
(assert (! (<= steering_wheel_torque 5.0) :named MRS_MRS_003))
; id=a770bd86-94d6-4448-8672-128f695dd9da, name=MRS-004
(assert (! (< stopping_distance 38.0) :named MRS_MRS_004))
; id=837b459c-06ab-46d4-9f4c-e308ca9b6709, name=MRS-005
(assert (! (<= suspension_deflection 80.0) :named MRS_MRS_005))
; id=47d48381-5c74-48ea-b0f1-870f269564a7, name=MRS-006
(assert (! (< vehicle_curb_weight 1600.0) :named MRS_MRS_006))

; ===== Document: ERS =====
; id=fc8272bc-8f9e-47bf-bff6-ab07453529d8, name=ERS-001
(assert (! (<= headlamp_power_consumption 70.0) :named ERS_ERS_001))
; id=6e9f28b1-b5f3-4d08-9e50-0f0e11605f32, name=ERS-002
(assert (! (>= infotainment_display_brightness 500.0) :named ERS_ERS_002))
; id=f1ad25db-b99e-491e-bba2-a8823007eea0, name=ERS-003
(assert (! (>= battery_capacity 55.0) :named ERS_ERS_003))
; id=7ef1c66f-f02e-4267-9356-74dbc534e14a, name=ERS-004
(assert (! (>= alternator_output_current 120.0) :named ERS_ERS_004))
; id=9625bd25-b5e5-4f36-862a-a72bc176e7b9, name=ERS-005
(assert (! (<= motor_torque_sensor 4.8) :named ERS_ERS_005))
; id=76656638-83f0-47f9-ab31-157e71d7a525, name=ERS-006
(assert (! (<= airbag_deployment_time 20.0) :named ERS_ERS_006))

; ===== Document: SRS =====
; id=56aabf5d-2b21-4a6d-8095-e5c0598cb011, name=SRS-001
(assert (! (> following_distance 2.0) :named SRS_SRS_001))
; id=9dcddefb-7be2-4ffd-a132-873948028260, name=SRS-002
(assert (! (< route_calculation_time 4.0) :named SRS_SRS_002))
; id=4b70d2e6-39a1-4d13-89e7-0fcb6561153c, name=SRS-003
(assert (! (> wheel_slip 5.0) :named SRS_SRS_003))
; id=6a10fc67-f917-4c4d-8d85-3ee3fcd4d273, name=SRS-004
(assert (! (<= speedometer_refresh_time 100.0) :named SRS_SRS_004))
; id=09ee4db1-60c5-4ac4-b562-deba2bb3de23, name=SRS-005
(assert (! (> state_of_charge 20.0) :named SRS_SRS_005))
; id=bb4ef81a-8022-414a-ad43-19915b40b984, name=SRS-006
(assert (! (>= corrective_torque 6.0) :named SRS_SRS_006))

(check-sat)
(get-model)
(get-unsat-core)
(exit)
