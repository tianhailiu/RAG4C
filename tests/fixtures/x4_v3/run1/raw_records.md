# Raw records from /home/tianhai/projects/RAG4C/tmp/graphrag/rag4c_graphrag_1796046434_339023_2f08f0be/output

Totals: ENUMTYPE 5, OBSERVABLE 30, RELATION 3, REQUIREMENT 9, SYSTEM 28, CARRIES 5, CONSUMES 2, CONTAINS 14, COVERS 13, HAS_OBSERVABLE 25, PRODUCES 2

## des.txt  (1 text unit)

- SYSTEM      AIRFRAME: definition=Airframe with an integrated payload bay
    evidence: an airframe with an integrated payload bay
- SYSTEM      BATTERY_PACK: definition=Battery pack of the drone
    evidence: a battery pack
- SYSTEM      DRONE: definition=Drone with an airframe, a battery pack, and four identical propulsion units ; parts_complete=yes
    evidence: The drone has no other components.
- SYSTEM      MOTOR: definition=Motor of a propulsion unit
    evidence: Each propulsion unit consists of a motor
- SYSTEM      PAYLOAD: definition=Item carried in the payload bay and not a component of the drone
    evidence: The payload is carried in the payload bay; it is not a component of the drone.
- SYSTEM      PAYLOAD_BAY: definition=Payload bay integrated into the airframe
    evidence: an airframe with an integrated payload bay
- SYSTEM      PROPELLER: definition=Propeller of a propulsion unit
    evidence: a propeller
- SYSTEM      PROPULSION_UNIT: definition=One of four identical propulsion units, each with a motor, a propeller, and a speed controller ; parts_complete=yes
    evidence: Each propulsion unit consists of a motor, a propeller, and a speed controller.
- SYSTEM      SPEED_CONTROLLER: definition=Speed controller of a propulsion unit
    evidence: a speed controller

- CARRIES        PAYLOAD_BAY -> PAYLOAD
    evidence: The payload is carried in the payload bay
- CONTAINS       AIRFRAME -> PAYLOAD_BAY: multiplicity=1
    evidence: an airframe with an integrated payload bay
- CONTAINS       DRONE -> AIRFRAME: multiplicity=1
    evidence: The drone consists of an airframe with an integrated payload bay
- CONTAINS       DRONE -> BATTERY_PACK: multiplicity=1
    evidence: The drone consists of an airframe with an integrated payload bay, a battery pack, and four identical propulsion units.
- CONTAINS       DRONE -> PROPULSION_UNIT: multiplicity=4 ; identical=yes
    evidence: The drone consists of an airframe with an integrated payload bay, a battery pack, and four identical propulsion units.
- CONTAINS       PROPULSION_UNIT -> MOTOR: multiplicity=1
    evidence: Each propulsion unit consists of a motor, a propeller, and a speed controller.
- CONTAINS       PROPULSION_UNIT -> PROPELLER: multiplicity=1
    evidence: Each propulsion unit consists of a motor, a propeller, and a speed controller.
- CONTAINS       PROPULSION_UNIT -> SPEED_CONTROLLER: multiplicity=1
    evidence: Each propulsion unit consists of a motor, a propeller, and a speed controller.

## ers.txt  (1 text unit)

- SYSTEM      BATTERY_PACK: definition=Battery pack
    evidence: The battery pack has a mass of 0.85 kg.
- OBSERVABLE  BATTERY_PACK_MASS: term=mass ; kind=mass ; unit_as_written=kg ; definition=Mass of the battery pack
    evidence: The battery pack has a mass of 0.85 kg.
- REQUIREMENT ERS-01: modality=fact ; then=battery_pack_mass = 0.85[kg]
    evidence: ERS-01: The battery pack has a mass of 0.85 kg.

- COVERS         ERS-01 -> BATTERY_PACK_MASS
    evidence: The battery pack has a mass of 0.85 kg.
- HAS_OBSERVABLE BATTERY_PACK -> BATTERY_PACK_MASS: stated=yes
    evidence: The battery pack has a mass of 0.85 kg.

## fcs.txt  (1 text unit)

- SYSTEM      DRONE: definition=Drone with propulsion units and a payload on board under FCS-01
    evidence: With the payload on board, the thrust-to-weight ratio of the drone
- SYSTEM      PAYLOAD: definition=Item carried on board the drone under FCS-01
    evidence: With the payload on board
- SYSTEM      PROPULSION_UNIT: definition=Propulsion unit of the drone
    evidence: all propulsion units of the drone
- OBSERVABLE  DRONE_TAKE_OFF_MASS: term=take-off mass of the drone ; kind=mass ; state=take-off ; symbol=m ; definition=Mass of the drone at take-off
    evidence: m is the take-off mass of the drone
- OBSERVABLE  DRONE_THRUST_TO_WEIGHT_RATIO: term=thrust-to-weight ratio of the drone ; kind=ratio ; symbol=TWR ; definition=Thrust-to-weight ratio of the drone defined by TWR = T/(m*g)
    evidence: the thrust-to-weight ratio of the drone, TWR = T/(m*g)
- OBSERVABLE  DRONE_TOTAL_MAXIMUM_STATIC_THRUST: term=total maximum static thrust of all propulsion units of the drone ; kind=force ; statistic=max ; aggregation=total ; over=propulsion_unit ; state=static ; symbol=T ; definition=Total maximum static thrust of all propulsion units of the drone
    evidence: T is the total maximum static thrust of all propulsion units of the drone
- OBSERVABLE  PAYLOAD_STATE: term=payload on board ; kind=enumeration ; enum_type=payload_state_type ; definition=On-board status of the payload
    evidence: With the payload on board
- REQUIREMENT FCS-01: modality=shall ; when=payload_state = ON_BOARD ; when_text=With the payload on board ; then=drone_thrust_to_weight_ratio >= 2
    evidence: FCS-01: With the payload on board, the thrust-to-weight ratio of the drone, TWR = T/(m*g), shall be at least 2, where T is the total maximum static thrust of all propulsion units of the drone, m is the take-off mass of the drone, and g = 9.81 m/s^2.
- RELATION    FCS-01_R1: expression=TWR = T/(m*g) ; symbols=TWR:drone_thrust_to_weight_ratio, T:drone_total_maximum_static_thrust, m:drone_take_off_mass, g:9.81[m/s^2]
    evidence: TWR = T/(m*g)
- ENUMTYPE    PAYLOAD_STATE_TYPE: values=ON_BOARD
    evidence: With the payload on board

- CARRIES        DRONE -> PAYLOAD
    evidence: With the payload on board, the thrust-to-weight ratio of the drone
- CONTAINS       DRONE -> PROPULSION_UNIT
    evidence: all propulsion units of the drone
- COVERS         FCS-01 -> DRONE_THRUST_TO_WEIGHT_RATIO
    evidence: the thrust-to-weight ratio of the drone, TWR = T/(m*g), shall be at least 2
- COVERS         FCS-01 -> PAYLOAD_STATE
    evidence: With the payload on board
- HAS_OBSERVABLE DRONE -> DRONE_TAKE_OFF_MASS: stated=yes
    evidence: the take-off mass of the drone
- HAS_OBSERVABLE DRONE -> DRONE_THRUST_TO_WEIGHT_RATIO: stated=yes
    evidence: the thrust-to-weight ratio of the drone
- HAS_OBSERVABLE DRONE -> DRONE_TOTAL_MAXIMUM_STATIC_THRUST: stated=no
    evidence: the total maximum static thrust of all propulsion units of the drone
- HAS_OBSERVABLE PAYLOAD -> PAYLOAD_STATE: stated=yes
    evidence: With the payload on board

## gls.txt  (1 text unit)

- SYSTEM      AIRFRAME: definition=The load-bearing structure of the drone
    evidence: Airframe: the load-bearing structure of the drone.
- SYSTEM      BATTERY_PACK: definition=The rechargeable battery that supplies electrical energy to the drone
    evidence: Battery pack: the rechargeable battery that supplies electrical energy to the drone.
- SYSTEM      DRONE: definition=The X4 delivery quadcopter, an unmanned aircraft that transports a payload
    evidence: Drone: the X4 delivery quadcopter, an unmanned aircraft that transports a payload.
- SYSTEM      MOTOR: definition=The electric motor of a propulsion unit that turns the propeller
    evidence: Motor: the electric motor of a propulsion unit that turns the propeller.
- SYSTEM      PAYLOAD: definition=The goods that the drone transports
    evidence: Payload: the goods that the drone transports.
- SYSTEM      PAYLOAD_BAY: definition=The compartment of the airframe in which the payload is carried
    evidence: Payload bay: the compartment of the airframe in which the payload is carried.
- SYSTEM      PROPELLER: definition=The rotating blades of a propulsion unit
    evidence: Propeller: the rotating blades of a propulsion unit.
- SYSTEM      PROPULSION_UNIT: definition=An assembly that produces thrust to lift the drone
    evidence: Propulsion unit: an assembly that produces thrust to lift the drone.
- SYSTEM      SPEED_CONTROLLER: definition=The electronic controller of a propulsion unit that sets the motor speed
    evidence: Speed controller: the electronic controller of a propulsion unit that sets the motor speed.
- OBSERVABLE  AIRFRAME_LANDING_LOADS: term=Landing loads ; kind=force ; state=landing ; definition=The forces that act on the airframe during landing
    evidence: Landing loads: the forces that act on the airframe during landing.
- OBSERVABLE  DRONE_TAKE_OFF_MASS: term=Take-off mass ; kind=mass ; state=take-off ; definition=The total mass of the drone at take-off
    evidence: Take-off mass: the total mass of the drone at take-off.
- OBSERVABLE  DRONE_TEST: term=test ; kind=enumeration ; enum_type=test_type ; definition=Type of test of the drone
    evidence: Endurance test: a test in which the drone operates continuously to check its durability.
- OBSERVABLE  DRONE_THRUST_TO_WEIGHT_RATIO: term=Thrust-to-weight ratio ; kind=ratio ; symbol=TWR ; definition=The ratio of the total maximum static thrust of the drone to its weight
    evidence: Thrust-to-weight ratio (TWR): the ratio of the total maximum static thrust of the drone to its weight.
- OBSERVABLE  DRONE_TOTAL_MAXIMUM_STATIC_THRUST: term=Total maximum static thrust ; kind=force ; statistic=max ; aggregation=total ; over=propulsion_unit ; state=static ; definition=The sum of the maximum static thrusts of all propulsion units of the drone
    evidence: Total maximum static thrust: the sum of the maximum static thrusts of all propulsion units of the drone.
- OBSERVABLE  DRONE_WEIGHT: term=weight ; kind=force ; definition=The drone's weight used as the denominator of the thrust-to-weight ratio
    evidence: the ratio of the total maximum static thrust of the drone to its weight
- OBSERVABLE  ELECTRICAL_ENERGY: term=electrical energy ; kind=energy ; definition=Electrical energy supplied by the battery pack to the drone
    evidence: the rechargeable battery that supplies electrical energy to the drone
- OBSERVABLE  MOTOR_MAXIMUM_COMMAND: term=maximum command ; kind=other:command ; statistic=max ; definition=The maximum command received by the motors at full throttle
    evidence: the motors receive the maximum command
- OBSERVABLE  MOTOR_SPEED: term=motor speed ; kind=speed ; definition=Speed of the motor set by the speed controller
    evidence: the electronic controller of a propulsion unit that sets the motor speed
- OBSERVABLE  OPERATING_CONDITION: term=operating condition ; kind=enumeration ; enum_type=operating_condition_type ; definition=Operating condition defined as full throttle when the motors receive the maximum command
    evidence: Full throttle: the operating condition in which the motors receive the maximum command.
- OBSERVABLE  PROPELLER_NUMBER_OF_REVOLUTIONS: term=number of revolutions ; kind=number of revolutions ; definition=The number of complete turns of a propeller
    evidence: the number of revolutions of a propeller per unit of time
- OBSERVABLE  PROPELLER_ROTATIONAL_SPEED: term=Rotational speed ; kind=rotational frequency ; definition=The number of revolutions of a propeller per unit of time
    evidence: Rotational speed: the number of revolutions of a propeller per unit of time.
- OBSERVABLE  PROPULSION_UNIT_MAXIMUM_STATIC_THRUST: term=Maximum static thrust ; kind=force ; statistic=max ; aggregation=per_instance ; state=static ; definition=The largest thrust that a propulsion unit produces while the drone does not move
    evidence: Maximum static thrust: the largest thrust that a propulsion unit produces while the drone does not move.
- OBSERVABLE  PROPULSION_UNIT_THRUST: term=thrust ; kind=force ; definition=Thrust produced by a propulsion unit to lift the drone
    evidence: an assembly that produces thrust to lift the drone
- OBSERVABLE  UNIT_OF_TIME: term=unit of time ; kind=duration ; definition=The time unit over which propeller revolutions are expressed for rotational speed
    evidence: the number of revolutions of a propeller per unit of time
- RELATION    GLS_R1: expression=TWR = T / W ; symbols=TWR:drone_thrust_to_weight_ratio, T:drone_total_maximum_static_thrust, W:drone_weight
    evidence: Thrust-to-weight ratio (TWR): the ratio of the total maximum static thrust of the drone to its weight.
- RELATION    GLS_R2: expression=S = N / t ; symbols=S:propeller_rotational_speed, N:propeller_number_of_revolutions, t:unit_of_time
    evidence: Rotational speed: the number of revolutions of a propeller per unit of time.
- ENUMTYPE    OPERATING_CONDITION_TYPE: values=FULL_THROTTLE
    evidence: Full throttle: the operating condition in which the motors receive the maximum command.
- ENUMTYPE    TEST_TYPE: values=ENDURANCE_TEST
    evidence: Endurance test: a test in which the drone operates continuously to check its durability.

- CARRIES        DRONE -> PAYLOAD
    evidence: Payload: the goods that the drone transports.
- CARRIES        PAYLOAD_BAY -> PAYLOAD
    evidence: the compartment of the airframe in which the payload is carried
- CONSUMES       DRONE -> ELECTRICAL_ENERGY
    evidence: the rechargeable battery that supplies electrical energy to the drone
- CONSUMES       MOTOR -> MOTOR_MAXIMUM_COMMAND
    evidence: the motors receive the maximum command
- CONTAINS       AIRFRAME -> PAYLOAD_BAY: multiplicity=1
    evidence: the compartment of the airframe in which the payload is carried
- CONTAINS       DRONE -> AIRFRAME: multiplicity=1
    evidence: the load-bearing structure of the drone
- CONTAINS       DRONE -> PROPULSION_UNIT
    evidence: all propulsion units of the drone
- CONTAINS       PROPULSION_UNIT -> MOTOR: multiplicity=1
    evidence: the electric motor of a propulsion unit
- CONTAINS       PROPULSION_UNIT -> PROPELLER: multiplicity=1
    evidence: Propeller: the rotating blades of a propulsion unit.
- CONTAINS       PROPULSION_UNIT -> SPEED_CONTROLLER: multiplicity=1
    evidence: the electronic controller of a propulsion unit
- HAS_OBSERVABLE AIRFRAME -> AIRFRAME_LANDING_LOADS: stated=yes
    evidence: Landing loads: the forces that act on the airframe during landing.
- HAS_OBSERVABLE DRONE -> DRONE_TAKE_OFF_MASS: stated=yes
    evidence: the total mass of the drone at take-off
- HAS_OBSERVABLE DRONE -> DRONE_TEST: stated=no
    evidence: a test in which the drone operates continuously to check its durability
- HAS_OBSERVABLE DRONE -> DRONE_THRUST_TO_WEIGHT_RATIO: stated=no
    evidence: Thrust-to-weight ratio (TWR): the ratio of the total maximum static thrust of the drone to its weight.
- HAS_OBSERVABLE DRONE -> DRONE_TOTAL_MAXIMUM_STATIC_THRUST: stated=yes
    evidence: the total maximum static thrust of the drone
- HAS_OBSERVABLE DRONE -> DRONE_WEIGHT: stated=yes
    evidence: the total maximum static thrust of the drone to its weight
- HAS_OBSERVABLE MOTOR -> MOTOR_SPEED: stated=yes
    evidence: sets the motor speed
- HAS_OBSERVABLE MOTOR -> OPERATING_CONDITION: stated=no
    evidence: the operating condition in which the motors receive the maximum command
- HAS_OBSERVABLE PROPELLER -> PROPELLER_NUMBER_OF_REVOLUTIONS: stated=yes
    evidence: the number of revolutions of a propeller
- HAS_OBSERVABLE PROPELLER -> PROPELLER_ROTATIONAL_SPEED: stated=yes
    evidence: Rotational speed: the number of revolutions of a propeller per unit of time.
- HAS_OBSERVABLE PROPULSION_UNIT -> PROPULSION_UNIT_MAXIMUM_STATIC_THRUST: stated=yes
    evidence: the largest thrust that a propulsion unit produces while the drone does not move
- HAS_OBSERVABLE PROPULSION_UNIT -> PROPULSION_UNIT_THRUST: stated=yes
    evidence: Propulsion unit: an assembly that produces thrust to lift the drone.
- PRODUCES       BATTERY_PACK -> ELECTRICAL_ENERGY
    evidence: Battery pack: the rechargeable battery that supplies electrical energy to the drone.
- PRODUCES       PROPULSION_UNIT -> PROPULSION_UNIT_THRUST
    evidence: Propulsion unit: an assembly that produces thrust to lift the drone.

## mrs.txt  (1 text unit)

- SYSTEM      AIRFRAME: definition=Airframe whose mass is specified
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

- SYSTEM      PROPELLER: definition=Propeller with a rotational speed limit
    evidence: The rotational speed of each propeller shall not exceed 9000 rpm.
- SYSTEM      PROPULSION_UNIT: definition=Propulsion unit with a stated mass and a maximum static thrust limit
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
    evidence: Each propulsion unit has a mass
- HAS_OBSERVABLE PROPULSION_UNIT -> PROPULSION_UNIT_MAXIMUM_STATIC_THRUST: stated=yes
    evidence: The maximum static thrust of each propulsion unit

## sys.txt  (1 text unit)

- SYSTEM      DRONE: definition=Drone that shall carry a payload
    evidence: The drone shall carry a payload with a mass of 1.5 kg.
- SYSTEM      PAYLOAD: definition=Item to be carried by the drone
    evidence: The drone shall carry a payload with a mass of 1.5 kg.
- OBSERVABLE  DRONE_TAKE_OFF_MASS: term=take-off mass ; kind=mass ; state=take-off ; scope=+payload ; unit_as_written=kg ; definition=Take-off mass of the drone including the payload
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
    evidence: The take-off mass of the drone, including the payload
- HAS_OBSERVABLE PAYLOAD -> PAYLOAD_MASS: stated=yes
    evidence: a payload with a mass of 1.5 kg

## tst.txt  (1 text unit)

- SYSTEM      PROPELLER: definition=Propeller tested at full throttle
    evidence: each propeller completed 2400 revolutions in 15 s.
- OBSERVABLE  PROPELLER_REVOLUTIONS: term=revolutions ; kind=number of revolutions ; aggregation=per_instance ; definition=Number of revolutions completed by each propeller
    evidence: each propeller completed 2400 revolutions
- OBSERVABLE  PROPELLER_REVOLUTIONS_DURATION: kind=duration ; aggregation=per_instance ; unit_as_written=s ; definition=Time in which each propeller completed the reported revolutions
    evidence: each propeller completed 2400 revolutions in 15 s.
- OBSERVABLE  TEST: term=test ; kind=enumeration ; enum_type=test_type ; definition=Kind of test in which the result was reported
    evidence: In the endurance test
- OBSERVABLE  THROTTLE: term=throttle ; kind=enumeration ; enum_type=throttle_type ; definition=Throttle setting during the test
    evidence: at full throttle
- REQUIREMENT TST-01: modality=test ; when=test = ENDURANCE AND throttle = FULL ; when_text=In the endurance test at full throttle ; then=propeller_revolutions = 2400 AND propeller_revolutions_duration = 15[s]
    evidence: TST-01: In the endurance test at full throttle, each propeller completed 2400 revolutions in 15 s.
- ENUMTYPE    TEST_TYPE: values=ENDURANCE
    evidence: In the endurance test
- ENUMTYPE    THROTTLE_TYPE: values=FULL
    evidence: at full throttle

- COVERS         TST-01 -> PROPELLER_REVOLUTIONS
    evidence: each propeller completed 2400 revolutions in 15 s.
- COVERS         TST-01 -> PROPELLER_REVOLUTIONS_DURATION
    evidence: each propeller completed 2400 revolutions in 15 s.
- COVERS         TST-01 -> TEST
    evidence: In the endurance test
- COVERS         TST-01 -> THROTTLE
    evidence: at full throttle
- HAS_OBSERVABLE PROPELLER -> PROPELLER_REVOLUTIONS: stated=yes
    evidence: each propeller completed 2400 revolutions
- HAS_OBSERVABLE PROPELLER -> PROPELLER_REVOLUTIONS_DURATION: stated=yes
    evidence: each propeller completed 2400 revolutions in 15 s.

## Issues (0)


Wrote 136 records to out/x4_closed_kinds/run1/raw_records.json
