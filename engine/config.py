"""Every constant of the simulation, in one place."""
GRID = 128            # cells per side
CELL_M = 50.0         # metres per cell, so a map is 6.4 km wide
HORIZON_MIN = 180     # the AI answers "180 or more" beyond this

# Fire spread, adapted from the Alexandridis cellular automaton.
P0 = 0.58             # base probability
C1, C2 = 0.10, 0.131  # wind. Published C1 is 0.045: raised here so that the front
                       # clearly speeds up with wind. Not fitted on real fires.
SLOPE_A = 0.078       # slope, per degree
STEP_T_MIN = 15.0     # our choice: minutes that P0 refers to on a 50 m cell
BURN_MIN = 25         # our choice: minutes a cell keeps burning

# (p_veg, p_den) by ESA WorldCover class. The pairs reuse the levels of the
# published model; matching them to WorldCover classes is our own choice.
FUEL = {
    10: (0.4, 0.0),    # trees
    20: (0.0, 0.0),    # shrubs
    30: (0.0, -0.4),   # grass
    40: (-0.3, -0.4),  # crops
    50: (-0.8, -0.4),  # built-up
    90: (-0.3, -0.4),  # wetland
    95: (-0.3, -0.4),  # mangrove
    100: (0.0, -0.4),  # moss, lichen
}                      # bare soil, snow and water do not burn

# Drones (our assumptions, small quadcopters)
DRONE_COUNT = 3             # same number everywhere in the app
DRONE_SPEED_M_MIN = 720.0   # 12 m/s
DRONE_VIEW_M = 200.0        # radius seen on the ground
DETECT_P = 0.95             # chance to see a burning cell under the drone
FIRST_FLIGHT_MIN = 10       # minutes between ignition and take-off

# Evacuation (our assumptions, to be replaced by local data)
PREP_MIN = 10.0             # minutes to warn people and leave
ROAD_KMH = 25.0
PEOPLE_PER_BUILT_CELL = 10.0  # about 4,000 people per km2 of buildings
PEOPLE_PER_MIN = 25.0       # what one road can carry
