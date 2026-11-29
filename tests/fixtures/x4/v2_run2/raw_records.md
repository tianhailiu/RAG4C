# Raw records from tests/fixtures/x4/v2_run2

Totals: ENUMTYPE 2, OBSERVABLE 14, RELATION 1, REQUIREMENT 9, SYSTEM 19, CARRIES 3, CONTAINS 8, COVERS 12, HAS_OBSERVABLE 12

## des.txt  (1 text unit)

- SYSTEM      AIRFRAME: definition=Airframe with an integrated payload bay
    evidence: an airframe with an integrated payload bay
- SYSTEM      BATTERY_PACK: definition=Battery pack of the quadcopter
    evidence: a battery pack
- SYSTEM      MOTOR: definition=Motor of a propulsion unit
    evidence: Each propulsion unit consists of a motor
- SYSTEM      PAYLOAD: definition=Item carried in the payload bay that is not a component of the quadcopter
    evidence: The payload is carried in the payload bay; it is not a component of the quadcopter.
- SYSTEM      PAYLOAD_BAY: definition=Bay integrated into the airframe where the payload is carried
    evidence: The X4 delivery quadcopter consists of an airframe with an integrated payload bay, a battery pack, and four identical propulsion units.
- SYSTEM      PROPELLER: definition=Propeller of a propulsion unit
    evidence: Each propulsion unit consists of a motor, a propeller, and a speed controller.
- SYSTEM      PROPULSION_UNIT: definition=One of four identical units, each consisting of a motor, a propeller, and a speed controller
    evidence: Each propulsion unit consists of a motor, a propeller, and a speed controller.
- SYSTEM      SPEED_CONTROLLER: definition=Speed controller of a propulsion unit
    evidence: Each propulsion unit consists of a motor, a propeller, and a speed controller.
- SYSTEM      X4_DELIVERY_QUADCOPTER: definition=Delivery quadcopter consisting of an airframe with an integrated payload bay, a battery pack, and four identical propulsion units ; parts_complete=yes
    evidence: The quadcopter has no other components.

- CARRIES        PAYLOAD_BAY -> PAYLOAD
    evidence: The payload is carried in the payload bay
- CONTAINS       AIRFRAME -> PAYLOAD_BAY: multiplicity=1
    evidence: an airframe with an integrated payload bay
- CONTAINS       PROPULSION_UNIT -> MOTOR: multiplicity=1
    evidence: Each propulsion unit consists of a motor
- CONTAINS       PROPULSION_UNIT -> PROPELLER: multiplicity=1
    evidence: Each propulsion unit consists of a motor, a propeller, and a speed controller.
- CONTAINS       PROPULSION_UNIT -> SPEED_CONTROLLER: multiplicity=1
    evidence: Each propulsion unit consists of a motor, a propeller, and a speed controller.
- CONTAINS       X4_DELIVERY_QUADCOPTER -> AIRFRAME: multiplicity=1
    evidence: The X4 delivery quadcopter consists of an airframe
- CONTAINS       X4_DELIVERY_QUADCOPTER -> BATTERY_PACK: multiplicity=1
    evidence: The X4 delivery quadcopter consists of an airframe with an integrated payload bay, a battery pack, and four identical propulsion units.
- CONTAINS       X4_DELIVERY_QUADCOPTER -> PROPULSION_UNIT: multiplicity=4 ; identical=yes
    evidence: four identical propulsion units

## ers.txt  (1 text unit)

- SYSTEM      BATTERY_PACK: definition=Selected battery pack
    evidence: The selected battery pack
- OBSERVABLE  BATTERY_PACK_MASS: term=mass ; kind=mass ; unit_as_written=kg ; definition=Mass of the selected battery pack
    evidence: The selected battery pack has a mass of 0.85 kg.
- REQUIREMENT ERS-01: modality=fact ; then=battery_pack_mass = 0.85[kg]
    evidence: ERS-01: The selected battery pack has a mass of 0.85 kg.

- COVERS         ERS-01 -> BATTERY_PACK_MASS
    evidence: The selected battery pack has a mass of 0.85 kg.
- HAS_OBSERVABLE BATTERY_PACK -> BATTERY_PACK_MASS: stated=yes
    evidence: The selected battery pack has a mass of 0.85 kg.

## fcs.txt  (1 text unit)

- SYSTEM      DRONE: definition=Drone with propulsion units that carries the payload under the stated condition
    evidence: With the payload on board, the thrust-to-weight ratio of the drone, TWR = T/(m*g), shall be at least 2, where T is the total maximum static thrust of all propulsion units of the drone, m is the all-up weight (AUW) of the drone, and g = 9.81 m/s^2.
- SYSTEM      PAYLOAD: definition=Item carried on board the drone under the stated condition
    evidence: With the payload on board
- SYSTEM      PROPULSION_UNIT: definition=Propulsion unit of the drone
    evidence: all propulsion units of the drone
- OBSERVABLE  DRONE_ALL_UP_WEIGHT: term=all-up weight (AUW) of the drone ; kind=weight ; state=all-up ; symbol=m ; definition=All-up weight (AUW) of the drone
    evidence: m is the all-up weight (AUW) of the drone
- OBSERVABLE  DRONE_PROPULSION_UNIT_TOTAL_MAXIMUM_STATIC_THRUST: term=total maximum static thrust of all propulsion units of the drone ; kind=force ; statistic=max ; aggregation=total ; over=propulsion_unit ; state=static ; symbol=T ; definition=Total maximum static thrust of all propulsion units of the drone
    evidence: T is the total maximum static thrust of all propulsion units of the drone
- OBSERVABLE  DRONE_THRUST_TO_WEIGHT_RATIO: term=thrust-to-weight ratio of the drone ; kind=ratio ; symbol=TWR ; definition=Thrust-to-weight ratio of the drone
    evidence: the thrust-to-weight ratio of the drone, TWR = T/(m*g)
- REQUIREMENT FCS-01: modality=shall ; when_text=With the payload on board ; then=drone_thrust_to_weight_ratio >= 2
    evidence: FCS-01: With the payload on board, the thrust-to-weight ratio of the drone, TWR = T/(m*g), shall be at least 2, where T is the total maximum static thrust of all propulsion units of the drone, m is the all-up weight (AUW) of the drone, and g = 9.81 m/s^2.
- RELATION    FCS-01_R1: expression=TWR = T/(m*g) ; symbols=TWR:drone_thrust_to_weight_ratio, T:drone_propulsion_unit_total_maximum_static_thrust, m:drone_all_up_weight, g:9.81[m/s^2]
    evidence: TWR = T/(m*g)

- CARRIES        DRONE -> PAYLOAD
    evidence: With the payload on board, the thrust-to-weight ratio of the drone
- CONTAINS       DRONE -> PROPULSION_UNIT
    evidence: all propulsion units of the drone
- COVERS         FCS-01 -> DRONE_THRUST_TO_WEIGHT_RATIO
    evidence: the thrust-to-weight ratio of the drone, TWR = T/(m*g), shall be at least 2
- HAS_OBSERVABLE DRONE -> DRONE_ALL_UP_WEIGHT: stated=yes
    evidence: the all-up weight (AUW) of the drone
- HAS_OBSERVABLE DRONE -> DRONE_PROPULSION_UNIT_TOTAL_MAXIMUM_STATIC_THRUST: stated=yes
    evidence: the total maximum static thrust of all propulsion units of the drone
- HAS_OBSERVABLE DRONE -> DRONE_THRUST_TO_WEIGHT_RATIO: stated=yes
    evidence: the thrust-to-weight ratio of the drone

## mrs.txt  (1 text unit)

- SYSTEM      AIRFRAME: definition=Structure required to withstand the specified landing loads
    evidence: The airframe mass shall be at least 1000 g to withstand the specified landing loads.
- OBSERVABLE  AIRFRAME_MASS: term=airframe mass ; kind=mass ; unit_as_written=g ; definition=Mass of the airframe
    evidence: The airframe mass shall be at least 1000 g
- REQUIREMENT MRS-01: modality=shall ; then=airframe_mass >= 1000[g]
    evidence: MRS-01: The airframe mass shall be at least 1000 g to withstand the specified landing loads.

- COVERS         MRS-01 -> AIRFRAME_MASS
    evidence: The airframe mass shall be at least 1000 g
- HAS_OBSERVABLE AIRFRAME -> AIRFRAME_MASS: stated=yes
    evidence: The airframe mass

## prs.txt  (1 text unit)

- SYSTEM      PROPELLER: definition=Item with a rotational speed limit
    evidence: The rotational speed of each propeller shall not exceed 9000 rpm.
- SYSTEM      PROPULSION_UNIT: definition=Unit with a stated mass and a maximum static thrust limit
    evidence: The maximum static thrust of each propulsion unit shall not exceed 1.8 kgf.
- OBSERVABLE  PROPELLER_ROTATIONAL_SPEED: term=rotational speed ; kind=rotational frequency ; aggregation=per_instance ; unit_as_written=rpm ; definition=Rotational speed of each propeller
    evidence: The rotational speed of each propeller shall not exceed 9000 rpm.
- OBSERVABLE  PROPULSION_UNIT_MASS: term=mass ; kind=mass ; aggregation=per_instance ; unit_as_written=g ; definition=Mass of each propulsion unit
    evidence: Each propulsion unit has a mass of 120 g.
- OBSERVABLE  PROPULSION_UNIT_MAXIMUM_STATIC_THRUST: term=maximum static thrust ; kind=force ; statistic=max ; aggregation=per_instance ; state=static ; unit_as_written=kgf ; definition=Maximum static thrust of each propulsion unit
    evidence: The maximum static thrust of each propulsion unit shall not exceed 1.8 kgf.
- REQUIREMENT PRS-01: modality=fact ; then=propulsion_unit_mass = 120[g]
    evidence: PRS-01: Each propulsion unit has a mass of 120 g.
- REQUIREMENT PRS-02: modality=shall ; then=propulsion_unit_maximum_static_thrust <= 1.8[kgf]
    evidence: PRS-02: The maximum static thrust of each propulsion unit shall not exceed 1.8 kgf.
- REQUIREMENT PRS-03: modality=shall ; then=propeller_rotational_speed <= 9000[rpm]
    evidence: PRS-03: The rotational speed of each propeller shall not exceed 9000 rpm.

- COVERS         PRS-01 -> PROPULSION_UNIT_MASS
    evidence: Each propulsion unit has a mass of 120 g.
- COVERS         PRS-02 -> PROPULSION_UNIT_MAXIMUM_STATIC_THRUST
    evidence: The maximum static thrust of each propulsion unit shall not exceed 1.8 kgf.
- COVERS         PRS-03 -> PROPELLER_ROTATIONAL_SPEED
    evidence: The rotational speed of each propeller shall not exceed 9000 rpm.
- HAS_OBSERVABLE PROPELLER -> PROPELLER_ROTATIONAL_SPEED: stated=yes
    evidence: The rotational speed of each propeller
- HAS_OBSERVABLE PROPULSION_UNIT -> PROPULSION_UNIT_MASS: stated=yes
    evidence: Each propulsion unit has a mass of 120 g.
- HAS_OBSERVABLE PROPULSION_UNIT -> PROPULSION_UNIT_MAXIMUM_STATIC_THRUST: stated=yes
    evidence: The maximum static thrust of each propulsion unit

## sys.txt  (1 text unit)

- SYSTEM      DRONE: definition=Drone required to carry a payload
    evidence: The drone shall carry a payload with a mass of 1.5 kg.
- SYSTEM      PAYLOAD: definition=Item to be carried by the drone
    evidence: The drone shall carry a payload with a mass of 1.5 kg.
- OBSERVABLE  DRONE_TAKE_OFF_MASS: term=take-off mass of the drone ; kind=mass ; state=take-off ; scope=+payload ; unit_as_written=kg ; definition=Take-off mass of the drone including the payload
    evidence: The take-off mass of the drone, including the payload, shall be less than 4 kg.
- OBSERVABLE  PAYLOAD_MASS: term=mass ; kind=mass ; unit_as_written=kg ; definition=Mass of the payload
    evidence: a payload with a mass of 1.5 kg
- REQUIREMENT SYS-01: modality=shall ; then=payload_mass = 1.5[kg]
    evidence: SYS-01: The drone shall carry a payload with a mass of 1.5 kg.
- REQUIREMENT SYS-02: modality=shall ; then=drone_take_off_mass < 4[kg]
    evidence: SYS-02: The take-off mass of the drone, including the payload, shall be less than 4 kg.

- CARRIES        DRONE -> PAYLOAD
    evidence: The drone shall carry a payload with a mass of 1.5 kg.
- COVERS         SYS-01 -> PAYLOAD_MASS
    evidence: The drone shall carry a payload with a mass of 1.5 kg.
- COVERS         SYS-02 -> DRONE_TAKE_OFF_MASS
    evidence: The take-off mass of the drone, including the payload, shall be less than 4 kg.
- HAS_OBSERVABLE DRONE -> DRONE_TAKE_OFF_MASS: stated=yes
    evidence: The take-off mass of the drone
- HAS_OBSERVABLE PAYLOAD -> PAYLOAD_MASS: stated=yes
    evidence: a payload with a mass of 1.5 kg

## tst.txt  (1 text unit)

- SYSTEM      PROPELLER: definition=Item whose revolutions were counted in the endurance test
    evidence: each propeller completed 2400 revolutions in 15 s.
- OBSERVABLE  PROPELLER_DURATION: kind=duration ; aggregation=per_instance ; unit_as_written=s ; definition=Time in which each propeller completed the stated revolutions
    evidence: each propeller completed 2400 revolutions in 15 s.
- OBSERVABLE  PROPELLER_REVOLUTIONS: term=revolutions ; kind=number of revolutions ; aggregation=per_instance ; definition=Number of revolutions completed by each propeller
    evidence: each propeller completed 2400 revolutions
- OBSERVABLE  TEST: term=test ; kind=enumeration ; enum_type=test_type ; definition=Test in which the result was reported
    evidence: In the endurance test
- OBSERVABLE  THROTTLE: term=throttle ; kind=enumeration ; enum_type=throttle_type ; definition=Throttle setting during the test
    evidence: at full throttle
- REQUIREMENT TST-01: modality=test ; when=test = ENDURANCE AND throttle = FULL ; when_text=In the endurance test at full throttle ; then=propeller_revolutions = 2400 AND propeller_duration = 15[s]
    evidence: TST-01: In the endurance test at full throttle, each propeller completed 2400 revolutions in 15 s.
- ENUMTYPE    TEST_TYPE: values=ENDURANCE
    evidence: the endurance test
- ENUMTYPE    THROTTLE_TYPE: values=FULL
    evidence: full throttle

- COVERS         TST-01 -> PROPELLER_DURATION
    evidence: each propeller completed 2400 revolutions in 15 s.
- COVERS         TST-01 -> PROPELLER_REVOLUTIONS
    evidence: each propeller completed 2400 revolutions
- COVERS         TST-01 -> TEST
    evidence: In the endurance test
- COVERS         TST-01 -> THROTTLE
    evidence: at full throttle
- HAS_OBSERVABLE PROPELLER -> PROPELLER_DURATION: stated=yes
    evidence: each propeller completed 2400 revolutions in 15 s.
- HAS_OBSERVABLE PROPELLER -> PROPELLER_REVOLUTIONS: stated=yes
    evidence: each propeller completed 2400 revolutions

## Issues (0)

