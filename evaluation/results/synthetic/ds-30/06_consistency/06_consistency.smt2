; Auto-generated SMT-LIB2 from requirement BNF
(set-logic QF_NRA)
(set-option :produce-models true)
(set-option :produce-unsat-cores true)
(declare-fun OPERATING_MODE () Enum)
(declare-fun adaptive_cruise_control_headway_time () Real)
(declare-fun alternator_current_output () Real)
(declare-fun autonomous_driving_function_velocity () Real)
(declare-fun battery_voltage () Real)
(declare-fun braking_distance () Real)
(declare-fun can_bus_data_rate () Real)
(declare-fun collision_warning_system_trigger_distance () Real)
(declare-fun diagnostic_trouble_code_logging_memory () Real)
(declare-fun door_opening_angle () Real)
(declare-fun ecu_response_time () Real)
(declare-fun fuse_rating () Real)
(declare-fun ground_clearance () Real)
(declare-fun headlamp_luminous_intensity () Real)
(declare-fun hmi_response_latency () Real)
(declare-fun horn_sound_pressure_level () Real)
(declare-fun infotainment_display_brightness () Real)
(declare-fun lane_keeping_assist_speed () Real)
(declare-fun li_ion_energy_storage_pack_capacity () Real)
(declare-fun load_capacity () Real)
(declare-fun navigation_route_recalculation_time () Real)
(declare-fun over_the_air_update_size () Real)
(declare-fun regenerative_braking_control_deceleration () Real)
(declare-fun roof_height () Real)
(declare-fun sensor_sampling_rate () Real)
(declare-fun steering_wheel_rotation () Real)
(declare-fun trunk_volume () Real)
(declare-fun voice_recognition_accuracy () Real)
(declare-fun wheel_diameter () Real)
(declare-fun windshield_thickness () Real)
(define-fun ABS ((x Real)) Real (ite (>= x 0.0) x (- x)))
(define-fun MAX ((a Real) (b Real)) Real (ite (>= a b) a b))
(define-fun MIN ((a Real) (b Real)) Real (ite (<= a b) a b))

; Ontology equalities (from 05_ontologies.json)
(assert (= navigation_route_recalculation_time ecu_response_time))

; ===== Document: MRS =====
; id=dee6c01b-049e-466e-bb6c-7d99763f4627, name=MRS-002
(assert (! (<= wheel_diameter 0.7) :named MRS_MRS_002))
; id=f1c53635-5f05-4bc5-94d3-2b4e04c12d0d, name=MRS-003
(assert (! (>= trunk_volume 450.0) :named MRS_MRS_003))
; id=a3fa7932-5358-4e4e-b01c-c2f18542a59f, name=MRS-004
(assert (! (>= ground_clearance 150.0) :named MRS_MRS_004))
; id=384d7d2a-b714-48fa-a36e-ab2c42b6ee98, name=MRS-005
(assert (! (<= door_opening_angle 65.0) :named MRS_MRS_005))
; id=038f08ba-c8df-4663-bd15-a422891ed118, name=MRS-006
(assert (! (<= steering_wheel_rotation 720.0) :named MRS_MRS_006))
; id=4a04115e-33d6-45bb-8a99-59d8d4d1b583, name=MRS-007
(assert (! (<= load_capacity 550.0) :named MRS_MRS_007))
; id=6577193f-1863-4702-a0fe-b7d354dca2b2, name=MRS-008
(assert (! (>= windshield_thickness 4.0) :named MRS_MRS_008))
; id=223ad3a4-946f-42e9-b2ae-9087c2041387, name=MRS-009
(assert (! (>= roof_height 1.2) :named MRS_MRS_009))
; id=62e3f212-3918-4358-8fb5-1e68b37d2663, name=MRS-010
(assert (! (<= braking_distance 42.0) :named MRS_MRS_010))

; ===== Document: ERS =====
; id=289b1dd1-16b0-48e9-bbb2-bd2201d88598, name=ERS-001
(assert (! (and (>= battery_voltage 11.5) (<= battery_voltage 14.5)) :named ERS_ERS_001))
; id=3cc2e9c9-502b-439d-99fc-2aa6dd0750df, name=ERS-002
(assert (! (<= alternator_current_output 120.0) :named ERS_ERS_002))
; id=4cf799c8-e0df-487f-9cc1-e7527641b13d, name=ERS-003
(assert (! (>= headlamp_luminous_intensity 1200.0) :named ERS_ERS_003))
; id=5ce3669b-918b-4859-8e44-58ef64bdc38a, name=ERS-004
(assert (! (<= infotainment_display_brightness 500.0) :named ERS_ERS_004))
; id=4fd2f294-c1fd-419c-bc6c-4e709f6dbc89, name=ERS-005
(assert (! (< ecu_response_time 10.0) :named ERS_ERS_005))
; id=8f35b5de-3cbd-43d1-8b01-d5415b598f6e, name=ERS-006
(assert (! (>= sensor_sampling_rate 100.0) :named ERS_ERS_006))
; id=57137ca1-a5ce-43c9-8691-62d473792b95, name=ERS-007
(assert (! (<= fuse_rating 30.0) :named ERS_ERS_007))
; id=c1d1a76f-ea8c-40d2-a7cd-bc8c57df6325, name=ERS-008
(assert (! (<= can_bus_data_rate 1.0) :named ERS_ERS_008))
; id=1bc420c5-f970-4252-a0bc-103a7938af91, name=ERS-009
(assert (! (>= horn_sound_pressure_level 105.0) :named ERS_ERS_009))
; id=583ffbc1-65c0-4233-8b00-2754289d4430, name=ERS-010
(assert (! (>= li_ion_energy_storage_pack_capacity 40.0) :named ERS_ERS_010))

; ===== Document: SRS =====
; id=876a233f-9f4e-42ce-bbd6-917222b1dcd9, name=SRS-001
(assert (! (>= adaptive_cruise_control_headway_time 2.0) :named SRS_SRS_001))
; id=d5f41d2a-b1a0-4bbb-aa8a-b31c6da4915a, name=SRS-002
(assert (! (<= navigation_route_recalculation_time 3.0) :named SRS_SRS_002))
; id=e67e87a0-cb79-485c-9313-e4df58908016, name=SRS-003
(assert (! (and (>= lane_keeping_assist_speed 60.0) (<= lane_keeping_assist_speed 180.0)) :named SRS_SRS_003))
; id=8ebac7f7-8c0a-4cdb-afba-5de89b184fb6, name=SRS-004
(assert (! (>= voice_recognition_accuracy 90.0) :named SRS_SRS_004))
; id=ef89bb0a-9dd3-4e17-a30e-c1eed48bc108, name=SRS-005
(assert (! (>= diagnostic_trouble_code_logging_memory 2000.0) :named SRS_SRS_005))
; id=42651b76-1f7c-45a8-9123-3a0425bd9fe8, name=SRS-006
(assert (! (<= over_the_air_update_size 500.0) :named SRS_SRS_006))
; id=57cd9221-b8d2-49e6-bb7d-5fe1f124f929, name=SRS-007
(assert (! (< hmi_response_latency 200.0) :named SRS_SRS_007))
; id=1d7dd93b-a706-4413-ad6c-0fffc1422ba7, name=SRS-008
(assert (! (= collision_warning_system_trigger_distance 20.0) :named SRS_SRS_008))
; id=8caa4f08-f850-4947-b050-6e48638b9162, name=SRS-009
(assert (! (>= regenerative_braking_control_deceleration 2.0) :named SRS_SRS_009))
; id=a5dbb9c4-cd48-4a9f-b87e-a54e7c815620, name=SRS-010
(assert (! (<= autonomous_driving_function_velocity 140.0) :named SRS_SRS_010))

(check-sat)
(get-model)
(get-unsat-core)
(exit)
