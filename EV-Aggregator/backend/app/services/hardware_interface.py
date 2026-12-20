from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal


@dataclass
class TelemetryReading:
    energy_delivered_kwh: Decimal
    power_kw: Decimal
    battery_pct: Decimal
    source: str
    is_simulated: bool


class ChargerHardwareInterface(ABC):
    """Hardware abstraction layer prepared for future OCPP 1.6J / 2.0.1 EVSE integration."""

    @abstractmethod
    def start_transaction(self, station_id: int, connector_id: int, booking_reference: str) -> str:
        ...

    @abstractmethod
    def read_telemetry(
        self,
        initial_battery_pct: Decimal,
        target_battery_pct: Decimal,
        battery_capacity_kwh: Decimal,
        effective_power_kw: Decimal,
        elapsed_seconds: int,
    ) -> TelemetryReading:
        ...

    @abstractmethod
    def stop_transaction(self, transaction_ref: str) -> bool:
        ...


class SimulatedChargerAdapter(ChargerHardwareInterface):
    """Academic demonstration simulator computing realistic EV charging curves."""

    def start_transaction(self, station_id: int, connector_id: int, booking_reference: str) -> str:
        return f"SIM-{station_id}-{connector_id}-{booking_reference}"

    def read_telemetry(
        self,
        initial_battery_pct: Decimal,
        target_battery_pct: Decimal,
        battery_capacity_kwh: Decimal,
        effective_power_kw: Decimal,
        elapsed_seconds: int,
    ) -> TelemetryReading:
        hours = Decimal(elapsed_seconds) / Decimal("3600")
        raw_energy = (effective_power_kw * hours).quantize(Decimal("0.001"))
        max_needed_energy = (
            battery_capacity_kwh * (target_battery_pct - initial_battery_pct) / Decimal("100")
        ).quantize(Decimal("0.001"))

        delivered = min(raw_energy, max(Decimal("0.000"), max_needed_energy))
        pct_gain = Decimal("0")
        if battery_capacity_kwh > 0:
            pct_gain = (delivered / battery_capacity_kwh) * Decimal("100")
        current_pct = min(target_battery_pct, (initial_battery_pct + pct_gain).quantize(Decimal("0.01")))

        return TelemetryReading(
            energy_delivered_kwh=delivered,
            power_kw=effective_power_kw,
            battery_pct=current_pct,
            source="simulator",
            is_simulated=True,
        )

    def stop_transaction(self, transaction_ref: str) -> bool:
        return True


class OCPPChargerStubAdapter(ChargerHardwareInterface):
    """Placeholder interface for future OCPP WebSocket central system integration."""

    def start_transaction(self, station_id: int, connector_id: int, booking_reference: str) -> str:
        raise NotImplementedError("Physical OCPP EVSE gateway is not connected in academic demo mode.")

    def read_telemetry(
        self,
        initial_battery_pct: Decimal,
        target_battery_pct: Decimal,
        battery_capacity_kwh: Decimal,
        effective_power_kw: Decimal,
        elapsed_seconds: int,
    ) -> TelemetryReading:
        raise NotImplementedError("Physical OCPP EVSE gateway is not connected in academic demo mode.")

    def stop_transaction(self, transaction_ref: str) -> bool:
        raise NotImplementedError("Physical OCPP EVSE gateway is not connected in academic demo mode.")


def get_hardware_adapter() -> ChargerHardwareInterface:
    return SimulatedChargerAdapter()
