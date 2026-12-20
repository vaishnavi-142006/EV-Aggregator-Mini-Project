# Charging Cost & Duration Formulas (INR)

EV Aggregator calculates charging estimates transparently on the backend:

1. **Required Energy (kWh)** = `Battery Capacity (kWh) × (Target % − Current %) / 100`
2. **Billable Energy (kWh)** = `Required Energy / Charging Efficiency` (default efficiency: 90%, accounting for AC/DC conversion losses without double counting)
3. **Effective Charging Power (kW)** = `min(Charger Power Rating, Vehicle Max Charging Power)`
4. **Estimated Charging Duration (hours)** = `Billable Energy / Effective Charging Power`
5. **Estimated Charging Cost (INR)** = `Billable Energy × Price per kWh`

## Example
For a 40 kWh EV charging from 20% to 80% on a 7.4 kW AC charger at ₹14/kWh:
- Required Energy = 40 × 0.60 = 24.0 kWh
- Billable Energy (at 90% efficiency) = 26.67 kWh
- Estimated Time = 26.67 / 7.4 ≈ 3.6 hours
- Estimated Cost = 26.67 × ₹14 ≈ ₹373.33
