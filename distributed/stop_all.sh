#!/bin/bash
# Stops every machine of the distributed simulator (SIGINT, like Ctrl+C).
pkill -INT -f "distributed/(environment|actuator|ml_unit|spark_unit|controller|thermostat|user_station|attacker).py"
echo "machines arretees"
